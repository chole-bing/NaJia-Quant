# -*- coding: utf-8 -*-
"""决策3 推送成功后回填 + HR-126 ④ 的如实说明（不硬销账）。"""
import json
from datetime import datetime
from pathlib import Path

LOOP = Path(__file__).resolve().parents[1] / "state" / "loop"
now = datetime.now().astimezone().isoformat(timespec="seconds")

# 1) 决策账：第 3 项 blocked -> done
P = LOOP / "boss_decisions_20261206.json"
d = json.loads(P.read_text(encoding="utf-8-sig"))
for it in d["items"]:
    if it["no"] == 3:
        it["status"] = "done"
        it["evidence_kind"] = "runtime"
        it["evidence"] = (
            "git remote -v → origin https://github.com/chole-bing/-.git；"
            "git -c http.version=HTTP/1.1 push -u origin dev → 26e87dc..23abbfa dev -> dev, exit=0；"
            "回读 git ls-remote origin refs/heads/dev → 23abbfa56cf4 与本地 git rev-parse dev 完全一致"
        )
        it.pop("blocker", None)
        it["note"] = ("首次两次 ls-remote 超时（github.com:443 不通）属本机链路抖动；"
                      "改 HTTP/1.1 + 低速率超时后推送成功。main 是 dev 的祖先，历史已全部在 dev 内。")
P.write_text(json.dumps(d, ensure_ascii=False, indent=1), encoding="utf-8")
print("decision 3 -> done")

# 2) HR-126：③ 补 push 证据；④ 如实标「结构性阻塞」；整条仍 applied=false
Q = LOOP / "human_rulings.json"
doc = json.loads(Q.read_text(encoding="utf-8-sig"))
r = [x for x in doc["rulings"] if x.get("id") == "HR-126"][0]
r["evidence"].append({
    "cmd": "git push -u origin dev && git ls-remote origin refs/heads/dev",
    "out": "③ 推送落地：26e87dc..23abbfa dev -> dev；远程回读 23abbfa56cf4 == 本地 rev-parse dev，exit=0",
    "exit": 0, "at": now, "by": "r59-decision",
})
r["evidence"].append({
    "cmd": ".venv/Scripts/python.exe scripts/align_loop_round.py --check",
    "out": "④ 实跑 FAIL：loop_state.round=58 / max(result)=59（差 +1）。原因已知且是协议要求的——"
           "r59 闸门 FAIL 时不许推进 round，故 loop_state 停在 58；脚本提示的 --write 会强行推 round，"
           "违反「GATE 非 PASS 不推进」，本轮不执行。待 r59 闸门转 PASS 后 --write 自然一致。",
    "exit": 1, "at": now, "by": "r59-decision",
})
r["status"] = "partial"
r["status_note_1206"] = ("① 完成（回填 HR-56）；② 批准并复验（三检查器 exit 0 / basis 69/69）；"
                         "③ 完成（push 26e87dc..23abbfa，远程回读一致）；"
                         "④ 结构性阻塞：align --check 报 58≠59，根因是闸门 FAIL 不推 round（协议明文），"
                         "非操作遗漏；r59 闸门转 PASS 后一条 --write 即消")
r["updated_at"] = now
Q.write_text(json.dumps(doc, ensure_ascii=False, indent=1), encoding="utf-8")
print("HR-126: ③ done / ④ structurally blocked; applied=false 保持")
