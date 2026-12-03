# coding: utf-8
"""P-B 批量产线唯一入口。任何 agent 接手只跑这里，不直接调子模块。

设计前提（来自 59 号 §一 的用户四答）
--------------------------------------------------------------------------
- 源码会**持续增长**、数量不定 → 一切操作按"批"设计，不许有"一个一个手工转"的路径
- 执行方会**换**（WorkBuddy agent → dsh → 新 agent）→ 状态必须落盘，不许存在
  agent 的上下文里；任何 agent 读完 `status` 都能接手
- 审查 agent **全量检查**，不抽样 → 每个包都要能被独立复算（见 check_pkg.py）

命令（六个，别加第七个）
--------------------------------------------------------------------------
    python -m b.batch ingest   --from inbox/
    python -m b.batch run      --to S2
    python -m b.batch status   [--brief]
    python -m b.batch apply-map --file _ledger/AWAITING_MAP.csv
    python -m b.batch run      --from S3 --to S7
    python -m b.batch lock     --status | --release --reason "..."

退出码（机器可判，59 号 §五）
--------------------------------------------------------------------------
    0  全部成功
    1  有失败项，但已跑完全部
    2  环境阻塞（kh 锁被占 / 数据缺），记 X4，**不许自动重试**
    3  契约冲突（撞到 P-B 没定义的情况），**停下 RAISE，不许自己解释**

幂等三铁律
--------------------------------------------------------------------------
1. `item_id` 由**原文内容**算（不是文件名、不是时间）→ 同一份源码投十次只入一次
2. `state.json` 是**唯一**真源，任何阶段只读它决定下一步
3. 重跑某阶段时，**先删该阶段及之后的产物**再写；不许留着旧产物让状态假装前进
"""
from __future__ import annotations

import argparse
import csv
import hashlib
import json
import os
import re
import secrets
import shutil
import socket
import sys
from dataclasses import dataclass
from datetime import datetime
from pathlib import Path

from b.lib import normalize
from b.parser import funcs as F
from b.parser import strip as S
from b.parser import tokenize as T
from b.translate import emit_kh
from b.verify import compare as C
from b.verify import run_kh as RK

# ---------------------------------------------------------------------------
# 常量
# ---------------------------------------------------------------------------

B_ROOT = Path(__file__).resolve().parent
WORK = B_ROOT / "work"
LEDGER = B_ROOT / "_ledger"
INBOX_CSV = LEDGER / "INBOX.csv"
AWAIT_CSV = LEDGER / "AWAITING_MAP.csv"
BOUNDARY_CSV = LEDGER / "BOUNDARY.csv"
GATE_MAX_AGE_H = 24          # 挑战时效：超过就作废，必须重发

# 模块边界（用户 2026-11-19 裁定，方案甲）：B 只收**有买卖信号的交易系统**，
# 指标类公式明确不纳入。裁定原文与理由见 b/BOUNDARY.md。
# 注意：`bool_candidates` 只能数出"语法上的布尔量"，数不出"哪个是买卖信号"——
# 后者是人的裁定（S2 人工闸本来就是这个职责）。所以边界判定分两层：
#   1) 机器可判的：一个布尔量都没有 → 直接非交易系统；
#   2) 人工已裁定的：`_ledger/BOUNDARY.csv` 里登记过的条目（带裁定人/时间/依据）。
# 两层都在函数白名单扫描**之前**生效，这样报错指向"这不是策略"，而不是
# "缺个函数 CONST"。
BOUNDARY_REASON = ("非交易系统公式：无买卖信号候选"
                   "（B 模块边界 2026-11-19：只收有买卖信号的交易系统，指标类公式不纳入）")
BOUNDARY_COLS = ["item_id", "src_name", "formula_hash", "class", "reason",
                 "decided_by", "decided_at", "doc"]


def gate_path() -> Path:
    """挑战文件位置。必须**运行时**取，不能用模块级常量：
    `_e2e_w3` 会重定向 LEDGER 做隔离，常量在 import 时就绑死了，会把挑战漏写到真实账本。"""
    return LEDGER / "gate_challenge.json"
INBOX_COLS = ["item_id", "src_name", "src_sha256", "ingested_at", "orig_lines", "note"]
AWAIT_COLS = ["item_id", "src_name", "candidate_var", "semantic",
              "triggers_250d", "kind", "decision", "expr_kind"]

S_NORMAL = ["S0", "S1", "S2", "S3", "S4", "S5", "S6", "S7"]
S_TERMINAL = ["X1", "X2", "X3", "X4", "X9"]
S_ALL = S_NORMAL + S_TERMINAL

# 契约（61 号 §2）只定义了 0/1/2/3，其中 2 = **参数错**。
# 旧实现让 EXIT_ENV = 2 去表示"kh 锁被占"，等于把"环境不可用"伪装成"参数错"，
# 自动化按契约分流会去改参数或无效重试。契约里没有这一档，就不许借号：
# 锁被占按"失败"上报（1），并在 stdout 写明原因。若确需区分，应由契约新增一个码。
EXIT_OK, EXIT_FAIL, EXIT_CONTRACT = 0, 1, 3
EXIT_ENV = EXIT_FAIL          # 环境不可用 → 归入失败，不再借用 2


class ContractGap(Exception):
    """撞到契约没定义的情况 → 退出码 3，停下 RAISE。"""


# ---------------------------------------------------------------------------
# 一、state.json
# ---------------------------------------------------------------------------

def _now() -> str:
    """ISO 时间戳，**必须带微秒**。

    原因：check_pkg C4 用 `confirmed_at > generated_at` 判"勾选是否发生在候选生成
    之后"，用来抓"AI 先编 signal_map 再补 candidates"这类伪造。秒级精度下，
    S2 与 apply-map 在同一秒内会取到相同字符串 → 合法流程被判伪造。
    """
    return datetime.now().isoformat(timespec="microseconds")


@dataclass
class Item:
    item_id: str
    src_name: str
    state: str
    dir: Path

    @property
    def state_path(self) -> Path:
        return self.dir / "state.json"

    def load(self) -> dict:
        if not self.state_path.exists():
            raise ContractGap(f"{self.item_id} 缺 state.json（state 只能从文件读，不许推断）")
        return json.loads(self.state_path.read_text(encoding="utf-8"))

    def save(self, d: dict) -> None:
        d["updated_at"] = _now()
        self.dir.mkdir(parents=True, exist_ok=True)
        self.state_path.write_text(json.dumps(d, ensure_ascii=False, indent=2),
                                   encoding="utf-8", newline="\n")
        self.state = d.get("state", self.state)

    def advance(self, new_state: str, **extra) -> dict:
        d = self.load()
        d.setdefault("history", []).append({"from": d.get("state"), "to": new_state,
                                            "at": _now()})
        d.update(extra)
        d["state"] = new_state
        self.save(d)
        return d

    def fail(self, terminal: str, reason: str, **extra) -> dict:
        if terminal not in S_TERMINAL:
            raise ValueError(f"{terminal} 不是终态")
        return self.advance(terminal, reason=reason, **extra)


def all_items() -> list[Item]:
    if not WORK.exists():
        return []
    out: list[Item] = []
    for d in sorted(WORK.iterdir()):
        if not d.is_dir() or not (d / "state.json").exists():
            continue
        try:
            st = json.loads((d / "state.json").read_text(encoding="utf-8"))
        except Exception:  # noqa: BLE001
            continue
        out.append(Item(d.name, st.get("src_name", ""), st.get("state", "?"), d))
    return out


def _reset_from(item: Item, stage: str) -> None:
    """重跑某阶段前的清理（幂等铁律 3）：删该阶段及之后的所有产物。

    只删**本 item 目录内、本产线命名**的文件，不做通配递归删除。
    """
    stage_files = {
        "S1": ["01_strip.json", "01_strip.md"],
        "S2": ["02_candidates.json"],
        "S4": ["04_strategy.py", "04_config.kh"],
        "S5": ["05_backtest.json", "05_result_dir.txt"],
        "S6": ["06_compare.json"],
        "S7": ["07_package.json"],
    }
    idx = S_NORMAL.index(stage)
    for s in S_NORMAL[idx:]:
        for name in stage_files.get(s, []):
            p = item.dir / name
            if p.exists():
                p.unlink()


# ---------------------------------------------------------------------------
# 二、ingest
# ---------------------------------------------------------------------------

def _read_text_any(p: Path) -> tuple[str, str]:
    text, enc = normalize.decode_bytes(p.read_bytes())
    return text, enc


def _ensure_ledger() -> None:
    LEDGER.mkdir(parents=True, exist_ok=True)
    if not INBOX_CSV.exists():
        with INBOX_CSV.open("w", encoding="utf-8-sig", newline="") as f:
            csv.writer(f, lineterminator="\n").writerow(INBOX_COLS)


def _inbox_rows() -> list[dict]:
    if not INBOX_CSV.exists():
        return []
    with INBOX_CSV.open("r", encoding="utf-8-sig", newline="") as f:
        return list(csv.DictReader(f))


def cmd_ingest(src_dir: Path, *, verbose: bool = True) -> int:
    """inbox/ 下所有新 .txt → S0。同内容只入一次（item_id 由内容算）。"""
    _ensure_ledger()
    if not src_dir.exists():
        raise ContractGap(f"入库目录不存在：{src_dir}")
    known = {r["item_id"] for r in _inbox_rows()}
    files = sorted([p for p in src_dir.iterdir()
                    if p.is_file() and p.suffix.lower() in (".txt", ".tdx", ".formula")])
    added = skipped = 0
    for p in files:
        raw = p.read_bytes()
        try:
            text, enc = normalize.decode_bytes(raw)
        except Exception as e:  # noqa: BLE001
            if verbose:
                print(f"  SKIP {p.name}: 解码失败 {e}")
            skipped += 1
            continue
        iid = normalize.item_id(raw)
        if iid in known:
            if verbose:
                print(f"  = {p.name} → {iid}（已入库，跳过）")
            skipped += 1
            continue

        norm = normalize.normalize(text)
        d = WORK / iid
        d.mkdir(parents=True, exist_ok=True)
        with (d / "source.txt").open("w", encoding="utf-8", newline="\n") as _f:
            _f.write(norm)
        Item(iid, p.name, "S0", d).save({
            "item_id": iid, "src_name": p.name, "state": "S0",
            "src_sha256": normalize.raw_sha256(raw),
            "formula_hash": normalize.formula_hash(text),
            "encoding": enc,
            "ingested_at": _now(), "history": [],
        })
        with INBOX_CSV.open("a", encoding="utf-8-sig", newline="") as f:
            csv.writer(f, lineterminator="\n").writerow([iid, p.name, normalize.raw_sha256(raw),
                                    _now(), len(norm.splitlines()), f"enc={enc}"])
        known.add(iid)
        added += 1
        if verbose:
            print(f"  + {p.name} → {iid}（{len(norm.splitlines())} 行，{enc}）")

    print(f"\n入库：新增 {added} / 跳过 {skipped}（共扫描 {len(files)} 个文件）")
    return EXIT_OK if added or skipped else EXIT_OK


# ---------------------------------------------------------------------------
# 三、S0 → S2（纯代码，不需要人也不需要模型）
# ---------------------------------------------------------------------------

BASE_ENV_NAMES = ("CLOSE", "OPEN", "HIGH", "LOW", "VOL")


def _strip_failure_reason(res: S.StripResult) -> str:
    hits = res.residual_hits[:3]
    return f"剥离后仍有 {len(res.residual_hits)} 处画图残留：{hits}"


def _boundary_rows() -> list[dict]:
    if not BOUNDARY_CSV.exists():
        return []
    with BOUNDARY_CSV.open("r", encoding="utf-8-sig", newline="") as f:
        return list(csv.DictReader(f))


def _boundary_lookup(item_id: str, formula_hash: str) -> dict | None:
    """查人工已裁定的边界条目。item_id（由内容算）优先，formula_hash 兜底。

    这里**不**推断“这条像指标”：边界是人的裁定，登记表就是裁定的凭据。
    登记表缺失 → 返回 None，退回机器可判的那一层，不会静默把条目吞掉。
    """
    rows = _boundary_rows()
    by_hash = None
    for r in rows:
        if (r.get("item_id") or "").strip() == item_id:
            return r
        if formula_hash and (r.get("formula_hash") or "").strip() == formula_hash:
            by_hash = r
    return by_hash


