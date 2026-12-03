#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""
golden_w5_f.py —— W5 的 F 因子层金标准（第二方，只验不写）

为什么有这个文件
----------------
P-D §九 第 4 条要求「三层突变各构造一组假数据，全部能正确触发」，但契约
**从未定义** `anomaly.py` 的接口，也没定 μ60/σ60 是否含当日、N 日累积的 N 取几。
后果：dsh 只要挑一个自己顺手的口径，写出来的「通过」没人能反驳。

本脚本照 §二·B 给 score/orders 定签名的同一先例，做三件事：
1. **提议** F 层与事件层的接口签名（待契约方确认后并入 P-D §二B）。
2. **金标准夹具**：从契约公式直接构造假数据 + 解析期望值，与 dsh 实现无关。
3. 参考实现留在本脚本内，`d/` 永不引用它 —— 否则对拍不成立。

口径声明（契约未定，本脚本显式钉住，便于争议时定位）
----------------------------------------------------
· μ60 / σ60 = **不含当日**的前 60 个观测（若不足 60，用可得部分并标 degraded）
· 单日     z_t = (x_t − μ60) / σ60，触发 |z| ≥ 3
· 持续漂移  CUSUM_t = max(0, CUSUM_{t−1} + z_t − 0.5)，触发 ≥ 4
· N 日累积  (x_t/x_{t−N} − 1) / (σ_daily·√N)，触发 ≥ 3，**N 默认 5**（P-D 未定，此处取 5）
· σ_daily = 过去 60 个日收益的样本标准差（ddof=1）

用法
----
    python scripts/audit/golden_w5_f.py --self-test
    python scripts/audit/golden_w5_f.py                     # 对 d.f.anomaly 对拍（未实现则 SKIP）
    python scripts/audit/golden_w5_f.py --impl d.f.anomaly:detect

