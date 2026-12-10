"""P-A · 五道闸门扩成 8 道（G1–G8）+ DSR / PBO。

阈值（P0 §2 决策 2/3/4/5/6，不可改）：
  G1 可执行    编译通过 + 回测跑通
  G2 有信号    **已裁撤（D29，2026-11-16）**：只输出 status=RETIRED / passed=null 的记录
  G3 扣成本为正 cost_adj_ret > 0
  G4 t 统计量   朴素 t > 3.5 且 有效天数 T >= 120（T 从裁撤的 G2 并入）
  G5 DSR       > 0.95（分母 = trials 行数）
  G6 PBO       < 0.40（CSCV, S=16）
  G7 分段一致   >= 3/4 季度 IC 同号（一期按季度）
  G8 相关性     |rho| < 0.75（**条件生效**：库里无因子可比对时记 RETIRED，不判过）

门数口径（全仓唯一一处，其余位置引用这里）：
  6 道无条件生效（G1/G3/G4/G5/G6/G7）+ G8 条件生效（有库才判）
  + G2 永久 RETIRED 一条记录 = gate_report 里恒 8 条。
  所以「7 道门全过」是不准确的旧说法；准确说法是「6 道 + G8 条件生效」。
"""
from __future__ import annotations

import hashlib
import math
from dataclasses import dataclass, field
from itertools import combinations

import numpy as np
import pandas as pd
from scipy import stats

EULER_GAMMA = 0.5772156649015329

T_MIN = 3.5
DSR_MIN = 0.95
PBO_MAX = 0.40
CORR_MAX = 0.75
# G2 已于 2026-11-16 裁撤（D29）。下面两个常数**只用于复算 2026-11-16 之前的历史
# gate_report**（那时 G2 还是有效门，v3 = NW t > 2.0 且 T >= 120）；新 trial 不跑 NW。
G2_T_MIN = 2.0
G2_N_MIN = 120
# G4 前置：有效天数下限，从裁撤的 G2 并入（唯一防「IC 集中在少数日子」的护栏）
G4_N_MIN = 120
SEGMENT_MIN_RATIO = 0.75  # >= 3/4 季度同号


# ------------------------------------------------- G2 v3 的 NW 口径 ----
def nw_bandwidth(T: int) -> int:
    """L = floor(4 × (T/100)^(2/9))，下限 1。P-A §四 逐字公式，无自由参数。"""
    if T <= 1:
        return 0
    return max(1, int(math.floor(4.0 * (T / 100.0) ** (2.0 / 9.0))))


def nw_tstat(x, L: int | None = None) -> tuple[float, int, float]:
    """返回 (t_IC, L, NW_Var)。x 为日频 RankIC 序列，NaN 自动剔除。"""
    arr = np.asarray(x, dtype=float)
    arr = arr[~np.isnan(arr)]
    T = int(arr.size)
    if T < 3:
        return float("nan"), 0, float("nan")
    if L is None:
        L = nw_bandwidth(T)
    L = max(1, min(int(L), T - 1))

    d = arr - arr.mean()
    var = float((d * d).mean())
    for k in range(1, L + 1):
        gamma_k = float((d[k:] * d[:-k]).mean())
        var += 2.0 * (1.0 - k / (L + 1.0)) * gamma_k
    if not np.isfinite(var) or var <= 0:
        return float("nan"), L, var
    return float(arr.mean() / math.sqrt(var / T)), L, var


@dataclass
class GateResult:
    gate_id: str
    passed: bool | None      # None = RETIRED（已裁撤的门不参与判定，但记录保留）
    value: float | None
    threshold: float | str | None
    reason: str
    detail: dict = field(default_factory=dict)
    status: str = "ACTIVE"   # "ACTIVE" | "RETIRED"

    def as_dict(self) -> dict:
        val = self.value
        if val is not None and isinstance(val, float) and np.isnan(val):
            val = None
        return {
            "gate_id": self.gate_id,
            "status": self.status,
            "passed": None if self.passed is None else bool(self.passed),
            "value": None if val is None else float(val),
            "threshold": self.threshold,
            "reason": self.reason,
            "detail": dict(self.detail),
        }