def _write_candidates_doc(it: Item, res, prog, cands: list[dict]) -> None:
    """落 02_candidates.json。边界判定也要留证：`candidates` 全列出来，
    让审查方自己看"这些布尔量到底是不是买卖信号"，而不是只信一句 reason。
    """
    st = it.load()
    doc = {
        "item_id": it.item_id,
        "src_name": it.src_name,
        "formula_hash": st.get("formula_hash"),
        "orig_lines": res.orig_lines,
        "clean_lines": res.clean_lines,
        "n_stmt": len(prog.stmts),
        "candidates": cands,
        "has_bool": bool(cands),
        "funcs_used": emit_kh._scan_funcs(prog),
        # step7 会删掉"从未被引用"的中间变量（P-B §四 规定）。这类变量可能是
        # 用户真正想用的信号，所以必须显式列出来给人看，不能静默消失。
        "dropped_unreferenced": list(res.orphan_assign_dropped),
        "generated_at": _now(),
    }
    (it.dir / "02_candidates.json").write_text(
        json.dumps(doc, ensure_ascii=False, indent=2), encoding="utf-8", newline="\n")


def _boundary_hit(it: Item, cands: list[dict]) -> dict | None:
    """命中模块边界 → 返回边界记录；否则 None。**必须在白名单扫描之前调用。**"""
    st = it.load()
    rec = _boundary_lookup(it.item_id, str(st.get("formula_hash") or ""))
    if rec is not None:
        return {**rec, "hit_by": "ledger(人工裁定)"}
    if not cands:
        # 机器可判的那一半：连一个语法布尔量都没有，不可能是交易系统
        return {"class": "no_bool_candidate", "reason": BOUNDARY_REASON,
                "decided_by": "machine", "decided_at": _now(),
                "doc": "b/BOUNDARY.md", "hit_by": "machine(零布尔量)"}
    return None


def cmd_run_to_s2(*, verbose: bool = True) -> tuple[int, dict]:
    """S0 → S1（剥离）→ S2（候选）。全程确定性代码。

    前置的**模块边界判定**（2026-11-19 用户裁定，方案甲）必须早于函数白名单扫描：
    否则"这条公式不是策略"会被报成"缺个函数 CONST"，把排查方向指到白名单上。
    `bool_candidates` 只看语法，解析成功就能算，所以这个顺序是可行的。
    """
    items = [i for i in all_items() if i.state == "S0"]
    stats = {"ok": 0, "X1": 0, "X9": 0, "X9b": 0, "skipped": 0}
    for it in items:
        _reset_from(it, "S1")
        text = (it.dir / "source.txt").read_text(encoding="utf-8")

        # ---- S1 剥离 ----
        st = it.load()
        try:
            res = S.strip(text)
        except Exception as e:  # noqa: BLE001
            it.fail("X1", f"剥离异常：{e}")
            stats["X1"] += 1
            if verbose:
                print(f"  X1 {it.src_name}: 剥离异常 {e}")
            continue
        (it.dir / "01_strip.json").write_text(
            json.dumps(res.as_dict(), ensure_ascii=False, indent=2), encoding="utf-8", newline="\n")
        (it.dir / "01_strip.md").write_text(res.log_markdown(), encoding="utf-8", newline="\n")
        if not res.passed:
            it.fail("X1", _strip_failure_reason(res),
                    clean_lines=res.clean_lines, orig_lines=res.orig_lines)
            stats["X1"] += 1
            if verbose:
                print(f"  X1 {it.src_name}: {_strip_failure_reason(res)}")
            continue

        # ---- 解析 + 候选 ----
        try:
            prog = T.parse(res.clean_text)
        except Exception as e:  # noqa: BLE001
            it.fail("X1", f"语法解析失败：{e}")
            stats["X1"] += 1
            if verbose:
                print(f"  X1 {it.src_name}: 解析失败 {e}")
            continue

        # Q7 未来函数：一票否决
        fut = T.check_future(prog)
        if fut:
            it.fail("X1", f"Q7 未来函数一票否决：{fut[:2]}", q7=fut)
            stats["X1"] += 1
            if verbose:
                print(f"  X1 {it.src_name}: 未来函数 {fut[:1]}")
            continue

        # ---- 模块边界（2026-11-19 用户裁定）先于函数白名单 ----
        # 顺序很重要：指标类公式常常同时用着白名单外函数（如 CONST）。先扫白名单
        # 会把"这条不是策略"报成"缺个函数"，把排查方向指到白名单上。这里先数
        # 布尔量（纯语法，不需要函数实现），再查人工裁定登记表，两条都在白名单之前。
        # 边界拒绝**不**算契约冲突（退出码 1，不是 3）：这是模块已明示的范围，
        # 不是"P-B 没定义"。
        cands = T.bool_candidates(prog)
        bhit = _boundary_hit(it, cands)
        if bhit:
            _write_candidates_doc(it, res, prog, cands)
            it.fail("X9", bhit.get("reason") or BOUNDARY_REASON,
                    boundary={
                        "class": bhit.get("class", ""),
                        "hit_by": bhit.get("hit_by", ""),
                        "n_bool_candidates": len(cands),
                        "candidate_names": [c["name"] for c in cands],
                        "decided_by": bhit.get("decided_by", ""),
                        "decided_at": bhit.get("decided_at", ""),
                        "doc": bhit.get("doc", "b/BOUNDARY.md"),
                        "note": ("机器只能数出语法布尔量（n_bool_candidates），"
                                 "其中是否有买卖信号由人工裁定，见 b/BOUNDARY.md。"
                                 "归档不外推：不补 CONST 等函数，指标类公式不纳入 B。"),
                    })
            stats["X9b"] += 1
            if verbose:
                print(f"  X9 {it.src_name}: 非交易系统（{bhit.get('hit_by')}，"
                      f"布尔量 {len(cands)} 个）{bhit.get('reason') or BOUNDARY_REASON}")
            continue

        # 白名单外函数 → X9 + 退出码 3（契约冲突，必须 RAISE 报备）
        bad = F.unsupported(prog)
        if bad:
            it.fail("X9", f"白名单外函数：{bad}", unsupported=bad)
            stats["X9"] += 1
            if verbose:
                print(f"  X9 {it.src_name}: 白名单外 {[b.get('func') for b in bad]}")
            continue

        # 未定义引用 → 契约缺口（不许自己猜是哪个字段）
        undef = T.undefined_refs(prog, allow=set(F.BASE_COLUMNS))
        if undef:
            raise ContractGap(
                f"{it.src_name}: 引用了未定义标识符 {undef}。"
                f"P-B 未规定如何处理（通常是指标参数未给默认值），需 RAISE 报备")

        _write_candidates_doc(it, res, prog, cands)
        it.advance("S2", n_candidates=len(cands), strip_ratio=res.ratio)
        stats["ok"] += 1
        if verbose:
            print(f"  S2 {it.src_name}: {len(cands)} 个候选 {[c['name'] for c in cands]}")
    return (EXIT_CONTRACT if stats["X9"] else
            (EXIT_FAIL if stats["X1"] or stats["X9b"] else EXIT_OK)), stats


# ---------------------------------------------------------------------------
# 四、人工闸（S2 → S3）
# ---------------------------------------------------------------------------

VALID_DECISIONS = {"BUY", "SELL", "FILTER", "SKIP", ""}


def _load_bars_from_data_root(tail_n: int | None = 250) -> tuple[dict | None, list[str]]:
    """派生引用版：直接从 d.data_root 的 etf_daily 读基准 K 线（510300.SH 前复权）。

    ⚠ 与 kh tape 不是同一份：archive 前复权价与 kh `kline_1d` 在除权边界有常量偏移
    （见 `b/export_bars.py` 头注）。实测切到本源后 `_e2e_w3` 的 KDJ 信号数 30+→24，
    W3 端到端 27 项有 2 项 FAIL。**故默认仍走 `_ledger/bars.csv`（kh tape）**，
    本函数由 `NJQUANT_BARS_SOURCE=data_root` 显式启用，供生产侧需要最新全档时使用。
    """
    from d import data_root as _dr
    p = _dr.etf_daily_path()
    if not p.exists():
        return None, []
    import pandas as pd

    df = pd.read_parquet(p, columns=["date", "code", "open", "high", "low",
                                     "close", "volume", "adj_factor"])
    df = df[df["code"] == "sh510300"].sort_values("date")
    if df.empty:
        return None, []
    if tail_n is not None:
        df = df.tail(int(tail_n))
    df = df.reset_index(drop=True)
    base = float(df["adj_factor"].iloc[-1]) or 1.0
    k = df["adj_factor"].astype(float) / base
    env = {"CLOSE": pd.Series(df["close"].to_numpy(float) * k.to_numpy(float)),
           "OPEN": pd.Series(df["open"].to_numpy(float) * k.to_numpy(float)),
           "HIGH": pd.Series(df["high"].to_numpy(float) * k.to_numpy(float)),
           "LOW": pd.Series(df["low"].to_numpy(float) * k.to_numpy(float)),
           "VOL": pd.Series(df["volume"].to_numpy(float))}
    try:
        env["DATE"] = pd.Series(
            pd.to_numeric(df["date"].astype(str).str.replace("-", "", regex=False))
            .to_numpy(float))
    except Exception:                                   # noqa: BLE001
        pass
    return env, [str(x) for x in df["date"].dt.strftime("%Y-%m-%d").tolist()]


def _load_bars_from_kh(tail_n: int | None = None) -> tuple[dict | None, list[str]]:
    """kh 库直读：从 kh 的 duckdb `kline_1d` 取基准 K 线（510300.SH）。

    为什么要有这一档（Q9 成立的前提）
    ------------------------------------------------------------------
    `_ledger/bars.csv` 只是这条 tape 在 2021-10-27 起的副本，取 tail(250) 后
    原公式侧只有 3~4 天触发，永远过不了 `compare.MIN_ORIG_DAYS=30`，对拍必判
    FAIL —— 而那个 FAIL 说明不了翻译对不对，只说明样本太少。kh 库同一条 tape
    全库 2463 根（2016-09-20 起），按 cutover 裁完仍有 1770 根，信号数才够对拍。
    顺带消掉 `b/export_bars.py` 头注里记的"archive 前复权价与 kh kline_1d 有常量
    偏移"这个干扰项：两侧同读 kh 自己的库。

    ⚠ 复权口径（2026-11-20 实测，**未改**，待裁）：这里读的是 `close`（不复权，
    `dividend_type='none'`），而 kh 回测按 `04_config.kh` 的 `dividend_type: front`
    走 `close_front`。两者在 2016-2023 有除权的日子里不等（实测 1770 根里
    B1 有 5 天、S1 有 7 天因此翻转）。改成读 `close_front` 就是"与策略侧同一条
    价"，但那等于改判定口径，要人裁。

    切分纪律（不许写死日期）
    ------------------------------------------------------------------
    dev 模式不许看测试段，所以**必须**用 `d.data_root.cutover_date()` 当上限
    （`date <= cap`）。那个值来自 `data/_split.yaml`，是唯一真源；在这里写死
    日期等于绕过切分点，且事后改切分点不会追溯到这里。

    `tail_n=None` 表示**全历史**。`_load_bars` 的 250 是 ledger 档的历史包袱，
    kh 档存在的意义正好就是"比 250 多"，所以默认不截断。

    复权口径（2026-11-20 实测修正，踩过坑）
    ------------------------------------------------------------------
    必须读 `open_front/high_front/low_front/close_front`，**不能读 `open/close`**。
    证据：kh 回测首笔成交 2017-01-03 价格 2.696，而当日 `close=3.396`、
    `close_front=2.683` —— kh 策略侧拿到的是**前复权价**。
    若本侧读不复权 `close`，两侧价的比值逐段漂移，差异会伪装成"策略漏信号"：
    实测 1770 根窗口里，不复权 B1 37 天 / S1 50 天，前复权 B1 38 天 / S1 51 天，
    差异 12 处全部落在除权边界（2018-02-22/23、2022-01-20、2023-02-03/06）。

    ⚠ `dividend_type` 列写的是 `'none'`，**但这不代表 `close` 就是策略用的价**——
    那一列标的是原始行情默认口径，前复权序列另存在 `*_front` 列里。
    上一版我只看最新一日（2026-11-13）三者恰好相等就断言"全程相等"，是错的：
    前复权以最后一日为基准，基准日必然相等，往前才会发散（2017-01-03 差 0.713）。
    """
    db = RK.KH_DATA_ROOT / "SH" / "510300.db"
    if not db.exists():
        return None, []
    from d import data_root as _dr
    cap = _dr.cutover_date()                       # YYYY-MM-DD（非 prod 也不许越过）
    import duckdb
    import pandas as pd

    con = duckdb.connect(str(db), read_only=True)
    try:
        # 前复权列：与 kh 策略侧同源（见上面「复权口径」）。
        # 起别名是为了让下游 env 构造保持 OPEN/CLOSE 的既有写法，避免两处口径分叉。
        df = con.execute(
            "select time,"
            " open_front as open, high_front as high, low_front as low,"
            " close_front as close, volume"
            " from kline_1d order by time").df()
    finally:
        con.close()
    if df.empty:
        return None, []

    df["date"] = pd.to_datetime(df["time"]).dt.strftime("%Y-%m-%d")
    df = df[df["date"] <= cap].reset_index(drop=True)
    if df.empty:
        return None, []
    if tail_n is not None:
        df = df.tail(int(tail_n)).reset_index(drop=True)
    env = {"CLOSE": pd.Series(df["close"].to_numpy(float)),
           "OPEN": pd.Series(df["open"].to_numpy(float)),
           "HIGH": pd.Series(df["high"].to_numpy(float)),
           "LOW": pd.Series(df["low"].to_numpy(float)),
           "VOL": pd.Series(df["volume"].to_numpy(float))}
    try:
        env["DATE"] = pd.Series(
            pd.to_numeric(df["date"].str.replace("-", "", regex=False)).to_numpy(float))
    except Exception:                                   # noqa: BLE001
        pass
    return env, [str(x) for x in df["date"].tolist()]


