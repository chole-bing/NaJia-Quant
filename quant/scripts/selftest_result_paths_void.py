#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""`check_result_paths.py` 的控制组：证明「已标注失效」没有被写成「一律放过」。

背景：本脚本原本把 4 行判成「解析不到」，其中 3 行是 `exit_code=1` 的失败运行
（`kh init` 未初始化，本来就不产生结果目录），1 行是结果目录已丢失。
如果直接把这 4 行从统计里删掉，检查器就会变成「永远绿」——
那比原来的假红更坏。所以必须证明：**只有挂了 `[PATH-VOID]` 标记的才放过，
没挂的、exit=0 的空路径必须照样判红。**

做法：把模块的 LEDGER/MIRROR 指到临时目录，喂三种台账，只看退出码与关键行。
不碰生产 CSV。

用法：python scripts/selftest_result_paths_void.py
"""
from __future__ import annotations

import csv
import importlib
import io
import sys
import tempfile
from contextlib import redirect_stdout
from pathlib import Path

QUANT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(QUANT / "scripts"))

CASES: list[tuple[str, bool, str]] = []


def chk(name: str, ok: bool, detail: str = "") -> None:
    CASES.append((name, ok, detail))
    print(f"  [{'PASS' if ok else 'FAIL'}] {name}" + (f" — {detail}" if detail else ""))


def run_with(rows: list[dict], mirrors: list[str]) -> tuple[int, str]:
    """在临时目录里跑检查器 main()，返回 (exit, stdout)。"""
    mod = importlib.import_module("check_result_paths")
    with tempfile.TemporaryDirectory() as td:
        tdp = Path(td)
        led = tdp / "ledger" / "runs.csv"
        mir = tdp / "ledger" / "artifacts"
        led.parent.mkdir(parents=True, exist_ok=True)
        mir.mkdir(parents=True, exist_ok=True)
        for m in mirrors:
            (mir / m).mkdir(parents=True, exist_ok=True)
        with led.open("w", encoding="utf-8-sig", newline="") as f:
            w = csv.DictWriter(f, fieldnames=["run_id", "label", "started_at",
                                              "exit_code", "result_dir", "note"],
                               lineterminator="\n")
            w.writeheader()
            w.writerows(rows)
        mod.LEDGER = led
        mod.MIRROR = mir
        mod.QUANT = tdp          # 打印里用了 LEDGER.relative_to(QUANT)，一起指过去
        buf = io.StringIO()
        try:
            with redirect_stdout(buf):
                code = mod.main()
        except SystemExit as e:  # main 里部分是 print+return，兜底
            code = int(e.code or 0)
        return code, buf.getvalue()


BASE = {"label": "", "started_at": "2026-12-01T00:00:00"}


def main() -> int:
    print("控制组：PATH-VOID 不能变成「放过一切」（临时台账，不碰生产）")

    # 1. 正常的镜像命中 → 绿
    rows = [{**BASE, "run_id": "R1", "exit_code": "0",
             "result_dir": "artifacts/ok1", "note": ""}]
    code, out = run_with(rows, ["ok1"])
    chk("1 相对路径命中仓库镜像 → exit=0", code == 0, f"exit={code}")

    # 2. exit=0 但空路径、无标记 → 必须红（这是真缺口，不许放过）
    rows = [{**BASE, "run_id": "R2", "exit_code": "0", "result_dir": "", "note": ""}]
    code, out = run_with(rows, [])
    chk("2 exit=0 的空路径未标注 → 必须 exit=1", code == 1, f"exit={code}")
    chk("2b 且要点名是哪一行", "R2" in out, out.strip().splitlines()[-1][:60])

    # 3. exit=1 的空路径 → 是事实不是缺陷，绿
    rows = [{**BASE, "run_id": "R3", "exit_code": "1", "result_dir": "", "note": "ERR 尚未初始化"}]
    code, out = run_with(rows, [])
    chk("3 失败运行(exit=1)无结果目录 → exit=0", code == 0, f"exit={code}")

    # 4. 挂了 [PATH-VOID] 的 → 绿，且单独计数
    rows = [{**BASE, "run_id": "R4", "exit_code": "0", "result_dir": "C:\\x\\gone",
             "note": "[PATH-VOID] 原结果目录已不存在；旧备注"}]
    code, out = run_with(rows, [])
    chk("4 已标注失效 → exit=0", code == 0, f"exit={code}")
    chk("4b 且要单列计数", "PATH-VOID" in out and "已标注失效" in out,
        [ln for ln in out.splitlines() if "已标注失效" in ln][:1])

    # 5. 绝对路径指向不存在的位置、且没标记 → 必须红（证明标记不是万能免死）
    rows = [{**BASE, "run_id": "R5", "exit_code": "0",
             "result_dir": "C:\\Users\\nobody\\AppData\\Local\\khQuant\\nope", "note": ""}]
    code, out = run_with(rows, [])
    chk("5 未标注的失效绝对路径 → 必须 exit=1", code == 1, f"exit={code}")

    bad = [n for n, ok, _ in CASES if not ok]
    print(f"\n{len(CASES) - len(bad)}/{len(CASES)} PASS" + (f"；FAIL={bad}" if bad else ""))
    print("RESULT=" + ("PASS" if not bad else "FAIL"))
    return 0 if not bad else 1


if __name__ == "__main__":
    sys.exit(main())
