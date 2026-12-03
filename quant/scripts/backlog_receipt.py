# -*- coding: utf-8 -*-
"""自动化收工：把执行回执写回看板卡片，并联动 human_rulings.applied。

前因 -> 问题 -> 后果
------------------
前因：老板要「执行后的回执到看板上」，以前只有 result_N.json，老板在看板上看不到。
问题：只写 result 会造成「机器说做完、看板说没做」；只改看板不写裁定会造成「看板说做完、闸门说没做」。
后果：本脚本两端一起写——① 用 backlog CLI 给卡片加执行回执 notes + 状态；
      ② 给 human_rulings.json 对应裁定写 applied=true + evidence；
      ③ 落一份机读凭据 backlog_receipt_<N>.json 供 G30 闸门验。

用法
----
  python scripts/backlog_receipt.py --round 51 --task TASK-1 --hr HR-66 \
      --cmd ".venv/Scripts/python.exe scripts/x.py" --out "PASS 3/3" --status 已完成
  python scripts/backlog_receipt.py --round 51 --check

退出码：0=成功 / 1=回执不完整 / 2=环境错
"""
from __future__ import annotations

import argparse
import io
import json
import re
import shutil
import subprocess
import sys
from datetime import datetime, timedelta, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
LOOP = ROOT / "quant" / "state" / "loop"
CN_TZ = timezone(timedelta(hours=8))


def now() -> str:
    return datetime.now(CN_TZ).strftime("%Y-%m-%dT%H:%M:%S%z")


def write_human_ruling(hr_id: str, round_n: int, cmd: str, out: str) -> bool:
    p = LOOP / "human_rulings.json"
    if not hr_id or not p.is_file():
        return False
    d = json.loads(p.read_text(encoding="utf-8-sig"))
    rows = d.get("rulings", []) if isinstance(d, dict) else d
    hit = None
    for r in rows:
        if str(r.get("id", "")) == hr_id:
            hit = r
            break
    if hit is None:
        return False
    ts = now()
    hit["applied"] = True
    hit["applied_by"] = "自动化 r{0}".format(round_n)
    hit["applied_at"] = ts
    hit["updated_at"] = ts
    hit["evidence"] = {
        "at": ts, "by": "自动化 r{0}".format(round_n),
        "measured": out[:500],
        "repro": cmd[:500],
    }
    p.write_text(json.dumps(d, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
    return True


def main() -> int:
    ap = argparse.ArgumentParser(description="执行回执写回看板")
    ap.add_argument("--round", type=int, required=True)
    ap.add_argument("--task", help="看板任务号，如 TASK-1")
    ap.add_argument("--hr", help="对应裁定号，如 HR-66")
    ap.add_argument("--cmd", help="复现命令")
    ap.add_argument("--out", help="命令输出摘要")
    ap.add_argument("--status", default="已完成", help="中文状态：待办/进行中/已完成")
    ap.add_argument("--check", action="store_true", help="只验凭据")
    args = ap.parse_args()

    receipt_path = LOOP / ("backlog_receipt_{0}.json".format(args.round))
    if args.check:
        if not receipt_path.is_file():
            print("[FAIL] 缺回执凭据：{0}".format(receipt_path.name))
            return 1
        d = json.loads(receipt_path.read_text(encoding="utf-8-sig"))
        items = d.get("receipts") or []
        # 必须：有回执 + 每条都有命令和输出（不能只有一句「已做完」）
        bad = [x for x in items if not x.get("cmd") or not x.get("out")]
        if not items or bad:
            print("[FAIL] 回执缺命令或输出：{0} 条".format(len(bad)))
            return 1
        print("[PASS] 回执 {0} 条，均带命令+输出".format(len(items)))
        return 0

    if not all([args.task, args.hr, args.cmd, args.out]):
        print("[FATAL] 四项必填：--task --hr --cmd --out（不许只写『已做完』）")
        return 2

    exe = shutil.which("backlog") or shutil.which("backlog.cmd")
    if not exe:
        print("[FATAL] 找不到 backlog CLI")
        return 2

    ts = now()
    # 实测 v1.57.4：--notes 里的换行会被 CLI 截断，只留第一行（命令与输出全丢）。
    # 因此改成单行结构化文本，用 " ｜ " 分隔；保证老板点开卡片能看见完整回执。
    note = ("[执行回执 r{0} · {1}] ｜ 命令：{2} ｜ 输出：{3} ｜ 时间：{4}"
            .format(args.round, args.hr, args.cmd, args.out[:500], ts))
    r = subprocess.run([exe, "task", "edit", args.task,
                        "--notes", note, "-s", args.status],
                       cwd=str(ROOT), capture_output=True, text=True)
    if r.returncode != 0:
        print("[FATAL] 看板回执失败：{0}{1}".format(r.stdout[-300:], r.stderr[-300:]))
        return 1

    ruled = write_human_ruling(args.hr, args.round, args.cmd, args.out)
    if not ruled:
        print("[WARN] 裁定 {0} 未在 human_rulings.json 找到，看板已写但裁定册未联动"
              .format(args.hr))

    item = {"task": args.task, "hr": args.hr, "cmd": args.cmd, "out": args.out[:800],
            "status": args.status, "at": ts, "ruling_updated": ruled}
    items = []
    if receipt_path.is_file():
        try:
            items = json.loads(receipt_path.read_text(encoding="utf-8-sig")).get("receipts") or []
        except Exception:
            items = []
    items = [x for x in items if str(x.get("task")) != args.task]
    items.append(item)
    receipt_path.write_text(json.dumps(
        {"round": args.round, "receipts": items, "updated_at": ts},
        ensure_ascii=False, indent=1), encoding="utf-8")

    back = json.loads(receipt_path.read_text(encoding="utf-8-sig"))
    if not any(x.get("task") == args.task and x.get("cmd") == args.cmd
               for x in back.get("receipts", [])):
        print("[FATAL] 回执凭据回读不一致")
        return 1
    print("[PASS] 回执已写回看板 {0}（状态={1}），裁定册联动={2}"
          .format(args.task, args.status, ruled))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
