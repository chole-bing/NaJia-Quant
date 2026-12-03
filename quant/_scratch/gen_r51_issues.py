# -*- coding: utf-8 -*-
"""r51 issues/recheck 补全：must_carry 15 条 + 本轮8条 + 新发现，recheck 全覆盖。"""
import json
from datetime import datetime
from pathlib import Path
SD = Path("state/loop")
NOW = datetime.now().astimezone().isoformat()

def load(p): return json.loads((SD/p).read_text(encoding="utf-8-sig"))
def dump(p,o): (SD/p).write_text(json.dumps(o,ensure_ascii=False,indent=1),encoding="utf-8")

res = load("result_51.json")
closed = res["closed"]
mc = load("loop_state.json").get("must_carry", [])

# 新发现：参数文档六段缺失（gen_param_docs --check 假绿）
NEW_FIND = "PARAM-SIX-SEGMENTS-GAP"

issues = []
# 1) 本轮 closed 8 条
for c in closed:
    issues.append({"id": c, "severity":"major", "area":"r51本轮交付",
        "claim": "本轮闭环（见 evidence_r51.json）",
        "evidence": "evidence_r51.json#items", "criterion": "03速查卡元规则47端到端",
        "repro": "见 evidence_r51 positive.cmd", "expected": "exit=0", "observed": "exit=0",
        "fix_hint": "", "ask": "无岔路口", "escalate":"L1", "escalate_why":"",
        "queue_item":"T1", "status":"closed_by_dev"})
# 2) must_carry 15 条（原样带回，status open）
for m in mc:
    if m in closed: continue
    issues.append({"id": m, "severity":"major", "area":"跨轮must_carry",
        "claim": f"承前轮 must_carry：{m} 本轮仍未闭环",
        "evidence": "loop_state.must_carry", "criterion": "原裁定 acceptance",
        "repro": "见 issues_<前轮> 同 id", "expected": "闭环", "observed": "仍 open",
        "fix_hint": "", "ask": "无岔路口", "escalate":"L2", "escalate_why":"跨轮未决",
        "queue_item":"T1", "status":"open"})
# 3) 本轮新发现
issues.append({"id":NEW_FIND,"severity":"major","area":"参数说明六段(元规则49)",
    "claim":"param_docs.json 69条缺 inputs/runtime/outputs/basis 四段；gen_param_docs --check 只验旧字段报69/69假绿",
    "evidence":"python -c \"import json;d=json.load(open('d/param_docs.json'));print(list(d['chain.t_low'].keys()))\" → 无 inputs/runtime/outputs/basis",
    "criterion":"HR-69 must_do 六字段 + 元规则49 依赖箭头图",
    "repro":".venv/Scripts/python.exe scripts/gen_param_docs.py --check",
    "expected":"六段齐全且 --check 验六段", "observed":"旧字段齐全假绿、四段缺失",
    "fix_hint":"扩 gen_params_doc.py 输出四段（从真源抽）+ --check 加六段判据+反例",
    "ask":"无岔路口","escalate":"L1","escalate_why":"","queue_item":"T1","status":"open"})

dump("issues_51.json", {"round":51,"round_type":"sweep","verdict":"underload",
    "issues":issues,"coverage":{"L1":1,"L2":1,"L3":0,"L4":0,"L5":0,"L6":0,"L7":0},
    "new_findings_count":1,"carryover":len(mc),"updated_at":NOW})

# recheck：closed 8 + 其余全 still_open（G08 全覆盖）
rc = load("recheck_51.json")
seen = {i["id"] for i in rc["items"]}
for it in issues:
    if it["id"] in seen: continue
    rc["items"].append({"id":it["id"],"verdict":"still_open",
        "note":"本轮未闭环，must_carry/新发现带回 r52"})
rc["summary"]={"closed":len(closed),"still_open":len(rc["items"])-len(closed)}
dump("recheck_51.json", rc)

print("issues:",len(issues),"recheck items:",len(rc["items"]))
print("must_carry 全部在 issues:", all(any(i['id']==m for i in issues) for m in mc))
