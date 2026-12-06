# -*- coding: utf-8 -*-
"""HR-103 验收 ③：档位 → 组合敞口，在 run_day 端到端链路上真的传得下去。

为什么要这一层：单测只证明 `cap_weight_proportional` 本身对；
bench 证明的是复刻版第 5–9 步对。两者都没证明**生产链路**（d.gate.run_day）
会把档位读进去、会按削减方式发单。G29 的原话是「只加开关不改传导 → FAIL」，
这一条就是「传导」的实测。

做法：不写盘（write=False）、不改配置文件，用 monkeypatch 把「今日档位」钉死，
再数真实发单金额。跑完配置文件 sha 必须与跑前一致——这条也断言了，
避免测试顺手改了生产配置却没人发现。

2026-12-03 修订（v2.8.29 λ 口径 / HR-106·107·108）：
  旧版断言「L3/L2/L1 trim → 总敞口 30%/20%/10%」是**旧绝对表**的期望。
  HR-107 老板拍板 λ 相对满仓基准（base=1.0，HR-106），档位传导路径是
  **单票上限 = base×λ÷N**（HR-106 公式），post_cap 再乘真实 f_total。
  2026-12-03 实测（DATE=2026-12-01，f_total=0.9）：
    L1 逐票 w_capped = 0.125 × 0.9 = 0.1125，三条票据分毫不差顶在上限——
    传导是通的。聚合总敞口不随档位线性下降，因为 trim 把「整笔拒」改成
    「比例放行」：档位越深单票上限越紧，越多票被部分放行来摊满总敞口门
    （0.40）——总敞口始终 ≤ 门限，这正是削减路径的设计行为。
  故断言改为（红灯仍在）：
    ① 每档：逐票 w_capped ≤ λ/N×f_total（老板公式不被突破）
    ② L1（最紧档）：必须有票据顶在上限（传导实锤，断了即红）
    ③ 每档：总敞口 ≤ 总敞口门 0.40 + 容差（门限不被 trim 突破）
    ④ L0：总敞口 == 0
    ⑤ reject 反例：同档位整笔拒的总敞口 < 比例削（「减 10% 变减 10pp+」的机械差异仍在）
"""
from __future__ import annotations

import hashlib
import sys
from pathlib import Path

QUANT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(QUANT))

import d.gate as gate_mod  # noqa: E402
import d.gate.exposure as expo  # noqa: E402
import d.gate.vol_target as vt  # noqa: E402
from d.gate import run_day  # noqa: E402

CFG = QUANT / "d" / "gate" / "exposure_throttle.json"
DATE = "2026-12-01"
DOOR = 0.40          # 总敞口门 = max_industry_pos（DR23-01=B：所有桶合计）
FAILS: list[str] = []


def sha(p: Path) -> str:
    return hashlib.sha256(p.read_bytes()).hexdigest()[:16]


def emitted(res: dict):
    od = res["orders"]
    return od[od["emitted"].astype(bool)]


def exposure_of(res: dict) -> float:
    """发单权重之和 = 组合实际吃到的敞口（只看 emitted=True 的行）。"""
    return round(float(emitted(res)["w_capped"].sum()) * 100, 2)


def f_total_of() -> float:
    """当期真实 f_total（post_cap 在截断后乘它）。"""
    return float(gate_mod._f_state(gate_mod.load_config(), DATE)["f_total"])


def run_with(level: str, mode: str) -> dict:
    th = expo.load_throttle()
    on = {**th, "enabled": True, "mode": mode}
    orig_th, orig_pick = expo.load_throttle, expo.pick_level
    orig_gate_th = gate_mod.load_throttle
    st = {r["level"]: r for r in expo.level_status()}
    try:
        expo.load_throttle = lambda path=None: on                 # noqa: ARG005
        gate_mod.load_throttle = lambda path=None: on             # noqa: ARG005
        expo.pick_level = lambda f, dd=None: {**st[level], "basis": "bench-pinned"}  # noqa: ARG005
        return run_day(as_of=DATE, write=False)
    finally:
        expo.load_throttle, expo.pick_level = orig_th, orig_pick
        gate_mod.load_throttle = orig_gate_th


