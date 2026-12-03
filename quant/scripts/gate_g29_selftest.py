# -*- coding: utf-8 -*-
"""G29 控制组自测（v2.8.27 / 元规则 45「风险调节挂暴露不挂选择」）。

跑法：python scripts/gate_g29_selftest.py   期望 exit=0（全部符合预期）

设计意图：G29 只在驱动**声称**闭环了 EXPOSURE-*/THROTTLE-* 时才判红，
所以必须有「没声称 → 不红」这条控制组，否则闸门会逼人虚报。
"""
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from accept._loop_gate import g29_judge, PASS, FAIL  # noqa: E402

# 真实的 limits.py（当前只有整笔拒单，没有按比例削减）
REAL_LIMITS = (ROOT / "d" / "gate" / "limits.py").read_text(encoding="utf-8")

# 伪造一份「有比例削减」的源码
FAKE_LIMITS = REAL_LIMITS + '''

def prorata_reduce(w: float, factor: float) -> float:
    """按比例削减单票权重（控制组用的假实现）。"""
    return max(0.0, float(w) * float(factor))
'''

# 2026-12-02 r48：真实 limits.py 已含 cap_weight_proportional（HR-103 落地）。
# 于是 S2/S3/S5 里「器里仍只有整笔拒单」这个前提**不再成立**——它们此前仍「通过」，
# 但红的原因变成了「档位实数不足」，不是它们名字说的那条。这就是假控制组：
# 名字测 A，实际测 B。所以显式造一份「旧口径」源码（把比例削减那一段切掉），
# 让 S2/S5 测的确实是「没有比例路径时必须红」。
_HR103_START = "# ─────────────────────────────────────────────────────────────────────────────\n# HR-103（2026-12-02）· 比例削减路径"
_PART = REAL_LIMITS.split(_HR103_START)
LEGACY_LIMITS = (_PART[0] + "def fee_for" + _PART[1].split("def fee_for", 1)[1]
                 if len(_PART) == 2 else REAL_LIMITS)

CASES = [
    # (名称, closed, limits_src, ev_text, 期望 verdict)
    ("S1 没声称做风控传导（无 EXPOSURE 条目）",
     ["PROBE-P11", "NF87-HR-87"], REAL_LIMITS, "{}", PASS),

    ("S2 声称做了，但器里仍只有整笔拒单（旧口径源码）",
     ["EXPOSURE-THROTTLE", "PROBE-P11"], LEGACY_LIMITS,
     '{"ladder": "0.40 / 0.30 / 0.20"}', FAIL),

    ("S3 有比例削减，但 evidence 没给档位实数",
     ["EXPOSURE-THROTTLE"], FAKE_LIMITS, '{"note": "已实现"}', FAIL),

    ("S4 有比例削减 + 两个档位实数",
     ["EXPOSURE-THROTTLE"], FAKE_LIMITS,
     '{"ladder": "40% → 30% → 20%"}', PASS),

    ("S5 THROTTLE- 前缀也认（防只测一种写法）",
     ["THROTTLE-V2"], LEGACY_LIMITS,
     '{"ladder": "0.40 / 0.20"}', FAIL),

    ("S6 条目名只是长得像（EXPOSURES- 多一个 S，不该命中）",
     ["EXPOSURES-LEDGER"], REAL_LIMITS, '{}', PASS),

    # S7：判据必须认得出**真实实现**的函数名（首版正则认不出 cap_weight_proportional，
    # 真文件恒红、夹具恒绿 —— 这条控制组就是防它复发的）
    ("S7 真实 limits.py（含 cap_weight_proportional）+ 档位实数 → 必须 PASS",
     ["THROTTLE-R48"], REAL_LIMITS,
     '{"ladder": "40% / 30% / 20% / 10% / 0%"}', PASS),

    # S8：旧口径源码即使给了档位实数，也必须因「无比例路径」而红
    ("S8 旧口径源码 + 档位实数齐全 → 仍须 FAIL（缺传导）",
     ["EXPOSURE-THROTTLE"], LEGACY_LIMITS,
     '{"ladder": "40% / 30% / 20% / 10% / 0%"}', FAIL),
]


def main() -> int:
    bad = 0
    for name, closed, src, ev, want in CASES:
        got, detail = g29_judge(closed, src, ev)
        ok = got == want
        print(f"[{'OK ' if ok else 'MIS'}] {name}")
        print(f"        期望 {want} / 实得 {got}")
        print(f"        {detail[:110]}")
        if not ok:
            bad += 1
    print()
    if bad:
        print(f"控制组失败 {bad} / {len(CASES)}")
        return 1
    print(f"控制组 {len(CASES)}/{len(CASES)} 全部通过")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
