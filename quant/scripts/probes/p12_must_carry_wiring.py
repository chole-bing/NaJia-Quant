# -*- coding: utf-8 -*-
"""P12 · must_carry 接线完整性（r43 固化，元规则 35）。

背景（D43 发现的真 bug）：result_NN.must_carry_next 带回的是字符串 id 清单，而两个
消费者——scripts/check_lost_issues.py 与 accept/_loop_gate.py(G17)——此前只认
`isinstance(x, dict)` 条目，字符串条目被静默丢弃：账面上「失联 0 / G17 PASS」是假绿。

本探针三查（只认事实不认声明）：
  1. 形态事实：读 loop_state.must_carry 与 result_<最新轮>.must_carry_next，
     统计字符串/字典形态条目数——有字符串条目而消费者不兼容即 RED。
  2. 消费者兼容：两个消费者源码必须含 str 形态分支（isinstance(x, str)）。
  3. 端到端兑现：must_carry 每个 id（两种形态）必须出现在本轮 issues / 上轮
     closed / 或被 G17 识别——逐 id 机械比对，缺一个即 RED。
"""
from __future__ import annotations
import glob
import json
import os
import re

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
LOOP = os.path.join(ROOT, "state", "loop")


def load(path):
    with open(path, encoding="utf-8-sig") as f:
        return json.load(f)


def main():
    facts, red = [], []

    # ---- 1. 形态事实 ----
    state = load(os.path.join(LOOP, "loop_state.json"))
    mc = state.get("must_carry") or []
    mc_ids = []
    for x in mc:
        if isinstance(x, dict) and x.get("id"):
            mc_ids.append(str(x["id"]).strip())
        elif isinstance(x, str) and x.strip():
            mc_ids.append(x.strip())
    str_form = [x for x in mc if isinstance(x, str) and x.strip()]
    facts.append(f"loop_state.must_carry {len(mc)} 条（str 形态 {len(str_form)} 条）：{mc_ids}")

    res_files = sorted(glob.glob(os.path.join(LOOP, "result_*.json")),
                       key=lambda p: int(re.search(r"result_(\d+)", p).group(1)))
    if res_files:
        latest = load(res_files[-1])
        mcn = latest.get("must_carry_next") or []
        facts.append(f"上轮 result must_carry_next {len(mcn)} 条：{mcn}")
    else:
        mcn = []

    # ---- 2. 消费者兼容（源码级事实） ----
    consumers = {
        "check_lost_issues": os.path.join(ROOT, "scripts", "check_lost_issues.py"),
        "G17 loop_gate": os.path.join(ROOT, "accept", "_loop_gate.py"),
    }
    for name, path in consumers.items():
        with open(path, encoding="utf-8") as f:
            src = f.read()
        if "isinstance(it, str)" in src or "isinstance(x, str)" in src:
            facts.append(f"{name}：str 形态分支在（兼容修复已落）")
        else:
            red.append(f"{name} 源码无 str 形态分支——字符串 must_carry 仍被静默忽略")

    # ---- 3. 端到端兑现 ----
    issues_ids = set()
    iss_files = sorted(glob.glob(os.path.join(LOOP, "issues_*.json")),
                       key=lambda p: int(re.search(r"issues_(\d+)", p).group(1)))
    # R59-P12-GLOB-BAK（2026-12-06 实测）：glob 会把 issues_59_bak_*.json 备份文件
    # 排在 issues_59.json 之后，[-1] 取到备份 → 新立条目被判「未兑现」假红。
    # 只认 issues_<纯数字>.json。
    iss_files = [p for p in iss_files if re.search(r"issues_\d+\.json$", os.path.basename(p))]
    if iss_files:
        for it in load(iss_files[-1]).get("issues") or []:
            issues_ids.add(str(it.get("id") or "").strip())
    res_files2 = sorted(glob.glob(os.path.join(LOOP, "result_*.json")),
                        key=lambda p: int(re.search(r"result_(\d+)", p).group(1)))
    closed_ids = set()
    if res_files2:
        r = load(res_files2[-1])
        for k in ("closed", "terminal"):
            v = r.get(k)
            if isinstance(v, list):
                for x in v:
                    closed_ids.add(x.strip() if isinstance(x, str) else str(x.get("id") or "").strip())

    all_mc = sorted(set(mc_ids) | {str(x).strip() for x in mcn if isinstance(x, str)})
    miss = [i for i in all_mc if i not in issues_ids and i not in closed_ids]
    if miss:
        red.append(f"must_carry 条目未兑现（不在本轮 issues 也不在上轮 closed）：{miss}")
    else:
        facts.append(f"端到端：{len(all_mc)} 条 must_carry 全部在账（issues_{iss_files[-1].split('issues_')[-1] if iss_files else '?'} 或上轮 closed）")

    verdict = "RED" if red else "GREEN"
    print(json.dumps({
        "probe": "P12",
        "verdict": verdict,
        "title": "must_carry 接线完整性（str 形态不被静默忽略）",
        "fact": "；".join(facts) + (("；RED: " + "；".join(red)) if red else ""),
        "expect": "must_carry 每条（dict/str 两形态）都被两个消费者识别并端到端兑现",
        "actual": (f"miss={miss}" if miss else f"{len(all_mc)} 条全兑现；消费者兼容={len(consumers) - len([r for r in red if '源码' in r])}/{len(consumers)}"),
        "source": "quant/state/loop/{loop_state,issues_*,result_*}.json + scripts/check_lost_issues.py + accept/_loop_gate.py",
        "repro": "python scripts/probes/p12_must_carry_wiring.py",
        "impact": "若 RED：调度链带回的必做项静默蒸发，账面假绿（D43 发现的原始 bug）",
    }, ensure_ascii=False))
    return 1 if red else 0


if __name__ == "__main__":
    raise SystemExit(main())