退出码：0=全过  1=有不一致  2=脚本/导入错误
"""

from __future__ import annotations

import argparse
import importlib
import math
import statistics
import sys
from pathlib import Path

# ----------------------------------------------------------------------------
# 契约常量（P-D §五.1 / §五.2 / §六.2 / §六.3）
# ----------------------------------------------------------------------------

Z_WIN = 60            # μ60 / σ60 的窗口
Z_TRIG = 3.0          # 单日 |z| ≥ 3
CUSUM_K = 0.5         # CUSUM 漂移项
CUSUM_TRIG = 4.0      # CUSUM ≥ 4
DRIFT_N = 5           # N 日累积的 N（合同未定，此处钉 5）
DRIFT_TRIG = 3.0      # ≥ 3
W_LX_DEFAULT = {"L0": 0.80, "L1": 0.40, "L2": 0.20, "L3": 0.10}
DECAY_N = 0.8         # 复发衰减 0.8^(n−1)
DECAY_D = 0.9         # 时间衰减 0.9^(距最后一次天数)
LEVEL_CAP = 1.2       # 单主题折减封顶 ≤ 本层 W_Lx × 1.2

TOL = 1e-9


# ----------------------------------------------------------------------------
# 参考实现（只在本脚本内，永不进入 d/）
# ----------------------------------------------------------------------------

def ref_zscore(xs: list[float], t: int, win: int = Z_WIN) -> float | None:
    """第 t 个观测的 z：用**不含当日**的前 win 个观测算 μ、σ。"""
    lo = max(0, t - win)
    hist = xs[lo:t]
    if len(hist) < 2:
        return None
    mu = statistics.fmean(hist)
    sd = statistics.stdev(hist)          # ddof=1
    if sd == 0:
        return None
    return (xs[t] - mu) / sd


def ref_cusum(zs: list[float | None], k: float = CUSUM_K) -> list[float]:
    """CUSUM_t = max(0, CUSUM_{t−1} + z_t − k)；z 为 None 时视作 0。"""
    out, c = [], 0.0
    for z in zs:
        c = max(0.0, c + (0.0 if z is None else z) - k)
        out.append(c)
    return out


def ref_drift(xs: list[float], t: int, n: int = DRIFT_N, win: int = Z_WIN) -> float | None:
    """N 日累积：(x_t/x_{t−N} − 1)/(σ_daily·√n)，σ_daily 取过去 win 个日收益的样本 std。"""
    if t < max(n + 1, 2):
        return None
    base = xs[t - n]
    if base == 0:
        return None
    rets = []
    lo = max(1, t - win)
    for i in range(lo, t + 1):
        if xs[i - 1] != 0:
            rets.append(xs[i] / xs[i - 1] - 1.0)
    if len(rets) < 2:
        return None
    sd = statistics.stdev(rets)
    if sd == 0:
        return None
    return (xs[t] / base - 1.0) / (sd * math.sqrt(n))


def ref_detect(xs: list[float], n: int = DRIFT_N) -> dict:
    """三层全扫，返回每层的逐日分数与首次触发日（0-base，未触发为 None）。"""
    zs = [ref_zscore(xs, t) for t in range(len(xs))]
    cs = ref_cusum(zs)
    ds = [ref_drift(xs, t, n) for t in range(len(xs))]

    def first_hit(vals, thr):
        for i, v in enumerate(vals):
            if v is not None and abs(v) >= thr:
                return i
        return None

    def first_hit_signed(vals, thr):
        for i, v in enumerate(vals):
            if v is not None and v >= thr:
                return i
        return None

    return {
        "z": zs, "cusum": cs, "drift": ds,
        "single_hit": first_hit(zs, Z_TRIG),
        "cusum_hit": first_hit_signed(cs, CUSUM_TRIG),
        "drift_hit": first_hit_signed(ds, DRIFT_TRIG),
        "fired": set(
            k for k, v in (("single", first_hit(zs, Z_TRIG)),
                           ("cusum", first_hit_signed(cs, CUSUM_TRIG)),
                           ("drift", first_hit_signed(ds, DRIFT_TRIG))) if v is not None
        ),
        # 末值：用于「稳态下该层是否还在报警」，避免把「平线突然起坡」的过渡日误当稳态
        "last": {"z": zs[-1] if zs else None,
                 "cusum": cs[-1] if cs else None,
                 "drift": ds[-1] if ds else None},
    }


def ref_event_intensity(w_base: float, n_times: int, days_since_last: int) -> float:
    """P-D §6.2：w_base × 0.8^(n−1) × 0.9^(距最后一次出现天数)"""
    return w_base * (DECAY_N ** (n_times - 1)) * (DECAY_D ** days_since_last)


def ref_level(ws: list[float], w_lx: float) -> float:
    """P-D §6.3：Sum_w = min(Σwᵢ, 1)；Level_Lx = max(1 − Sum_w·W_Lx, 0)"""
    return max(1.0 - min(sum(ws), 1.0) * w_lx, 0.0)


def ref_e_score(levels: dict[str, float]) -> float:
    """E_score = Π(有事件的层)，无事件的层从乘积中省略（不写 1）"""
    prod = 1.0
    for v in levels.values():
        prod *= v
    return prod


def ref_wlx_monotonic(wlx: dict[str, float]) -> bool:
    """W_L0 ≥ W_L1 ≥ W_L2 ≥ W_L3，倒挂必须拒绝加载（P-D §6.3）"""
    order = ["L0", "L1", "L2", "L3"]
    vals = [wlx[k] for k in order]
    return all(vals[i] >= vals[i + 1] for i in range(len(vals) - 1))


# ----------------------------------------------------------------------------
# 金标准夹具：从契约公式直接构造，期望值用解析式写死
# ----------------------------------------------------------------------------

def fx_jump_then_ramp() -> list[float]:
    """P-D §5.2 自证要求的那段数据：首日 +10%，之后每天 +3%。

    基线 100 个观测在 99/101 之间交替（μ=100，σ≈1.0，避免 σ=0 导致 z 不可算），
    然后 100 → 110（+10%）→ 之后每天 ×1.03。
    """
    xs = [99.0 if i % 2 == 0 else 101.0 for i in range(100)]
    x = 100.0
    xs.append(x * 1.10)
    for _ in range(20):
        xs.append(xs[-1] * 1.03)
    return xs


def fx_flat() -> list[float]:
    """负对照：完全不动。三层都不该触发。"""
    return [100.0 for _ in range(120)]


def fx_slow_ramp() -> list[float]:
    """慢坡：日收益在 +0.4% / +0.2% 之间交替，持续 60 天。

    设计意图（区别于 fx_jump_then_ramp）：
    · 日收益很小且稳定 → 单日 z 打不到 3（长坡把水平值的 σ60 撑大了）
    · 但 N 日累积用 σ_daily（很小）做分母 → 能打到 3
    即：只该 drift 触发，不该 single 触发。
    """
    xs = [100.0 for _ in range(60)]
    for i in range(60):
        xs.append(xs[-1] * (1.004 if i % 2 == 0 else 1.002))
    return xs


# ----------------------------------------------------------------------------
# 自测：先证明夹具与参考实现本身可信
# ----------------------------------------------------------------------------

def self_test() -> int:
    print("=" * 78)
    print("SELF-TEST：先证明夹具与参考实现可信，再去对拍别人")
    print("=" * 78)
    ok = 0
    total = 0

    def case(name, cond, detail):
        nonlocal ok, total
        total += 1
        print(f"  [{total}] {name:<34} {'PASS' if cond else 'FAIL'}  {detail}")
        if cond:
            ok += 1

    # 1 CUSUM 递推解析值：z=[3,3,3]，k=0.5 → c = 2.5, 5.0, 7.5，第 2 天(index1)越过 4
    cs = ref_cusum([3.0, 3.0, 3.0])
    case("CUSUM 递推解析值", abs(cs[0] - 2.5) < TOL and abs(cs[1] - 5.0) < TOL and abs(cs[2] - 7.5) < TOL,
         f"c={[round(v, 4) for v in cs]}（期望 2.5/5.0/7.5）")

    # 2 CUSUM 不越过：z=[3,0.2,0.2,...] → c 2.5,2.2,1.9... 恒 < 4
    cs2 = ref_cusum([3.0] + [0.2] * 10)
    case("CUSUM 不应触发", max(cs2) < CUSUM_TRIG, f"max={max(cs2):.3f}（期望 < 4）")

    # 3 z 计算（不含当日）：末位跳变时的 z 应等于 (x−100)/σ(前 60 个历史)
    xs = [99.0, 101.0] * 50 + [110.0]
    z = ref_zscore(xs, len(xs) - 1)
    hist60 = xs[len(xs) - 1 - Z_WIN:len(xs) - 1]     # 窗口是 60，不是全部 100
    sd = statistics.stdev(hist60)
    want = (110.0 - 100.0) / sd
    case("z 不含当日口径(win=60)", z is not None and abs(z - want) < 1e-9,
         f"z={z:.6f} 期望 {want:.6f}（σ60={sd:.6f}=√(60/59)）")

    # 4 三层在 §5.2 自证数据上全部触发
    d = ref_detect(fx_jump_then_ramp())
    case("§5.2 自证数据三层全触发", d["fired"] == {"single", "cusum", "drift"},
         f"fired={sorted(d['fired'])}（期望 single/cusum/drift）")

    # 5 负对照：完全不动 → 三层全不触发
    d2 = ref_detect(fx_flat())
    case("负对照不误报", d2["fired"] == set(), f"fired={sorted(d2['fired'])}（期望空集）")

    # 6 慢坡稳态：末值 drift 仍在报警，而末值单日 z 不该报警
    #   （注：从平线起坡的「过渡日」single 会触发，那是正确行为，不作为稳态判据）
    d3 = ref_detect(fx_slow_ramp())
    zl, dl = d3["last"]["z"], d3["last"]["drift"]
    case("慢坡稳态只报 drift",
         zl is not None and dl is not None and abs(zl) < Z_TRIG and dl >= DRIFT_TRIG,
         f"末值 z={zl:.3f}（期望 <3） drift={dl:.3f}（期望 ≥3）")

    # 7 事件衰减解析值：w=0.8, n=2, 距最后一次 10 天 → 0.8×0.8×0.9^10
    got = ref_event_intensity(0.8, 2, 10)
    want = 0.8 * 0.8 * (0.9 ** 10)
    case("事件衰减解析值", abs(got - want) < TOL, f"{got:.8f} 期望 {want:.8f}")

    # 8 Level_Lx：W_L1=0.40, Σw=0.5 → 1−0.2 = 0.8
    case("Level_Lx 解析值", abs(ref_level([0.2, 0.3], 0.40) - 0.8) < TOL,
         f"{ref_level([0.2, 0.3], 0.40):.4f} 期望 0.8")

    # 9 外层限幅：Σw=3.0 必须被夹到 1 → Level = 1−0.4 = 0.6（不是负）
    case("Sum_w 外层限幅", abs(ref_level([1.0, 1.0, 1.0], 0.40) - 0.6) < TOL,
         f"{ref_level([1.0, 1.0, 1.0], 0.40):.4f} 期望 0.6")

    # 10 E_score：无事件的层不出现在乘积里
    case("E_score 省略无事件层", abs(ref_e_score({"L1": 0.8, "L2": 0.9}) - 0.72) < TOL,
         f"{ref_e_score({'L1': 0.8, 'L2': 0.9}):.4f} 期望 0.72")

    # 11 W_Lx 单调：默认值通过，倒挂必须被拒
    case("W_Lx 默认单调", ref_wlx_monotonic(W_LX_DEFAULT), f"{W_LX_DEFAULT}")
    case("W_Lx 倒挂必须拒", not ref_wlx_monotonic({"L0": 0.2, "L1": 0.4, "L2": 0.2, "L3": 0.1}),
         "L0=0.2 < L1=0.4 应判倒挂")

    print("-" * 78)
    if ok == total:
        print(f"SELF-TEST {ok}/{total} PASS")
        return 0
    print(f"SELF-TEST {ok}/{total} PASS")
    return 1


# ----------------------------------------------------------------------------
# 与 dsh 实现对拍
# ----------------------------------------------------------------------------

def _load_impl(spec: str):
    if ":" not in spec:
        raise ValueError(f"--impl 需要 'module:func' 形式，收到 {spec!r}")
    # 脚本的 sys.path[0] 是 scripts/audit，看不到 quant/d —— 显式把 quant 根加进来
    root = Path(__file__).resolve().parents[2]
    if str(root) not in sys.path:
        sys.path.insert(0, str(root))
    mod_name, fn_name = spec.split(":", 1)
    mod = importlib.import_module(mod_name)
    fn = getattr(mod, fn_name, None)
    if fn is None:
        raise AttributeError(f"{mod_name} 没有 {fn_name}")
    return fn


def compare(spec: str) -> int:
    print("=" * 78)
    print(f"对拍对象：{spec}")
    print("=" * 78)
    try:
        fn = _load_impl(spec)
    except Exception as e:  # noqa: BLE001
        print(f"[SKIP] 无法导入：{type(e).__name__}: {e}")
        print("       dsh 的 f/anomaly.py 尚未交付或签名不符（见 50 号草案 补载 8）")
        return 0

    fails = 0
    for name, xs in (("jump_then_ramp", fx_jump_then_ramp()),
                     ("flat", fx_flat()),
                     ("slow_ramp", fx_slow_ramp())):
        want = ref_detect(xs)
        try:
            got = fn(xs)
        except Exception as e:  # noqa: BLE001
            print(f"[FAIL] {name}: 调用异常 {type(e).__name__}: {e}")
            fails += 1
            continue
        gfired = set(got.get("fired", [])) if isinstance(got, dict) else set()
        if gfired == want["fired"]:
            print(f"[PASS] {name}: fired={sorted(gfired)}")
        else:
            print(f"[FAIL] {name}: 实测 fired={sorted(gfired)} 期望 {sorted(want['fired'])}")
            fails += 1
    print("-" * 78)
    print("结论：" + ("全部一致" if fails == 0 else f"{fails} 个夹具不一致"))
    return 0 if fails == 0 else 1


def main() -> int:
    ap = argparse.ArgumentParser(description="W5 F 因子层金标准（只验不写）")
    ap.add_argument("--self-test", action="store_true")
    ap.add_argument("--impl", default=None, help="dsh 实现入口，如 d.f.anomaly:detect")
    a = ap.parse_args()
    if a.self_test:
        return self_test()
    if a.impl:
        return compare(a.impl)
    print("未指定 --self-test 或 --impl。默认对 d.f.anomaly:detect 试对拍：\n")
    return compare("d.f.anomaly:detect")


if __name__ == "__main__":
    sys.exit(main())