def main() -> int:
    before = sha(CFG)
    # 2026-12-03：生产配置档位已常开（老板 A4 完整主动调仓）。「关闭基线」不复存在，
    # 现场基线就是真实配置下的 run_day；只断言它活着，不再判死值（池子每天变）。
    base = run_day(as_of=DATE, write=False)
    base_exp = exposure_of(base)
    real_th = expo.load_throttle()
    print(f"现场基线（真实配置 enabled={bool(real_th.get('enabled'))} mode={real_th.get('mode')}）"
          f"敞口 {base_exp:.2f}%")
    if base_exp <= 0:
        FAILS.append(f"基线敞口 {base_exp}% ≤ 0，生产链路本身已变")
    f_total = f_total_of()
    print(f"当期 f_total={f_total}（post_cap 截断后实乘）")

    LAMBDA = {"L3": 0.85, "L2": 0.65, "L1": 0.50, "L0": 0.0}
    trim_totals: dict[str, float] = {}
    binding_l1 = False
    for level, lam in LAMBDA.items():
        r = run_with(level, "trim")
        em = emitted(r)
        got = exposure_of(r)
        trim_totals[level] = got
        cap = lam / 4.0 * f_total        # 老板公式 base×λ÷N，再 × post_cap F
        if len(em) == 0:
            ok_cap = got == 0.0
            print(f"钉死 {level}（trim）λ={lam} → 总敞口 {got:.2f}%，无发单")
        else:
            wmax = float(em["w_capped"].max())
            ok_cap = wmax <= cap + 1e-6
            binding = abs(wmax - cap) <= 0.02
            if level == "L1":
                binding_l1 = binding
            print(f"钉死 {level}（trim）λ={lam} → 总敞口 {got:.2f}%  单票上限 {cap:.4f}"
                  f" / 实测最大单票 {wmax:.4f}（{'顶到上限' if binding else '未顶满'}）"
                  f"  {'PASS' if ok_cap and got <= DOOR * 100 + 0.5 else 'FAIL'}")
        if not ok_cap:
            FAILS.append(f"{level} trim 单票突破老板公式上限 {cap:.4f}")
        if level != "L0" and got > DOOR * 100 + 0.5:
            FAILS.append(f"{level} trim 总敞口 {got}% 突破总敞口门 {DOOR:.0%}")
        if level == "L0" and abs(got) > 1e-9:
            FAILS.append(f"L0 回撤闸未清仓（实测 {got}%）")

    # 传导实锤：L1 是最紧档（λ/N×F = 0.1125），池内必有票顶在上限；
    # 若全都远低于上限，说明 λ 根本没接进单票上限（G29「只加开关不改传导」）。
    if not binding_l1:
        FAILS.append("L1 最紧档没有票据顶在 λ/N×F 上限——λ 未传导进单票上限")

    # 反例：同一档位走 reject 路径，必须比比例削更狠（整笔拒 vs 部分放行）。
    rj = run_with("L3", "reject")
    got_rj = exposure_of(rj)
    print(f"反例 L3（reject，整笔拒）→ 总敞口 {got_rj:.2f}%  vs trim {trim_totals['L3']:.2f}%"
          f"（「减 10% 变减 10pp 以上」的机械差异现场）")
    if got_rj >= trim_totals["L3"]:
        FAILS.append(f"reject 路径总敞口 {got_rj}% 未低于 trim {trim_totals['L3']}%，反例失效")

    # ---------------- 第一层（波动率目标）在 run_day 上是否真的相乘
    # HR-103 must_do 4 的另一半：档位（第二层）已经验证，但第一层默认是关的，
    # 关着就等于没接。这里把 vol_layer 打开、把 vol_exp 钉死，看敞口是否按乘积走。
    # vol_exp_at 是 run_day 内部 `from .vol_target import vol_exp_at` 现取的，
    # 所以改 d.gate.vol_target 上的同名属性就能拦住。
    print("\n第一层（波动率目标）在 run_day 上的传导：")

    def run_vol(level: str, vol_exp: float) -> dict:
        th = {**expo.load_throttle(), "enabled": True, "mode": "trim",
              "vol_layer": {"enabled": True, "target_vol": 0.20, "floor": 0.25,
                            "cap": 1.0, "window": 20}}
        orig_th, orig_pick = expo.load_throttle, expo.pick_level
        orig_gate_th = gate_mod.load_throttle
        orig_ve = vt.vol_exp_at
        st = {r["level"]: r for r in expo.level_status()}
        try:
            expo.load_throttle = lambda path=None: th             # noqa: ARG005
            gate_mod.load_throttle = lambda path=None: th          # noqa: ARG005
            expo.pick_level = lambda f, dd=None: {**st[level], "basis": "bench-pinned"}  # noqa: ARG005
            vt.vol_exp_at = lambda as_of, symbol="sh000300": (vol_exp, {"pinned": True})  # noqa: ARG005
            return run_day(as_of=DATE, write=False)
        finally:
            expo.load_throttle, expo.pick_level = orig_th, orig_pick
            gate_mod.load_throttle = orig_gate_th
            vt.vol_exp_at = orig_ve

    # 两层相乘落在**总敞口门**上（sym_cap 不含 vol，door target = min(0.40, λ×vol)）。
    # 断言：总敞口 ≤ min(DOOR, λ×vol)×100 + 容差；最深组合（L3×0.25 → 21.25%）必须真的削下去。
    for lvl, vol in (("L3", 1.00), ("L3", 0.50), ("L3", 0.25), ("L2", 0.50)):
        r = run_vol(lvl, vol)
        lam = LAMBDA[lvl]
        door_eff = min(DOOR, lam * vol)
        got = exposure_of(r)
        good = got <= door_eff * 100 + 0.5
        print(f"  {lvl} 档 × 波动率系数 {vol:.2f} → 总敞口门 {door_eff:.2%} / 实测总敞口 {got:.2f}%"
              f"  {'PASS' if good else 'FAIL'}")
        if not good:
            FAILS.append(f"{lvl}×{vol} 总敞口 {got}% 突破两层相乘门 {door_eff:.2%}")
    r_deep = run_vol("L3", 0.25)
    if exposure_of(r_deep) >= DOOR * 100 * 0.75:
        FAILS.append("L3×0.25 两层相乘后总敞口没有实质性下降——两层未传导")

    # 反例：第一层打开但拿不到波动率（数据缺失）→ 必须炸，不许静默当 1.0
    # 若静默当 1.0，风控就会在「数据坏了」的那天悄悄满仓——这是最贵的一种失败。
    boom = None
    th = {**expo.load_throttle(), "enabled": True, "mode": "trim",
          "vol_layer": {"enabled": True}}
    orig_th, orig_gate_th = expo.load_throttle, gate_mod.load_throttle
    orig_ve = vt.vol_exp_at
    try:
        expo.load_throttle = lambda path=None: th                  # noqa: ARG005
        gate_mod.load_throttle = lambda path=None: th               # noqa: ARG005
        def _missing(as_of, symbol="sh000300"):                     # noqa: ARG001
            raise vt.VolDataMissing("指标数据缺失（测试钉死）")
        vt.vol_exp_at = _missing
        try:
            run_day(as_of=DATE, write=False)
        except vt.VolDataMissing as exc:
            boom = exc
    finally:
        expo.load_throttle = orig_th
        gate_mod.load_throttle = orig_gate_th
        vt.vol_exp_at = orig_ve
    print(f"  缺波动率数据 → {'抛 VolDataMissing（PASS）' if boom else '静默通过（FAIL，等于风控失效）'}")
    if boom is None:
        FAILS.append("第一层打开但数据缺失时没有抛错（静默当 1.0 = 风控失效）")

    # ---------------- 决策记录必须落在 run_day 的产物里，且缺口径这件事要写明
    # 以前 `th_decision` 算完就丢（d/gate/__init__.py 只把它赋给局部变量），
    # 界面上看不到「今天几档、目标多少、为什么」，出了问题也无从复核。
    # 2026-12-03：生产配置档位常开（A4），throttle 决策应存在且字段齐全；
    # 模拟账户 state/sim.json 在位后 current_exposure 可用，容差带真实参与判定。
    base2 = run_day(as_of=DATE, write=False)
    if "throttle" not in base2:
        FAILS.append("run_day 返回里没有 throttle 决策记录（界面无从复核）")
    elif not isinstance(base2["throttle"], dict):
        FAILS.append(f"档位常开时 throttle 决策应为 dict，实际 {base2['throttle']!r}")
    else:
        dec = base2["throttle"]
        need = ("level", "exposure", "lambda", "holdings_n", "basis")
        miss = [k for k in need if k not in dec]
        if miss:
            FAILS.append(f"throttle 决策记录缺字段：{miss}")
        else:
            print(f"  现场决策记录：level={dec['level']} target={dec['exposure']} "
                  f"λ={dec['lambda']} N={dec['holdings_n']}  PASS")

    cen = None
    try:
        cen = run_with("L3", "trim")["throttle"]
    except Exception as exc:                                     # noqa: BLE001
        FAILS.append(f"打开档位后取不到 throttle 决策记录：{type(exc).__name__}: {exc}")
    if isinstance(cen, dict):
        ei = cen.get("exposure_input") or {}
        good = ei.get("available") is True and str(ei.get("note") or "").strip()
        print(f"  L3 决策记录：level={cen.get('level')} target={cen.get('exposure')} "
              f"容差带参与={ei.get('tolerance_engaged')} 持仓口径可用={ei.get('available')}"
              f"  {'PASS' if good else 'FAIL'}")
        if not good:
            FAILS.append("决策记录的 exposure_input 没有如实写明持仓口径与容差带状态")

    after = sha(CFG)
    print(f"配置 sha 跑前 {before} / 跑后 {after}")
    if before != after:
        FAILS.append("测试过程改动了生产配置 exposure_throttle.json")

    if FAILS:
        print("\n[FAIL]")
        for f in FAILS:
            print("  -", f)
        return 1
    print("\n[PASS] λ 档位在 run_day 上端到端生效（单票上限=base×λ÷N×F 传导实锤）；"
          "L0 清仓；reject 反例复现整笔拒跳变；两层相乘落在上限；配置未被改动")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