@dataclass
class GateContext:
    executed: bool = True
    n_days: int = 0
    cost_adj_ret: float = float("nan")
    t_stat: float = float("nan")
    daily_returns: pd.Series | None = None
    n_trials: int = 1
    trial_sharpes: np.ndarray | None = None
    ic: pd.Series | None = None
    factor_values: pd.DataFrame | None = None
    existing_factors: dict[str, pd.DataFrame] = field(default_factory=dict)
    pbo_value: float = float("nan")
    window_trading_days: int = 0  # 挖掘窗口实际交易日数（仅披露用）
    n_cross: pd.Series | None = None  # 每日截面标的数（G4 披露字段 n_cross_median）


# --------------------------------------------------------------- DSR ----

def deflated_sharpe_ratio(
    sr: float,
    n_obs: int,
    n_trials: int,
    skew: float = 0.0,
    kurt: float = 3.0,
    sr_variance: float | None = None,
) -> float:
    """Bailey & López de Prado 的 Deflated Sharpe Ratio。

    sr 为未年化（同频）Sharpe；n_trials 是 trials 行数（唯一分母来源）。
    """
    if not np.isfinite(sr) or n_obs < 3:
        return float("nan")
    if n_trials <= 1:
        sr0 = 0.0
    else:
        var = sr_variance if (sr_variance is not None and np.isfinite(sr_variance)) else 0.0
        z = stats.norm.ppf
        sr0 = float(
            np.sqrt(max(var, 0.0))
            * ((1.0 - EULER_GAMMA) * z(1.0 - 1.0 / n_trials) + EULER_GAMMA * z(1.0 - 1.0 / (n_trials * np.e)))
        )
    denom = np.sqrt(max(1.0 - skew * sr + (kurt - 1.0) / 4.0 * sr ** 2, 1e-12))
    return float(stats.norm.cdf((sr - sr0) * np.sqrt(n_obs - 1) / denom))


# --------------------------------------------------------------- PBO ----