def _resolve_backtest_window(start: str | None, end: str | None,
                             bars_dates: list[str]) -> tuple[str, str, str]:
    """解析 kh 回测窗口。终点一律不许越过切分点（data/_split.yaml 的 cutover_date）。

    R1-06（2026-11-24 裁 A）：原实现在没有 bars 时默认到「切分点之后一年」，
    越过切分点 2023-12-29 且越界不报错、不留痕。现在默认终点从
    `d.data_root.cutover_date()` 派生，并且**任何来源**（cli / bars.csv / 默认）
    给出的 end 越界都直接抛 ContractGap —— 不提供 --allow-test 之类绕过开关；
    确需跑测试段须改 yaml 并在 `_AGENT-LOOP/人工改动登记.md` 留痕。
    """
    from d import data_root as _dr

    cap = _dr.cutover_date().replace("-", "")      # YYYYMMDD，唯一上限来源
    if start and end:
        _s, _e, _src = start, end, "cli"
    elif bars_dates:
        _s = bars_dates[0].replace("-", "")
        _e = bars_dates[-1].replace("-", "")
        _src = "bars.csv"
    else:
        _s, _e, _src = "20200101", cap, "default(no-bars,cutover)"
    if _e > cap:
        raise ContractGap(
            f"回测终点 {_e} 越过切分点 {cap}（窗口来源 {_src}），拒绝跑批；"
            f"确需测试段请改 data/_split.yaml 并在 _AGENT-LOOP/人工改动登记.md 留痕")
    return _s, _e, _src


class BarsConfigError(RuntimeError):
    """基准 K 线配置/数据缺失。HR-09 A_STRICT：必须停机，不许退回默认值继续跑。"""


def _load_bars(tail_n: int | None = 250) -> tuple[dict | None, list[str]]:
    """读近 250 日基准 K 线（用于 `triggers_250d` 与「原公式信号」）。

    三档来源，由 `NJQUANT_BARS_SOURCE` 选，**默认仍 `ledger`**（切默认会改掉
    `_e2e_w3` 的一致性基线，属判定口径变更，须先归因再裁）：
      · `ledger`（默认）→ `_ledger/bars.csv`，tail(250)
      · `kh`           → kh 库 `kline_1d` 直读，全历史但按 `cutover_date` 裁剪
      · `data_root`    → `d.data_root` 的 etf_daily（archive 前复权，有常量偏移）
    没有文件就返回 (None, [])，调用方写 `NA` 而不是 0，**不许编数**。

    ⚠ 已知口径问题（2026-11-19 实测，**未改**，待裁）：`_do_compare` 也走这个
    tail(250) 当判定窗口。KDJ 这类 15 分钟公式在日线 250 根里只有 3~4 个卖点，
    永远过不了 `compare.MIN_ORIG_DAYS=30`，对拍必判 FAIL。P-B §八 的示例用的是
    「2500 天里错 5 天」，多年窗口才是 Q9 的原意。改窗口会连带改掉
    `b/_e2e_w3` 的一致性基线（实测买入 recall 1.0 → 0.886），属判定口径变更，
    所以这里保持原样，只把事实写清楚。
    """
    import os
    src = (os.environ.get("NJQUANT_BARS_SOURCE") or "ledger").strip().lower()
    if src == "kh":
        # kh 档不按 tail_n 截断（默认全历史）：这一档要解决的正是"250 根信号太少"。
        # 上限由 `_load_bars_from_kh` 内部按 cutover_date 裁剪。
        return _load_bars_from_kh(None)
    if src == "data_root":
        return _load_bars_from_data_root(tail_n)
    # R1-07（2026-11-27）：训练/对拍只许读 `bars_research.csv`（<= 切分点）。
    # 全量 `bars.csv` 1225 行里有 693 行晚于 2023-12-29，只作审计证据保留，绝不进研发输入。
    # 兼容旧名 bars_train.csv（内容与 research 同源），两者都缺则按 HR-09 A_STRICT 停机。
    p = LEDGER / "bars_research.csv"
    if not p.exists():
        p = LEDGER / "bars_train.csv"
    # HR-01（2026-11-25 老板裁定）：bars.csv 里 date>2023-12-29 的 693 行属已发生
    # 的测试段泄漏，训练链路只许读 research/train 那份。
    # 原 bars.csv 保留原样作审计证据，绝不覆盖；若 research 文件缺失，退回 bars.csv 但
    # **在读取后硬过滤**并告警，宁可少数据也不许把测试段当训练样本。
    _legacy = False
    if not p.exists():
        # HR-09（A_STRICT，2026-11-25 老板裁定）：**禁止静默退回 bars.csv**。
        # 原实现只打一行 ⚠ 就继续跑，产物照常落盘 —— 谁来都看不出这次用的是
        # 含 693 行测试段泄漏的旧文件。老板原话：「静默使用默认值继续跑是逃避责任」。
        _expect = p
        p = LEDGER / "bars.csv"
        raise BarsConfigError(
            "基准 K 线训练集缺失，已按 HR-09 A_STRICT 停机（不静默退回 bars.csv）。"
            f"缺失文件：{_expect}（exists={_expect.exists()}）；"
            f"期望：{_expect.name} 存在且含 date/open/high/low/close/volume；"
            f"实际：不存在；同目录 bars.csv exists={(LEDGER / 'bars.csv').exists()}"
            "（旧文件含 date>切分点 的测试段行，不许当训练样本）；"
            "修复：.venv/Scripts/python.exe scripts/make_bars_train.py"
        )
    if not p.exists():
        return None, []
    import pandas as pd

    df = pd.read_csv(p, encoding="utf-8-sig")
    df.columns = [str(c).lower() for c in df.columns]
    need = {"date", "open", "high", "low", "close", "volume"}
    _missing = sorted(need - set(df.columns))
    if _missing:
        # R15-03（2026-11-29）：原实现 `return None, []` —— 缺列时静默降级成"没有基准
        # K 线"，下游写 NA 继续跑，产物照常落盘。HR-09 A_STRICT：必须报出
        # 文件 + 字段 + 期望 vs 实际，并停机。
        raise BarsConfigError(
            "基准 K 线训练集字段缺失，已按 HR-09 A_STRICT 停机。"
            f"文件：{p}；"
            f"期望字段：{sorted(need)}（6 列，日期 + 开高低收量）；"
            f"实际字段：{list(df.columns)}；"
            f"缺失字段：{_missing}；"
            f"行数：{len(df)}"
        )
    _bad_cols = []
    for _c in ("open", "high", "low", "close", "volume"):
        _conv = pd.to_numeric(df[_c], errors="coerce")
        _n_bad = int(_conv.isna().sum())
        if _n_bad:
            _sample = df[_c][_conv.isna()].iloc[0]
            _bad_cols.append(f"{_c} 有 {_n_bad} 行非数值（首个实际值={_sample!r}，期望数值型）")
    if _bad_cols:
        raise BarsConfigError(
            "基准 K 线训练集字段类型错误，已按 HR-09 A_STRICT 停机。"
            f"文件：{p}；"
            f"期望：open/high/low/close/volume 全部可转 float；"
            f"实际：{'; '.join(_bad_cols)}"
        )
    for _c in ("open", "high", "low", "close", "volume"):
        df[_c] = pd.to_numeric(df[_c], errors="coerce")
    # 训练集硬过滤（HR-01）：无论读的是 bars_train.csv 还是退回的 bars.csv，
    # 大于切分点的行一律丢弃并告警。日期有两种写法（2023-12-29 / 20231229），
    # 先归一成 8 位数字再比，避免字符串比较误判。
    def _d8(x: object) -> str:
        return "".join(ch for ch in str(x) if ch.isdigit())[:8]

    try:
        from d import data_root as _dr_cap
        _cap8 = _d8(_dr_cap.cutover_date())
        _bad_rows = df[df["date"].map(_d8) > _cap8]
        # R1-07 断言（2026-11-27，由「静默丢弃+告警」改为抛错）：
        # 研发输入里出现切分点之后的行 = 测试段泄漏，必须停下来，不许过滤后继续跑。
        if len(_bad_rows):
            raise BarsConfigError(
                f"训练集越界：{p.name} 有 {len(_bad_rows)} 行 date > 切分点 {_cap8}"
                f"（首行 {_bad_rows.iloc[0]['date']}）；"
                f"期望只读 bars_research.csv（<= {_cap8}），"
                "修复：.venv/Scripts/python.exe scripts/make_bars_train.py")
    except BarsConfigError:
        raise
    except Exception as _exc:                           # noqa: BLE001
        # HR-09：过滤失效 = 训练段混进测试段行，静默继续等于把泄漏当正常。
        raise BarsConfigError(
            "基准 K 线训练集隔离未生效，已按 HR-09 A_STRICT 停机。"
            f"文件：{p}；"
            "期望：d.data_root.cutover_date() 可读，且 date 列可归一成 8 位数字；"
            f"实际：{type(_exc).__name__}: {_exc}；"
            "修复：检查 d/data_root.py 的 cutover 配置与 bars 文件 date 列格式"
        ) from _exc
    if _legacy:
        print("⚠ _load_bars: 未找到 bars_train.csv，已退回 bars.csv 并就地过滤", file=sys.stderr)
    if tail_n is not None:
        df = df.tail(int(tail_n))
    df = df.reset_index(drop=True)
    # 切分纪律哨兵（2026-11-20 补，**只告警不改数据**）
    #
    # 事实更新（R47，2026-12-01）：本注释原先写「`_ledger/bars.csv` 一直写到
    # 2026-11-13，tail(250) 全在切分点之后」，那是 R1-07 之前的状态。现在：
    #   · 研发链路只读 `bars_research.csv`（532 行，2021-10-27 ~ 2023-12-29），
    #     tail(250) = 2023-01-26 ~ 2023-12-29，**整段在切分点之前**；
    #   · 越界行已在上面被 raise BarsConfigError 拦住，走不到这里。
    # 所以下面这个「全部越界」分支现在是**冗余防线**（全越界 ⊂ 有越界，先被拦），
    # 保留是为了：万一将来有人把上面的 raise 换成 warn，这里还能喊一声。
    # 原 tape 已移入 `_ledger/_audit/bars.csv`，只作审计证据，不再进研发输入。
    try:
        from d import data_root as _dr_sentinel
        _cap = _dr_sentinel.cutover_date()
        _probe = [str(x) for x in df["date"].tolist()]
        # 这里的日期有**两种写法**：'2023-12-29'（ledger/kh 档）与 '20230116'
        # （自检夹具与部分数据源）。直接字符串比会全错：
        #     '20230116' > '2023-12-29'  →  True   （第 5 位 '0'(0x30) > '-'(0x2D)）
        # 于是"全部越界"会误报在训练段数据上，而真正的越界反被噪声淹没。
        # 所以先取纯数字 8 位再比 —— 两种写法都归一成 20231229。
        def _d8(x: object) -> str:
            return "".join(ch for ch in str(x) if ch.isdigit())[:8]

        _cap_s = _d8(_cap)
        if _probe and all(_d8(d) > _cap_s for d in _probe):
            print("⚠ _load_bars: %d 根基准 K 线全部在切分点 %s 之后（%s~%s）"
                  " → 引用它算出的指标/对拍属测试段数据，不可作为判定证据。"
                  "裁切方案见 b/README.md §C-3。"
                  % (len(_probe), _cap, _probe[0], _probe[-1]), file=sys.stderr)
    except Exception:                                   # noqa: BLE001
        pass
    env = {"CLOSE": pd.Series(df["close"].to_numpy(float)),
           "OPEN": pd.Series(df["open"].to_numpy(float)),
           "HIGH": pd.Series(df["high"].to_numpy(float)),
           "LOW": pd.Series(df["low"].to_numpy(float)),
           "VOL": pd.Series(df["volume"].to_numpy(float))}
    try:
        env["DATE"] = pd.Series(
            pd.to_numeric(df["date"].astype(str).str.replace("-", "", regex=False))
            .to_numpy(float))
    except Exception:                                   # noqa: BLE001
        pass
    return env, [str(x) for x in df["date"].tolist()]

