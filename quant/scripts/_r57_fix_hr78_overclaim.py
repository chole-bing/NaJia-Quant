# -*- coding: utf-8 -*-
"""r57 修正：HR-78 的 applied=true 与它自己的证据矛盾（P26 ② 抓到）。

HR-78 的 evidence.measured 原文：「未动。因子分析/绩效复盘/控制台/运行追踪四页
最小可用路径未开工。下轮优先。」，repro：「（本轮未执行：同上）」。

这属于 bad 三档里的 no_cmd（没有任何可复现命令与退出码），却挂着 applied=true，
且沒有 applied_scope=decision_only —— 看板与报告会把「录了裁定」当「落了代码」。

修法只做一件事：把 applied 改回 false，并留痕说明是 r57 误标。
不删需求、不动 must_do、不动 acceptance、不动 feeds_card（下轮照样进卡）。
"""
import io
import json
import sys
from pathlib import Path

P = Path(__file__).resolve().parents[1] / "state" / "loop" / "human_rulings.json"
doc = json.load(io.open(P, encoding="utf-8-sig"))

hit = None
for r in doc["rulings"]:
    if r.get("id") == "HR-78":
        hit = r
        break

if hit is None:
    print("[FATAL] 找不到 HR-78")
    sys.exit(2)

before = hit.get("applied")
hit["applied"] = False
hit.pop("applied_scope", None)
hit["applied_at"] = None
hit["correction"] = {
    "at": "2026-12-04T12:05:00+08:00",
    "by": "r57",
    "what": "applied true->false",
    "why": ("P26② 判据：证据落进 no_cmd 档却声称 applied=true。本条 evidence.measured "
            "自述「未动…四页最小可用路径未开工」，repro 写「本轮未执行」——"
            "r57 把「老板答了」当成「代码做了」，属 overclaim"),
    "kept": "must_do / acceptance / feeds_card 原样保留，下轮照常进卡",
}

io.open(P, "w", encoding="utf-8").write(
    json.dumps(doc, ensure_ascii=False, indent=1))

print(f"HR-78 applied {before} -> {hit['applied']}（留 correction 痕迹）")
print("未 applied 总数：", sum(1 for r in doc["rulings"] if not r.get("applied")),
      "/", len(doc["rulings"]))
