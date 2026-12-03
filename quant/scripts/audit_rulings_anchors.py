# -*- coding: utf-8 -*-
"""R33-02 销账质量复核（round 34, dev-D）：对 human_rulings.json 中 applied=true 的每条
核验其 evidence 引用的锚点是否真实存在。锚点三类：
  A. evidence 文本里引用的 evidence_<NN>.json(#KEY) —— 文件存在且 KEY 在文件中出现
  B. evidence 文本里引用的仓库文件路径（正则抓 <seg>/... 形式）—— 文件存在
  C. ruling.issue_ref 的 issue id —— 在 state/loop/{issues,report,evidence}_*.json 中可检索到
verdict：verifiable（≥1 锚点实锚）/ unverifiable（0 锚点）。
只读不改；退出码 0=全部 verifiable，1=存在 unverifiable。
"""
import json, os, re, glob, sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
LOOP = os.path.join(ROOT, "state", "loop")

doc = json.load(open(os.path.join(LOOP, "human_rulings.json"), encoding="utf-8-sig"))
loop_json = {os.path.basename(p): open(p, encoding="utf-8-sig").read()
             for p in glob.glob(os.path.join(LOOP, "*.json")) + glob.glob(os.path.join(LOOP, "*.md"))}

def anchors_for(r):
    found, misses = [], []
    texts = []
    ev = r.get("evidence") or []
    if isinstance(ev, list):
        for e in ev:
            if isinstance(e, dict):
                texts.append(str(e.get("cmd") or ""))
                texts.append(str(e.get("out") or ""))
    blob = " || ".join(texts)

    # A: evidence_NN.json(#KEY)
    for m in re.finditer(r"evidence_(\d+)\.json(?:#([\w\-]+))?", blob):
        fname = "evidence_%s.json" % m.group(1)
        key = m.group(2)
        if fname in loop_json:
            if not key or key in loop_json[fname]:
                found.append("%s%s" % (fname, "#" + key if key else ""))
            else:
                misses.append("%s 缺键 %s" % (fname, key))
        else:
            misses.append(fname + " 不存在")

    # B: 仓库文件路径
    for m in set(re.findall(r"(?:scripts|state|accept|ui|engine|b|c|d|e|_AGENT-LOOP|logs)/[\w\-./]+\.(?:py|json|md|yaml|csv|jsonl|txt)", blob)):
        p = m.replace("/", os.sep)
        if os.path.exists(os.path.join(ROOT, p)):
            found.append(p)
        else:
            misses.append(p + " 不存在")

    # C: issue_ref 可检索
    for ref in (r.get("issue_ref") or []):
        rid = str(ref)
        hits = [n for n, t in loop_json.items() if rid in t and n.startswith(("issues_", "report_", "evidence_"))]
        if hits:
            found.append("issue_ref %s → %s" % (rid, ",".join(sorted(hits)[:3])))
        else:
            misses.append("issue_ref %s 全库 0 检索" % rid)
    return found, misses

bad = []
for r in doc.get("rulings", []):
    if r.get("applied") is not True:
        continue
    found, misses = anchors_for(r)
    verdict = "verifiable" if found else "unverifiable"
    print("%-8s %s" % (r["id"], verdict))
    for f in found[:4]:
        print("    [+] %s" % f)
    for m_ in misses[:4]:
        print("    [-] %s" % m_)
    if not found:
        bad.append(r["id"])

print("\napplied=true 总数=%d，verifiable=%d，unverifiable=%d %s"
      % (len([r for r in doc["rulings"] if r.get("applied") is True]),
         len([r for r in doc["rulings"] if r.get("applied") is True]) - len(bad), len(bad), bad))
sys.exit(1 if bad else 0)
