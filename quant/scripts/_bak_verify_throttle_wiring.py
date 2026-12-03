# -*- coding: utf-8 -*-
"""HR-103 验收 ③：档位 → 组合敞口，在 run_day 端到端链路上真的传得下去。

为什么要这一层：单测只证明 `cap_weight_proportional` 本身对；
bench 证明的是复刻版第 5–9 步对。两者都没证明**生产链路**（d.gate.run_day）
会把档位读进去、会按削减方式发单。G29 的原话是「只加开关不改传导 → FAIL」，
这一条就是「传导」的实测。

做法：不写盘（write=False）、不改配置文件，用 monkeypatch 把「今日档位」钉死，
再数真实发单金额。跑完配置文件 sha 必须与跑前一致——这条也断言了，
避免测试顺手改了生产配置却没人发现。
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
FAILS: list[str] = []


def sha(p: Path) -> str:
    return hashlib.sha256(p.read_bytes()).hexdigest()[:16]


def exposure_of(res: dict) -> float:
    """发单权重之和 = 组合实际吃到的敞口（只看 emitted=True 的行）。"""
    od = res["orders"]
    em = od[od["emitted"].astype(bool)]
    return round(float(em["w_capped"].sum()) * 100, 2)


def run_with(level: str, mode: str) -> dict:
    th = expo.load_throttle()
    on = {**th, "enabled": True, "mode": mode}
    orig_th, orig_pick = expo.load_throttle, expo.pick_level
    # run_day 用 `from .exposure import load_throttle` 直接绑了名字，只改 expo 上的
    # 属性不够——必须在 d.gate 模块上也换一遍（首版就是漏了这一步，四条全 FAIL）。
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
    base = run_day(as_of=DATE, write=False)
    base_exp = exposure_of(base)
    print(f"基线（档位关闭）敞口 {base_exp:.2f}%  发单 {len(base['orders'])} 行")
    if abs(base_exp - 40.0) > 0.5:
        FAILS.append(f"基线敞口 {base_exp}% 不等于 40%（说明生产链路本身已变）")

    for level, want in (("L3", 30.0), ("L2", 20.0), ("L1", 10.0), ("L0", 0.0)):
        r = run_with(level, "trim")
        got = exposure_of(r)
        ok = abs(got - want) <= 1.0
        print(f"钉死 {level}（trim）目标 {want:.0f}% → 实测 {got:.2f}%  "
              f"{'PASS' if ok else 'FAIL'}")
        if not ok:
            FAILS.append(f"{level} trim 目标 {want}% 实测 {got}%")

    # 反例：同一档位走 reject 路径，必须复现跳变（L3 目标 30% → 实际掉到 20%）
    rj = run_with("L3", "reject")
    got_rj = exposure_of(rj)
    print(f"钉死 L3（reject，现行路径）目标 30% → 实测 {got_rj:.2f}%"
          f"（这就是「减 10% 变减 10pp 以上」的现场）")
    if abs(got_rj - 20.0) > 1.0:
        FAILS.append(f"reject 路径未复现 20% 跳变（实测 {got_rj}%），反例失效")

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

    # L3 档 30%：×1.0 → 30%；×0.5 → 15%；×0.25 → 7.5%
    for lvl, vol, want in (("L3", 1.00, 30.0), ("L3", 0.50, 15.0), ("L3", 0.25, 7.5),
                           ("L2", 0.50, 10.0)):
        r = run_vol(lvl, vol)
        got = exposure_of(r)
        good = abs(got - want) <= 1.0
        print(f"  {lvl} 档 × 波动率系数 {vol:.2f} → 期望 {want:.1f}% 实测 {got:.2f}%  "
              f"{'PASS' if good else 'FAIL'}")
        if not good:
            FAILS.append(f"{lvl}×{vol} 期望 {want}% 实测 {got}%")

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
    base2 = run_day(as_of=DATE, write=False)
    if "throttle" not in base2:
        FAILS.append("run_day 返回里没有 throttle 决策记录（界面无从复核）")
    elif base2["throttle"] is not None:
        FAILS.append(f"档位关闭时 throttle 应为 None，实际 {base2['throttle']!r}")
    else:
        print("  关闭时 throttle=None（与接线前一致）  PASS")

    cen = None
    try:
        cen = run_with("L3", "trim")["throttle"]
    except Exception as exc:                                     # noqa: BLE001
        FAILS.append(f"打开档位后取不到 throttle 决策记录：{type(exc).__name__}: {exc}")
    if isinstance(cen, dict):
        ei = cen.get("exposure_input") or {}
        good = ei.get("available") is False and ei.get("tolerance_engaged") is False
        print(f"  L3 决策记录：level={cen.get('level')} target={cen.get('exposure')} "
              f"容差带参与={ei.get('tolerance_engaged')}  {'PASS' if good else 'FAIL'}")
        if not good:
            FAILS.append("决策记录没有如实写明「容差带因缺持仓口径未参与」")
        if not str(ei.get("note") or "").strip():
            FAILS.append("决策记录里 exposure_input.note 为空，看板上仍看不出原因")

    after = sha(CFG)
    print(f"配置 sha 跑前 {before} / 跑后 {after}")
    if before != after:
        FAILS.append("测试过程改动了生产配置 exposure_throttle.json")

    if FAILS:
        print("\n[FAIL]")
        for f in FAILS:
            print("  -", f)
        return 1
    print("\n[PASS] 档位在 run_day 上端到端生效；关闭时 40% 不变；reject 反例复现跳变；配置未被改动")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
