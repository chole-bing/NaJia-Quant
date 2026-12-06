# -*- coding: utf-8 -*-
"""HR-103 验收 ③：档位 → 组合敞口，在 run_day 端到端链路上真的传得下去。

v2.8.33 夹具化重写（R59-PREEXISTING-REDS-2 ①，2026-12-06）
=============================================================

为什么重写：旧版断言「总敞口 ≤ 0.40」是 HR-117（老板 2026-12-04）**之前**的旧口径。
HR-117 把 chain.max_industry_pos 0.40→1.0（不启用），总敞口门移交
`full_exposure_base×λ`（全局累计口径）与 max_total_pos（1.0 禁杠杆）双门接管。
旧版同时用当日实况池 + 硬编码 0.40 门 → 池漂移 + 判据过期双重失配，
自 HR-117 落地起长期红（A/B 对拍：旧码 bak_r59f4 同败 exit=1，非回归、系既有红）。

本版做法（判据照 R59-PREEXISTING-REDS-2.criterion 三条）：
  ① **固定夹具**：池 / F / E / Watch / 持仓口径全部 monkeypatch 钉死，
     结果不随当日池漂移；跑完生产配置 sha 必须与跑前一致。
  ② 断言全部换 HR-117 口径：门 = base×λ（现取 limits，不硬编码），
     单票 = base×λ÷N×F（老板公式），emitted ≤ λ×F + 容差。
  ③ **「突破门必须红」的反例语义保留在闸门函数直调层**：固定输入下
     放行 / 削减 / 拒单三态必须逐字复现；谁把「超门」改成全放行，这里立刻红。

结构性事实（本版固化，登记 R59-TRIM-DEAD-PATH）：
  h_strategy×h_regime = 1.0 且 t_low=0.26 > λ/N 时，**凡准入票 w_target ≥ t_low > λ/N，
  全部顶在单票上限**；N 票 × λ/N = λ 恰好填满门 → trim 的「部分放行」
  （0 < room < w）在 run_day 端到端**不可达**，只有 room=0 的整笔拒。
  因此 trim 与 reject 的机械差异只能在闸门函数直调层演示——这不是接线坏了，
  是配置参数下的数学必然。若将来 h < λ/N ÷ t_low，端到端差异重新可达。
"""
from __future__ import annotations

import hashlib
import sys
from contextlib import contextmanager
from pathlib import Path

QUANT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(QUANT))

import pandas as pd  # noqa: E402

import d.gate as gate_mod  # noqa: E402
import d.gate.exposure as expo  # noqa: E402
import d.gate.vol_target as vt  # noqa: E402
from d.gate import run_day  # noqa: E402
from d.gate.limits import cap_weight, cap_weight_proportional  # noqa: E402

CFG = QUANT / "d" / "gate" / "exposure_throttle.json"
FIX_DATE = "2026-12-01"
FAILS: list[str] = []

# ---------------------------------------------------------------- 固定夹具
# 4 只真实存在的 ETF 代码（industry_of 查得到「股票」，不会触发行业未知拒单），
# 价格/打分全部钉死：close=10.0、s0=0.90（≥ t_low 0.26，w_target=0.90 顶单票上限）。
FIX_CODES = ["sh510010", "sh510020", "sh510030", "sh510050"]
FIX_POOL = pd.DataFrame([
    {"code": c, "name": f"夹具{i}", "close": 10.0, "s0": 0.90,
     "ret_win": 0.05, "s0_source": "fixture"}
    for i, c in enumerate(FIX_CODES)
])
FIX_POOL_META = {
    "cross_check": {}, "pool_size": len(FIX_POOL), "suspended_removed": 0,
    "suspended_note": "夹具固定，无停牌剔除", "route": None, "checked": False,
    "fields": None, "note": "verify_throttle_wiring 固定夹具", "dropped_rows": 0,
}
FIX_F = {"f_total": 0.90, "f_raw": 0.90, "f_dry_run": False,
         "f_source": "fixture", "f_missing": False}


