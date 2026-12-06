# -*- coding: utf-8 -*-
"""r59-seg3 落账：F4 闭环 + 失联清扫条目。只写 issues_59.json。"""
import json
from pathlib import Path

P = Path(__file__).resolve().parents[1] / "state" / "loop" / "issues_59.json"
d = json.load(open(P, encoding="utf-8-sig"))
iss = d["issues"]

for i in iss:
    if i["id"] == "R59-F4-POSTCAP-RATIO":
        i["status"] = "closed_by_dev"
        i["fixed_in"] = "r59-seg3"
        i["root_cause"] = (
            "post_cap 口径下总敞口门记账累计了乘 F 后的权重：每票 x0.9 后门看到敞口被腾空，"
            "放进下一只票（exposure_trim 0.085）把总敞口重新填满 → F=1.0 发 4 票 84839 元，"
            "F=0.9 发 5 票 83867 元，聚合比 0.9885，传导失效。现金预算=1.0 全程不约束，"
            "守卫旧注释「现金约束票会被补满」的解释被实测证伪。"
        )
        i["fix"] = (
            "d/gate/__init__.py：门记账改用乘 F 前权重（w_pre_f），门与 F=1.0 同包络不被放松，"
            "实际敞口只会更紧（0.9x target）；scripts/shadow_f_compare.py post_cap 分支同步修齐保口径零漂移。"
            "备份：d/gate/__init__.py.bak_r59f4、scripts/shadow_f_compare.py.bak_r59f4。"
        )
        i["evidence"] = [
            "修前复现：.venv/Scripts/python.exe scripts/check_f_apply_mode.py → 4 PASS / 1 FAIL（T4 ratio=0.9885）exit=1",
            "逐票归因：.venv/Scripts/python.exe scripts/_r59_f4_diag.py（F=1.0 4 票/84839；F=0.9 5 票/83867，第 5 票 exposure_trim）",
            "修后验证：.venv/Scripts/python.exe scripts/check_f_apply_mode.py → 5 PASS / 0 FAIL exit=0（T4 ratio=0.8991）",
            "回归：accept/check.py --all → 42 PASS / 0 FAIL exit=0（67.4s）；test_exposure_trim.py → 17/17 PASS",
            "对拍：shadow_f_compare.py --mode post_cap --levels 1.0,0.9 → 金额 -10.0%，名单不变",
        ]
        i["closed_at"] = "2026-12-06T21:42:00+08:00"
        break
else:
    raise SystemExit("F4 not found")

new_id = "LOST-ISSUES-SWEEP-175"
if new_id not in [i["id"] for i in iss]:
    iss.append({
        "id": new_id, "severity": "major", "area": "账本卫生",
        "claim": "check_lost_issues.py 实测失联 175 条（既不收口、也不在当轮 issues/consecutive_open/human_rulings），exit=1。含 r13-r31 旧编号、PKG-SHA 碎片、MC-*、UNFREEZE-*、NF*/FIX* doing 残留。",
        "evidence": ".venv/Scripts/python.exe scripts/check_lost_issues.py → 失联 175，exit=1（r59-seg3 实跑）",
        "criterion": "逐条二选一：真有活 → 进 issues+must_carry；不做了 → human_rulings 留痕销账。清零后 check_lost_issues exit=0。",
        "status": "open", "created_in": "r59",
        "note": "按检测器「二选一」要求登记专项；不与 G17 现有 must_carry 混算。",
    })

d["issues"] = iss
json.dump(d, open(P, "w", encoding="utf-8"), ensure_ascii=False, indent=1)
print("issues_59 updated: F4 closed_by_dev +", new_id, "| total", len(iss))
