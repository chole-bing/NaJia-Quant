"""P-A · Runner：唯一允许写 ledger 的入口。

固定四步（P-A 卡 §三 P-A.4）：
  1. 提假设（20 条，每条带经济逻辑 + 表达式）
  2. 编译去重 —— 编译失败或 expr_hash 重复 → 丢弃，**不计入 N**
  3. 实回测（≤30 个）—— 过 Runner，逐条写 ledger.trials
  4. 筛选与变异 —— 过闸门进精英池，其余按 §四 规则变异

禁止：跳过 Runner 直接调 backtest.py / 直接 evaluate 后自报数字。
"""
from __future__ import annotations

import json
from dataclasses import dataclass, field
from pathlib import Path

import numpy as np
import pandas as pd

from . import dsl, evaluate, gates, ops
from .backtest import run_portfolio
from .ledger import Ledger

ROOT = Path(__file__).resolve().parents[1]
RUN_ID = "RUN-001"
TOP_N = 5


@dataclass
class TrialOutcome:
    ok: bool
    trial_id: str | None
    expr: str
    reason: str = ""
    metrics: dict = field(default_factory=dict)
    verdicts: list = field(default_factory=list)
    passed_all: bool = False
    daily_net: pd.Series | None = None
    factor_values: pd.DataFrame | None = None  # 轮末补算 G8 用（DR8-01=C）


def load_pool_mask(pool_path: Path, panel) -> pd.DataFrame:
    """把 pool_snapshot 的 in_pool 转成 date × code 的布尔宽表。"""
    snap = pd.read_parquet(pool_path, columns=["date", "code", "in_pool"])
    snap["date"] = pd.to_datetime(snap["date"])
    wide = snap.pivot(index="date", columns="code", values="in_pool")
    wide = wide.reindex(index=panel.dates, columns=panel.codes)
    return wide.fillna(False).astype(bool)


