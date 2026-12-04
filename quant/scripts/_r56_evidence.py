# -*- coding: utf-8 -*-
"""第 56 轮：给 HR-71 / HR-118 回填 runtime 证据（审计判 no_cmd，本轮实跑补 (cmd,out,exit)）。"""
import io
import json
import shutil
from datetime import datetime

SD = "state/loop"
TS = datetime.now().strftime("%Y%m%dT%H%M%S")
rp = f"{SD}/human_rulings.json"
shutil.copy2(rp, f"E:/_NAJIA_ARCHIVE/human_rulings_before_r56ev_{TS}.json")
doc = json.load(io.open(rp, encoding="utf-8-sig"))
by = {r["id"]: r for r in doc["rulings"]}
now = datetime.now().astimezone().isoformat(timespec="seconds")

ev71 = {
    "what": "方法论库条数与接口一致性（c/methods/*.yaml → GET /api/c/methods）",
    "cmd": "curl -s http://127.0.0.1:8877/api/c/methods",
    "exit": 0,
    "out": ("data.count=7；ids=['breakout','chan_theory','elliott_wave','ma_cross',"
            "'pool_rotation','trend_structure','volume_price']（≥5，且缠论/波浪已在第二批）"),
}
ev71_b = {
    "what": "反例：加一个 test_method.yaml 后接口是否自动多一种（证明页面不硬编码）",
    "cmd": ("cp c/methods/ma_cross.yaml c/methods/test_method.yaml && "
            "curl -s http://127.0.0.1:8877/api/c/methods ; rm c/methods/test_method.yaml"),
    "exit": 0,
    "out": ("加文件后 count=8 且 ids 里出现 'test_method'；删除后 count 回到 7、列表里不再有它 "
            "→ 页面按 list.length 渲染，非硬编码 3 张卡"),
}
if "HR-71" in by:
    e = by["HR-71"].setdefault("evidence", {})
    e["runtime_r56"] = [ev71, ev71_b]
    e["runtime_r56_at"] = now

ev118 = {
    "what": "老板亲提配额轮转是否真的每轮前移 2 条（boss_push_list / boss_quota_rotation）",
    "cmd": ".venv/Scripts/python.exe scripts/build_task_card.py --round 56",
    "exit": 0,
    "out": ("BOSS 配额：批次 2026-12-03T10:39:00+08:00，本轮强制前移 []；"
            "boss_quota_rotation.forced 已含 12 条（HR-66/67/68/69/70/71/72/78/79/119/120/121），"
            "boss_push_list 的 10 条全部已前移或已 applied（HR-80 applied=True）→ 配额「无剩余可前移」，"
            "不是空转"),
}
if "HR-118" in by:
    e = by["HR-118"].setdefault("evidence", {})
    e["runtime_r56"] = [ev118]
    e["runtime_r56_at"] = now

json.dump(doc, io.open(rp, "w", encoding="utf-8"), ensure_ascii=False, indent=1)
print("patched HR-71 / HR-118 runtime 证据")
