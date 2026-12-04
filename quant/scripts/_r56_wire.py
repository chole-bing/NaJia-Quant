# -*- coding: utf-8 -*-
"""第 56 轮：登记「新判据没有周期性入口」的缺口（元规则 47）。"""
import io
import json
import shutil
from datetime import datetime

P = "state/loop/issues_56.json"
shutil.copy2(P, "E:/_NAJIA_ARCHIVE/issues_56_bak_wire_%s.json" % datetime.now().strftime("%H%M%S"))
d = json.load(io.open(P, encoding="utf-8-sig"))
now = datetime.now().astimezone().isoformat(timespec="seconds")

NEW = {
    "id": "R56-NEW-SCRIPTS-UNWIRED",
    "severity": "major",
    "area": "工程 · 元规则 47 接线",
    "claim": ("本轮新增/固化的脚本只有人工在跑：scripts/backfill_kh_plan_sha.py、"
              "scripts/check_ladder_limits.py、scripts/_r56_hr68_counter.py、"
              "scripts/_r56_record_evidence.py。它们不在 run_probes（31 条探针）里，"
              "也不在 accept/check.py 的 A–F 组里 —— 按元规则 47「模块存在 ≠ 已接线」，"
              "等于判据写好了但没人会再跑它，下个月就烂。"),
    "evidence": ("grep 全仓：以上文件除被本轮 _r56_* 一次性脚本调用外，无任何周期性入口引用；"
                 "accept/_test_manifest.json 是文件哈希清单，不是测试套件，接不进去。"),
    "criterion": ("每个新判据必须有周期性入口：要么进 run_probes（给 P32/P33 编号），"
                  "要么进 accept/check.py 某组。仅有「人工记得跑」不算接线。"),
    "repro": "grep -rn check_ladder_limits scripts/ accept/ --include=*.py",
    "cmd_exit": 1,
    "status": "open",
    "escalate": "L1",
    "note": ("kh_plan 一项略好：C12 已在 c/build.py 里对每个出包调用 verify_sources，算有入口；"
             "其余三项确实裸奔。"),
}

ids = {x["id"] for x in d["issues"]}
if NEW["id"] in ids:
    for x in d["issues"]:
        if x["id"] == NEW["id"]:
            x.update(NEW)
else:
    d["issues"].append(NEW)
d["updated_at"] = now
json.dump(d, io.open(P, "w", encoding="utf-8"), ensure_ascii=False, indent=1)

c = [x["id"] for x in d["issues"] if x.get("status") == "closed_by_dev"]
o = [x["id"] for x in d["issues"] if x.get("status") == "open"]

rc = json.load(io.open("state/loop/recheck_56.json", encoding="utf-8-sig"))
rc["items"] = [{"id": i, "verdict": "closed"} for i in c] + \
              [{"id": i, "verdict": "still_open"} for i in o]
rc["closed"], rc["still_open"] = len(c), len(o)
rc["closed_ids"], rc["still_open_ids"] = c, o
rc["generated_at"] = now
json.dump(rc, io.open("state/loop/recheck_56.json", "w", encoding="utf-8"),
          ensure_ascii=False, indent=1)

r = json.load(io.open("state/loop/result_56.json", encoding="utf-8-sig"))
r["closed"] = c
r["closed_count"] = len(c)
r["must_carry"] = sorted(o)
r["generated_at"] = now
json.dump(r, io.open("state/loop/result_56.json", "w", encoding="utf-8"),
          ensure_ascii=False, indent=1)
print("issues %d：closed %d / open %d" % (len(d["issues"]), len(c), len(o)))
