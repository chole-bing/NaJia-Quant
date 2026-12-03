#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""r50 收尾：更新 issues_50.json（闭环 3 条、新增 2 条、其余保持稳定 id）。

为什么要脚本：issues 的 id 必须跨轮稳定。上一轮的教训（r15）是每轮给旧条目换新编号，
`consecutive_open` 每轮归 1，跨轮熔断结构上永远达不到。所以本轮只改 status 与新增，
**旧 id 一个都不重编号**。
"""
from __future__ import annotations

import json
from datetime import datetime, timezone, timedelta
from pathlib import Path

SD = Path(__file__).resolve().parents[1] / "state" / "loop"
P = SD / "issues_50.json"
TZ = timezone(timedelta(hours=8))
NOW = datetime.now(TZ).isoformat(timespec="seconds")

CLOSE = {
    "R50-01": {
        "observed": "审计定性完成：69 条 applied=true 用统一口径（applied_evidence_lib）复核得 "
                    "runtime 3 / narrative 21 / weak 37 / empty 8——原『54 条缺证据』是检查器只认一种"
                    "存放形态造成的假红。随后逐条真跑 69 条命令：reproduced 21 / 不具证伪力 10 / "
                    "不一致 3 / 超时 2 / 保守跳过 10 / 无可跑命令 23。台账分档现为 runtime 24 / "
                    "narrative 12 / weak 27 / empty 6，21 条实测证据已回填（含真实 exit + 输出头 + rerun_at）。",
        "evidence": "scripts/verify_applied_runtime.py --write --backfill → reprouced 21、回填 21 条、"
                    "回读 runtime=24；scripts/selftest_applied_evidence.py 20/20 PASS；"
                    "state/loop/applied_runtime_50.json（69 条逐条判定）",
        "residual": "23 条没有任何可执行命令（HR-64/65/73/96-98/102/106-110/114-116 等）+ 3 条命令跑不通"
                    "（HR-41 缺 import json、HR-43 审计本身红、HR-77 依赖本地服务）——已拆到 R50-05",
        "close_note": "闭环的是「不知道缺口在哪」这件事，不是「缺口已补齐」。残余已单列 R50-05，"
                      "不许把审计完成当成补证据完成。",
    },
    "R49-09": {
        "observed": "实迁完成：87 行外机绝对路径 → 0 行；86 个结果目录真搬进 c/w4/_ledger/artifacts/"
                    "（20 MB）；4 行按事实标注（1 行原目录已丢失标 [PATH-VOID]，3 行 exit=1 本无结果目录）。"
                    "check_result_paths.py 由 exit=1 转 exit=0。",
        "evidence": "python scripts/migrate_run_artifacts.py --apply → 复制 86 / 改写 86 / 回读不可解析 0 → PASS；"
                    "python scripts/check_result_paths.py → 绝对路径 0 行、镜像命中 86、解析不到 0 → PASS；"
                    "python scripts/selftest_result_paths_void.py → 7/7 PASS",
        "close_note": "此前只出清单未搬数据，本轮真搬；AppData 原件保留作冷备份，未删。",
    },
}

ADD = [
    {
        "id": "R50-05",
        "severity": "major",
        "area": "state/loop/human_rulings.json（销账证据）",
        "claim": "23 条 applied=true 的裁定抽不出任何可执行命令，另有 3 条命令原样跑不通——"
                 "这批销账目前只有人的描述，没有机器能复算的东西",
        "evidence": "state/loop/applied_runtime_50.json 中 verdict ∈ {no-cmd, mismatch} 的 26 条："
                    "no-cmd 23（HR-64/65/73/96/97/98/102/106/107/108/109/110/114/115/116 等）、"
                    "mismatch 3（HR-41/43/77）",
        "criterion": "每条要么补一条『跑得出非零信息』的命令并用 verify_applied_runtime.py 复跑为 reproduced；"
                     "要么把 applied 改回 false 并写清是没做还是没证据",
        "repro": "python scripts/verify_applied_runtime.py --timeout 60",
        "expected": "no-cmd=0 且 mismatch=0",
        "observed": "no-cmd=23、mismatch=3",
        "fix_hint": "HR-41 是命令少写 `import json`（补上即能跑）；HR-43 是审计脚本自身红；"
                    "HR-77 依赖 127.0.0.1 本地服务。其余 20 条当时就没记命令，只能回滚 applied=false。",
        "ask": "无岔路口（逐条处置由开发方定，但『补不出证据就改 false』不许含糊）",
        "escalate": "L1",
        "escalate_why": "",
        "queue_item": "T2",
        "status": "open",
    },
    {
        "id": "R50-06",
        "severity": "minor",
        "area": "state/loop/human_rulings.json（字段完整性）",
        "claim": "audit_human_rulings.py --check 仍有 75 条历史字段违规：C1 applied_by 为空 27、"
                 "C4 未闭环 status 不在枚举 27、C3 抽不出证据 18、C2 updated_at 早于 applied_at 3",
        "evidence": "python scripts/audit_human_rulings.py --check → exit=1，75 条",
        "criterion": "四类各自归零；C1/C4 是字段补全，C3 与 R50-05 同源",
        "repro": "python scripts/audit_human_rulings.py --check",
        "expected": "0 条违规",
        "observed": "75 条（C1×27 / C4×27 / C3×18 / C2×3）",
        "fix_hint": "C3 与 R50-05 合并处理；C1 补 applied_by 要写真实执行方，不许填占位串；"
                    "C4 需要逐条确认那些 applied=false 的裁定到底处于 done/partial/not_done 哪一档",
        "ask": "无岔路口",
        "escalate": "L1",
        "escalate_why": "",
        "queue_item": "T3",
        "status": "open",
    },
]


def main() -> int:
    doc = json.loads(P.read_text(encoding="utf-8-sig"))
    issues = doc["issues"] if isinstance(doc, dict) else doc
    idx = {i["id"]: i for i in issues}

    for iid, patch in CLOSE.items():
        it = idx.get(iid)
        if it is None:
            print(f"[WARN] {iid} 不存在，跳过")
            continue
        it.update(patch)
        it["status"] = "closed"
        it["closed_at"] = NOW
        print(f"[close] {iid}")

    for new in ADD:
        if new["id"] in idx:
            print(f"[skip] {new['id']} 已存在")
            continue
        new["opened_at"] = NOW
        issues.append(new)
        idx[new["id"]] = new
        print(f"[add] {new['id']}")

    if isinstance(doc, dict):
        doc["updated_at"] = NOW
    P.write_text(json.dumps(doc, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    op = [i["id"] for i in issues if i.get("status") != "closed"]
    print(f"总 {len(issues)} 条｜open {len(op)}｜closed {len(issues) - len(op)}")
    print("open ids:", op)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
