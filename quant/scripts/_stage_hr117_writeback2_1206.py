# -*- coding: utf-8 -*-
"""_stage_hr117_writeback2_1206.py · HR-117 裁定回写 v2（时间戳脚本内现取，遵守 G13）。"""
import json
from datetime import datetime
from pathlib import Path

QUANT = Path(__file__).resolve().parents[1]
P = QUANT / "state" / "loop" / "human_rulings.json"
NOW = datetime.now().astimezone().isoformat(timespec="seconds")

d = json.loads(P.read_text(encoding="utf-8-sig"))
for r in d["rulings"]:
    if r["id"] == "HR-117":
        r["applied"] = True
        r["applied_by"] = "主Agent（WorkBuddy 会话 2026-12-06 落地并回写）"
        r["applied_at"] = NOW
        r["status"] = "done"
        r["updated_at"] = NOW
        r["status_note"] = ("2026-12-06 会话落地：config.yaml 两参改动 + effective_symbol_cap 唯一逻辑源 "
                            "+ M2 三道门 + 快照/探针对齐 + 台账同步；commit bc655b3（dev）。"
                            "端到端快照替换被常驻进程锁挡（limits_20261203.json WinError 5×3），"
                            "验收证据以单元级 level_effect 证明 + 下个交易日日更自动出真快照补齐。")
        r["evidence"] = {
            "at": NOW,
            "by": "主Agent",
            "measured": (
                "① config.yaml: chain.max_symbol_pos.default 0.50→0.40、chain.max_industry_pos.default 0.40→1.0"
                "（YAML 解析断言过）；② 单元级：level_effect(硬顶1.0,单票0.40,N=4) ladder_effective=true，"
                "四档敞口 100/85/65/50%=意图值，单票 0.25/0.2125/0.1625/0.1250；"
                "N=2 满仓派生 0.50→生效 0.40 截顶=True（老板点名场景）；旧配置对照复现病根 ladder_effective=false；"
                "③ effective_symbol_cap 唯一逻辑源 + M2 三道门（LIMIT_KEYS 含 chain.max_symbol_pos，缺项抛错）；"
                "④ 探针：p02 GREEN（台账 69 条不一致 0）、p17 GREEN（旧快照向后兼容）+ 控制组 4/4、"
                "p38 GREEN（basis 四档 11/9/49 错误 0）、gate selftest 44/45"
                "（G3.4 为 HEAD 基线同样红的陈年旧账：手算把 F 折进 s_final 与 f_apply_mode 现行口径不符，另行立账）；"
                "⑤ gen_params_doc.py 重跑 69 条覆盖；⑥ commit bc655b3 on dev"
            ),
            "repro": (
                ".venv/Scripts/python.exe -S scripts/_stage_hr117_uniteval_1206.py；"
                ".venv/Scripts/python.exe scripts/probes/p02_params_vs_source.py；"
                ".venv/Scripts/python.exe scripts/probes/p17_trade_channel.py；"
                "git -C quant log --oneline -2"
            ),
        }
json.dump(d, P.open("w", encoding="utf-8"), ensure_ascii=False, indent=2)
d2 = json.loads(P.read_text(encoding="utf-8-sig"))
h = next(x for x in d2["rulings"] if x["id"] == "HR-117")
print("HR-117:", h["applied"], h["status"], h["applied_at"], "| 未回写总数:",
      sum(1 for i in d2["rulings"] if not i.get("applied")))