class Runner:
    def __init__(self, panel, pool_mask: pd.DataFrame | None, ledger: Ledger,
                 run_id: str = RUN_ID, top_n: int = TOP_N,
                 start_date=None, end_date=None, snapshot_id: str | None = None):
        self.panel = panel
        self.mask = pool_mask
        self.ledger = ledger
        self.run_id = run_id
        self.top_n = top_n
        self.start_date = start_date
        self.end_date = end_date
        self.snapshot_id = snapshot_id
        self.window_days = len(panel.dates)
        self.existing_factors: dict[str, pd.DataFrame] = {}

    # ------------------------------------------------------------ 主流程
    def _write_ic_series(self, trial_id: str, ic: pd.Series, rank_ic: pd.Series,
                         n_cross: pd.Series) -> Path:
        """runs/<RUN>/ic/<trial_id>.parquet，列 date/ic/rank_ic/n_cross。

        P-A §四：第二方复算 t_IC 只认这个文件，不认 results 表里的聚合自报值。
        """
        out = ROOT / "runs" / self.run_id / "ic"
        out.mkdir(parents=True, exist_ok=True)
        df = pd.DataFrame({
            "date": pd.DatetimeIndex(ic.index),
            "ic": ic.to_numpy(dtype=float),
            "rank_ic": rank_ic.reindex(ic.index).to_numpy(dtype=float),
            "n_cross": n_cross.reindex(ic.index).to_numpy(dtype="int64"),
        })
        p = out / f"{trial_id}.parquet"
        df.to_parquet(p, index=False)
        return p

    def run_trial(self, expr: str, round_no: int, params: dict | None = None,
                  dryrun: bool = False) -> TrialOutcome:
        # ---- 2a. 编译（失败不算 trial）----
        try:
            ast = dsl.compile_expr(expr, n_codes=len(self.panel.codes))
        except dsl.DSLError as e:
            return TrialOutcome(False, None, expr, reason=f"compile: {e}")

        h = dsl.expr_hash(expr)
        # ---- 2b. 去重（重复不算 trial）----
        if self.ledger.exists_hash(h, self.run_id):
            return TrialOutcome(False, None, expr, reason="duplicate expr_hash")

        # ---- 3a. pending 行（单独事务）----
        tid = self.ledger.begin_trial(
            run_id=self.run_id, round_no=round_no, expr=expr, expr_hash=h,
            params=params, start_date=self.start_date, end_date=self.end_date,
            snapshot_id=self.snapshot_id, dryrun=dryrun,
        )

        try:
            # ---- 3b. 回测 ----
            fac = ops.evaluate(ast, self.panel.data)
            if self.mask is not None:
                fac_used = fac.where(self.mask.reindex_like(fac).fillna(False).astype(bool))
            else:
                fac_used = fac

            ret = evaluate.forward_return(self.panel["open"])
            ic = evaluate.ic_series(fac_used, ret)
            ric = evaluate.rank_ic_series(fac_used, ret)
            bt = run_portfolio(fac_used, self.panel, top_n=self.top_n, min_n=20,
                               mask=None, )

            # 日频 IC 序列落盘：第二方复算 t_IC 只认这个文件（P-A §四）
            n_cross = (fac_used.notna() & ret.reindex_like(fac_used).notna()).sum(axis=1)
            self._write_ic_series(tid, ic, ric, n_cross)

            metrics = {
                "ic_mean": float(ic.mean()),
                "rank_ic_mean": float(ric.mean()),
                "icir": evaluate.icir(ic),
                "sharpe": bt["sharpe"],
                "mdd": bt["mdd"],
                "turnover": bt["turnover_mean"],
                "trades": bt["trades"],
                "cost_adj_ret": bt["cost_adj_ret"],
            }

            if dryrun:
                # 草稿阶段：指标字段代码层强制置空
                metrics = {k: None for k in metrics}

            # ---- 3c. results + done（同一事务）----
            self.ledger.finish_trial(tid, metrics)
        except Exception as e:  # 跑崩：删掉 pending，不算 trial
            self.ledger.conn.execute("DELETE FROM trials WHERE trial_id=?", [tid])
            return TrialOutcome(False, None, expr, reason=f"runtime: {type(e).__name__}: {e}")

        # ---- 4. 闸门 ----
        verdicts: list = []
        passed_all = False
        if not dryrun:
            n_days = int(ric.notna().sum())
            t_stat = (float(ric.mean() / (ric.std(ddof=1) / np.sqrt(n_days)))
                      if n_days > 1 and ric.std(ddof=1) > 0 else float("nan"))
            ctx = gates.GateContext(
                executed=True, n_days=n_days,
                cost_adj_ret=float(bt["cost_adj_ret"]), t_stat=t_stat,
                daily_returns=bt["daily_net"], n_trials=max(self.ledger.dsr_denominator(self.run_id), 1),
                ic=ric, factor_values=fac_used,
                existing_factors=dict(self.existing_factors),
                # PBO 不在这里传：它需要整轮候选的收益矩阵，由 run_round() 轮末统一补算并回写。
                # 此处留默认（未算）→ gate_g6 落 status=PENDING/passed=null，绝不返回 False。
                window_trading_days=self.window_days,
                n_cross=n_cross,
            )
            verdicts = gates.run_gates(ctx)
            passed_all = gates.all_passed(verdicts)
            self.ledger.write_verdicts(tid, verdicts)

        return TrialOutcome(True, tid, expr, metrics=metrics,
                            verdicts=verdicts, passed_all=passed_all,
                            daily_net=bt["daily_net"], factor_values=fac_used)

    # ------------------------------------------------------------ 批量
    def run_round(self, hypotheses: list[dict], round_no: int,
                  max_trials: int = 30) -> dict:
        """跑一轮：编译去重 → 实回测（≤ max_trials）→ 汇总。"""
        seen: set[str] = set()
        outcomes: list[TrialOutcome] = []
        dropped: list[tuple[str, str]] = []

        for hy in hypotheses:
            expr = hy["expr"]
            if len(outcomes) >= max_trials:
                dropped.append((expr, "round cap reached"))
                continue
            if expr in seen:
                dropped.append((expr, "dup in round"))
                continue
            seen.add(expr)
            out = self.run_trial(expr, round_no, params=hy.get("params"))
            if not out.ok:
                dropped.append((expr, out.reason))
                continue
            outcomes.append(out)
            if out.passed_all:
                fac = ops.evaluate(dsl.compile_expr(expr, n_codes=len(self.panel.codes)),
                                   self.panel.data)
                self.existing_factors[expr] = fac

        # ---- 轮末统一补算 PBO 并回写 G6 ----
        # 不能在第 155 行直接传 nan：那会让每条新 trial 的 G6 恒 FAIL（审计 2026-11-16 指出的漏项）。
        # 选法 a：用**本轮**候选的日收益矩阵现算 CSCV，回写到每条 trial。
        pbo = float("nan")
        rets = {o.trial_id: o.daily_net for o in outcomes
                if o.daily_net is not None and len(o.daily_net) > 2}
        if len(rets) >= 2:
            mat = pd.concat(rets, axis=1).dropna()
            if len(mat) >= 32:
                pbo = gates.pbo_cscv(mat.to_numpy(), n_blocks=16, max_combos=2000)
        if np.isfinite(pbo):
            for o in outcomes:
                newv = []
                for v in o.verdicts:
                    if v.gate_id == "G6":
                        newv.append(gates.GateResult(
                            "G6", pbo < gates.PBO_MAX, float(pbo), f"< {gates.PBO_MAX}",
                            f"PBO={pbo:.4f}（CSCV S=16，{mat.shape[0]} 天 × {mat.shape[1]} 候选）"))
                    else:
                        newv.append(v)
                o.verdicts = newv
                o.passed_all = gates.all_passed(newv)
                self.ledger.write_verdicts(o.trial_id, newv)

        # ---- 轮末按本轮全部 trial 的 Sharpe 分布重算 G5（R1-04）----
        # 跑批途中 ctx.trial_sharpes 只能为空（单条 trial 拿不到整批分布）→ var_sr=0、
        # DSR 的方差项整块消失，多试几次对判定几乎没影响。批次收尾在这里补齐，
        # sr_arr 口径与 scripts/pa4_regrade.py:89-91 一致（日频、未年化、std>0 才收）。
        sr_arr = np.array([float(s.mean() / s.std(ddof=1)) for s in rets.values()
                           if s.std(ddof=1) > 0]) if rets else np.array([])
        if len(sr_arr) > 2:
            n_tr = max(self.ledger.dsr_denominator(self.run_id), 1)
            for o in outcomes:
                if o.daily_net is None or len(o.daily_net) < 3:
                    continue
                g5 = gates.g5_recompute(o.daily_net, sr_arr, n_tr)
                o.verdicts = [g5 if v.gate_id == "G5" else v for v in o.verdicts]
                o.passed_all = gates.all_passed(o.verdicts)
                self.ledger.write_verdicts(o.trial_id, o.verdicts)

        # ---- 轮末补算 G8（ruling_8 DR8-01=C）----
        # 跑批途中库里没有可比对因子 → _g8 只能落 status=RETIRED / passed=null /
        # value=null（「首因子」是事实，不是 0.0）。轮末若本批已有 ≥2 个因子，就用
        # 真实 Spearman 重算并回写；others 必须排除自身，否则 rho 恒为 1。
        pool = {o.expr: o.factor_values for o in outcomes if o.factor_values is not None}
        n_g8_filled = 0
        if len(pool) >= 2:
            for o in outcomes:
                others = {k: v for k, v in pool.items() if k != o.expr}
                if o.factor_values is None or not others:
                    continue
                g8 = gates.g8_recompute(o.factor_values, others)
                o.verdicts = [g8 if v.gate_id == "G8" else v for v in o.verdicts]
                o.passed_all = gates.all_passed(o.verdicts)
                self.ledger.write_verdicts(o.trial_id, o.verdicts)
                n_g8_filled += 1

        return {
            "round_no": round_no,
            "n_hypotheses": len(hypotheses),
            "n_trials": self.ledger.dsr_denominator(self.run_id),
            "n_dropped": len(dropped),
            "dropped": dropped,
            "outcomes": outcomes,
            "n_passed_all": sum(1 for o in outcomes if o.passed_all),
            "ledger_trials": self.ledger.count_trials(self.run_id),
            "pbo": None if not np.isfinite(pbo) else float(pbo),
            "n_g8_filled": n_g8_filled,
        }


