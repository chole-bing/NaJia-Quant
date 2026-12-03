# coding: utf-8
"""修掉本轮三份 JSON 里的未来时间戳（写的时候误判了系统时间）。"""
import datetime
import io
import json
from pathlib import Path

Q = Path(__file__).resolve().parents[1]
now = datetime.datetime.now().astimezone()
print("NOW", now.isoformat(timespec="seconds"))
stamp = now.isoformat(timespec="seconds")

for name in ("result_13.json", "evidence_13.json", "decision_request_13.json"):
    p = Q / "state/loop" / name
    d = json.load(io.open(p, encoding="utf-8"))
    if "generated_at" in d:
        d["generated_at"] = stamp
    if name == "result_13.json":
        for x in d.get("partial", []):
            if x.get("reason"):
                x["reason"] = x["reason"].replace("此刻 11:2x 盘中", "此刻 11:09 盘中")
    io.open(p, "w", encoding="utf-8", newline="\n").write(
        json.dumps(d, ensure_ascii=False, indent=2))
    print("fixed", name, "→", d.get("generated_at"))

# 复核：扫全部时间戳，任何晚于 now 的都列出来
bad = []
for name in ("result_13.json", "evidence_13.json", "decision_request_13.json"):
    txt = io.open(Q / "state/loop" / name, encoding="utf-8").read()
    for m in __import__("re").findall(r"2026-\d\d-\d\dT\d\d:\d\d:\d\d", txt):
        try:
            t = datetime.datetime.fromisoformat(m).replace(tzinfo=now.tzinfo)
        except ValueError:
            continue
        if t > now:
            bad.append((name, m))
print("future_stamps=", bad if bad else "none")