def pbo_cscv(returns_matrix: np.ndarray, n_blocks: int = 16,
             max_combos: int = 4000, seed: int = 7) -> float:
    """Combinatorially Symmetric Cross Validation 估计 PBO。

    returns_matrix: (T, K) 各候选的日收益。返回过拟合概率（越小越好）。
    """
    m = np.asarray(returns_matrix, dtype=float)
    if m.ndim != 2 or m.shape[1] < 2:
        return float("nan")
    T, K = m.shape
    if T < n_blocks * 2:
        return float("nan")

    blocks = np.array_split(np.arange(T), n_blocks)
    # 块内统计量 = 夏普（与 G5 的日频 mean/std(ddof=1) 同口径，ruling_6 DR6-01=A）。
    # 旧实现用块内 nanmean：均值序与夏普序相反时会选中夏普更差的候选（R1-05 缺陷本体）。
    with np.errstate(invalid="ignore", divide="ignore"):
        blk_mu = np.array([np.nanmean(m[b], axis=0) for b in blocks])  # (S, K)
        blk_sd = np.array([np.nanstd(m[b], axis=0, ddof=1) for b in blocks])  # (S, K)
        # 块内 std==0（或含 NaN）的单列保护：该块该候选记 0，不产生 inf/NaN 污染排序。
        block_sh = np.divide(blk_mu, blk_sd, out=np.zeros_like(blk_mu), where=blk_sd > 0)
    block_sh[~np.isfinite(block_sh)] = 0.0

    all_combos = list(combinations(range(n_blocks), n_blocks // 2))
    if len(all_combos) > max_combos:
        rng = np.random.default_rng(seed)
        pick = rng.choice(len(all_combos), max_combos, replace=False)
        all_combos = [all_combos[i] for i in sorted(pick)]

    hits = 0
    for tr in all_combos:
        te = [i for i in range(n_blocks) if i not in tr]
        tr_sr = block_sh[list(tr)].mean(axis=0)
        te_sr = block_sh[te].mean(axis=0)
        best = int(np.argmax(tr_sr))
        oos_rank = int(np.sum(te_sr < te_sr[best]))
        if oos_rank / max(K - 1, 1) < 0.5:  # 最优候选在样本外落到后半 → 过拟合
            hits += 1
    return hits / max(len(all_combos), 1)


# ------------------------------------------------------------ 各闸门 ----

def _g1(ctx: GateContext) -> GateResult:
    ok = bool(ctx.executed)
    return GateResult("G1", ok, 1.0 if ok else 0.0, "编译通过 + 回测跑通",
                      "编译并回测成功" if ok else "编译或回测失败")


def _g2(ctx: GateContext) -> GateResult:
    """G2 已于 2026-11-16 裁撤（D29）：只留记录，不再判定。

    09 契约：status 必须是 "RETIRED"、passed/value/threshold 必须是 null、
    detail.reason 给一句证据。**若仍输出 passed 布尔值即判不合格**（假装门还在比缺记录更有害）。
    """
    return GateResult(
        "G2", None, None, None,
        "与 G4 判同一条 RankIC 序列的 t；G4 ⊆ G2，独家拦下 0 条，裁撤后 78 条结果 0 变化（D29）",
        {"reason": "与 G4 判同一条 RankIC 序列的 t；G4 ⊆ G2，独家拦下 0 条，裁撤后 78 条结果 0 变化（D29）"},
        status="RETIRED",
    )


def _g3(ctx: GateContext) -> GateResult:
    ok = bool(np.isfinite(ctx.cost_adj_ret) and ctx.cost_adj_ret > 0)
    return GateResult("G3", ok, ctx.cost_adj_ret, "> 0",
                      f"扣成本后累计收益 {ctx.cost_adj_ret:.4f}")


def _g4(ctx: GateContext) -> GateResult:
    """G4：朴素 t > 3.5 且 有效天数 T >= 120（T 于 2026-11-16 从裁撤的 G2 并入）。

    前提：IC 序列必须是 1 日非重叠前瞻收益的截面 RankIC（P-A 冻结块）。
    必填披露字段 detail.T / detail.n_cross_median（09 契约）。
    """
    ic = ctx.ic
    T = int(ic.dropna().size) if ic is not None else 0
    ncm = float(ctx.n_cross.median()) if (ctx.n_cross is not None and len(ctx.n_cross)) else float("nan")
    ok = bool(np.isfinite(ctx.t_stat) and ctx.t_stat > T_MIN and T >= G4_N_MIN)
    return GateResult(
        "G4", ok, ctx.t_stat, f"> {T_MIN} 且 T >= {G4_N_MIN}",
        f"朴素 t={ctx.t_stat:.3f}，T={T}，截面中位 {ncm:.0f} 只",
        {"T": T,
         "n_cross_median": None if not np.isfinite(ncm) else ncm,
         "t_naive": None if not np.isfinite(ctx.t_stat) else float(ctx.t_stat)},
    )


def _g5(ctx: GateContext) -> GateResult:
    dr = ctx.daily_returns
    if dr is None or len(dr) < 3:
        return GateResult("G5", False, float("nan"), f"> {DSR_MIN}", "无日收益序列，DSR 无法计算")
    sr = float(dr.mean() / dr.std(ddof=1)) if dr.std(ddof=1) > 0 else float("nan")
    skew = float(stats.skew(dr, bias=False))
    kurt = float(stats.kurtosis(dr, fisher=False, bias=False))
    var_sr = float(np.var(ctx.trial_sharpes, ddof=1)) if (ctx.trial_sharpes is not None
                                                          and len(ctx.trial_sharpes) > 2) else 0.0
    dsr = deflated_sharpe_ratio(sr, len(dr), max(ctx.n_trials, 1), skew, kurt, var_sr)
    ok = bool(np.isfinite(dsr) and dsr > DSR_MIN)
    return GateResult("G5", ok, dsr, f"> {DSR_MIN}",
                      f"DSR={dsr:.4f}（N_trials={ctx.n_trials}, SR_daily={sr:.4f}, "
                      f"skew={skew:.2f}, kurt={kurt:.2f}）")


def g5_recompute(daily_returns: pd.Series, trial_sharpes: np.ndarray,
                 n_trials: int) -> GateResult:
    """批次收尾用「本轮全部 trial 的 Sharpe 分布」重算 G5（R1-04）。

    跑批途中还没有整批的 Sharpe 分布，ctx.trial_sharpes 只能为空 → var_sr=0，
    DSR 的方差项整块消失。轮末补算走这个入口，口径与 scripts/pa4_regrade.py 的
    sr_arr（日频、未年化、std>0）逐值一致，保证「在线 == 离线」。
    """
    return _g5(GateContext(executed=True, daily_returns=daily_returns,
                           n_trials=n_trials, trial_sharpes=trial_sharpes))


def _g6(ctx: GateContext) -> GateResult:
    """G6：PBO < 0.40。

    跑批途中 pbo_value 还没算出来（PBO 需要整轮候选的收益矩阵）→ 落 status=PENDING、
    passed=null，**不能返回 False**：那会把「还没算」误判成「没过」，让整轮新 trial 全部
    卡在 G6（2026-11-16 审计指出的漏项）。批次结束后由 Runner 统一补算并回写。
    """
    v = ctx.pbo_value
    if not np.isfinite(v):
        return GateResult("G6", None, None, f"< {PBO_MAX}",
                          "PBO 待批次结束后统一计算（status=PENDING，未判）",
                          {}, status="PENDING")
    ok = v < PBO_MAX
    return GateResult("G6", ok, float(v), f"< {PBO_MAX}", f"PBO={v:.4f}（CSCV, S=16）")


def _g7(ctx: GateContext) -> GateResult:
    ic = ctx.ic
    if ic is None or ic.notna().sum() < 8:
        return GateResult("G7", False, float("nan"), f">= {SEGMENT_MIN_RATIO:.0%} 季度同号",
                          "IC 序列过短，分段一致性无法判定")
    q = ic.dropna().groupby(pd.PeriodIndex(ic.dropna().index, freq="Q")).mean()
    if len(q) < 4:
        return GateResult("G7", False, float("nan"), f">= {SEGMENT_MIN_RATIO:.0%} 季度同号",
                          f"季度数不足（{len(q)} < 4）")
    base = 1.0 if ic.dropna().mean() > 0 else -1.0
    ratio = float((np.sign(q) == base).mean())
    ok = ratio >= SEGMENT_MIN_RATIO
    return GateResult("G7", ok, ratio, f">= {SEGMENT_MIN_RATIO:.0%} 季度同号",
                      f"{int((np.sign(q) == base).sum())}/{len(q)} 个季度与整体 IC 同号")


def _arr_sha12(df: pd.DataFrame) -> str:
    """因子值数组的指纹（sha256 前 12 位）。

    用于 G8 的「同一数组自比对」识别（ruling_11 D内部编号 04=A）：两条 ACTIVE 行的 rho
    到 16 位完全相同，只能说明「两侧是同一串数」，账本里没有指纹就查不出来。
    取 stack 后的 float64 字节 + 列序，NaN 统一成哨兵值，保证同一份数组稳定同指纹。
    """
    a = df.stack(future_stack=True).to_numpy(dtype="float64", copy=True)
    a = np.where(np.isfinite(a), a, -1.0e308)
    h = hashlib.sha256(np.ascontiguousarray(a, dtype="float64").tobytes())
    return h.hexdigest()[:12]


def _g8(ctx: GateContext) -> GateResult:
    """G8：与已入库因子 |rho| < 0.75。

    RETIRED 的条件：库里没有任何因子可比对（existing_factors 为空）。
    2026-11-24（ruling_4 DR4-04=A）：这种状态下旧写法 return passed=True / value=0.0 /
    status=ACTIVE —— 98/98 条恒真、恒 0.0，等于一道装饰门，会让「7 道门全过」这句话
    虚高一格。现在如实记 RETIRED：不参与 all_passed 判定，但记录保留在 gate_report 里。
    有库时不得返回常量：必须给出真实 spearman 最大值。

    2026-11-25（ruling_11 D内部编号 04=A）：账本加记 compared_factor_id + 两侧数组指纹；
    两侧指纹相同 = 自己跟自己比（rho 必为 1），**不看 rho 直接判红**。
    """
    if not ctx.existing_factors or ctx.factor_values is None:
        return GateResult("G8", None, None, f"|rho| < {CORR_MAX}",
                          "无已有因子可比对 → RETIRED（不参与判定，不记 0.0）",
                          {"n_existing": 0}, status="RETIRED")
    self_sha = _arr_sha12(ctx.factor_values)
    worst, who, other_sha_of_worst = 0.0, "", ""
    self_compare = False
    for name, other in ctx.existing_factors.items():
        other_sha = _arr_sha12(other)
        if other_sha == self_sha:
            # 同一数组自比：rho 恒等 1，这道门等于没比。直接判红并留证。
            self_compare = True
            worst, who, other_sha_of_worst = 1.0, name, other_sha
            break
        a = ctx.factor_values.stack(future_stack=True)
        b = other.stack(future_stack=True)
        both = pd.concat([a, b], axis=1).dropna()
        if len(both) < 50:
            continue
        rho = abs(float(both.iloc[:, 0].corr(both.iloc[:, 1], method="spearman")))
        if np.isfinite(rho) and rho > worst:
            worst, who, other_sha_of_worst = rho, name, other_sha
    ok = worst < CORR_MAX
    detail = {"compared_factor_id": who, "self_sha12": self_sha,
              "other_sha12": other_sha_of_worst, "self_compare": self_compare}
    if self_compare:
        return GateResult("G8", False, worst, f"|rho| < {CORR_MAX}",
                          f"自比对：两侧数组指纹相同（{self_sha}）→ 直接判红", detail)
    return GateResult("G8", ok, worst, f"|rho| < {CORR_MAX}",
                      f"与已有因子最大相关 {worst:.3f}（{who or '无'}）", detail)


def g8_recompute(factor_values: pd.DataFrame,
                 others: dict[str, pd.DataFrame]) -> GateResult:
    """批次收尾补算 G8（ruling_8 DR8-01=C）。

    跑批途中因子库为空 → _g8 只能落 RETIRED/null（首因子无对照物，这是事实，不是 0）。
    轮末若本批已有 ≥2 个因子，就用**真实** Spearman 秩相关重算并回写，让这道门真的能判。
    others 必须排除自身，否则 rho 恒为 1。
    """
    return _g8(GateContext(executed=True, factor_values=factor_values,
                           existing_factors=dict(others)))


def run_gates(ctx: GateContext) -> list[GateResult]:
    return [_g1(ctx), _g2(ctx), _g3(ctx), _g4(ctx), _g5(ctx), _g6(ctx), _g7(ctx), _g8(ctx)]


def all_passed(results: list[GateResult]) -> bool:
    """全 ACTIVE 门都过才算过。

    RETIRED 不参与判定：G2 永久裁撤；G8 在「无已入库因子」时 RETIRED。
    PENDING（G6 待批次补算）视为**未过**，不能算通过。
    期望的 ACTIVE 条数 = 7（G1/G3/G4/G5/G6/G7 + G8）减去本次 RETIRED 的 G8，
    不做「固定 7」硬编码——否则 G8 一 RETIRED 就全员判负。
    """
    retired = {r.gate_id for r in results if r.status == "RETIRED"} - {"G2"}
    active = [r for r in results if r.status == "ACTIVE"]
    return len(active) == (7 - len(retired)) and all(bool(r.passed) for r in active)
