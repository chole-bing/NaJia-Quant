# -*- coding: utf-8 -*-
"""把 R49-09 的真实成因写清（原 claim 只写了「M1 验收红」，不够定位）。"""
import io
import json
from pathlib import Path

P = Path(__file__).resolve().parent.parent / "state" / "loop" / "issues_49.json"
CLAIM = ("M1 验收红：c/w4/_ledger/runs.csv 里的回测结果路径指向 "
         r"C:\Users\14997\AppData\Local\khQuant\backtest_results\..." + "，"
         "而不是项目数据根 E:/Quant/khQuant。属「数据根两套」——"
         "与 r49 早先那次 kh 路径误判同源（当时我误以为 kh 不存在）。")
OBS = ("exit=1；日志逐行列出 AppData 路径的 run 记录；"
       "末尾 [FAIL] gate_report 覆盖: 70/70 (resolved=70, ghost=0) 之后仍判 FAIL"
       "（这条本身自相矛盾：覆盖 70/70 却判 FAIL，判据需要复核）")
FIX = ("① 改 khQuant 输出根指向 E:/Quant/khQuant（配置层）；"
       "② 或迁移历史 runs.csv 的路径字段；"
       "③ 复核 gate_report 那条 FAIL 的判据是否与 70/70 自相矛盾")

d = json.load(io.open(P, encoding="utf-8-sig"))
hit = 0
for it in d["issues"]:
    if it.get("id") == "R49-09":
        it["claim"] = CLAIM
        it["observed"] = OBS
        it["fix_hint"] = FIX
        hit += 1
json.dump(d, io.open(P, "w", encoding="utf-8", newline="\n"), ensure_ascii=False, indent=1)
print("[OK] R49-09 已更新 %d 条" % hit)
