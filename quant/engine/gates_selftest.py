"""G8 自检：有库时必须给真实 rho，无库时必须 RETIRED。

存在理由（ruling_4 DR4-04 constraints 第 2 条）：`engine/gates.py::_g8` 改完之后
如果没人验，它仍然可能是「只写分支、永远不触发」的装饰。这里用合成数据把两条
路径都走一遍，并要求**坏输入会红**：

  有库（existing_factors 非空）→ value 必须是真实 spearman（非 None、非 0.0 常量），status=ACTIVE
  无库（existing_factors 为空）→ status=RETIRED、passed=None（不参与 all_passed）
"""
from __future__ import annotations

import numpy as np
import pandas as pd

from .gates import GateContext, _g8, pbo_cscv


def _panel(seed: int, n: int = 120, m: int = 8) -> pd.DataFrame:
    rng = np.random.default_rng(seed)
    idx = pd.bdate_range("2020-01-01", periods=n)
    cols = [f"s{i:02d}" for i in range(m)]
    return pd.DataFrame(rng.normal(0, 1, (n, m)), index=idx, columns=cols)


def _selftest() -> list[tuple[str, bool, str]]:
    res: list[tuple[str, bool, str]] = []

    def check(name: str, cond: bool, detail: str = "") -> None:
        res.append((name, bool(cond), detail))

    # ① 有库：与一条独立的合成因子比，rho 必须是真实值
    fv = _panel(1)
    other = _panel(2)
    r = _g8(GateContext(factor_values=fv, existing_factors={"syn-other": other}))
    check("G8 有库时给真实 rho（非 None、非 0.0 常量）且 status=ACTIVE",
          r.status == "ACTIVE" and r.value is not None and r.value != 0.0
          and isinstance(r.passed, bool),
          f"status={r.status} value={r.value} passed={r.passed}")

    # ② 高相关必须被拦：同一张因子当「已入库因子」，rho≈1 → passed=False
    r_dup = _g8(GateContext(factor_values=fv, existing_factors={"syn-same": fv}))
    check("G8 与自身比对时 rho≈1 → passed=False（门确实在拦）",
          r_dup.value is not None and r_dup.value > 0.99 and r_dup.passed is False,
          f"value={r_dup.value} passed={r_dup.passed}")

    # ③ 无库：RETIRED，且 passed=None（不参与 all_passed）
    r0 = _g8(GateContext(factor_values=fv, existing_factors={}))
    check("G8 无库时 RETIRED 且 passed=None（不得记 0.0、不得算通过）",
          r0.status == "RETIRED" and r0.passed is None and r0.value is None,
          f"status={r0.status} value={r0.value} passed={r0.passed}")

    # ④ 块内统计量必须是夏普，不是均值（ruling_6 DR6-01=A / R1-05）
    #    确定性构造（不用随机数，避免 flaky）：16 块 × 20 天 = 320 天。
    #      A：每天 +0.0010，交替 ±1e-4 → 夏普≈10，块均值≈+0.0010
    #      B：前 160 天每天 +0.0100、后 160 天每天 -0.0060，交替 ±1.2e-2
    #          → 全局均值 +0.0020（均值序 B 胜）、全局夏普≈0.17（夏普序 A 胜）
    #          → 训练段(前8块) B 均值高但夏普低；样本外(后8块) B 均值掉到 -0.0060
    T = 320
    t = np.arange(T)
    alt = np.where(t % 2 == 0, 1.0, -1.0)
    col_a = 0.0010 + 1e-4 * alt
    col_b = np.where(t < 160, 0.0100, -0.0060) + 1.2e-2 * alt
    m = np.column_stack([col_a, col_b])
    blocks = np.array_split(np.arange(T), 16)
    blk_mean = np.array([np.nanmean(m[b], axis=0) for b in blocks])
    blk_sr = np.array([np.nanmean(m[b], axis=0) / np.nanstd(m[b], axis=0, ddof=1)
                       for b in blocks])
    mean_order = int(np.argmax(blk_mean.mean(axis=0)))
    sharpe_order = int(np.argmax(blk_sr.mean(axis=0)))
    pbo_new = pbo_cscv(m, n_blocks=16, seed=7)
    check("PBO 块内统计量为夏普：均值序(B)与夏普序(A)相反时按夏普序判（pbo≈0）",
          mean_order == 1 and sharpe_order == 0 and pbo_new is not None
          and np.isfinite(pbo_new) and pbo_new < 0.5,
          f"mean_order={mean_order} sharpe_order={sharpe_order} pbo={pbo_new}")

    # ⑤ 反证：同一矩阵、同一个 tr/te 组合，旧口径（块内 nanmean）必须选 B 并判过拟合
    #    → 证明 ④ 不是空断言（把 pbo_cscv 改回 nanmean，④ 立刻红）
    tr = list(range(8))
    te = list(range(8, 16))
    legacy_best = int(np.argmax(blk_mean[tr].mean(axis=0)))
    te_mean = blk_mean[te].mean(axis=0)
    legacy_rank = int(np.sum(te_mean < te_mean[legacy_best]))
    check("旧口径（块内 nanmean）在同矩阵上会选 B 并判过拟合 → 新断言可红",
          legacy_best == 1 and legacy_rank / 1 < 0.5,
          f"legacy_best={legacy_best} legacy_oos_rank={legacy_rank}")

    # ⑥ std==0 单列保护：恒定列不得产生 inf/NaN
    m2 = np.column_stack([col_a, np.full(T, 0.002), col_b])
    pbo_zero_std = pbo_cscv(m2, n_blocks=16, seed=7)
    check("PBO 块内 std==0 的候选被记 0，结果仍是有限值（无 inf/NaN）",
          pbo_zero_std is not None and np.isfinite(pbo_zero_std)
          and 0.0 <= pbo_zero_std <= 1.0,
          f"pbo={pbo_zero_std}")

    # ⑦ 同一数组自比必须判红，且必须留下两侧指纹（ruling_11 D内部编号 04=A）
    #    用一个**不同对象、数值相同**的副本 —— 真实故障就是这样：库里存的其实是自己。
    #    坏实现（不查指纹）只会给出 rho=1 → 仍然 passed=False，所以本条额外要求
    #    detail 里 compared_factor_id / self_sha12 / other_sha12 齐全且两侧指纹相同，
    #    并单独要求 reason 自报「自比对」；把 _arr_sha12 改成常量即红。
    fv_copy = fv.copy(deep=True)
    r_sc = _g8(GateContext(factor_values=fv, existing_factors={"syn-copy": fv_copy}))
    _det = r_sc.detail or {}
    # 同一用例内带反证：**不同**数组不许被误判成自比对（指纹恒等实现会在这里红）
    r_df = _g8(GateContext(factor_values=fv, existing_factors={"syn-other2": _panel(7)}))
    _dd = r_df.detail or {}
    check("G8 同一数组自比（不同对象、同数值）→ passed=False 且两侧指纹相同并留证；"
          "不同数组不得误判为自比",
          r_sc.passed is False
          and _det.get("compared_factor_id") == "syn-copy"
          and _det.get("self_sha12") and _det.get("self_sha12") == _det.get("other_sha12")
          and _det.get("self_compare") is True
          and "自比对" in r_sc.reason
          and _dd.get("self_compare") is False
          and _dd.get("self_sha12") and _dd.get("other_sha12")
          and _dd.get("self_sha12") != _dd.get("other_sha12")
          and r_df.passed is True,
          f"passed={r_sc.passed} self={_det.get('self_sha12')} other={_det.get('other_sha12')} "
          f"cmp={_det.get('compared_factor_id')} | 反证 self={_dd.get('self_sha12')} "
          f"other={_dd.get('other_sha12')} passed={r_df.passed}")

    return res


if __name__ == "__main__":
    rows = _selftest()
    for name, ok, detail in rows:
        print(("PASS " if ok else "FAIL ") + name + (f"  [{detail}]" if detail else ""))
    raise SystemExit(0 if all(ok for _, ok, _ in rows) else 1)