def write_round_file(out_dir: Path, result: dict) -> Path:
    """把本轮结果落 round_NN.json（不含收益装饰，只记事实）。"""
    out_dir = Path(out_dir)
    out_dir.mkdir(parents=True, exist_ok=True)
    payload = {
        "round_no": result["round_no"],
        "n_hypotheses": result["n_hypotheses"],
        "n_trials": result["n_trials"],
        "n_dropped": result["n_dropped"],
        "dropped": [{"expr": e, "reason": r} for e, r in result["dropped"]],
        "n_passed_all": result["n_passed_all"],
        "ledger_trials": result["ledger_trials"],
        # HR-11：PBO 是**逐轮**属性（每轮候选集不同），落在这里；产物顶层不许再放一个。
        "pbo": result.get("pbo"),
        "trials": [
            {
                "trial_id": o.trial_id,
                "expr": o.expr,
                "metrics": {k: (None if v is None else float(v)) for k, v in o.metrics.items()},
                "gates": [v.as_dict() for v in o.verdicts],
                "passed_all": o.passed_all,
            }
            for o in result["outcomes"]
        ],
    }
    p = out_dir / f"round_{result['round_no']:02d}.json"
    p.write_text(json.dumps(payload, ensure_ascii=False, indent=2), encoding="utf-8")
    return p
