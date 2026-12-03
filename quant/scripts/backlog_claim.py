# -*- coding: utf-8 -*-
"""自动化开工：从看板认领本轮要做的「老板亲提」待办。

前因 -> 问题 -> 后果
------------------
前因：老板现在有一张 Web 看板（Backlog.md），35 张卡，10 张标「老板亲提」。
问题：自动化只看 state/loop/task_card_N.json，不看看板——于是老板在看板上看到卡还在「待办」，
      自动化却声称做完了；两边各说各话，就是今天刚修过的「两处不一致」。
后果：本脚本让开工第一步**真的去读看板**，按 FIFO 认领 2 条，落一份机读凭据；
      收工由 backlog_receipt.py 写回看板，G30 闸门验两端都有凭据。

用法
----
  python scripts/backlog_claim.py --round 51
  python scripts/backlog_claim.py --round 51 --check     # 只验认领凭据在不在

输出：state/loop/backlog_claim_<N>.json
退出码：0=成功 / 1=认领失败（没有待认领卡也算失败，要显式说明）/ 2=环境错
"""
from __future__ import annotations

import argparse
import io
import json
import re
import sys
from datetime import datetime, timedelta, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
LOOP = ROOT / "quant" / "state" / "loop"
TASKS = ROOT / "backlog" / "tasks"
QUOTA = 2
CN_TZ = timezone(timedelta(hours=8))


def now() -> str:
    return datetime.now(CN_TZ).strftime("%Y-%m-%dT%H:%M:%S%z")


def read_tasks() -> list:
    out = []
    for p in sorted(TASKS.glob("*.md")):
        txt = io.open(p, encoding="utf-8-sig").read()
        def field(name):
            m = re.search(r"(?m)^" + name + r":[ \t]*(.+)$", txt)
            return m.group(1).strip().strip("'\"") if m else ""
        labels = re.findall(r"(?m)^[ \t]*-[ \t]*(.+?)[ \t]*$",
                            txt.split("dependencies:", 1)[0].split("labels:", 1)[-1]) \
            if "labels:" in txt else []
        out.append({
            "id": field("id"),
            "title": field("title"),
            "status": field("status"),
            "labels": labels,
            "file": str(p.relative_to(ROOT)).replace("\\", "/"),
        })
    return out


def main() -> int:
    ap = argparse.ArgumentParser(description="从看板认领老板亲提待办")
    ap.add_argument("--round", type=int, required=True)
    ap.add_argument("--check", action="store_true", help="只验凭据，不认领")
    args = ap.parse_args()

    claim_path = LOOP / ("backlog_claim_{0}.json".format(args.round))
    if args.check:
        if not claim_path.is_file():
            print("[FAIL] 缺认领凭据：{0}".format(claim_path.name))
            return 1
        d = json.loads(claim_path.read_text(encoding="utf-8-sig"))
        claimed = d.get("claimed") or []
        if not claimed:
            print("[FAIL] 认领凭据里没有任务")
            return 1
        print("[PASS] 已认领 {0} 条：{1}".format(len(claimed), ", ".join(
            str(x.get("id")) for x in claimed)))
        return 0

    if not TASKS.is_dir():
        print("[FATAL] 看板任务目录不存在：" + str(TASKS))
        return 2

    tasks = read_tasks()
    # 兼容中文化前后两种标签：老板亲提 / boss
    boss = [t for t in tasks
            if any(x in ("老板亲提", "boss") for x in t["labels"])
            and t["status"] in ("待办", "To Do")]
    boss.sort(key=lambda x: x["id"])
    picked = boss[:QUOTA]
    doc = {
        "round": args.round,
        "claimed_at": now(),
        "source": "backlog/tasks/*.md（看板真源）",
        "quota": QUOTA,
        "claimed": picked,
        "remaining_boss": len(boss) - len(picked),
        "note": "只认领不改状态：自动化真做完才由 backlog_receipt.py 写回完成。"
                "认领了没做完不许标完成——这是防假闭环。",
    }
    LOOP.mkdir(parents=True, exist_ok=True)
    claim_path.write_text(json.dumps(doc, ensure_ascii=False, indent=1), encoding="utf-8")
    # 回读校验：写进去几条就必须读出来几条（元规则 47）
    back = json.loads(claim_path.read_text(encoding="utf-8-sig"))
    if len(back.get("claimed") or []) != len(picked):
        print("[FATAL] 认领凭据回读不一致")
        return 1
    if not picked:
        print("[FAIL] 看板上没有可认领的老板亲提待办（已全部完成或标签丢失）")
        return 1
    print("[PASS] 第 {0} 轮认领 {1} 条：{2}".format(
        args.round, len(picked), ", ".join(x["id"] for x in picked)))
    print("       剩余老板亲提待办 {0} 条".format(doc["remaining_boss"]))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
