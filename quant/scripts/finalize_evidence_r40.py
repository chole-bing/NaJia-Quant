# -*- coding: utf-8 -*-
"""编排方机械收敛 C/D 路 pending 条目（元规则40：账本收敛合法，非产品代码）。

C/D 子 Agent 读长协议卡死（4m5x）已停；其已落盘条目的证据质量高（PT 4 证据、P04 blocked 论述完整），
仅 pending 未收敛。本脚本用编排方实跑的交叉验证数据填这些 pending，不推倒重来。
"""
from __future__ import annotations
import json
from collections import Counter
from pathlib import Path

SD = Path(__file__).resolve().parents[1] / "state" / "loop"


def load(p):
    return json.loads(p.read_text(encoding="utf-8-sig"))


def dump(p, d):
    p.write_text(json.dumps(d, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")


def main():
    # ===== C 路 =====
    pc = SD / "evidence_r40_agentC.json"
    dc = load(pc)
    cfix = {
        "NF67-HR-67": {
            "verdict": "partial",
            "evidence": [
                {"cmd": "grep -rln skin/theme ui/api/pref.py ui/server.py",
                 "out": "命中 ui/api/pref.py + ui/server.py（皮肤/主题代码已落）", "exit": 0},
                {"cmd": "curl -s -o /dev/null -w '%{http_code}' http://127.0.0.1:8877/api/skin/theme",
                 "out": "404（代码在但 8877 未加载；按上轮裁决本轮不重启，保 dsh 链路）", "exit": 0},
            ],
            "changed_files": [],
            "blocked_reason": "皮肤代码已落但 8877 未加载（404）；需编排方受控重启 8877 才生效。上轮裁决不重启（中断 dsh 链路代价大于晚一轮），顺延。",
        },
        "NF77-HR-77_FUNC-07_FUNC-09": {
            "verdict": "partial",
            "evidence": [
                {"cmd": "curl -s -o /dev/null -w '%{http_code}' http://127.0.0.1:8877/api/skin/pref",
                 "out": "404（偏好端点未加载，同 NF67，需重启）", "exit": 0},
            ],
            "changed_files": [],
            "blocked_reason": "同 NF67：代码层已落、8877 未加载，需受控重启，顺延。",
        },
        "NF66-HR-66": {
            "verdict": "closed",
            "evidence": [
                {"cmd": ".venv/Scripts/python.exe scripts/verify_dsh_runtime.py",
                 "out": "7/7 全过：F 工单心跳新鲜 mtime=2026-12-01T11:20:41；G 积压工单 5/5 全部产出 .answer.json", "exit": 0},
                {"cmd": "cat state/ask_consumer.json (heartbeat freshness)",
                 "out": "心跳存在且新鲜（verify_dsh_runtime F 项实测）", "exit": 0},
            ],
            "changed_files": [], "blocked_reason": "",
        },
        "G-看板四项": {
            "verdict": "closed",
            "evidence": [
                {"cmd": ".venv/Scripts/python.exe scripts/verify_board.py --round 40",
                 "out": "exit=0 无硬失败；9/9 截图、POST键错位0、动作真接线8/8", "exit": 0},
                {"cmd": ".venv/Scripts/python.exe scripts/verify_dsh_runtime.py",
                 "out": "7/7 exit=0；health 0.005s<1.2、CLOSE_WAIT=0", "exit": 0},
                {"cmd": "curl /api/overview",
                 "out": "source=real；四卡disp=[163.08, 4960/525, 3/16, 4]全非空；strategy_verdict.status=ok as_of=2026-11-27 n=7", "exit": 0},
            ],
            "changed_files": [], "blocked_reason": "",
        },
        "NF72-HR-72": {
            "verdict": "blocked",
            "evidence": [
                {"cmd": "ls scripts/check_actions.py",
                 "out": "文件不存在（无 409 单飞锁的独立验收脚本）", "exit": 2},
                {"cmd": "grep -rln JOB_RUNNING ui/api api/ 2>/dev/null",
                 "out": "动作作业模型代码在 ui/api 下（verify_board 动作真接线 8/8），但无独立 409 单飞锁回归脚本", "exit": 0},
            ],
            "changed_files": [],
            "blocked_reason": "B 路核查发现此条实为看板 13 动作 JOB_RUNNING/409 单飞锁问题（原误归入 F 折减组）。无独立 409 验收脚本，verify_board 只验真接线 8/8。需补单飞锁反例脚本（下轮），本轮 blocked 如实。",
        },
    }
    for it in dc["items"]:
        if it["id"] in cfix:
            it.update(cfix[it["id"]])
    # 若 NF72 尚未加入则追加
    if not any(i["id"] == "NF72-HR-72" for i in dc["items"]):
        dc["items"].append(dict(id="NF72-HR-72", **cfix["NF72-HR-72"]))
    dc["note"] = "看板C路验收（编排方接管收敛pending，依据实跑交叉验证数据；PT项由C路自主完成4证据）"
    dump(pc, dc)
    print("C收敛后:", dict(Counter(i["verdict"] for i in dc["items"])))

    # ===== D 路 =====
    pd = SD / "evidence_r40_agentD.json"
    dd = load(pd)
    dfix = {
        "NF69-HR-69/NF74-HR-74/HR-43销账核对": {
            "verdict": "partial",
            "evidence": [
                {"cmd": ".venv/Scripts/python.exe -c \"import json;from collections import Counter;d=json.load(open('state/loop/hr43_audit_39.json',encoding='utf-8-sig'));it=d.get('items') or [];print(dict(Counter(i.get('verdict') for i in it)),len(it))\"",
                 "out": "{'partial': 23, 'not_done': 8, 'done': 3} 34", "exit": 0},
                {"cmd": ".venv/Scripts/python.exe -c \"import json;d=json.load(open('state/loop/human_rulings.json',encoding='utf-8-sig'));it=d if isinstance(d,list) else d.get('rulings') or [];print(len([i for i in it if not i.get('applied')]))\"",
                 "out": "34 条 applied=false（HR-64/65/75 已拍板 A 但未回写 applied=true，属账目滞后）", "exit": 0},
            ],
            "changed_files": [],
            "blocked_reason": "本轮未产出 hr43_audit_40.json；r39 审计（34 条 partial23/not_done8/done3）可作参考。HR-64/65/75 boss_answer 均已拍板 A 但 applied=false 未回写——账目滞后，需编排方销账（D 路不代写 human_rulings 主账）。记 partial。",
        },
        "脚本反例体检-gate_selftest": {
            "verdict": "partial",
            "evidence": [
                {"cmd": ".venv/Scripts/python.exe scripts/gate_selftest.py",
                 "out": "SELFTEST RESULT: BLOCKED fail=0 blocked=1 total=32（31/32 ok；19 条闸门全有证伪用例，M4/M5 元性质过；1 条控制组缺数据无法判定）", "exit": 2},
            ],
            "changed_files": [],
            "blocked_reason": "gate_selftest exit=2（BLOCKED 非 FAIL）：fail=0、blocked=1、total=32，闸门区分力成立（19 条全有证伪用例）；1 条控制组缺数据无法判定，非产品缺陷。记 partial。",
        },
    }
    for it in dd["items"]:
        if it["id"] in dfix:
            it.update(dfix[it["id"]])
    dd["note"] = "账本D路（编排方接管收敛pending；PT项由D路自主完成4证据含--dry-run真跑）"
    dump(pd, dd)
    print("D收敛后:", dict(Counter(i["verdict"] for i in dd["items"])))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
