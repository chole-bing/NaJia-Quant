# -*- coding: utf-8 -*-
"""第 56 轮：登记「最后一处裸 trade_cal.load()」加固 + 本段回归实测。"""
import io
import json
import shutil
from datetime import datetime
from pathlib import Path

SD = Path("state/loop")
TS = datetime.now().strftime("%Y%m%dT%H%M%S")
now = datetime.now().astimezone().isoformat(timespec="seconds")
p = SD / "issues_56.json"
shutil.copy2(p, f"E:/_NAJIA_ARCHIVE/issues_56_bak_cal_{TS}.json")
doc = json.load(io.open(p, encoding="utf-8-sig"))

NEW = {
    "id": "R56-CAL-SELFPROOF-REST",
    "severity": "major",
    "area": "交易日历 · 自证覆盖",
    "claim": ("上一段只把 ensure_fresh 接进了 d/pipeline 第 0 步与 d/ingest/scheduler，"
              "其余裸 trade_cal.load() 没动。本轮扫全仓后补两处："
              "① d/verify/streak.py —— 裸 load 时 latest_trade_day() 会返回一个「看起来正常」的旧日期，"
              "「连续 N 日达标」被静默算成上一周的数；改为 ensure_fresh()，建不出来直接抛给调用方判 BLOCKED。"
              "② d/f/compute.py 的 _end_date_gap —— 裸 load 时 cal_max 停在旧日期，"
              "「end 晚于末日」这条分支会把「日历没重建」伪装成「源数据未发布」，报错指向错的地方。"),
    "evidence": ("d.verify.test_streak 6/6 PASS（含注入 cal 的 t1–t6，退出码 0）；"
                 "d.f.selftest 自证通过（手算 2026-12-03 pct=0.1120 触发 M1 → 0.90 == 落盘 0.90）；"
                 "_end_date_gap 三态实测：12-03 放行 / 12-04（交易日但缺行）判缺 / 12-05 起判「无法证明」/ 空串放行"),
    "criterion": ("两处都必须先自证日历再判定；日历建不出来时不许返回「放行」也不许返回「非交易日」，"
                  "要给出「无法判定」并让上层 fail-closed。ui/api 两处只读展示暂不纳入（不改展示语义）。"),
    "repro": ("python -m d.verify.test_streak; python -m d.f.selftest; "
              "python -c \"from d.f.compute import _end_date_gap; ...\""),
    "cmd_exit": 0,
    "status": "open",
    "escalate": "L1",
    "note": ("按 G11 禁本轮自封闭环，本轮新建不本轮结。备份：d/verify/_bak_streak_*.py、"
             "E:/_NAJIA_ARCHIVE/_bak_compute_090526.py（第一版）。"
             "残留未处理：ui/api/adapt_overview.py:448 与 ui/api/freshness.py:117 仍是裸 load —— "
             "它们是只读展示，且改了会动首屏口径，留给下一轮单独做。"),
}

ids = {x["id"] for x in doc["issues"]}
if NEW["id"] in ids:
    for x in doc["issues"]:
        if x["id"] == NEW["id"]:
            x.update(NEW)
else:
    doc["issues"].append(NEW)
doc["updated_at"] = now
json.dump(doc, io.open(p, "w", encoding="utf-8"), ensure_ascii=False, indent=1)

closed_ids = [x["id"] for x in doc["issues"] if x.get("status") == "closed_by_dev"]
open_ids = [x["id"] for x in doc["issues"] if x.get("status") == "open"]
print(f"issues {len(doc['issues'])}：closed {len(closed_ids)} / open {len(open_ids)}")

# recheck / result 同步（G02/G08/P04 只认同一口径）
rc = json.load(io.open(SD / "recheck_56.json", encoding="utf-8-sig"))
rc["items"] = [{"id": i, "verdict": "closed", "by": "驱动自查"} for i in closed_ids] + \
              [{"id": i, "verdict": "still_open", "by": "驱动自查"} for i in open_ids]
rc["closed"], rc["still_open"] = len(closed_ids), len(open_ids)
rc["closed_ids"], rc["still_open_ids"] = closed_ids, open_ids
rc["generated_at"] = now
json.dump(rc, io.open(SD / "recheck_56.json", "w", encoding="utf-8"), ensure_ascii=False, indent=1)

res = json.load(io.open(SD / "result_56.json", encoding="utf-8-sig"))
res["closed"] = closed_ids
res["closed_count"] = len(closed_ids)
res["must_carry"] = sorted(set(open_ids))
res["generated_at"] = now
json.dump(res, io.open(SD / "result_56.json", "w", encoding="utf-8"), ensure_ascii=False, indent=1)
print(f"result closed={res['closed_count']} must_carry={len(res['must_carry'])}")
