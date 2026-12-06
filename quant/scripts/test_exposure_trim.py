# -*- coding: utf-8 -*-
"""HR-103 单测：比例削减路径 + 档位表。无 pytest 依赖，直接 `python scripts/test_exposure_trim.py`。

为什么单独一个文件：这份判据的价值全在**反例会不会真的失败**。
所以下面每组都有「正例」和「应该输的反例」，并且最后一段是**平价测试**——
把 cap_weight_proportional 的 target_exposure 留空，逐组与现行 cap_weight 对拍，
必须 100% 一致。不一致就说明「新增路径改了旧行为」，那是比不实现更坏的事。
"""
from __future__ import annotations

import sys
from pathlib import Path

QUANT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(QUANT))

from d.gate.exposure import (ThrottleConfigError, effective_limits, ladder_gap,  # noqa: E402
                             level_status, load_throttle, pick_level)
from d.gate.limits import cap_weight, cap_weight_proportional  # noqa: E402

LIM = {"max_total_pos": 1.0, "max_industry_pos": 0.40, "max_symbol_pos": 0.40}
RESULTS: list[tuple[str, bool, str]] = []


def check(name: str, ok: bool, detail: str = "") -> None:
    RESULTS.append((name, ok, detail))


def run() -> int:
    # 1 放行：额度够
    w, note = cap_weight_proportional(0.20, industry="stock", total_used=0.0,
                                      industry_used=0.0, limits=LIM, target_exposure=0.40)
    check("T1 额度够时原样放行", w == 0.20 and note is None, f"w={w} note={note}")

    # 2 削减：已用 0.20、目标 0.30、本笔要 0.20 → 只给 0.10
    w, note = cap_weight_proportional(0.20, industry="stock", total_used=0.20,
                                      industry_used=0.20, limits=LIM, target_exposure=0.30)
    check("T2 超档位按剩余 room 削减（0.20→0.10）",
          abs(w - 0.10) < 1e-9 and note and note["kind"] == "trim",
          f"w={w} kind={note and note.get('kind')} granted={note and note.get('granted')}")

    # 3 额度耗尽 → 拒（kind=reject，不是 granted=0 的 trim）
    w, note = cap_weight_proportional(0.20, industry="stock", total_used=0.30,
                                      industry_used=0.30, limits=LIM, target_exposure=0.30)
    check("T3 room=0 时判拒单而非 0 权重削减",
          w == 0.0 and note and note["kind"] == "reject",
          f"w={w} kind={note and note.get('kind')}")

    # 4 互斥：不传目标 → 退化为整笔拒（旧口径）
    w, note = cap_weight_proportional(0.20, industry="stock", total_used=0.25,
                                      industry_used=0.25, limits=LIM, target_exposure=None)
    check("T4 target_exposure=None 时退化为整笔拒", w == 0.0 and note["kind"] == "reject",
          f"w={w} kind={note and note.get('kind')}")

    # 5 优先级：杠杆硬顶永远整笔拒，不许被 trim 削成部分放行
    w, note = cap_weight_proportional(0.60, industry="stock", total_used=0.50,
                                      industry_used=0.50, limits=LIM, target_exposure=0.40)
    check("T5 杠杆硬顶优先于比例削减（整笔拒）",
          w == 0.0 and note["gate"] == "max_total_pos" and note["kind"] == "reject",
          f"gate={note and note.get('gate')} w={w}")

    # 6 优先级：行业未知永远整笔拒
    w, note = cap_weight_proportional(0.20, industry="unknown", total_used=0.0,
                                      industry_used=0.0, limits=LIM, target_exposure=0.40)
    check("T6 行业未知优先于比例削减（整笔拒）",
          w == 0.0 and note["gate"] == "industry_unknown", f"gate={note and note.get('gate')}")

    # 7 平价测试：不传目标时与现行 cap_weight 逐组一致（零行为变化的硬证据）
    diff = 0
    samples = []
    for used in (0.0, 0.10, 0.20, 0.30, 0.35, 0.40):
        for w0 in (0.02, 0.10, 0.20, 0.30):
            for ind in ("stock", "unknown"):
                samples.append((w0, used, ind))
    for w0, used, ind in samples:
        a = cap_weight(w0, industry=ind, total_used=used, industry_used=used, limits=LIM)
        b = cap_weight_proportional(w0, industry=ind, total_used=used,
                                    industry_used=used, limits=LIM, target_exposure=None)
        if abs(a[0] - b[0]) > 1e-12 or (a[1] is None) != (b[1] is None):
            diff += 1
    check(f"T7 与现行 cap_weight 平价（{len(samples)} 组）", diff == 0, f"不一致 {diff} 组")

    # 8 档位表：≥4 档、每档都能折出敞口（λ 或绝对 exposure）
    #    2026-12-03：v2.8.29 改 λ 口径后，本文件 T8/T9/T12/T13/T14 全部失效——
    #    ladder_gap() 直接 KeyError，整支测试崩在第 85 行，**自 λ 改口径起从未跑过**。
    #    修法：判据改 λ 语义，不删测试、不放宽到「随便都过」。
    lv = level_status()
    gaps = ladder_gap()
    check("T8 档位数 ≥4 且每档有 lambda 或 exposure",
          len(lv) >= 4 and all(("lambda" in x) or ("exposure" in x) for x in lv),
          f"档位 {[(x['level'], x.get('lambda'), x.get('exposure')) for x in lv]}")
    # T9：原判据「相邻 ≤10pp」是针对旧绝对表 40/30/20/10 定的。老板 A3 选中等四档后
    # λ=1.00/0.85/0.65/0.50，相邻最大 0.20，偏差已登记 HR-114。这里按**登记值**断言，
    # 不是「放宽到不红」：超过 0.20 仍然 FAIL。
    check("T9 相邻档位差 ≤0.20（HR-114 登记值；原 ≤0.10 已随绝对表废止）",
          max(gaps) <= 0.20 + 1e-9, f"gaps={[f'{g:.0%}' for g in gaps]}")

    # 10 tested 标记：0 触发的档必须 tested=false（元规则 46）
    untested = [x["level"] for x in lv if not x["tested"]]
    check("T10 零触发档位标 untested 且被点名", set(untested) >= {"L1", "L0"},
          f"untested={untested} hits={[(x['level'], x['f_raw_hits']) for x in lv]}")

    # 11 反例必红：f_raw 缺失不许兜底成 L4
    raised = False
    try:
        pick_level(None)
    except ThrottleConfigError:
        raised = True
    check("T11 f_raw 缺失必须抛错（不许静默按正常档放行）", raised)

    # 12 反例必红：档位边界 0.87 落到 0.85 档（λ=0.65，更保守），不是 0.90 档（λ=0.85）
    got = pick_level(0.87)
    check("T12 f_raw=0.87 取更保守档（λ=0.65，不是 0.85）",
          abs(float(got["lambda"]) - 0.65) < 1e-9,
          f"level={got['level']} lambda={got.get('lambda')} basis={got.get('basis')}")

    # 12b 老板四个举例必须精确命中（HR-106/107/110：满仓 λ=1.00 / 八成 λ=0.80）
    from d.gate.exposure import derived_symbol_cap
    got4 = {(n, lam): derived_symbol_cap(1.0, lam, n)
            for n in (2, 4) for lam in (1.0, 0.80)}
    want4 = {(2, 1.0): 0.50, (2, 0.80): 0.40,
             (4, 1.0): 0.25, (4, 0.80): 0.20}
    diff4 = {k: (got4[k], v) for k, v in want4.items() if abs(got4[k] - v) > 1e-9}
    check("T12b 派生单票上限四例（2只50%/2只八成40%/4只25%/4只八成20%）",
          not diff4, f"不符 {diff4}")

    # 12c 反例：holdings_n 缺失/非法必须抛错，不许退回旧常量 0.20
    raised_n = []
    for bad_n in (None, 0, -1, True, 2.5):
        try:
            derived_symbol_cap(1.0, 1.0, bad_n)  # type: ignore[arg-type]
        except ThrottleConfigError:
            raised_n.append(bad_n)
    check("T12c holdings_n 非法必须抛错（None/0/-1/True/2.5）",
          len(raised_n) == 5, f"抛错 {raised_n}")

    # 13 关闭时零行为变化（用配置副本，不写盘；config 现已 enabled=true，不能靠默认值）
    th = load_throttle()
    th_off = {**th, "enabled": False}
    lim2, dec = effective_limits(LIM, th_off, f_raw=0.80, base=1.0, holdings_n=4)
    check("T13 enabled=false 时限额原样返回且无决策记录",
          dec is None and lim2["max_industry_pos"] == 0.40,
          f"dec={dec} cap={lim2['max_industry_pos']}")

    # 14 打开时折算正确：f_raw=0.85 → L2 λ=0.65；总敞口 0.65，单票 0.65÷4=0.1625
    #    这里必须用「硬顶=1.0」的限额组测**档位机制本身**：生产 params.yaml 的
    #    max_industry_pos 仍是 0.40，会把 0.65 截成 0.40 —— 那是硬顶问题，
    #    由探针 P17 单独判（不许在这里用 0.40 的限额把 λ 断言改成「反正都是 0.40」）。
    th_on = {**th, "enabled": True, "mode": "trim"}
    LIM_OPEN = {"max_total_pos": 1.0, "max_industry_pos": 1.0, "max_symbol_pos": 0.40}
    lim3, dec3 = effective_limits(LIM_OPEN, th_on, f_raw=0.85, base=1.0, holdings_n=4)
    check("T14 enabled=true 时按 λ=0.65 压总敞口并留凭证",
          dec3 and abs(lim3["max_industry_pos"] - 0.65) < 1e-9
          and abs(lim3["max_symbol_pos_derived"] - 0.1625) < 1e-9
          and dec3["tested"] is True,
          f"cap={lim3['max_industry_pos']} sym={lim3.get('max_symbol_pos_derived')} "
          f"level={dec3 and dec3.get('level')}")

    # 15 反例：f_raw 缺失 + 档位开启，必须抛错（不许当 1.0 放行）
    raised_f = False
    try:
        effective_limits(LIM, th_on, f_raw=None, base=1.0, holdings_n=4)
    except ThrottleConfigError:
        raised_f = True
    check("T15 档位开启但 f_raw 缺失必须抛错", raised_f)

    bad = [r for r in RESULTS if not r[1]]
    for name, ok, detail in RESULTS:
        print(f"[{'PASS' if ok else 'FAIL'}] {name}" + (f"  {detail}" if detail else ""))
    print("-" * 60)
    print(f"{len(RESULTS) - len(bad)}/{len(RESULTS)} PASS")
    return 1 if bad else 0


if __name__ == "__main__":
    raise SystemExit(run())