def _trigger_counts(prog: T.Program, cands: list[dict], env: dict | None) -> dict[str, str]:
    """近 250 日各候选触发次数。不能算就返回 'NA'，**不填 0**。

    填 0 的后果：用户会以为"这信号一年没触发"从而 SKIP 掉一个其实有效的条件。
    """
    if env is None:
        return {c["name"]: "NA" for c in cands}
    out: dict[str, str] = {}
    try:
        vals = F.evaluate(prog, env)
    except Exception:  # noqa: BLE001
        return {c["name"]: "NA" for c in cands}
    for c in cands:
        v = vals.get(c["name"])
        if v is None:
            out[c["name"]] = "NA"
            continue
        try:
            out[c["name"]] = str(int((v.fillna(0) != 0).sum()))
        except Exception:  # noqa: BLE001
            out[c["name"]] = "NA"
    return out


def _rows_fingerprint(rows: list[dict]) -> str:
    """候选集合指纹：只看"有哪些行"，不含 decision。

    用途是防"另造一张表"：apply-map 时必须证明你填的这张表就是当初发出去的那张。
    """
    keys = sorted(f"{r.get('item_id')}|{r.get('candidate_var')}" for r in rows)
    return hashlib.sha256("\n".join(keys).encode("utf-8")).hexdigest()


def _issue_gate(rows: list[dict]) -> str:
    """发一张一次性人工闸挑战，返回**明文口令**。

    A1 修复（2026-11-17）：原先 `apply-map` 里 `confirmed_by` 直接写死字符串
    "user"、`confirmed_at` 取当前时间，于是任何执行方只要把 decision 列填上，
    产出的包就自带一份"合法人工勾选证据"——61 号 §3 那条红线在框架层是敞开的。

    现在改成：口令由本函数生成，**明文只出现在终端输出里，不落盘**；
    磁盘上只留 sha256、候选集合指纹、签发时间。apply-map 必须拿对口令才能推进，
    用掉即作废（一次性），超时（GATE_MAX_AGE_H 小时）作废。

    能力边界（必须说清，不能假装）：同机同权限下，执行方若主动去读终端输出、
    再冒用口令，框架拦不住。它做的是把"顺手默认填表"变成"必须显式去拿口令"——
    也就是从"无意识污染"抬到"主动作弊且留痕"。密码学意义上的防伪造需要外部
    信任根（用户私钥 / 独立机器），不在本模块职责内。
    """
    token = secrets.token_hex(4).upper()
    rec = {
        "token_sha256": hashlib.sha256(token.encode("utf-8")).hexdigest(),
        "rows_fingerprint": _rows_fingerprint(rows),
        "n_rows": len(rows),
        "issued_at": _now(),
        "max_age_h": GATE_MAX_AGE_H,
    }
    LEDGER.mkdir(parents=True, exist_ok=True)
    gate_path().write_text(json.dumps(rec, ensure_ascii=False, indent=2),
                         encoding="utf-8", newline="\n")
    return token


def _verify_gate(token: str, table_rows: list[dict]) -> dict:
    """校验挑战。校验不过一律 ContractGap（退出码 3），不许放行。**不消费。**"""
    if not gate_path().exists():
        raise ContractGap(
            "没有有效的人工闸挑战（_ledger/gate_challenge.json 不存在）。"
            "先跑 `run --to S2` 拿口令，再 apply-map --token。")
    rec = json.loads(gate_path().read_text(encoding="utf-8"))
    got = hashlib.sha256((token or "").strip().upper().encode("utf-8")).hexdigest()
    if got != rec.get("token_sha256"):
        raise ContractGap("口令不匹配。口令是一次性的，且只在 `run --to S2` 的终端输出里出现一次。")
    if _rows_fingerprint(table_rows) != rec.get("rows_fingerprint"):
        raise ContractGap(
            "表里的候选集合与发口令时的记录不一致（有人增删了行）。"
            "要么用原表，要么重跑 `run --to S2` 重新发口令。")
    try:
        age_h = (datetime.now() - datetime.fromisoformat(rec["issued_at"])).total_seconds() / 3600
    except Exception:                          # noqa: BLE001
        age_h = 1e9
    if age_h > rec.get("max_age_h", GATE_MAX_AGE_H):
        raise ContractGap(f"口令已过期（签发 {age_h:.1f} 小时前）。重跑 `run --to S2` 重发。")
    return rec


def _burn_gate() -> None:
    """作废挑战（一次性）。只在真的有条目被推进后调用，防重放。"""
    gate_path().unlink(missing_ok=True)


def build_awaiting_map() -> tuple[int, Path | None]:
    """把所有 S2 的候选汇总成一张 `AWAITING_MAP.csv`，人只填 decision 列。"""
    items = [i for i in all_items() if i.state == "S2"]
    if not items:
        return 0, None
    env, _dates = _load_bars()
    rows: list[dict] = []
    for it in items:
        doc = json.loads((it.dir / "02_candidates.json").read_text(encoding="utf-8"))
        prog = None
        try:
            clean = json.loads((it.dir / "01_strip.json")
                               .read_text(encoding="utf-8"))["clean_text"]
            prog = T.parse(clean)
        except Exception:  # noqa: BLE001
            prog = None
        trig = _trigger_counts(prog, doc["candidates"], env) if prog else {}
        for c in doc["candidates"]:
            rows.append({
                "item_id": it.item_id, "src_name": it.src_name,
                "candidate_var": c["name"], "semantic": c["semantics"],
                "triggers_250d": trig.get(c["name"], "NA"),
                # 59 号 §六 契约：kind 只能是 bool / state。
                # 细分类型（CROSS/AND/FILTER/比较…）另放 expr_kind，不污染契约列。
                "kind": "bool",
                "decision": "",
                "expr_kind": c["kind"],
            })
    # A2 修复（2026-11-17）：这张表以前是整体覆盖写，decision 列硬写空串。
    # 用户填到一半、只要再跑一次 `run --to S2`（哪怕没有任何新条目）就会被他自己的
    # 工具清空，而且毫无提示。人工填的东西不许被程序吃掉，所以先把旧勾选捞回来。
    kept: dict[tuple, str] = {}
    if AWAIT_CSV.exists():
        try:
            with AWAIT_CSV.open("r", encoding="utf-8-sig", newline="") as f:
                for r in csv.DictReader(f):
                    dec = (r.get("decision") or "").strip().upper()
                    if dec in VALID_DECISIONS and dec:
                        kept[(r.get("item_id"), r.get("candidate_var"))] = dec
        except Exception:                      # noqa: BLE001
            kept = {}                          # 旧表坏了就当没有，不许因此中断
    n_kept = 0
    for r in rows:
        d = kept.get((r["item_id"], r["candidate_var"]), "")
        if d:
            r["decision"] = d
            n_kept += 1

    LEDGER.mkdir(parents=True, exist_ok=True)
    with AWAIT_CSV.open("w", encoding="utf-8-sig", newline="") as f:
        w = csv.DictWriter(f, fieldnames=AWAIT_COLS, lineterminator="\n")
        w.writeheader()
        for r in rows:
            w.writerow({k: r.get(k, "") for k in AWAIT_COLS})
    if n_kept:
        print(f"  （保留已填 decision {n_kept} 行，未被覆盖）")

    # A1：发一次性人工闸口令。明文只在这里出现一次，磁盘上只留哈希。
    token = _issue_gate(rows)
    print("\n" + "=" * 64)
    print(f"GATE TOKEN: {token}")
    print("=" * 64)
    print("  口令只出现在本行一次，不落盘、不写文件。填完 decision 列后：")
    print(f"    python -m b.batch apply-map --file {AWAIT_CSV.name} --token {token}")
    print(f"  一次性，用掉作废；{GATE_MAX_AGE_H} 小时内有效；超时/表被改则重跑 run --to S2。")
    print("  执行方无权代填 decision —— 代填的包会被 C4 判为无人工确认。")
    return len(rows), AWAIT_CSV


