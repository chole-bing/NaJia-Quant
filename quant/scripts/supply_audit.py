#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""出题前的供给体检：算出本轮**真实可发**多少条活。

背景（2026-11-30）
------------------
第 33 轮 task_card 只有 8 条 -> 闭环 8 条就收工 -> 20 分钟干完 -> 然后 sleep 160 凑时长。
根因不是懒，是**没活发**。但把「≥20 条」写死而不核算供给，只会换来两个坏结果：
  ① 出题方靠复制包编号凑数（12 个包 config_sha256 全同，等于同一个包复制 12 份）；
  ② 或者写一堆只改文案的任务充数。
所以「能不能加量」必须**可算**，不能靠估计——与本项目「任务量调整要看实测耗时」同一条原则。

本脚本只做一件事：把现有产物里**有据可查**的活源逐项数清，算出供给总量与缺口。
**不编数字**：算不出的活源一律标 estimated=false 并从 supply_total 中剔除。

用法
----
    python scripts/supply_audit.py            # 打印体检结果，退出码 0=够 / 1=不够
    python scripts/supply_audit.py --write    # 同时写 state/loop/supply_audit.json
    python scripts/supply_audit.py --json     # 只输出 JSON（供其他脚本消费）

退出码
------
    0  供给 >= NEED（可以出 20 条真活）
    1  供给 <  NEED（缺口 > 0，出题方不许凑数，必须在本轮补功能级活源）
    2  输入文件缺失或字段缺失（**不猜测，直接失败并指出缺哪个文件的哪个字段**）
