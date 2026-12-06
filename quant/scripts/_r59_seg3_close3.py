# -*- coding: utf-8 -*-
"""r59-seg3 收轮落账（第 4 批）：既有红立账 + 最终工时现取。"""
import json
from datetime import datetime, timedelta, timezone
from pathlib import Path

SD = Path(__file__).resolve().parents[1] / "state" / "loop"
TZ = timezone(timedelta(hours=8))
NOW = datetime.now(TZ).isoformat(timespec="seconds")


def load(p):
    return json.load(open(p, encoding="utf-8-sig"))


def dump(p, doc):
    json.dump(doc, open(p, "w", encoding="utf-8"), ensure_ascii=False, indent=1)


P = SD / "issues_59.json"
d = load(P)
iss = d["issues"]
new_id = "R59-PREEXISTING-REDS-2"
if new_id not in [i["id"] for i in iss]:
    iss.append({
        "id": new_id, "severity": "major", "area": "回归测试卫生 · 既有红对拍基线",
        "claim": ("两条从未登记的既有红/阻塞（r59-seg3 收尾回归时新发现，非本次改动引入——"
                  "已用备份 d/gate/__init__.py.bak_r59f4 做 A/B 对拍，旧代码同样失败）："),
        "items_detail": [
            {"id": "verify_throttle_wiring.py", "state": "RED exit=1（新旧代码均失败）",
             "fact": ("旧码：L1 trim 49.5% / L3×1.0 84.15% / L3×0.5 42.08% 突破 40% 门；"
                      "新码（F4 修复后）：45.0% / 76.5% / 反例失效一条——F4 修复反而改善 7.65pp，"
                      "但测试整体仍红，疑似测试用当日实况池数据而非固定夹具，数据漂移导致判据失配。"
                      "近几轮无人跑过它，属静默既有红。")},
            {"id": "d/test_guard.py", "state": "BLOCKED exit=2（既有环境缺件）",
             "fact": "缺 data/_test/etf_daily_test.parquet 测试集（stderr GBK 乱码顺带记录）；与本次改动无关。"},
        ],
        "criterion": ("① verify_throttle_wiring：改成固定夹具数据（不随当日池漂移）且五条断言在新码下 "
                      "exit=0，同时保留「突破门必须红」的反例语义；② test_guard：补齐测试集或显式登记"
                      "长期 BLOCKED 的豁免理由。两者都须留 A/B 基线（本条 evidence 已带）。"),
        "status": "open", "created_in": "r59",
        "evidence": [
            "A/B 对拍：bak_r59f4(旧) exit=1（84.15%）vs 新 exit=1（76.5%）→ 非回归、系既有红",
            "d/test_guard.py exit=2 BLOCKED（缺 data/_test/etf_daily_test.parquet）",
        ],
        "note": "宪法 8：发现即立账。下轮优先排 verify_throttle_wiring 夹具化（风控接线守卫长期红比假绿更危险）。",
    })
    print("issues_59 +", new_id)
dump(P, d)

# result_59 追加回归结果 + 最终工时
R = SD / "result_59.json"
r = load(R)
r.setdefault("seg3_extra_verification", [])
r["seg3_extra_verification"].append([
    "verify_throttle_wiring.py：新 exit=1 / 旧(bak) exit=1 → A/B 判定既有红，立 R59-PREEXISTING-REDS-2",
    "d/test_guard.py exit=2 BLOCKED（缺测试集，既有）→ 同上立账",
    "test_rebalance_tol.py 10/10 PASS exit=0",
])
segs = r["elapsed_segments"]
seg3 = segs[-1]
t0 = datetime(2026, 12, 6, 21, 24, 42, tzinfo=TZ)
seg3["to"] = NOW
seg3["min"] = round((datetime.now(TZ) - t0).total_seconds() / 60.0, 1)
r["round_elapsed_min"] = round(sum(s["min"] for s in segs), 1)
r["round_elapsed_src"] = f"date 现取 {NOW} − 段3 起点 2026-12-06T21:24:42+08:00（段1+2 沿用已落账值）"
r["min_per_close"] = round(r["round_elapsed_min"] / max(len(r["closed"]), 1), 2)
r["updated_at"] = NOW
dump(R, r)
print("final stamp:", NOW, "elapsed=", r["round_elapsed_min"], "min_per_close=", r["min_per_close"])
