#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""回测结果路径可解析性检查（R49-09）——换机前必须先知道「会断多少条」。

问题
----
`c/w4/_ledger/runs.csv` 的 `result_dir` 列有 87 行写的是绝对路径
（`C:\\Users\\<user>\\AppData\\Local\\khQuant\\backtest_results\\...`）。
这条路在**本机**成立，在**任何另一台机器**上必然不成立。老板正计划把项目迁到
另一台电脑，所以这不是「风格问题」，是「迁过去就跑不了」。

为什么不去改 CSV 里的历史路径
----------------------------
那是每次回测当时写下的记录。把它改成相对路径而不搬数据，等于让记录指向一个
并不存在的位置——比原来的绝对路径更坏（原来至少在本机能打开）。
所以本脚本**只读不写 CSV**，做三件事：
  1. 量化：多少行是绝对路径、多少行在本机能打开、多少行已经找不到了；
  2. 解析：给出确定的解析顺序（原样 → KH_BACKTEST_ROOT → 仓库内镜像），
     让消费者有唯一口径，不必各自拼路径；
  3. 迁移清单：打印「需要搬到仓库内」的目录与总大小，供迁移脚本按单执行。

退出码：0 = 全部可解析；1 = 有不可解析的（换机必断）；2 = 前置缺失。
"""
from __future__ import annotations

import csv
import os
import re
import sys
from pathlib import Path

QUANT = Path(__file__).resolve().parents[1]
LEDGER = QUANT / "c" / "w4" / "_ledger" / "runs.csv"
MIRROR = QUANT / "c" / "w4" / "_ledger" / "artifacts"

#: 解析顺序（唯一口径，别处不许再拼一套）
#:   1) 原样当绝对路径
#:   2) `KH_BACKTEST_ROOT` 下同名目录（迁移到新机时只要设这一个环境变量）
#:   3) 仓库内镜像 `c/w4/_ledger/artifacts/<basename>`（真正的可迁移形态）


def resolve(raw: str) -> tuple[Path | None, str]:
    if not raw:
        return None, "空"
    p = Path(raw)
    if p.is_absolute() and p.is_dir():
        return p, "原样"
    base = p.name
    root = os.environ.get("KH_BACKTEST_ROOT")
    if root:
        cand = Path(root) / base
        if cand.is_dir():
            return cand, "KH_BACKTEST_ROOT"
    cand = MIRROR / base
    if cand.is_dir():
        return cand, "仓库镜像"
    return None, "找不到"


def _is_abs_foreign(raw: str) -> bool:
    return bool(re.match(r"^[A-Za-z]:[\\/]", raw or "")) or (raw or "").startswith("\\\\")


#: 已标注失效的标记。挂在 note 上，表示「这条运行当时就没有结果目录 / 结果目录已随
#: AppData 清理丢失」。它不是「检查器没查到」，而是「查到并已定性」，两者必须分开数，
#: 否则永远修不绿（同一个假红：把做对了的判成错）。
VOID_MARK = "[PATH-VOID]"


def main() -> int:
    if not LEDGER.is_file():
        print(f"[FAIL] 缺台账：{LEDGER}")
        return 2
    rows = list(csv.DictReader(LEDGER.open(encoding="utf-8-sig")))
    if not rows:
        print(f"[FAIL] {LEDGER.name} 没有数据行")
        return 2

    foreign, ok_local, ok_mirror, ok_root, missing = [], 0, 0, 0, []
    voided = []
    need_migrate = []
    for r in rows:
        raw = (r.get("result_dir") or "").strip()
        note = r.get("note") or ""
        if VOID_MARK in note:
            voided.append((r.get("run_id", "?"), note.split(VOID_MARK, 1)[1][:60].strip()))
            continue
        if not raw:
            # exit_code≠0 的运行本来就不产生结果目录（如 kh init 未初始化），
            # 记空是对的，不是缺陷。旧版把这类也数成「解析不到」，属假红。
            if str(r.get("exit_code", "")).strip() not in ("0", "", "None"):
                voided.append((r.get("run_id", "?"), f"失败运行 exit={r.get('exit_code')}，无结果目录"))
            else:
                missing.append((r.get("run_id", "?"), "空路径（exit=0，需补数据或标 PATH-VOID）"))
            continue
        if _is_abs_foreign(raw):
            foreign.append(raw)
        got, how = resolve(raw)
        if got is None:
            missing.append((r.get("run_id", "?"), raw))
        elif how == "原样":
            ok_local += 1
        elif how == "仓库镜像":
            ok_mirror += 1
        elif how == "KH_BACKTEST_ROOT":
            ok_root += 1
        if how != "仓库镜像":
            need_migrate.append(Path(raw).name if raw else "")

    total = len(rows)
    print(f"台账 {LEDGER.relative_to(QUANT)}：{total} 行")
    print(f"  绝对路径（含盘符/UNC）：{len(foreign)} 行")
    print(f"  可在本机原样打开：{ok_local} 行"
          f"；经 KH_BACKTEST_ROOT 解析：{ok_root} 行"
          f"；仓库镜像命中：{ok_mirror} 行")
    print(f"  解析不到：{len(missing)} 行"
          + (f"；已标注失效（{VOID_MARK}）：{len(voided)} 行" if voided else ""))
    if voided:
        print(f"  已标注失效明细（前 5，不计入失败）：")
        for rid, why in voided[:5]:
            print(f"    - {rid}: {why}")
    if missing:
        print("  解析不到的明细（前 10）：")
        for rid, raw in missing[:10]:
            print(f"    - {rid}: {raw[:90]}")
        if len(missing) > 10:
            print(f"    …另 {len(missing) - 10} 行（共 {len(missing)} 行）")

    need = sorted({n for n in need_migrate if n})
    print(f"\n迁移清单：{len(need)} 个结果目录需要落到 {MIRROR.relative_to(QUANT)}/ 才能脱离本机路径")
    if need:
        print("  （迁移脚本按此清单逐目录复制，不要整体搬 AppData）")
        for n in need[:8]:
            print(f"    - {n}")
        if len(need) > 8:
            print(f"    …另 {len(need) - 8} 个")
    print("\n解析口径（唯一）：原样绝对路径 → KH_BACKTEST_ROOT/<basename> → "
          "c/w4/_ledger/artifacts/<basename>")

    if missing:
        print("\nRESULT=FAIL：有结果目录连本机都找不到——迁移前必须先补数据或标注为已失效")
        return 1
    if foreign:
        print("\nRESULT=PASS（有条件）：本机全部可解析，但 "
              f"{len(foreign)} 行仍是外机绝对路径；换机前需设 KH_BACKTEST_ROOT 或搬镜像")
        return 0
    print("\nRESULT=PASS：无外机绝对路径")
    return 0


if __name__ == "__main__":
    sys.exit(main())