@contextmanager
def fixture():
    """把池 / F / E / Watch / 持仓口径全部钉死。退出时逐项还原。"""
    saved = {k: getattr(gate_mod, k) for k in
             ("build_pool", "_f_state", "_e_state", "_watch_state",
              "_portfolio_positions", "_portfolio_exposure")}
    gate_mod.build_pool = lambda as_of, cfg: (
        FIX_POOL.copy(), pd.Timestamp(FIX_DATE), "fixture", dict(FIX_POOL_META))
    gate_mod._f_state = lambda cfg, t: dict(FIX_F)
    gate_mod._e_state = lambda t: {"e_score": 1.0, "levels": {},
                                   "warnings": [], "n_events": 0}
    gate_mod._watch_state = lambda cfg: {
        "watch": 1.0, "block_buy": False, "force_liquidate": False,
        "watch_source": "fixture", "watch_coeff_cfg": 0.5,
        "watch_note": "夹具固定：无观察名单"}
    gate_mod._portfolio_positions = lambda: {"ok": True, "positions": {}}
    gate_mod._portfolio_exposure = lambda asset: 0.0
    try:
        yield
    finally:
        for k, v in saved.items():
            setattr(gate_mod, k, v)


def sha(p: Path) -> str:
    return hashlib.sha256(p.read_bytes()).hexdigest()[:16]


def emitted(res: dict) -> pd.DataFrame:
    od = res["orders"]
    return od[od["emitted"].astype(bool)]


def exposure_of(res: dict) -> float:
    """发单权重之和 = 组合实际吃到的敞口（只看 emitted=True 的行）。"""
    return round(float(emitted(res)["w_capped"].sum()) * 100, 2)


def run_with(level: str, mode: str) -> dict:
    """夹具 + 钉死档位/模式后跑 run_day（不写盘）。"""
    th = expo.load_throttle()
    on = {**th, "enabled": True, "mode": mode}
    st = {r["level"]: r for r in expo.level_status()}
    orig_th, orig_pick = expo.load_throttle, expo.pick_level
    orig_gate_th = gate_mod.load_throttle
    try:
        expo.load_throttle = lambda path=None: on                  # noqa: ARG005
        gate_mod.load_throttle = lambda path=None: on              # noqa: ARG005
        expo.pick_level = lambda f, dd=None: {**st[level], "basis": "bench-pinned"}  # noqa: ARG005
        return run_day(as_of=FIX_DATE, write=False)
    finally:
        expo.load_throttle, expo.pick_level = orig_th, orig_pick
        gate_mod.load_throttle = orig_gate_th