def cmd_apply_map(path: Path, *, verbose: bool = True,
                  token: str = "") -> tuple[int, dict]:
    """读人工勾选，S2 → S3。**本函数不产生任何 decision，只读。**

    `token` 是 `run --to S2` 发的一次性口令，缺了不许推进（A1）。
    """
    if not path.exists():
        raise ContractGap(f"勾选表不存在：{path}")
    with path.open("r", encoding="utf-8-sig", newline="") as f:
        rows = list(csv.DictReader(f))
    if not rows:
        return EXIT_OK, {"rows": 0}

    # 先验口令再谈内容：没有口令，后面一格都不许动
    gate = _verify_gate(token, rows)

    bad: list[str] = []
    by_item: dict[str, list[dict]] = {}
    for r in rows:
        dec = (r.get("decision") or "").strip().upper()
        if dec not in VALID_DECISIONS:
            bad.append(f"{r.get('src_name')}/{r.get('candidate_var')}: decision={dec!r} 非法"
                       f"（只能 BUY/SELL/FILTER/SKIP 或空）")
            continue
        r["decision"] = dec
        by_item.setdefault(r.get("item_id", ""), []).append(r)

    promoted, kept, to_x2 = 0, 0, 0
    for iid, rs in by_item.items():
        d = WORK / iid
        if not d.exists():
            bad.append(f"{iid}: work 目录不存在")
            continue
        it = Item(iid, rs[0].get("src_name", ""), "S2", d)
        st = it.load()
        if st.get("state") != "S2":
            bad.append(f"{rs[0].get('src_name')}: 状态是 {st.get('state')}，不是 S2（可能已勾过）")
            continue

        buy = [r for r in rs if r["decision"] == "BUY"]
        sell = [r for r in rs if r["decision"] == "SELL"]
        filt = [r for r in rs if r["decision"] == "FILTER"]
        skip = [r for r in rs if r["decision"] == "SKIP"]

        # 全部候选都是 state → 只能做因子（P-B §六 原文）
        if rs and all(r.get("kind") == "state" for r in rs) and not (buy or sell):
            it.fail("X2", "全部候选 kind=state，没有可交易的布尔信号")
            to_x2 += 1
            continue

        if not buy and not sell:
            kept += 1
            continue                       # 还空着，保持 S2
        if buy and not sell:
            # P-B §六：只有买没有卖 = 缺出场，不许进 S3
            it.save({**st, "await_note": "缺 SELL（只有买没有卖）"})
            kept += 1
            if verbose:
                print(f"  ! {rs[0].get('src_name')}: 只有 BUY 没有 SELL，保持 S2")
            continue
        if sell and not buy:
            it.save({**st, "await_note": "缺 BUY（只有卖没有买）"})
            kept += 1
            continue

        sm = {
            "item_id": iid,
            "buy_vars": sorted({r["candidate_var"] for r in buy}),
            "sell_vars": sorted({r["candidate_var"] for r in sell}),
            "filter_vars": sorted({r["candidate_var"] for r in filt}),
            "skip_vars": sorted({r["candidate_var"] for r in skip}),
            # 59 号 §六 原文：买入条件可多选（AND 关系）。此处照契约取 and，
            # 若某指标确实需要 OR，必须在 AWAITING_MAP 之外显式写 signal_map 并说明。
            "combine": "and",
            "decided_at": _now(),
            "decided_by": "user",
            # check_pkg C4 按这两个键名判"是否真经过人工勾选"，且校验
            # confirmed_at 必须晚于 02_candidates.json 的 generated_at。
            "confirmed_at": _now(),
            "confirmed_by": "user(gate-token)",
            # A1：把"凭什么说这是人确认的"写成可核对的证据，而不是一句硬编码的
            # 字符串。审查方可以拿 token_fingerprint 与当天 run 的终端记录对照。
            "confirmation": {
                "channel": "gate-token",
                "token_fingerprint": gate["token_sha256"][:12],
                "rows_fingerprint": gate["rows_fingerprint"],
                "issued_at": gate["issued_at"],
                "applied_at": _now(),
                "host": socket.gethostname(),
                "pid": os.getpid(),
                "note": ("口令由 run --to S2 发放、apply-map 消费，一次性。"
                         "框架只能证明'有人拿到了口令'，不能证明此人是用户本人；"
                         "同机同权限下任何软件方案都做不到后者。"),
            },
        }
        (d / "03_signal_map.json").write_text(
            json.dumps(sm, ensure_ascii=False, indent=2), encoding="utf-8", newline="\n")
        it.advance("S3", signal_map=sm)
        promoted += 1
        if verbose:
            print(f"  S3 {sm['item_id']}: BUY={sm['buy_vars']} SELL={sm['sell_vars']}")

    for b in bad:
        print(f"  ! {b}")
    if promoted:
        _burn_gate()          # 真推进了才作废；停在 S2 时口令保留，便于改表重试
    else:
        print("  （本次没有条目进 S3，口令保留未作废，改完可再用）")
    print(f"\n勾选应用：S3 {promoted} / 仍 S2 {kept} / X2 {to_x2} / 非法行 {len(bad)}")
    return (EXIT_FAIL if bad else EXIT_OK), {"promoted": promoted, "kept": kept,
                                             "x2": to_x2, "bad": len(bad)}


# ---------------------------------------------------------------------------
# 五、S3 → S7
# ---------------------------------------------------------------------------

def cmd_run_s3_s7(*, dry_run: bool = False, verbose: bool = True,
                  kh_root: Path | None = None,
                  stocks: list[str] | None = None,
                  start: str | None = None, end: str | None = None,
                  n_trials: int = 1) -> tuple[int, dict]:
    """翻译 → 回测 → 对拍 → 出包。kh 相关全部走 run_kh（含锁）。

    `kh_root` 只用于测试注入（默认走 check_pkg 自己的 LOCALAPPDATA 逻辑）。

    `stocks/start/end/n_trials` 是 2026-11-17 外置的参数（原来全写死成
    510300.SH + 2020–2024 + n_trials=1）。默认值保持原行为，但**区间默认改为
    跟随 `_ledger/bars.csv` 的日期范围**——原因见 `_do_compare` 的窗口断言：
    对拍两侧必须是同一段日历，否则策略侧全 False、recall=0，失败原因还会被
    显示成"策略漏信号"，把排查方向指反。
    """
    items = [i for i in all_items() if i.state in ("S3", "S4", "S5", "S6")]
    stats = {"S7": 0, "X1": 0, "X3": 0, "X4": 0, "skipped": 0}
    worst = EXIT_OK

    for it in items:
        try:
            st = it.load()
            sm = st.get("signal_map") or {}

            # ---------- S4 翻译 ----------
            if it.state in ("S3", "S4"):
                _reset_from(it, "S4")
                clean = json.loads((it.dir / "01_strip.json").read_text(encoding="utf-8"))["clean_text"]
                prog = T.parse(clean)
                try:
                    em = emit_kh.emit_strategy(
                        prog, buy_vars=sm["buy_vars"], sell_vars=sm["sell_vars"],
                        combine=sm.get("combine", "and"),
                        item_id=it.item_id, src_name=it.src_name,
                        formula_hash=st.get("formula_hash", ""), generated_at=_now())
                except emit_kh.CodegenError as e:
                    it.fail("X1", f"翻译失败：{e}")
                    stats["X1"] += 1
                    worst = max(worst, EXIT_CONTRACT)   # 白名单外/未定义 = 契约缺口
                    continue
                with (it.dir / "04_strategy.py").open("w", encoding="utf-8",
                                                       newline="\n") as _f:
                    _f.write(em.strategy_py)
                # 回测区间必须与对拍基准同源：优先用调用方显式给的，其次跟随
                # bars.csv 的日期范围，最后才落到历史默认值（并标注来源）。
                _env_b, _bars_dates = _load_bars()
                _stocks = list(stocks or ["510300.SH"])
                # R1-06：窗口解析统一走 _resolve_backtest_window —— 默认终点从切分配置
                # 派生，且 cli / bars.csv / 默认三档越界一律抛 ContractGap。
                # （bars.csv 的日期是 YYYY-MM-DD，kh config 只认 YYYYMMDD，故内部换格式。）
                _start, _end, _win_src = _resolve_backtest_window(start, end, _bars_dates)
                cfg = emit_kh.emit_config(
                    strategy_path=str((it.dir / "04_strategy.py").resolve()),
                    data_root=str(RK.KH_DATA_ROOT), stock_list=_stocks,
                    start=_start, end=_end)
                (it.dir / "04_config.kh").write_text(cfg, encoding="utf-8", newline="\n")
                it.advance("S4", emit_warnings=em.warnings, funcs_used=em.used_funcs,
                           backtest_window={"stocks": _stocks, "start": _start,
                                            "end": _end, "source": _win_src},
                           n_trials=int(n_trials))

            # ---------- S5 回测（kh） ----------
            if it.state in ("S4", "S5"):
                _reset_from(it, "S5")
                try:
                    RK.acquire_lock(it.item_id)
                except RK.KhLocked as e:
                    it.fail("X4", f"kh 锁被占：{e}")
                    stats["X4"] += 1
                    worst = max(worst, EXIT_ENV)
                    if verbose:
                        print(f"  X4 {it.src_name}: 锁被占，跳过（不等待、不重试）")
                    continue
                try:
                    run = RK.run_kh(it.dir / "04_config.kh", item_id=it.item_id,
                                    dry_run=dry_run)
                except RK.KhError as e:
                    # 不要在这里 release：下面有 finally，两个出口都释放等于释放两次
                    it.fail("X3", f"kh 运行失败：{e}")
                    stats["X3"] += 1
                    worst = max(worst, EXIT_FAIL)
                    if verbose:
                        print(f"  X3 {it.src_name}: {e}")
                    continue
                finally:
                    RK.release_lock()

                if run.exit_code != 0:
                    it.fail("X3", f"kh 退出码 {run.exit_code}：{run.stdout_tail[-400:]}")
                    stats["X3"] += 1
                    worst = max(worst, EXIT_FAIL)
                    continue
                if run.result_dir:
                    (it.dir / "05_result_dir.txt").write_text(str(run.result_dir), encoding="utf-8", newline="\n")
                (it.dir / "05_backtest.json").write_text(
                    json.dumps(run.as_dict(), ensure_ascii=False, indent=2), encoding="utf-8", newline="\n")
                # P-B §七 原文："结果目录名就是 run_id"。check_pkg C7 按 kh_root/kh_run_id
                # 找目录，所以这里存的必须是**目录名**，不是本模块自造的批次号。
                kh_rid = run.result_dir.name if run.result_dir else ""
                it.advance("S5", kh_run_id=kh_rid, runs_ledger_id=run.run_id,
                           kh_result_dir=str(run.result_dir) if run.result_dir else None)

            # ---------- S6 对拍 ----------
            if it.state in ("S5", "S6"):
                _reset_from(it, "S6")
                rdir = (it.dir / "05_result_dir.txt")
                if dry_run or not rdir.exists():
                    it.save({**it.load(), "compare_skipped": "dry_run 或 kh 未产出结果目录"})
                    stats["skipped"] += 1
                    if verbose:
                        print(f"  ~ {it.src_name}: 跳过对拍（无结果目录）")
                    continue
                try:
                    rep = _do_compare(it, Path(rdir.read_text(encoding="utf-8").strip()))
                except Exception as e:  # noqa: BLE001
                    it.fail("X3", f"对拍失败：{e}")
                    stats["X3"] += 1
                    worst = max(worst, EXIT_FAIL)
                    continue
                (it.dir / "06_compare.json").write_text(
                    json.dumps(rep, ensure_ascii=False, indent=2), encoding="utf-8", newline="\n")
                if rep["verdict"] == "FAIL":
                    it.fail("X3", f"对拍不过（一致率 {rep.get('consistency')}）", compare=rep)
                    stats["X3"] += 1
                    worst = max(worst, EXIT_FAIL)
                    continue
                it.advance("S6", compare=rep)

            # ---------- S7 出包 ----------
            if it.state == "S6":
                _reset_from(it, "S7")
                pkg_dir = _build_package(it)
                check = _run_check_pkg(pkg_dir, kh_root=kh_root)
                (it.dir / "07_package.json").write_text(
                    json.dumps({"package_dir": str(pkg_dir), "check_pkg": check},
                               ensure_ascii=False, indent=2), encoding="utf-8", newline="\n")
                if not check["passed"]:
                    it.fail("X3", f"check_pkg 未通过：{check['failed']}", package_check=check)
                    stats["X3"] += 1
                    worst = max(worst, EXIT_FAIL)
                    continue
                it.advance("S7", package_dir=str(pkg_dir))
                stats["S7"] += 1
                if verbose:
                    print(f"  S7 {it.src_name}: {pkg_dir.name}")

        except ContractGap:
            raise                    # 契约冲突：按 59 号 §五 整批停下 RAISE，不许吞
        except Exception as e:       # noqa: BLE001
            # B1：产线不许被单条未捕获异常整批带走。落 X3、记账、继续下一条。
            import traceback as _tb
            _tb_txt = _tb.format_exc()[-2000:]
            try:
                it.fail("X3", f"未捕获异常，本条中止：{type(e).__name__}: {e}",
                        traceback=_tb_txt)
            except Exception:        # noqa: BLE001
                print(f"  !! {it.item_id} 连失败状态都写不进：{e}")
                print(_tb_txt)
            stats["X3"] += 1
            worst = max(worst, EXIT_FAIL)
            if verbose:
                print(f"  X3 {it.src_name}: 未捕获异常 {type(e).__name__}: {e}")
            continue
    return worst, stats


