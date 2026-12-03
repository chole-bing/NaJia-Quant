# coding: utf-8
"""看板反向控制组：把页面真的改坏 → `scripts/verify_board.py` 必须报红 → 还原必须转绿（R24-06 / HR-35）。

为什么要这个脚本
----------------
HR-35 的要求是「没有截图的评分无效」，此前的反向证据只有一份 2026-11-17 的文字记录
（`accept/_drills/tamper_20261117.md`），机器侧 0 条反向用例。也就是说：
**没人证明过看板验收在页面坏掉时真的会红**。一条只会绿的检查，和没有检查是一回事。

做法（两步，一步都不能省）
--------------------------
1. 备份目标页 → `E:\\_NAJIA_ARCHIVE\\negctrl_<时间戳>\\`（不许把备份留在仓库里）；
2. 把页面换成一段极短的桩（正文远小于 2000 字节）→ 跑 `verify_board`，**必须 rc≠0
   且硬失败里点名该页**；
3. 从备份还原（`shutil.copy2`，保留 mtime）→ 再跑一次，**必须 rc=0**；
4. 打印 `NEGCTRL: PASS` / `NEGCTRL: FAIL`，退出码 0/1。

安全性：还原走 `finally`，即使第 2 步超时/抛异常也会把页面放回去 —— 这个脚本绝不允许
把看板留在坏的状态下退出。

用法：
    .venv\\Scripts\\python.exe accept/board_negcontrol.py
    .venv\\Scripts\\python.exe accept/board_negcontrol.py --page ui/static/pages/help.html --round 424
"""
from __future__ import annotations

import argparse
import os
import shutil
import subprocess
import sys
from datetime import datetime
from pathlib import Path

QUANT = Path(__file__).resolve().parents[1]
ARCHIVE = Path(os.environ.get("NAJIA_ARCHIVE", r"E:\_NAJIA_ARCHIVE"))
STUB = ("<!doctype html><html><head><meta charset=\"utf-8\"><title>NEGCTRL</title></head>"
        "<body><!-- NEGCTRL: 故意改坏（验证看板验收会不会红） --></body></html>\n")


def _run_board(rnd: int, timeout: int = 420) -> tuple[int, str]:
    env = dict(os.environ)
    env.setdefault("TEMP", r"E:\_NAJIA_TMP")
    env.setdefault("TMP", r"E:\_NAJIA_TMP")
    env.setdefault("TMPDIR", r"E:\_NAJIA_TMP")
    env.setdefault("PYTHONIOENCODING", "utf-8")
    env.setdefault("PYTHONUTF8", "1")
    p = subprocess.run([sys.executable, str(QUANT / "scripts" / "verify_board.py"),
                        "--round", str(rnd)],
                       cwd=str(QUANT), env=env, capture_output=True, timeout=timeout)
    out = (p.stdout or b"").decode("utf-8", "replace") + (p.stderr or b"").decode("utf-8", "replace")
    return p.returncode, out


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--page", default="ui/static/pages/help.html")
    ap.add_argument("--round", type=int, default=424,
                    help="verify_board 的轮次号（默认 424，避免覆盖审核方本轮的截图与 roundXX.json）")
    args = ap.parse_args()

    page = (QUANT / args.page).resolve()
    if not page.is_file() or QUANT not in page.parents:
        print(f"NEGCTRL: FAIL —— 目标页不存在或不在仓库内：{page}")
        return 1

    ts = datetime.now().strftime("%Y%m%d-%H%M%S")
    bdir = ARCHIVE / f"negctrl_{ts}"
    bdir.mkdir(parents=True, exist_ok=True)
    backup = bdir / page.name
    shutil.copy2(page, backup)
    orig_bytes = page.read_bytes()
    print(f"① 备份 {page.relative_to(QUANT)} → {backup}（{len(orig_bytes)} 字节）")

    red_ok = green_ok = restored = False
    rc_bad = rc_good = -1
    out_bad = out_good = ""
    try:
        page.write_text(STUB, encoding="utf-8")
        print(f"② 改坏页面（{len(STUB.encode('utf-8'))} 字节，远低于 2000 字节门槛）")
        rc_bad, out_bad = _run_board(args.round)
        # verify_board 的硬失败按**路由**点名（`页面 /help 不通`），不按文件名，
        # 所以这里同时认 文件名 / 路由两种写法（早期只认文件名，控制组自己会假红）。
        name_hit = page.name in out_bad or f"/{page.stem}" in out_bad
        red_ok = rc_bad != 0 and "硬失败" in out_bad and name_hit
        print(f"   改坏后 verify_board rc={rc_bad}；"
              f"{'已点名该页' if red_ok else '★没有点名该页 → 反向控制组不成立'}")
    finally:
        shutil.copy2(backup, page)
        restored = page.read_bytes() == orig_bytes
        print(f"③ 已还原（字节一致={restored}）")

    if restored:
        rc_good, out_good = _run_board(args.round)
        green_ok = rc_good == 0
        print(f"④ 还原后 verify_board rc={rc_good}（{'转绿' if green_ok else '★仍红'}）")

    ok = red_ok and restored and green_ok
    print()
    print(f"   坏 → rc={rc_bad} / 好 → rc={rc_good}；硬失败片段：")
    for ln in out_bad.splitlines():
        if "硬失败" in ln or "页面" in ln or "- " in ln:
            print("     | " + ln.strip()[:120])
    print()
    print(f"NEGCTRL: {'PASS' if ok else 'FAIL'}")
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main())
