#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""把回测结果目录从「本机 AppData 绝对路径」迁成「仓库内相对路径」。

为什么（R49-09 的实际搬迁段）
----------------------------
`c/w4/_ledger/runs.csv` 的 90 行里 87 行 `result_dir` 是
`C:\\Users\\14997\\AppData\\Local\\khQuant\\backtest_results\\<basename>`。
后果有两个：
  ① 换台机器（用户正在准备迁到另一台电脑）整本台账全部解析不到；
  ② AppData 被清理一次，历史回测结果就永久丢了。
检查器 `check_result_paths.py` 早就把这个列出来，但只出了清单、没搬。

本脚本做实际搬迁，分三步且每步可单独验证：
  1. 把每个可打开的目录树复制到 `c/w4/_ledger/artifacts/<basename>`（已存在且非空则跳过）；
  2. 把 CSV 的 `result_dir` 改写成相对路径 `artifacts/<basename>`；
     现有解析器第三级正好是 `c/w4/_ledger/artifacts/<basename>`，改完即命中，不改解析器；
  3. 回读每一行新值，用 `check_result_paths.resolve()` 实测能否解析，解析不了就整体回滚。

安全：默认 dry-run，必须加 `--apply` 才写盘；写前备份 CSV；任何一步失败自动还原并 exit=2。
不删原目录（AppData 里的原件保留，作为离线冷备份），只复制。

用法：
  python scripts/migrate_run_artifacts.py            # 干跑，只打印计划
  python scripts/migrate_run_artifacts.py --apply    # 真搬
"""
from __future__ import annotations

import csv
import io
import shutil
import sys
from datetime import datetime, timezone, timedelta
from pathlib import Path

QUANT = Path(__file__).resolve().parents[1]
LEDGER_DIR = QUANT / "c" / "w4" / "_ledger"
CSV_PATH = LEDGER_DIR / "runs.csv"
MIRROR = LEDGER_DIR / "artifacts"
TZ = timezone(timedelta(hours=8))

sys.path.insert(0, str(QUANT / "scripts"))
from check_result_paths import resolve, _is_abs_foreign  # noqa: E402


def copy_tree(src: Path, dst: Path) -> tuple[bool, str]:
    if dst.is_dir() and any(dst.iterdir()):
        return False, "目标已存在且非空，跳过"
    dst.mkdir(parents=True, exist_ok=True)
    shutil.copytree(src, dst, dirs_exist_ok=True)
    return True, "已复制"


def main() -> int:
    apply = "--apply" in sys.argv
    if not CSV_PATH.is_file():
        print(f"[FAIL] 缺台账：{CSV_PATH}")
        return 2
    raw = CSV_PATH.read_bytes()
    text = raw.decode("utf-8-sig")
    rows = list(csv.DictReader(io.StringIO(text)))
    if not rows:
        print("[FAIL] 台账 0 行")
        return 2
    fields = list(rows[0].keys())

    plan, skipped, void = [], [], []
    for r in rows:
        val = (r.get("result_dir") or "").strip()
        if val.startswith("artifacts/"):
            skipped.append((r["run_id"], "已是相对路径"))
            continue
        if not val:
            if str(r.get("exit_code", "")).strip() not in ("0", ""):
                void.append((r["run_id"], "失败运行无结果目录（exit≠0，正常）"))
            else:
                void.append((r["run_id"], "empty 且 exit=0，需人补数据"))
            continue
        src = Path(val)
        if not src.is_dir():
            void.append((r["run_id"], "原路径已不存在"))
            if str(r.get("exit_code", "")).strip() == "0":
                # 跑成了但结果目录丢了：这是「事实已失效」，必须留痕，
                # 不许静默留一个指不到任何地方的绝对路径
                r["note"] = (f"[PATH-VOID] 原结果目录已不存在（{val}），"
                             f"需重跑或人工补数据；" + (r.get("note") or ""))
            continue
        plan.append((r, src, src.name))

    print(f"台账 {len(rows)} 行｜待迁移 {len(plan)}｜已相对路径 {len(skipped)}｜无法迁移 {len(void)}")
    for rid, why in void:
        print(f"  无法迁移 {rid}: {why}")
    if not apply:
        for r, src, base in plan[:5]:
            print(f"  计划 {r['run_id']}: {src.name} → artifacts/{base}")
        if len(plan) > 5:
            print(f"  …另 {len(plan) - 5} 条")
        print("\n[DRY-RUN] 未写盘。加 --apply 执行。")
        return 0

    bak = CSV_PATH.with_name(f"_bak_runs_{datetime.now(TZ):%Y%m%d-%H%M%S}.csv")
    bak.write_bytes(raw)
    print(f"备份 {bak.name}")

    MIRROR.mkdir(parents=True, exist_ok=True)
    copied = failed = 0
    for r, src, base in plan:
        try:
            done, why = copy_tree(src, MIRROR / base)
            r["result_dir"] = f"artifacts/{base}"
            copied += 1 if done else 0
            if not done:
                print(f"  {r['run_id']}: {why}（路径已改写）")
        except Exception as e:  # noqa: BLE001
            failed += 1
            print(f"  [FAIL] {r['run_id']} {src} → {MIRROR / base}: {type(e).__name__}: {e}")
    if failed:
        CSV_PATH.write_bytes(raw)
        print(f"[ROLLBACK] {failed} 条复制失败，CSV 已还原，未改动一行")
        return 2

    buf = io.StringIO()
    w = csv.DictWriter(buf, fieldnames=fields, lineterminator="\n")
    w.writeheader()
    w.writerows(rows)
    CSV_PATH.write_bytes(buf.getvalue().encode("utf-8-sig"))

    # 回读校验：逐行用生产解析器实测
    rows2 = list(csv.DictReader(io.StringIO(CSV_PATH.read_text(encoding="utf-8-sig"))))
    bad = []
    for r in rows2:
        val = (r.get("result_dir") or "").strip()
        if not val or "[PATH-VOID]" in (r.get("note") or ""):
            continue
        p, how = resolve(val)
        if p is None:
            bad.append((r["run_id"], val, how))
        elif _is_abs_foreign(val):
            bad.append((r["run_id"], val, "仍是绝对路径"))
    print(f"复制 {copied} 个目录｜改写 {len(plan)} 行｜回读不可解析 {len(bad)} 条")
    for rid, val, how in bad[:10]:
        print(f"  {rid}: {how}｜{val[:80]}")
    if bad:
        CSV_PATH.write_bytes(raw)
        print("[ROLLBACK] 回读有不可解析行，CSV 已还原")
        return 2
    print("RESULT=PASS：全部 result_dir 已是仓库内相对路径，且逐行可解析")
    return 0


if __name__ == "__main__":
    sys.exit(main())
