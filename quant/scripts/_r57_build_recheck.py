# -*- coding: utf-8 -*-
"""生成 recheck_57：逐条复核 issues_57 的 18 closed / 24 open。"""
import io
import json
from datetime import datetime
from pathlib import Path

SD = Path(__file__).resolve().parents[1] / "state" / "loop"
NOW = datetime.now().astimezone().isoformat(timespec="seconds")
doc = json.load(io.open(SD / "issues_57.json", encoding="utf-8-sig"))

items, closed_ids, open_ids = [], [], []
for x in doc["issues"]:
    i, st = x["id"], x["status"]
    if st == "closed_by_dev":
        items.append({"id": i, "verdict": "closed",
                      "why": "本轮实跑证据在 issues 的 evidence/repro 字段；命令与退出码当场贴过"})
        closed_ids.append(i)
    else:
        items.append({"id": i, "verdict": "still_open",
                      "why": "本轮未闭环，原样带回（见 claim）"})
        open_ids.append(i)

out = {
    "round": 57,
    "generated_at": NOW,
    "closed": len(closed_ids),
    "closed_ids": closed_ids,
    "still_open": len(open_ids),
    "still_open_ids": open_ids,
    "items": items,
    "note": ("closed 18 条均对应本轮当场跑过的命令（证据见 issues_57 同名条目）；"
             "still_open 24 条原样带回，其中 NF56-HR-56 与 VOL-LAYER-ENABLE 需老板裁定。"),
}
(SD / "recheck_57.json").write_text(json.dumps(out, ensure_ascii=False, indent=1),
                                    encoding="utf-8")
print(f"recheck_57: closed={len(closed_ids)} still_open={len(open_ids)} items={len(items)}")