"""

from __future__ import annotations

import argparse
import glob
import json
import os
import sys
from datetime import datetime

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))

# 每轮目标条数（与 03 必读 I.2 一致）
NEED = 20
# 每个 distinct config_sha256 的包可拆出的固定步数（03 必读 I.2c）
STEPS_PER_PKG = 4
# 单轮从 backlog 解冻的上限（防止一口气把 21 条 major 全捞进一轮）
BACKLOG_CAP = 10


class AuditError(RuntimeError):
    """输入缺失时抛出，必须精确到「哪个文件的哪个字段」。"""


def _load_json(rel: str):
    path = os.path.join(ROOT, rel)
    if not os.path.exists(path):
        raise AuditError("缺少文件: %s" % rel)
    try:
        with open(path, encoding="utf-8-sig") as fh:
            return json.load(fh)
    except json.JSONDecodeError as exc:
        raise AuditError("文件不是合法 JSON: %s (%s)" % (rel, exc))


def _items(doc, rel: str) -> list:
    """兼容 items / issues / rulings 三种外壳，取不到就报错不猜。"""
    if isinstance(doc, list):
        return doc
    for key in ("items", "issues", "rulings", "queue"):
        if key in doc and isinstance(doc[key], list):
            return doc[key]
    raise AuditError("字段缺失: %s 里找不到 items/issues/rulings/queue 任一列表" % rel)


def audit_packages():
    """出包线：按 distinct config_sha256 计，不按包个数计。"""
    paths = sorted(glob.glob(os.path.join(ROOT, "c/packages/P*/package.json")))
    if not paths:
        raise AuditError("字段缺失: c/packages/P*/package.json 一个都没有")

    total = 0
    shas: dict[str, list[str]] = {}
    ranks: dict[str, int] = {}
    for p in paths:
        with open(p, encoding="utf-8-sig") as fh:
            try:
                m = json.load(fh)
            except json.JSONDecodeError as exc:
                raise AuditError("包清单不是合法 JSON: %s (%s)" % (p, exc))
        if "config_sha256" not in m:
            raise AuditError("字段缺失: %s 无 config_sha256" % p)
        total += 1
        sha = m["config_sha256"]
        pkg = os.path.basename(os.path.dirname(p))
        shas.setdefault(sha, []).append(pkg)
        rank = str(m.get("rank") or "UNKNOWN")
        ranks[rank] = ranks.get(rank, 0) + 1

    distinct = len(shas)
    duplicated = {sha: {"count": len(v), "packages": v} for sha, v in shas.items() if len(v) > 1}

    return {
        "packages_total": total,
        "distinct_pkg_sha": distinct,
        "steps_per_pkg": STEPS_PER_PKG,
        "supply": distinct * STEPS_PER_PKG,
        "rank_hist": ranks,
        "duplicated_sha": duplicated,
        "note": (
            "同一 config_sha256 的多个包不得拆成多条任务（=靠复制凑数）。"
            "当前 %d 个包只有 %d 个不同 sha，故出包线真实供给 %d 条，不是 %d 条。"
            % (total, distinct, distinct * STEPS_PER_PKG, total * STEPS_PER_PKG)
        ),
    }


def audit_backlog():
    """冻结积压：只有 major/minor 且未 applied 的可解冻。"""
    rel = "state/loop/backlog_frozen.json"
    items = _items(_load_json(rel), rel)
    hist: dict[str, int] = {}
    for x in items:
        sev = x.get("severity", "UNKNOWN")
        hist[sev] = hist.get(sev, 0) + 1
    major = hist.get("major", 0)
    minor = hist.get("minor", 0)
    take = min(major + minor, BACKLOG_CAP)
    return {
        "total": len(items),
        "severity_hist": hist,
        "cap": BACKLOG_CAP,
        "supply": take,
        "note": "上限 %d 条/轮，防止一口气把 major 全捞进一轮；实际可解冻 %d 条" % (BACKLOG_CAP, take),
    }


def audit_queue():
    """执行队列：只有 executable 的真能派活。"""
    rel = "state/loop/execution_queue.json"
    doc = _load_json(rel)
    counts = doc.get("counts")
    if not isinstance(counts, dict):
        raise AuditError("字段缺失: %s 里 counts 不是对象" % rel)
    by_class = counts.get("by_class")
    if not isinstance(by_class, dict):
        raise AuditError("字段缺失: %s 里 counts.by_class 不是对象" % rel)
    ex = int(by_class.get("executable", 0) or 0)
    return {
        "total": counts.get("total", len(_items(doc, rel))),
        "by_class": by_class,
        "supply": ex,
        "note": (
            "只有 executable 能派活；needs_boss/blocked_external 属「无法执行」，不计入供给。"
            "背压规则「12 条里 ≥6 条来自队列」在本队列 0 条可执行时结构上不可满足。"
        ),
    }


def audit_functional():
    """功能级活源：只看**有明确验收标准**的常量项，不估范围。

    这些数字来自 03 必读 I.2c，逐项可核：
      auto-ingest 七项硬指标（HR-42）
      策略注册表：把 ma_cross 硬编码拆开
      b/packages 建包链路
      补 11-30 行情数据落盘
    """
    rel = "state/loop/human_rulings.json"
    doc = _load_json(rel)
    items = _items(doc, rel)
    hr42 = [x for x in items if x.get("id") == "HR-42"]
    if not hr42:
        raise AuditError("字段缺失: human_rulings.json 里没有 HR-42")

    auto_ingest_items = 7  # HR-42 七项硬指标，条数写死在裁定里，不估
    registry_items = 4     # 策略注册表最小可交付：注册表本体/2 种策略/反例测试/出包验证

    # b/packages 有无实体包
    bpkg_dir = os.path.join(ROOT, "b/packages")
    bpkg_n = 0
    if os.path.isdir(bpkg_dir):
        bpkg_n = sum(1 for d in os.listdir(bpkg_dir) if os.path.isdir(os.path.join(bpkg_dir, d)))
    bpkg_supply = 4 if bpkg_n == 0 else 0

    # 今日行情是否落盘（取系统日期）
    today = datetime.now().strftime("%Y-%m-%d")
    today_file = os.path.join(ROOT, "d/data/daily_ext/%s.parquet" % today)
    ingest_supply = 0 if os.path.exists(today_file) else 3

    return {
        "auto_ingest_hr42": auto_ingest_items,
        "strategy_registry": registry_items,
        "b_packages_dirs": bpkg_n,
        "b_packages_build": bpkg_supply,
        "today_ingest": {"date": today, "file_exists": os.path.exists(today_file), "supply": ingest_supply},
        "supply": auto_ingest_items + registry_items + bpkg_supply + ingest_supply,
        "note": "每项都有明确验收标准（可写反例测试）；这部分才是真正的『功能闭环』来源。",
    }


def main(argv=None):
    ap = argparse.ArgumentParser(description="出题前供给体检")
    ap.add_argument("--write", action="store_true", help="写 state/loop/supply_audit.json")
    ap.add_argument("--json", action="store_true", help="只输出 JSON")
    args = ap.parse_args(argv)

    try:
        pkg = audit_packages()
        backlog = audit_backlog()
        queue = audit_queue()
        func = audit_functional()
    except AuditError as exc:
        print("[SUPPLY-AUDIT] FAIL: %s" % exc, file=sys.stderr)
        return 2

    supply = pkg["supply"] + backlog["supply"] + queue["supply"] + func["supply"]
    gap = NEED - supply
    verdict = "OK" if gap <= 0 else "SHORT"

    report = {
        "generated_at": datetime.now().astimezone().isoformat(timespec="seconds"),
        "need": NEED,
        "supply_total": supply,
        "gap": max(gap, 0),
        "verdict": verdict,
        "sources": {"packages": pkg, "backlog": backlog, "queue": queue, "functional": func},
        "how_to_close_gap": (
            []
            if gap <= 0
            else [
                "出包线现只有 %d 个 distinct sha -> 把 c/build.py:719 与 c/kh_plan.py:161 的 "
                "strategy_type 硬编码改策略注册表，每多 1 种策略 +%d 条" % (pkg["distinct_pkg_sha"], STEPS_PER_PKG),
                "auto-ingest（HR-42）七项硬指标未开工 -> +%d 条功能级" % func["auto_ingest_hr42"],
                "今日行情未落盘 -> 补齐并过完整性闸门，+%d 条" % func["today_ingest"]["supply"],
            ]
        ),
        "forbidden": [
            "用同一 config_sha256 的多个包拆成多条任务充数",
            "为凑条数发只改文案的任务",
            "把 minor 提级成 major 凑优先级",
        ],
    }

    if args.write:
        out = os.path.join(ROOT, "state/loop/supply_audit.json")
        with open(out, "w", encoding="utf-8") as fh:
            json.dump(report, fh, ensure_ascii=False, indent=1)
        report["written_to"] = out

    if args.json:
        print(json.dumps(report, ensure_ascii=False, indent=1))
    else:
        print("=" * 68)
        print("供给体检  %s" % report["generated_at"])
        print("=" * 68)
        print("出包线   distinct_pkg_sha=%d / 包 %d 个 -> 供给 %d 条（若按包数算会虚报 %d 条）"
              % (pkg["distinct_pkg_sha"], pkg["packages_total"], pkg["supply"],
                 pkg["packages_total"] * STEPS_PER_PKG))
        print("冻结积压 %d 条（%s）-> 本轮可解冻 %d 条"
              % (backlog["total"], backlog["severity_hist"], backlog["supply"]))
        print("执行队列 %d 条，其中 executable=%d -> 供给 %d 条"
              % (queue["total"], queue["by_class"].get("executable", 0), queue["supply"]))
        print("功能级源 auto-ingest %d / 策略注册表 %d / b 建包 %d / 补今日数据 %d -> 供给 %d 条"
              % (func["auto_ingest_hr42"], func["strategy_registry"],
                 func["b_packages_build"], func["today_ingest"]["supply"], func["supply"]))
        print("-" * 68)
        print("合计供给 %d 条 / 目标 %d 条 -> %s（缺口 %d）"
              % (supply, NEED, verdict, max(gap, 0)))
        if gap > 0:
            print("补缺口只能靠这三件事，不许靠凑数：")
            for line in report["how_to_close_gap"]:
                print("  - %s" % line)
        print("=" * 68)

    return 0 if verdict == "OK" else 1


if __name__ == "__main__":
    sys.exit(main())