def _do_compare(it: Item, result_dir: Path) -> dict:
    """用 kh 原始输出重算一致率。

    两条口径纪律（都是踩过坑才写下来的）
    ------------------------------------------------------------------
    1. **比"触发日"，不比"持仓状态"**。通达信公式的布尔量是一个*触发*（当天为真），
       而策略的持仓会在买入后连续多天为真。拿触发日去比持仓状态，信号再对也会算成
       低分（实测 0.58 vs 真实 1.0）。所以两侧都取"当天发生了该方向的动作"。
    2. **买卖两侧分别对拍，取差的那一侧**。只比买入会漏掉"卖错了"这类错误，
       而卖错在持仓口径下会被买对掩盖。

    **不许用 kh 结果反推原公式信号**——那等于自己跟自己对答案。原公式信号必须用
    本机同一段历史独立算（`_ledger/bars.csv`），两边独立的两个数才叫对拍。
    """
    import pandas as pd

    st = it.load()
    clean = json.loads((it.dir / "01_strip.json").read_text(encoding="utf-8"))["clean_text"]
    prog = T.parse(clean)
    sm = st["signal_map"]

    env, dates = _load_bars()
    if env is None:
        # R47：原文案写「缺 _ledger/bars.csv」，但 `_load_bars` 自 R1-07 起只读
        # `bars_research.csv`（缺则抛错，不会走到这里）。文案指错文件会把排查引到
        # 已作废的 tape 上，故改为指向真实读取的两个文件。
        raise RuntimeError(
            "缺基准 K 线（bars_research.csv / bars_train.csv 都读不到），"
            "无法算原公式信号（不许用 kh 结果反推）；"
            "修复：.venv/Scripts/python.exe scripts/make_bars_train.py")
    vals = F.evaluate(prog, env)
    idx = pd.RangeIndex(len(dates))

    def _combine(names: list[str]) -> pd.Series:
        out = None
        for v in names:
            s = pd.Series((vals[v].fillna(0) != 0).to_numpy(), index=idx)
            out = s if out is None else ((out & s) if sm.get("combine", "and") == "and"
                                         else (out | s))
        return out if out is not None else pd.Series(False, index=idx)

    orig_buy, orig_sell = _combine(sm["buy_vars"]), _combine(sm.get("sell_vars") or [])

    # ---- 策略侧：从 kh 的 trades.csv 取"当天有没有该方向的成交" ----
    trades = RK.read_signals(result_dir)
    rebuilt = RK.rebuild_positions(trades)
    buy_days, sell_days = set(), set()
    for r in rebuilt:
        side = r["side"]
        if side in ("buy", "b", "1"):
            buy_days.add(str(r["date"]))
        elif side in ("sell", "s", "2"):
            sell_days.add(str(r["date"]))
    strat_buy = pd.Series([d in buy_days for d in dates], index=idx)
    strat_sell = pd.Series([d in sell_days for d in dates], index=idx)

    # ---- B2 窗口同源断言（2026-11-17 新增）----
    # 原公式侧只有 bars.csv 的 tail(250)，策略侧是 kh 跑出来的整段回测。
    # 两者日历若不相交，策略侧会全 False、recall=0、判决 FAIL，而报告会写成
    # "策略漏信号"——把排查方向指到策略上，实际是窗口配错。必须当场说清。
    _trade_days = {str(r["date"]) for r in rebuilt}
    if _trade_days:
        _bars_set = set(dates)
        _ov = _trade_days & _bars_set
        if not _ov:
            raise RuntimeError(
                f"对拍窗口不重叠：kh 成交日 {min(_trade_days)}..{max(_trade_days)}"
                f"（{len(_trade_days)} 天）与 bars 窗口 {dates[0]}..{dates[-1]}"
                f"（{len(dates)} 天）无一天交集。这不是策略漏信号，是回测区间与"
                f"基准 K 线不同源 —— 请让 04_config.kh 的区间跟随 bars.csv，"
                f"或补导足够的 bars。")
        if len(_ov) < max(30, int(0.2 * len(dates))):
            print(f"  ! 警告：对拍窗口重叠仅 {len(_ov)}/{len(dates)} 天，"
                  f"一致率代表性不足")

    r_buy = C.consistency_one(orig_buy, strat_buy, idx)
    has_sell = bool(sm.get("sell_vars"))
    r_sell = C.consistency_one(orig_sell, strat_sell, idx) if has_sell else None

    # 取差的那一侧当门禁用值（保守：不让一侧的好成绩掩盖另一侧的错）
    worst, direction, rows_orig, rows_strat = r_buy, "buy", orig_buy, strat_buy
    if r_sell is not None:
        key = lambda r: (r["consistency"], r["recall"], -r["false_pos"])  # noqa: E731
        if key(r_sell) < key(r_buy):
            worst, direction, rows_orig, rows_strat = r_sell, "sell", orig_sell, strat_sell

    res = dict(worst)
    res["direction"] = direction
    res["by_direction"] = {"buy": _slim(r_buy),
                           "sell": _slim(r_sell) if r_sell else None}
    res["result_dir"] = str(result_dir)
    res["dropped_columns"] = ["positions"]

    # 原始信号序列必须随包走：审查 agent 要能独立复算（D47 / check_pkg C5）。
    # 写的是**被判定的那一侧**，与 gate_report 里的数同源。
    res["signals"] = [
        {"date": dates[i],
         "orig_signal": int(bool(rows_orig.iloc[i])),
         "strat_signal": int(bool(rows_strat.iloc[i]))}
        for i in range(len(dates))
    ]
    orig_days = [dates[i] for i in range(len(dates)) if bool(rows_orig.iloc[i])]
    strat_days = [dates[i] for i in range(len(dates)) if bool(rows_strat.iloc[i])]
    res["diff_report_md"] = C.diff_report(orig_days, strat_days)
    return res


def _slim(r: dict) -> dict:
    """只留汇报用的几项，避免 by_direction 里塞整个 gates 结构。"""
    return {k: r.get(k) for k in ("consistency", "consistency_on_union",
                                  "neither_days_share", "consistency_excl_neither",
                                  "sparse_sample",
                                  "recall",
                                  "false_pos", "orig_signal_days", "strat_signal_days",
                                  "union_days", "verdict", "warn", "reason")}


def _write_signals_csv(pkg_dir: Path, signals: list[dict]) -> Path:
    """写 `06_signals.csv`。check_pkg C5 靠它**独立复算**，列名不能改。"""
    p = pkg_dir / "06_signals.csv"
    with p.open("w", encoding="utf-8-sig", newline="") as f:
        w = csv.DictWriter(f, fieldnames=["date", "orig_signal", "strat_signal"],
                           extrasaction="ignore", lineterminator="\n")
        w.writeheader()
        for r in signals:
            w.writerow(r)
    return p


def _build_package(it: Item) -> Path:
    """按 P-B §三之二 的 22 字段组包。路径 `b/packages/P<yyyymmdd>-B-<四位序号>`。"""
    st = it.load()
    # 组包前置：缺一件就不许组包，报清楚缺哪件，不许抛 FileNotFoundError 让人猜
    need = ["source.txt", "01_strip.json", "02_candidates.json", "03_signal_map.json",
            "04_strategy.py", "04_config.kh", "05_backtest.json", "06_compare.json"]
    lack = [n for n in need if not (it.dir / n).exists()]
    if lack:
        raise ContractGap(
            f"{it.item_id} 组包前置不全，缺 {lack}。"
            f"状态是 {st.get('state')}，说明没跑到 S6 就想出包（不许跳阶段）")
    pkgs = B_ROOT / "packages"
    pkgs.mkdir(parents=True, exist_ok=True)
    date = datetime.now().strftime("%Y%m%d")
    seq = 1
    while (pkgs / f"P{date}-B-{seq:04d}").exists():
        seq += 1
    pid = f"P{date}-B-{seq:04d}"
    d = pkgs / pid
    d.mkdir(parents=True)
    for name in ("01_strip.json", "01_strip.md", "02_candidates.json",
                 "03_signal_map.json", "04_strategy.py", "04_config.kh",
                 "05_backtest.json", "06_compare.json"):
        src = it.dir / name
        if src.exists():
            shutil.copy2(src, d / name)
    # 原文在本模块里叫 source.txt，但 check_pkg C9 按 `src.txt` 找（包内文件名是契约）
    src_txt = it.dir / "source.txt"
    if src_txt.exists():
        shutil.copy2(src_txt, d / "src.txt")

    # 审查 agent 要能独立复算，就必须有原始信号序列（check_pkg C5 依赖它）
    cmp_ = st.get("compare") or json.loads(
        (it.dir / "06_compare.json").read_text(encoding="utf-8"))
    if "signals" in cmp_:
        _write_signals_csv(d, cmp_["signals"])
    diff_rel = ""
    if cmp_.get("diff_report_md"):
        (d / "06_diff_report.md").write_text(cmp_["diff_report_md"], encoding="utf-8", newline="\n")
        diff_rel = "06_diff_report.md"
    pj = {
        # ---- P-B §三之二 22 必填字段（check_pkg C1 逐字段比类型，少一个即 FAIL）----
        "package_id": pid,
        "rank": "draft",             # 升 official 是独立审计动作，不由批量脚本自动给
        "status": "scored",
        "producer": "b.batch/emit_kh",
        "signal_type": "tdx_signal",
        "pool_snapshot_id": st.get("kh_result_dir") or "NA",
        "config_json": json.loads((it.dir / "04_config.kh").read_text(encoding="utf-8")),
        "params_locked_at": "",      # 草稿未锁参；出 official 时写入且此后不可变
        "trial_ledger_id": it.item_id,
        "backtest_run_id": st.get("kh_run_id") or "",
        "parent_package_id": None,
        "gate_report": {
            "Q7": {"passed": True},
            "Q9": {
                "consistency": cmp_.get("consistency"),
                "recall": cmp_.get("recall"),
                "false_pos": cmp_.get("false_pos"),
                "consistency_on_union": cmp_.get("consistency_on_union"),
            },
        },
        # B4 要的是"包自己能报出 Q9 一致率"，读的是**顶层** q9。只写在
        # gate_report.Q9 里，验收方按契约找顶层字段会报"无 Q9 记录"——
        # 这不是命名洁癖，是"记录存在但读不到"那种最容易被误判成没做的形态。
        # 两个字段同源（都来自 S6 的 06_compare.json），不许各算一遍。
        "q9": {
            "agreement": cmp_.get("consistency"),
            "consistency_on_union": cmp_.get("consistency_on_union"),
            "recall": cmp_.get("recall"),
            "false_pos": cmp_.get("false_pos"),
            "direction": cmp_.get("direction"),
            "n_bars": cmp_.get("n_bars"),
            "orig_signal_days": cmp_.get("orig_signal_days"),
            "strat_signal_days": cmp_.get("strat_signal_days"),
            "verdict": cmp_.get("verdict"),
            "method": ("原公式侧 = b.parser.funcs.evaluate(净文本, bars.csv)；"
                       "策略侧 = kh trades.csv 逐日重建成交；两侧按同一日历逐日比对"
                       "（全样本分母，P-B §八 D46）"),
            "computed_at": _now(),
        },
        # A3：原来是字面量 1。同一公式改参数跑十次也报"只试过 1 次"，DSR 类
        # 判据直接吃这个数。改为由 run 阶段传入（默认 1），并显式标注来源，
        # 让"我不知道真实试验次数"这件事在产物上是可见的，而不是伪装成 1。
        "n_trials": int(st.get("n_trials") or 1),
        "created_at": _now(),
        "operator": "b.batch",
        "source_formula": src_txt.read_text(encoding="utf-8") if src_txt.exists() else "",
        "formula_hash": st.get("formula_hash") or "",
        "func_used": list(st.get("funcs_used") or []),
        "rejected_funcs": [],
        "param_grid": {},
        "diff_report": diff_rel,
        "kh_run_id": st.get("kh_run_id") or "",
        # ---- 本产线附加字段（不属 22 项，仅便于追溯）----
        "item_id": it.item_id,
        "src_name": it.src_name,
        "src_sha256": st.get("src_sha256"),
        "signal_map": st.get("signal_map"),
        "kh_result_dir": st.get("kh_result_dir"),
        "review_status": "PENDING_SECOND_PARTY",
        "n_trials_source": ("cli" if st.get("n_trials") else
                            "default(未声明真实试验次数，按 1 记)"),
        "backtest_window": st.get("backtest_window"),
        # R32-B4：主表红条 B4 的验收要求包自带 config_sha256 / strategy_type。
        # config_sha256 = 04_config.kh 文件字节 sha256（与 C 线 config_sha256 同精神：
        # 复核方拿文件一算就能对上，不许"声明了但算不出来"）。
        # strategy_type：B 线产物统一是「TDX 公式翻译出的信号策略」，按 formula_hash
        # 派生，同公式同类型、不同公式不同值，杜绝"12 包同一个 strategy_type"的假供给。
        "config_sha256": hashlib.sha256(
            (it.dir / "04_config.kh").read_bytes()).hexdigest(),
        "strategy_type": "tdx_signal_" + (st.get("formula_hash") or "")[:12],
        # FIX-R35-01（2026-12-01）：与 c/build.py:385-398 同一模式，出包源头写
        # gates 固定 8 键 G1–G8（G2=RETIRED、其余 ACTIVE，passed 全 null）。
        # r35 只做了数据回填（c/backfill_b_gates.py），根因未修——B 线新出的包
        # gates 键数=0，P-Z B1 判 gates 键数=8 因此 FAIL。必须在源头写。
        "gates": {f"G{i}": {"gate_id": f"G{i}", "status": "ACTIVE", "passed": None,
                            "value": None, "threshold": None,
                            "note": "出包时尚未判定（没有记录 ≠ 通过）"}
                  for i in (1, 3, 4, 5, 6, 7, 8)},
    }
    # G2 于 2026-11-16 裁撤（P-A §G2），记录保留但 passed 必须为 null。
    pj["gates"]["G2"] = {"gate_id": "G2", "status": "RETIRED", "passed": None,
                         "value": None, "threshold": None,
                         "note": "G2 与 G4 判同一 RankIC t，G4⊇G2、独家拦下 0 条（2026-11-16 裁撤）"}
    (d / "package.json").write_text(json.dumps(pj, ensure_ascii=False, indent=2),
                                    encoding="utf-8", newline="\n")
    return d


