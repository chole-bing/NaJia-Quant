# -*- coding: utf-8 -*-
"""r59 · 回写四条裁定的诚实性修复（P10 / P26）。

1. HR-117/HR-123/HR-125：本轮真跑复现命令拿到 exit=0，补结构化证据
   {"cmd","out","exit"} 并把 applied_scope 置为 implemented（证据升 runtime）。
2. HR-126：boss_answer 含「待老板」（③ 项待老板发 GitHub 仓址）却 applied=true
   → 诚实回滚 applied=false，注明已完成子项与待办子项。
"""
import json
from pathlib import Path

P = Path("state/loop/human_rulings.json")
doc = json.loads(P.read_text(encoding="utf-8-sig"))
by_id = {r.get("id"): r for r in doc["rulings"]}

RUNTIME_EVIDENCE = {
    "HR-117": [
        {
            "cmd": ".venv/Scripts/python.exe scripts/probes/p02_params_vs_source.py",
            "out": "p02 GREEN：参数台账与真源一致（可比对部分），exit=0（r59 现场实跑）",
            "exit": 0,
        },
        {
            "cmd": ".venv/Scripts/python.exe scripts/probes/p17_trade_channel.py",
            "out": "p17 GREEN：交易通道与限制/计划/分析快照，exit=0（r59 现场实跑）",
            "exit": 0,
        },
    ],
    "HR-123": [
        {
            "cmd": ".venv/Scripts/python.exe -S scripts/selftest_regate.py",
            "out": "SELFTEST REGATE RESULT: PASS（控制组 A/B/C 三组全 ok，exit=0，r59 现场实跑）",
            "exit": 0,
        },
    ],
    "HR-125": [
        {
            "cmd": ".venv/Scripts/python.exe -S scripts/probes/p32_board_launcher.py --selftest",
            "out": "控制组 PASS 6 / FAIL 0（含超预算 60s 反例 RED 正确，exit=0，r59 现场实跑）",
            "exit": 0,
        },
    ],
}

for rid, entries in RUNTIME_EVIDENCE.items():
    r = by_id[rid]
    ev = r.get("evidence")
    if isinstance(ev, list):
        ev.extend(entries)
    elif isinstance(ev, dict):
        lst = ev.setdefault("runtime_evidence_r59", [])
        if isinstance(lst, list):
            lst.extend(entries)
        else:
            ev["runtime_evidence_r59"] = entries
    else:
        r["evidence"] = {"runtime_evidence_r59": entries}
    r["applied_scope"] = "implemented"
    r["scope_note_r59"] = "r59 现场实跑复现命令拿 exit=0，证据升 runtime，scope=implemented（修 P26 no_cmd 欠账）"

# HR-126 诚实回滚
r = by_id["HR-126"]
r["applied"] = False
r["applied_scope"] = "decision_only"
prev = r.pop("applied_by", None)
r["note_r59_rollback"] = (
    "r59 诚实回滚（修 P10）：boss_answer ③ 项「老板已自建仓库，待老板发地址配置 remote」"
    "仍待老板输入，整条不许标 applied=true。子项状态：①=B 已回填 HR-56 完成；"
    "②=B 明细已出待批；④=A align_loop_round --check 已验（两账一致 exit=0）。"
    "仅 ③ 待老板发仓址，老板答复后整条方可销账。"
    + ("（原 applied_by=%s，回滚留痕）" % prev if prev else "")
)

P.write_text(json.dumps(doc, ensure_ascii=False, indent=1), encoding="utf-8")
print("OK: HR-117/123/125 -> runtime+implemented; HR-126 -> applied=false")
