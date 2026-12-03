#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""r50 第三批证据：回测路径实迁 + 裁定审计 C3 统一口径。"""
from __future__ import annotations

import json
from pathlib import Path

EV = Path(__file__).resolve().parents[1] / "state" / "loop" / "evidence_r50.json"

NEW = {
    "RUN-PATHS-MIGRATED": {
        "what": "回测台账 87 行外机绝对路径全部改成仓库内相对路径，86 个结果目录真搬进 c/w4/_ledger/artifacts/（20 MB），4 行按事实标注失效",
        "why": "R49-09 之前只出了「迁移清单」，一行没搬。老板正要把项目迁到另一台电脑，"
               "而 runs.csv 里每行 result_dir 都是 `C:\\Users\\14997\\AppData\\Local\\khQuant\\...`——"
               "换机后整本台账全部解析不到，历史回测结果等于没了。清单不是搬迁。",
        "positive": {
            "cmd": "python scripts/migrate_run_artifacts.py --apply && python scripts/check_result_paths.py",
            "exit": 0,
            "out": "复制 86 个目录｜改写 86 行｜回读不可解析 0 条｜RESULT=PASS；"
                   "检查器：台账 90 行 / 绝对路径 0 行 / 仓库镜像命中 86 行 / 解析不到 0 行 / "
                   "已标注失效 4 行 → RESULT=PASS：无外机绝对路径（改前：绝对路径 87 行、解析不到 4 行、exit=1）",
        },
        "counterexample": {
            "cmd": "python scripts/selftest_result_paths_void.py",
            "exit": 0,
            "out": "7/7 PASS｜2 exit=0 的空路径未标注 → 必须 exit=1 且点名 R2；"
                   "5 未标注的失效绝对路径 → 必须 exit=1；4 已标注 [PATH-VOID] → exit=0 且单列计数。"
                   "证明「标注失效」没有被写成「一律放过」",
        },
        "artifact": "scripts/migrate_run_artifacts.py（新建，dry-run 默认 + 备份 + 复制失败整体回滚）；"
                    "c/w4/_ledger/artifacts/（86 目录 20 MB）；c/w4/_ledger/runs.csv（86 行路径改写）；"
                    "scripts/check_result_paths.py（新增 PATH-VOID 口径）",
    },
    "AUDIT-C3-UNIFY": {
        "what": "audit_human_rulings.py 的 C3 改用 applied_evidence_lib；并把「真表不绿就不跑控制组」改成「挑一条干净行当种子 + 加负控制」",
        "why": "这是同一类病的第三处：C3 只认 `evidence` 列表，于是把 evidence_r38/partial_evidence/"
               "自由嵌套 dict 里的证据全判成「不是非空列表」，单这一条就贡献 18 条假红。"
               "更要命的是它的 --selftest 开头写着「真表本身就红，先修表再跑控制组」——"
               "真表有 75 条历史违规，意味着**这个控制组从来没运行过一次**。"
               "「0 条违规」于是既可能是表干净，也可能是检查器没在查，两者无法区分。",
        "positive": {
            "cmd": "python scripts/audit_human_rulings.py --selftest",
            "exit": 0,
            "out": "真表状态 exit=1（另行报告，不绑架控制组）｜缺 applied_by → RED 命中 1 条｜"
                   "applied=true 无 evidence → RED 命中 1 条｜status 空 → RED 命中 1 条｜"
                   "updated_at 过期 → RED 命中 1 条｜负控制·改无关字段 → GREEN 命中 0 条｜"
                   "种子行 HR-01（真表里本来就干净的行）",
        },
        "counterexample": {
            "cmd": "python scripts/audit_human_rulings.py --check（改前 / 改后同一份台账）",
            "exit": 1,
            "out": "改前 C3 报 18 条「evidence 不是非空列表」（全是 evidence_r38 / 嵌套 dict 的真证据）；"
                   "改后 C3 报表口径变成逐条点名 `evidence:measured 无 cmd`，"
                   "剩下 18 条是真的没有命令。真表仍有 75 条历史违规（C1×27 / C4×27 / C3×18 / C2×3），"
                   "本轮不掩盖、留作下一轮整批处理",
        },
        "artifact": "scripts/audit_human_rulings.py（C3 改用库；控制组改为种子行 + 负控制）",
    },
}


def main() -> int:
    doc = json.loads(EV.read_text(encoding="utf-8-sig"))
    for k, v in NEW.items():
        if k in doc["items"]:
            print(f"[skip] {k}")
            continue
        doc["items"][k] = v
        doc["header"]["closed"].append(k)
        print(f"[add] {k}")
    EV.write_text(json.dumps(doc, ensure_ascii=False, indent=2), encoding="utf-8")
    print(f"closed={len(doc['header']['closed'])} items={len(doc['items'])}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