def _ensure_q11(pkg_dir: Path, *, verbose: bool = True) -> None:
    """R34-A（2026-11-30）：promote 前补齐 gate_extra.Q11（双 sha 重渲一致性）。

    为什么要有这个函数：DR32-01 硬门（_gate_dual_sha）要求包必须带 Q11.sha_a/sha_b，
    但 B 线 emit_kh 出包路径（_build_package）从来没写过 gate_extra —— C 线
    c/build.py:396 写了，B 线漏了。结果是「包本身完全合法（check_pkg 11 项 PASS）」
    却因"缺证据字段"被硬门拦下（实测 P20261130-B-0001，exit 4）。

    这里不是伪造证据，而是**真算**：拿包内 src.txt 用同一条产线
    （b.parser.tokenize.parse → b.translate.emit_kh.emit_strategy）重渲两次，
    要求：①两次渲染字节级一致（Q11 确定性）；②与随包 04_strategy.py 字节级一致
    （证明包里这份策略就是本产线确定性产出的，不是手改过的）。
    generated_at 从随包策略头部回读——原文嵌入时间戳，重渲必须带同一时间戳才能对上。
    三者任一不齐 → ContractGap，不写 Q11，promote 照样被硬门拦住。

    已有合法 Q11（gate_extra.Q11 优先，gates.Q11 兜底）的包不重算，幂等。
    """
    pj_path = pkg_dir / "package.json"
    pj = json.loads(pj_path.read_text(encoding="utf-8"))
    has_q11 = any(
        isinstance(((pj.get(k) or {}).get("Q11") or {}).get("sha_a"), str)
        and ((pj.get(k) or {}).get("Q11") or {}).get("sha_b")
        for k in ("gate_extra", "gates"))
    if has_q11:
        return

    strat_path = pkg_dir / "04_strategy.py"
    src_path = pkg_dir / "src.txt"
    if not strat_path.exists() or not src_path.exists():
        raise ContractGap(
            f"{pkg_dir.name} 缺 04_strategy.py/src.txt，无法复算 Q11 重渲一致性")
    shipped = strat_path.read_text(encoding="utf-8")
    m = re.search(r"^#\s+generated_at\s*:\s*(.*)$", shipped, re.MULTILINE)
    if not m:
        raise ContractGap(f"{pkg_dir.name} 的 04_strategy.py 头部没有 generated_at，"
                          "无法按同参重渲复算 Q11")
    sm = pj.get("signal_map") or {}
    # 与 S4 翻译同源：优先包内 01_strip.json 的 clean_text（S4 用的就是它），没有才退 src.txt
    strip_f = pkg_dir / "01_strip.json"
    if strip_f.exists():
        text = json.loads(strip_f.read_text(encoding="utf-8-sig"))["clean_text"]
    else:
        text = src_path.read_text(encoding="utf-8-sig")
    prog = T.parse(text)
    kw = dict(buy_vars=sm.get("buy_vars") or [], sell_vars=sm.get("sell_vars") or [],
              combine=sm.get("combine", "and"), item_id=pj.get("item_id") or "",
              src_name=pj.get("src_name") or "", formula_hash=pj.get("formula_hash") or "",
              generated_at=re.search(r"^#\s+generated_at\s*:\s*(.*)$",
                                     shipped, re.MULTILINE).group(1).strip())
    r1 = emit_kh.emit_strategy(prog, **kw)
    r2 = emit_kh.emit_strategy(prog, **kw)
    sha_a = hashlib.sha256(shipped.encode("utf-8")).hexdigest()
    sha_b = hashlib.sha256(r2.strategy_py.encode("utf-8")).hexdigest()
    if r1.strategy_py != r2.strategy_py:
        raise ContractGap(f"{pj.get('package_id')} Q11 复算失败：两次重渲字节不一致"
                          f"（{sha_b[:12]}），渲染不确定，不许补 Q11")
    if r2.strategy_py != shipped:
        raise ContractGap(f"{pj.get('package_id')} Q11 复算失败：重渲结果与随包 "
                          f"04_strategy.py 字节不一致（随包 sha_a={sha_a[:12]} vs "
                          f"重渲 sha_b={sha_b[:12]}），包内策略与产线产物不符，不许补 Q11")
    ge = pj.setdefault("gate_extra", {})
    ge["Q11"] = {
        "sha_a": sha_a, "sha_b": sha_b, "equal": True, "n_renders": 2,
        "method": ("重渲自证：src.txt → tokenize.parse → emit_kh.emit_strategy 重渲两次，"
                   "两次字节一致且与随包 04_strategy.py 字节一致（R34-A promote 前回填）"),
        "computed_at": _now(),
    }
    pj_path.write_text(json.dumps(pj, ensure_ascii=False, indent=2),
                       encoding="utf-8", newline="\n")
    if verbose:
        print(f"  R34-A Q11 回填：sha_a==sha_b=={sha_a[:12]}（双渲+随包文件三方一致）")


def _gate_dual_sha(pj: dict, *, pkg_label: str = "") -> dict:
    """DR32-01（R31-13 · 裁定 add_dual_sha_hard_gate）：出包晋级的最小硬门。

    判据（缺一即 raise ContractGap → main() 返回非 0，绝不产 official）：
      1. Q11.sha_a / Q11.sha_b 必须是非空字符串；
      2. 两者必须相等（C6 重渲一致性 / render_deterministic 口径）。
    取值口径（R32-B5）：真源是 gate_extra.Q11 —— 2026-11-30 逐包实测 12/12 包都写在
    gate_extra 里，gates.Q11 与顶层 sha256/sha256_b 都是历史口径且恒为 None。
    原写法只读 gates.Q11，导致「双 sha 齐全的包」被判成「缺 sha，不许升 official」，
    与 accept/check.py 的 q11_record() 口径不一致。这里改成同一读序：
    gate_extra.Q11 优先 → 缺失才回退 gates.Q11（再退顶层 sha256/sha256_b），判据不变。
    只读 package.json 字段，不重渲染、不碰判据、不改任何阈值。本项目的
    ContractGap 就是 b.batch 的专用契约异常（等价于别处说的 ActionError），
    main() catch 后返回 EXIT_CONTRACT（非 0）。
    """
    label = pkg_label or str(pj.get("package_id") or "候选包")
    q11 = ((pj.get("gate_extra") or {}).get("Q11")
           or (pj.get("gates") or {}).get("Q11")
           or {"sha_a": pj.get("sha256"), "sha_b": pj.get("sha256_b")})
    sha_a, sha_b = q11.get("sha_a"), q11.get("sha_b")
    lack = [k for k, v in (("sha_a", sha_a), ("sha_b", sha_b))
            if not isinstance(v, str) or not v.strip()]
    if lack:
        raise ContractGap(
            f"{label} 缺 Q11.{'/'.join(lack)}（gate_extra.Q11 与 gates.Q11、顶层 sha256/sha256_b 三处均无），"
            f"不许升 official")
    if sha_a != sha_b:
        raise ContractGap(
            f"{label} C6 重渲一致性不过：sha_a={sha_a} != sha_b={sha_b}，不许升 official")
    return {"sha_a": sha_a, "sha_b": sha_b, "equal": True}


def _promote_official(pkg_dir: Path, *, run_id: str, operator: str, verbose: bool = True) -> int:
    """T1 Step 3（2026-11-18）：把 draft 包升 official，并在升级瞬间锁定参数。

    为什么是新函数而不是在既有分支里加一行：`_build_package` 恒写
    `rank="draft"`，且注释明写「升 official 是独立审计动作，不由批量脚本
    自动给」—— 也就是说 b/batch.py 原本**根本没有出 official 的分支**，没有可插
    调用点的位置。draft 出包流程因此一字未改，补的是那个「独立审计动作」的入口。

    时序（A6 铁律）：锁参数必须早于该 run 的首条 trial。本函数如实调用
    `Ledger.mark_params_locked` 并落盘真实时间戳；若该 run 的 trial 早已在跑，
    锁必然晚于首条 trial，A6 会判 FAIL —— 这里不伪造时间戳去迁就判据。
    """
    from engine.ledger import Ledger

    pj_path = pkg_dir / "package.json"
    if not pj_path.exists():
        raise ContractGap(f"{pkg_dir} 缺 package.json，不是包目录")
    pj = json.loads(pj_path.read_text(encoding="utf-8"))

    if pj.get("rank") == "official":
        raise ContractGap(f"{pj.get('package_id')} 已是 official，不许二次升级")
    # R1-03（2026-11-24 裁 A）：promote 前必须过包校验，verdict != PASS 一律抛错。
    # 顺序铁律：先跑包校验 → 再判 params_locked_at → 最后写 rank（不许先写再校验）。
    _chk = _run_check_pkg(pkg_dir)
    if _chk["verdict"] != "PASS":
        _failed = ", ".join(_chk["failed"]) or "无（见 n_fail）"
        raise ContractGap(
            f"{pj.get('package_id')} 包校验未通过 verdict={_chk['verdict']}"
            f"（失败 {_chk['n_fail']} 项 / skip {_chk['n_skip']} 项）：{_failed}；"
            f"缺门包不许升 official")
    # DR32-01（R31-13 · 裁定 add_dual_sha_hard_gate）：包校验 PASS 仍不够，
    # 必须再加双 sha + C6 一致性硬门；缺 sha_a/sha_b 或不等 → ContractGap（非 0），
    # 不写 rank、不产 official。顺序仍在 params_locked_at 之前。
    # R34-A：B 线 emit_kh 出包路径漏写 gate_extra.Q11（C 线写了），导致合法包
    # 被硬门拦下（实测 P20261130-B-0001）。promote 前先真算回填（重渲两次 +
    # 与随包文件字节比对），算不出/不一致仍会被下面的硬门拦住，不放水。
    _ensure_q11(pkg_dir)
    pj = json.loads(pj_path.read_text(encoding="utf-8"))   # 回填可能写了 gate_extra.Q11，重载
    _dual = _gate_dual_sha(pj, pkg_label=str(pj.get("package_id") or pkg_dir.name))
    if pj.get("params_locked_at"):
        # 已有锁值却还是 draft → 状态自相矛盾，停下 RAISE，不许覆盖已有时间戳
        raise ContractGap(
            f"{pj.get('package_id')} 已有 params_locked_at={pj['params_locked_at']!r} "
            f"但 rank={pj.get('rank')!r}，状态矛盾，覆盖会抹掉首次锁定时间")

    led = Ledger()
    try:
        try:
            ts = led.mark_params_locked(run_id)
            n_done = led.count_trials(run_id, done_only=True)
        except ValueError as e:
            # R34-A（2026-11-30）：B 线产物在 engine.trials 里**永远没有** trial
            # （B 线的运行记录在 b/_ledger/runs.csv 和包内 05_backtest.json），
            # 所以 ui-<date> 这类 run_id 必然 ValueError → 动作作业必败。
            # 把别人的 run 硬塞锁值是污染别的 run 的 A6 审计；伪造 trial 是造假。
            # 这里如实降级：params 锁只写进 package.json（promote 本来就写
            # params_locked_at），并在包里留 params_lock_ledger 说明为何不动
            # engine 账本——不静默、可复核。B 线参数来自 TDX 公式本身，n_trials=1，
            # 本就不存在「边跑边调参」要防。
            if verbose:
                print(f"  R34-A 提示：run_id={run_id} 不在 engine.trials（{e}）")
                print("  R34-A 降级：params 锁仅写 package.json（B 线无 engine trial，"
                      "锁参语义在包内 params_locked_at，账本留痕见 params_lock_ledger）")
            ts = datetime.now().isoformat(timespec="seconds")
            n_done = 0
            pj["params_lock_ledger"] = {
                "mode": "package_only",
                "reason": str(e),
                "requested_run_id": run_id,
                "decided_at": ts,
            }
    finally:
        led.close()

    pj["params_locked_at"] = ts
    pj["rank"] = "official"
    pj["operator"] = operator
    pj_path.write_text(json.dumps(pj, ensure_ascii=False, indent=2),
                       encoding="utf-8", newline="\n")
    if verbose:
        print(f"{pj.get('package_id')} → official；params_locked_at={ts}（run_id={run_id}，"
              f"该 run 已完成 trial {n_done} 条）")
        print(f"  DR32-01 双 sha 硬门已过：gates.Q11.sha_a==sha_b=={_dual['sha_a']}（C6 重渲一致）")
        print("  注意：若 ts 晚于该 run 首条 trial，A6 会判 FAIL（说明锁是事后补的，不是边跑边调参的反证）")
    return EXIT_OK


