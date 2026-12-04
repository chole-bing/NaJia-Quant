# -*- coding: utf-8 -*-
"""重建 baseline.selftest：让「399/399」这种数字可复现（R50-08）。

问题（2026-12-04 r57 实测）
--------------------------
`state/loop/baseline.json` 的 selftest 段原文只有三个数：

    {"total": 399, "pass": 399, "failed": []}

没有命令、没有生成时间、没有分组明细。G07 只验 `pass + len(failed) == total`
—— **399 = 399 + 0 自洽，于是永远绿**。而 r57 当场真跑
`python -m _selftest_all` 得到的是 **288/288**，差 111 项。

自洽但不真实，是宪法第 4 条「账本自洽 ≠ 产品可用」的原样复现：
数字内部对得上，与事实对不上，而没有任何闸门在查「这个数是从哪来的」。

本脚本做三件事
--------------
1. 真跑 `python -m _selftest_all`，解析每组 `PASS/FAIL n/n` 与末尾 `合计 N/N`；
2. 交叉校验：分组求和 == 合计（不等就拒绝写盘，不许把一个自相矛盾的数写进 baseline）；
3. 把 cmd / generated_at / groups / exit_code 一并写回，让下一个接手的人能原样重跑。

用法
----
    python scripts/refresh_baseline_selftest.py            # dry-run，只打印
    python scripts/refresh_baseline_selftest.py --write    # 写回 baseline.json
"""
from __future__ import annotations

import argparse
import io
import json
import re
import shutil
import subprocess
import sys
from datetime import datetime
from pathlib import Path

QUANT = Path(__file__).resolve().parents[1]
BASELINE = QUANT / "state" / "loop" / "baseline.json"
CMD = [sys.executable, "-m", "_selftest_all"]

GROUP_RE = re.compile(r"^(?P<name>.+?)\s{2,}(?P<verdict>PASS|FAIL)\s+(?P<ok>\d+)/(?P<tot>\d+)")
TOTAL_RE = re.compile(r"合[计計]\s*(?P<ok>\d+)/(?P<tot>\d+)")


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--write", action="store_true")
    ap.add_argument("--timeout", type=int, default=600)
    args = ap.parse_args()

    if not BASELINE.is_file():
        print(f"[FATAL] 缺 {BASELINE}")
        return 2

    print(f"跑：{' '.join(CMD)}  (cwd={QUANT})")
    cp = subprocess.run(CMD, cwd=str(QUANT), capture_output=True, text=True,
                        encoding="utf-8", errors="replace", timeout=args.timeout)
    out = (cp.stdout or "") + (cp.stderr or "")
    groups = []
    for line in out.splitlines():
        m = GROUP_RE.match(line.strip())
        if m:
            groups.append({
                "name": m.group("name").strip(),
                "verdict": m.group("verdict"),
                "pass": int(m.group("ok")),
                "total": int(m.group("tot")),
            })
    tm = TOTAL_RE.search(out)
    if not groups or not tm:
        print("[FATAL] 解析不出分组或合计行 → 拒绝写盘（不许猜一个数）")
        print(out[-800:])
        return 2

    ok_sum = sum(g["pass"] for g in groups)
    tot_sum = sum(g["total"] for g in groups)
    rep_ok, rep_tot = int(tm.group("ok")), int(tm.group("tot"))
    if (ok_sum, tot_sum) != (rep_ok, rep_tot):
        print(f"[FATAL] 分组求和 {ok_sum}/{tot_sum} ≠ 合计行 {rep_ok}/{rep_tot}"
              f" → 自相矛盾，拒绝写盘")
        return 2
    if cp.returncode not in (0, 1):
        print(f"[FATAL] 自测进程异常退出 rc={cp.returncode}")
        return 2

    failed = [g["name"] for g in groups if g["verdict"] == "FAIL" or g["pass"] != g["total"]]
    doc = json.load(io.open(BASELINE, encoding="utf-8-sig"))
    old = doc.get("selftest") or {}
    new = {
        "total": rep_tot,
        "pass": rep_ok,
        "failed": failed,
        "groups": groups,
        "cmd": "python -m _selftest_all",
        "cmd_cwd": "quant/",
        "exit_code": cp.returncode,
        "generated_at": datetime.now().astimezone().isoformat(timespec="seconds"),
        "generated_by": "scripts/refresh_baseline_selftest.py",
    }

    print(f"旧：total={old.get('total')} pass={old.get('pass')} "
          f"（无 cmd / 无 generated_at）")
    print(f"新：total={new['total']} pass={new['pass']} failed={len(failed)} "
          f"exit={cp.returncode} 组数={len(groups)}")
    drift = (old.get("total"), old.get("pass")) != (new["total"], new["pass"])
    if drift:
        print(f"变化：是（{old.get('total')}/{old.get('pass')} → "
              f"{new['total']}/{new['pass']}）")
    else:
        print("变化：否")

    if not args.write:
        print("（dry-run；加 --write 写回 baseline.json）")
        return 0

    bak = BASELINE.with_name(f"_bak_baseline_{datetime.now().strftime('%H%M%S')}.json")
    shutil.copy2(BASELINE, bak)
    doc["selftest"] = new
    BASELINE.write_text(json.dumps(doc, ensure_ascii=False, indent=1), encoding="utf-8")
    print(f"已写 {BASELINE.relative_to(QUANT)}（备份 {bak.name}）")
    return 0


if __name__ == "__main__":
    sys.exit(main())