def main() -> int:
    from d.gate import load_config, values, load_limits

    cfg = load_config()
    v = values(cfg)
    base_base = float(v["chain.full_exposure_base"])     # 满仓基准（老板 A1=100%）
    n_hold = int(v["chain.holdings_n"])                  # N：单票上限 = base×λ÷N
    f_total = float(FIX_F["f_total"])                    # post_cap 截断后实乘
    lims = load_limits()
    base_cap = float(lims["max_industry_pos"])           # HR-117：1.0 = 不启用行业门
    LAMBDA = {"L3": 0.85, "L2": 0.65, "L1": 0.50, "L0": 0.0}

    print(f"夹具：{len(FIX_POOL)} 票 / date={FIX_DATE} / F={f_total} / base={base_base}"
          f" / N={n_hold} / max_industry_pos={base_cap}（HR-117：1.0=行业门不启用）")
    print(f"总敞口门 = full_exposure_base×λ（每档现算，不再硬编码 0.40——那是 HR-117 前的旧口径）")

    before = sha(CFG)
    with fixture():
        # ---- 断言 0：现场基线活着（真实配置 enabled=True mode=trim，f_raw=0.9 → L3）
        base = run_day(as_of=FIX_DATE, write=False)
        base_exp = exposure_of(base)
        lam3 = LAMBDA["L3"]
        expect_base = round(lam3 * base_base * f_total * 100, 2)
        print(f"\n现场基线（真实配置 mode={expo.load_throttle().get('mode')}）→ "
              f"总敞口 {base_exp:.2f}%（HR-117 口径理论值 L3: λ×F = {expect_base:.2f}%）")
        if base_exp <= 0:
            FAILS.append(f"基线敞口 {base_exp}% ≤ 0，生产链路本身已变")

        # ---- 断言 1–3：逐档 trim，单票 = base×λ÷N×F（老板公式），总敞口 ≤ λ×F
        trim_totals: dict[str, float] = {}
        binding_l1 = False
        print()
        for level, lam in LAMBDA.items():
            r = run_with(level, "trim")
            em = emitted(r)
            got = exposure_of(r)
            trim_totals[level] = got
            door = lam * base_base                       # HR-117 口径：门 = base×λ
            cap = lam / n_hold * f_total                 # 老板公式 base×λ÷N，再 ×F
            door_out = round(door * f_total * 100, 2)    # emitted 口径的门（×F 后）
            if len(em) == 0:
                ok_cap = got == 0.0
                print(f"钉死 {level}（trim）λ={lam} → 总敞口 {got:.2f}%，无发单"
                      f"（门 {door:.2f}）  {'PASS' if ok_cap else 'FAIL'}")
            else:
                wmax = float(em["w_capped"].max())
                ok_cap = wmax <= cap + 1e-6
                binding = abs(wmax - cap) <= 0.02
                if level == "L1":
                    binding_l1 = binding
                ok_door = got <= door_out + 0.5
                print(f"钉死 {level}（trim）λ={lam} → 总敞口 {got:.2f}%（门 {door_out:.2f}%）"
                      f"  单票上限 {cap:.4f} / 实测最大单票 {wmax:.4f}"
                      f"（{'顶到上限' if binding else '未顶满'}）"
                      f"  {'PASS' if ok_cap and ok_door else 'FAIL'}")
            if not ok_cap:
                FAILS.append(f"{level} trim 单票突破老板公式上限 {cap:.4f}")
            if level != "L0" and got > door_out + 0.5:
                FAILS.append(f"{level} trim 总敞口 {got}% 突破 base×λ×F 门 {door_out:.2f}%")
            if level == "L0" and abs(got) > 1e-9:
                FAILS.append(f"L0 回撤闸未清仓（实测 {got}%）")

        # ---- 断言 2b：传导实锤——L1 最紧档必须有票顶在 λ/N×F 上限
        if not binding_l1:
            FAILS.append("L1 最紧档没有票据顶在 λ/N×F 上限——λ 未传导进单票上限")

        # ---- 反例（直调层 · 固定输入）：放行 / 削减 / 拒单三态逐字复现
        # 「突破门必须红」：谁把超门改成全放行，这三条立刻红。
        print("\n反例（闸门函数直调 · 固定输入，门 target=0.85）：")
        lims_door = {**lims, "max_industry_pos": 0.85}
        g1 = cap_weight_proportional(0.10, industry="股票", total_used=0.00,
                                     industry_used=0.00, limits=lims_door,
                                     target_exposure=0.85)
        ok1 = g1[0] == 0.10 and g1[1] is None
        print(f"  ① 门内（used=0.00, w=0.10）→ granted={g1[0]:.4f} kind={'放行' if g1[1] is None else g1[1].get('kind')}"
              f"  {'PASS' if ok1 else 'FAIL'}")
        if not ok1:
            FAILS.append(f"门内应全放行，实际 granted={g1[0]} note={g1[1]}")

        g2 = cap_weight_proportional(0.15, industry="股票", total_used=0.80,
                                     industry_used=0.80, limits=lims_door,
                                     target_exposure=0.85)
        ok2 = (g2[1] is not None and g2[1].get("kind") == "trim"
               and abs(g2[0] - 0.05) < 1e-6 and g2[0] < 0.15)
        print(f"  ② 超门有量（used=0.80, w=0.15；0.95≤max_total_pos 不触杠杆门）→"
              f" granted={g2[0]:.4f}（削减到 room=0.05）"
              f" kind={g2[1].get('kind') if g2[1] else None}"
              f"  {'PASS' if ok2 else 'FAIL'}")
        if not ok2:
            FAILS.append(f"超门应部分削减到 room=0.05，实际 granted={g2[0]} note={g2[1]}")

        g3 = cap_weight_proportional(0.30, industry="股票", total_used=0.85,
                                     industry_used=0.85, limits=lims_door,
                                     target_exposure=0.85)
        ok3 = (g3[1] is not None and g3[1].get("kind") == "reject" and g3[0] == 0.0)
        print(f"  ③ 门已满（used=0.85, w=0.30）→ granted={g3[0]:.4f}"
              f" kind={g3[1].get('kind') if g3[1] else None}"
              f"  {'PASS' if ok3 else 'FAIL'}")
        if not ok3:
            FAILS.append(f"门满应整笔拒，实际 granted={g3[0]} note={g3[1]}")

        g4 = cap_weight(0.15, industry="股票", total_used=0.80,
                        industry_used=0.80, limits=lims_door)
        ok4 = g4[0] == 0.0 and g4[1] is not None
        print(f"  ④ reject 路径同参（cap_weight, used=0.80, w=0.15）→ granted={g4[0]:.4f}"
              f"（整笔拒，机械差异：trim 给 0.05 / reject 给 0）"
              f"  {'PASS' if ok4 else 'FAIL'}")
        if not ok4:
            FAILS.append(f"reject 路径应整笔拒 0，实际 granted={g4[0]} note={g4[1]}")

        # ---- 结构性事实（登记 R59-TRIM-DEAD-PATH）：h=1.0 且 t_low > λ/N 时
        # 凡准入票都顶单票上限，N×λ/N=λ 恰好填满门 → 端到端 trim 部分放行不可达。
        t_low = float(v["chain.t_low"])
        h_eff = float(v["health.h_strategy"]) * float(v["health.h_regime"])
        dead_path = h_eff >= 1.0 - 1e-12 and t_low > lam3 / n_hold
        print(f"\n结构性事实：h={h_eff} t_low={t_low} vs λ/N={lam3 / n_hold:.4f} → "
              + ("准入票全顶上限，trim 部分放行端到端不可达（R59-TRIM-DEAD-PATH）"
                 if dead_path else "端到端 trim 部分放行可达")
              + "（事实陈述，不判 PASS/FAIL）")

        # ---- 断言 4：第一层（波动率目标）在 run_day 上真的相乘
        # 两层相乘落在总敞口门：door_eff = min(base_cap, λ×vol)（base_cap 现取 limits）。
        print("\n第一层（波动率目标）在 run_day 上的传导：")

        def run_vol(level: str, vol_exp: float) -> dict:
            th = {**expo.load_throttle(), "enabled": True, "mode": "trim",
                  "vol_layer": {"enabled": True, "target_vol": 0.20, "floor": 0.25,
                                "cap": 1.0, "window": 20}}
            st = {r["level"]: r for r in expo.level_status()}
            orig_th, orig_pick = expo.load_throttle, expo.pick_level
            orig_gate_th = gate_mod.load_throttle
            orig_ve = vt.vol_exp_at
            try:
                expo.load_throttle = lambda path=None: th          # noqa: ARG005
                gate_mod.load_throttle = lambda path=None: th       # noqa: ARG005
                expo.pick_level = lambda f, dd=None: {**st[level], "basis": "bench-pinned"}  # noqa: ARG005
                vt.vol_exp_at = lambda as_of, symbol="sh000300": (vol_exp, {"pinned": True})  # noqa: ARG005
                return run_day(as_of=FIX_DATE, write=False)
            finally:
                expo.load_throttle, expo.pick_level = orig_th, orig_pick
                gate_mod.load_throttle = orig_gate_th
                vt.vol_exp_at = orig_ve

        for lvl, vol in (("L3", 1.00), ("L3", 0.50), ("L3", 0.25), ("L2", 0.50)):
            r = run_vol(lvl, vol)
            lam = LAMBDA[lvl]
            door_eff = min(base_cap, lam * vol)
            got = exposure_of(r)
            good = got <= door_eff * f_total * 100 + 0.5
            print(f"  {lvl} 档 × 波动率系数 {vol:.2f} → 总敞口门 {door_eff * f_total * 100:.2f}%"
                  f"（门 = min({base_cap}, λ×vol)×F） / 实测总敞口 {got:.2f}%"
                  f"  {'PASS' if good else 'FAIL'}")
            if not good:
                FAILS.append(f"{lvl}×{vol} 总敞口 {got}% 突破两层相乘门 {door_eff:.2%}")
        r_deep = run_vol("L3", 0.25)
        if exposure_of(r_deep) >= lam3 * base_base * f_total * 100 * 0.75:
            FAILS.append("L3×0.25 两层相乘后总敞口没有实质性下降——两层未传导")

        # ---- 反例 ⑤：第一层打开但拿不到波动率 → 必须炸，不许静默当 1.0
        boom = None
        th = {**expo.load_throttle(), "enabled": True, "mode": "trim",
              "vol_layer": {"enabled": True}}
        orig_th, orig_gate_th = expo.load_throttle, gate_mod.load_throttle
        orig_ve = vt.vol_exp_at
        try:
            expo.load_throttle = lambda path=None: th              # noqa: ARG005
            gate_mod.load_throttle = lambda path=None: th           # noqa: ARG005

            def _missing(as_of, symbol="sh000300"):                 # noqa: ARG001
                raise vt.VolDataMissing("指标数据缺失（测试钉死）")
            vt.vol_exp_at = _missing
            try:
                run_day(as_of=FIX_DATE, write=False)
            except vt.VolDataMissing as exc:
                boom = exc
        finally:
            expo.load_throttle = orig_th
            gate_mod.load_throttle = orig_gate_th
            vt.vol_exp_at = orig_ve
        print(f"  缺波动率数据 → {'抛 VolDataMissing（PASS）' if boom else '静默通过（FAIL，等于风控失效）'}")
        if boom is None:
            FAILS.append("第一层打开但数据缺失时没有抛错（静默当 1.0 = 风控失效）")

        # ---- 断言 5：决策记录必须落在 run_day 的产物里，且缺口径如实写明
        base2 = run_day(as_of=FIX_DATE, write=False)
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
                print(f"\n现场决策记录：level={dec['level']} target={dec['exposure']} "
                      f"λ={dec['lambda']} N={dec['holdings_n']}  PASS")

        cen = None
        try:
            cen = run_with("L3", "trim")["throttle"]
        except Exception as exc:                                     # noqa: BLE001
            FAILS.append(f"打开档位后取不到 throttle 决策记录：{type(exc).__name__}: {exc}")
        if isinstance(cen, dict):
            ei = cen.get("exposure_input") or {}
            good = ei.get("available") is True and str(ei.get("note") or "").strip()
            print(f"L3 决策记录：level={cen.get('level')} target={cen.get('exposure')} "
                  f"容差带参与={ei.get('tolerance_engaged')} 持仓口径可用={ei.get('available')}"
                  f"  {'PASS' if good else 'FAIL'}")
            if not good:
                FAILS.append("决策记录的 exposure_input 没有如实写明持仓口径与容差带状态")

    after = sha(CFG)
    print(f"\n配置 sha 跑前 {before} / 跑后 {after}")
    if before != after:
        FAILS.append("测试过程改动了生产配置 exposure_throttle.json")

    if FAILS:
        print("\n[FAIL]")
        for f in FAILS:
            print("  -", f)
        return 1
    print("\n[PASS] λ 档位在 run_day 上端到端生效：单票 = base×λ÷N×F（HR-117 口径门 = base×λ）；"
          "L0 清仓；放行/削减/拒单三态直调复现；两层相乘落在门上；缺波动率抛错；"
          "决策记录字段齐；夹具钉死不随池漂移；配置未被改动")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