def _run_check_pkg(pkg_dir: Path, kh_root: Path | None = None) -> dict:
    """调 11 项校验器。**INCOMPLETE 不算通过**（check_pkg 自己的口径）。"""
    from b import check_pkg as CK
    out = CK.check_pkg(pkg_dir, kh_root=kh_root)
    return {
        "verdict": out["verdict"],
        "passed": out["verdict"] == "PASS",
        "n_pass": out["n_pass"], "n_fail": out["n_fail"], "n_skip": out["n_skip"],
        "failed": [r["id"] for r in out["results"] if r["ok"] is False],
        "skipped": [r["id"] for r in out["results"] if r["ok"] is None],
        "detail": out["results"],
    }


# ---------------------------------------------------------------------------
# 六、status
# ---------------------------------------------------------------------------

def cmd_status(*, brief: bool = False) -> int:
    items = all_items()
    counts = {s: 0 for s in S_ALL}
    for it in items:
        counts[it.state] = counts.get(it.state, 0) + 1
    await_n = counts.get("S2", 0)
    n_await_rows = 0
    if AWAIT_CSV.exists():
        with AWAIT_CSV.open("r", encoding="utf-8-sig", newline="") as f:
            n_await_rows = sum(1 for _ in csv.DictReader(f))

    lock = RK.lock_status()
    if brief:
        row = "  ".join(f"{s}={counts[s]}" for s in S_ALL if counts.get(s))
        print(f"条目 {len(items)} | {row or '（空）'}")
        print(f"待勾候选行 {n_await_rows}（S2 条目 {await_n}）"
              + (f" | kh.lock 占用中 item={lock.get('item_id')} stale={lock.get('stale')}"
                 if lock else " | kh.lock 空闲")
              + (f" | runs.csv {sum(1 for _ in RK.RUNS_CSV.open('r', encoding='utf-8-sig')) - 1} 次"
                 if RK.RUNS_CSV.exists() else ""))
        return EXIT_OK

    print(f"{'item_id':<16} {'state':<4} {'src_name':<28} note")
    print("-" * 128)
    for it in items:
        st = it.load()
        note = st.get("reason") or st.get("await_note") or ""
        # note 给足宽度：边界/白名单这两类 reason 本身就有 60+ 字，截到 44 会在
        # 半句话处断开（"只收有买卖信号的交易"），读的人反而看不出结论。
        print(f"{it.item_id:<16} {it.state:<4} {it.src_name[:26]:<28} {note[:76]}")
    print()
    print("  ".join(f"{s}={counts[s]}" for s in S_ALL if counts.get(s)) or "（空）")
    print(f"待勾候选行 {n_await_rows}；kh.lock：{lock or '空闲'}")
    return EXIT_OK


# ---------------------------------------------------------------------------
# 七、锁命令
# ---------------------------------------------------------------------------

def cmd_lock(*, status: bool = False, release: bool = False, reason: str = "") -> int:
    if status:
        st = RK.lock_status()
        print(json.dumps(st, ensure_ascii=False, indent=2) if st else "kh.lock 空闲")
        return EXIT_OK
    if release:
        if not reason.strip():
            print("!! 人工解锁必须给 --reason（P0 §4.4：危险操作要人输确认）")
            return EXIT_FAIL
        ok = RK.release_lock(reason=reason)
        print(f"已释放：{ok}（理由：{reason}）" if ok else "kh.lock 本就不存在")
        return EXIT_OK
    print("用法：--status 或 --release --reason \"...\"")
    return EXIT_FAIL


# ---------------------------------------------------------------------------
# 八、CLI
# ---------------------------------------------------------------------------

def cmd_retry(target: str | None = None, reason: str = "", *,
              verbose: bool = True) -> int:
    """把终态条目退回 S0。不改判定口径，只开一条有记录的回头路。"""
    items = [i for i in all_items() if i.state in S_TERMINAL]
    if target:
        items = [i for i in items
                 if i.item_id.startswith(target) or i.src_name == target
                 or target in i.src_name]
    if not items:
        if verbose:
            print("没有处于终态（X1/X2/X3/X4/X9）的条目，无需重跑")
        return EXIT_OK
    for it in items:
        d = it.load()
        prev = d.get("state", "?")
        prev_reason = str(d.get("reason", ""))
        _reset_from(it, "S1")
        for k in ("reason", "unsupported", "q7", "clean_lines", "orig_lines",
                  "removed_vars", "empty_assign_dropped", "n_candidates", "strip_ratio",
                  "boundary"):
            d.pop(k, None)
        d.setdefault("history", []).append({
            "from": prev, "to": "S0", "at": _now(),
            "retry_reason": reason or "(未填写)",
            "prev_fail_reason": prev_reason,
        })
        d["state"] = "S0"
        it.save(d)
        if verbose:
            print(f"  ↺ {it.src_name} [{prev} → S0]  上次原因：{prev_reason[:70]}")
    if verbose:
        print(f"\n重跑：{len(items)} 条退回 S0（history 已记录 retry_reason）")
    return EXIT_OK


def build_parser() -> argparse.ArgumentParser:
    ap = argparse.ArgumentParser(prog="python -m b.batch", description="P-B 批量产线唯一入口")
    sub = ap.add_subparsers(dest="cmd", required=True)

    p = sub.add_parser("ingest", help="inbox/ 下新源码入库（幂等）")
    p.add_argument("--from", dest="src", default=str(B_ROOT / "inbox"))

    p = sub.add_parser("run", help="跑批")
    p.add_argument("--to", dest="to", choices=S_NORMAL)
    p.add_argument("--from", dest="fr", choices=S_NORMAL)
    p.add_argument("--dry-run", action="store_true", help="不真的调 kh")
    # C4 修复：标的与区间外置，默认保持原行为；区间不给时跟随 bars.csv
    p.add_argument("--stock", dest="stocks", action="append", default=None,
                   help="回测标的，可重复；默认 510300.SH")
    p.add_argument("--start", default=None, help="回测起（YYYYMMDD）；不给则跟随 bars.csv")
    p.add_argument("--end", default=None, help="回测止（YYYYMMDD）；不给则跟随 bars.csv")
    p.add_argument("--n-trials", dest="n_trials", type=int, default=1,
                   help="真实试验次数（调参轮数）；默认 1 并在包内标注来源")

    p = sub.add_parser("status", help="看状态")
    p.add_argument("--brief", action="store_true")

    p = sub.add_parser("apply-map", help="应用人工勾选")
    p.add_argument("--file", default=str(AWAIT_CSV))
    p.add_argument("--token", default="", help="run --to S2 发放的一次性口令（必填）")

    p = sub.add_parser("lock", help="kh 锁")
    p.add_argument("--status", action="store_true")
    p.add_argument("--release", action="store_true")
    p.add_argument("--reason", default="")

    # 第七个命令（2026-11-17 新增，执行方提出，待审计方签核）
    # 理由：终态（X1/X2/X9）没有任何回退入口。修好代码后想重跑只能手改 state.json，
    # 而手改状态文件等于绕过账本本身。此命令不改任何判定口径，只把终态条目退回 S0，
    # 并在 history 里留 retry_reason 与 prev_reason，原失败原因不会被抹掉。
    p = sub.add_parser("retry", help="把终态条目（X1/X2/X3/X4/X9）退回 S0 重跑")
    p.add_argument("--item", default=None, help="item_id 前缀或源码文件名；省略=全部终态")
    p.add_argument("--reason", default="", help="为何重跑（写进 history）")

    # T1（2026-11-18）：出 official 的分支原本不存在（_build_package 恒写 draft）。
    # 这里补上那个「独立审计动作」的入口：升 official 的同时锁参数（A6 要求），
    # 只改 package.json 的 rank / params_locked_at / operator，不动任何判定口径。
    p = sub.add_parser("promote-official",
                       help="把 draft 包升 official，并调用 ledger.mark_params_locked 锁参")
    p.add_argument("--pkg", required=True, help="包目录，如 b/packages/P20261117-B-0001")
    p.add_argument("--run-id", required=True,
                   help="ledger.duckdb 里的 run_id（不是 kh_run_id），锁参写入这一 run")
    p.add_argument("--operator", default="b.batch", help="操作者（写进 package.json）")
    return ap


def main(argv: list[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    try:
        if args.cmd == "ingest":
            return cmd_ingest(Path(args.src))
        if args.cmd == "status":
            return cmd_status(brief=args.brief)
        if args.cmd == "lock":
            return cmd_lock(status=args.status, release=args.release, reason=args.reason)
        if args.cmd == "retry":
            return cmd_retry(args.item, args.reason)
        if args.cmd == "promote-official":
            return _promote_official(Path(args.pkg), run_id=args.run_id,
                                     operator=args.operator)
        if args.cmd == "apply-map":
            rc, _ = cmd_apply_map(Path(args.file), token=args.token)
            return rc
        if args.cmd == "run":
            if args.to == "S2" and not args.fr:
                rc, _stats = cmd_run_to_s2()
                n, path = build_awaiting_map()
                if n:
                    print(f"\n人工闸：{n} 行候选 → {path}")
                    print("  只填 decision 列：BUY / SELL / FILTER / SKIP（留空=待定）")
                return rc
            if args.fr == "S3" or args.to == "S7":
                rc, _st2 = cmd_run_s3_s7(
                    dry_run=args.dry_run, stocks=args.stocks,
                    start=args.start, end=args.end, n_trials=args.n_trials)
                return rc
            print("!! 只支持 --to S2 或 --from S3 --to S7")
            return EXIT_FAIL
    except ContractGap as e:
        print(f"\n>>> 契约冲突（退出码 {EXIT_CONTRACT}）：{e}")
        print(">>> 按 59 号 §五：停下 RAISE 报备，不许自己解释")
        return EXIT_CONTRACT
    except BarsConfigError as e:
        # R15-03：基准 K 线坏数据必须是干净的非 0 退出，不许落到 traceback 就算"报错"。
        print(f"\n>>> 基准K线配置错误（退出码 {EXIT_FAIL}）：{e}", file=sys.stderr)
        print(">>> 按 HR-09 A_STRICT：停机，不许静默退回默认值继续跑", file=sys.stderr)
        return EXIT_FAIL
    return EXIT_FAIL


if __name__ == "__main__":
    sys.exit(main())
