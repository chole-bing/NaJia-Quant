#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""HR-68 / NF68 判据脚本：/api/overview 七块数据源声明检查。

为什么要有这个文件
------------------
HR-68 的 acceptance 原文是 `python scripts/check_overview_blocks.py → exit=0 且 7/7 有源`，
但此脚本长期缺失，导致老板亲提的 BOSS 配额条目「验收标准写了却无法验」——
接口 data.sources.blocks 其实已经给全 7 块的 source/fields/status/updated_at/source_path，
缺的只是把「7/7 有源」变成机器可判的 exit code。

判据（严格照 should_do / acceptance）：
  1. 七个稳定块 id 必须全部出现在 data.sources.blocks：
     ov-advice / ov-events / ov-event-analysis / ov-strategy-run /
     ov-strategy-brief / ov-market / ov-market-analysis
  2. 每块必须带 source(非空) + fields(非空数组) + status；status != ok → 判 missing 并点名
  3. data.missing_blocks 必须为空（接口自报的缺口）
  4. source_path 若给出且为绝对路径，文件/目录应存在（缺失标 missing 指名，不静默）
  反例：把任一块数据源改名 → 该块必须 missing + 指名是哪块、缺哪个源字段，不许静默为空或 0。

用法：
    .venv/Scripts/python.exe scripts/check_overview_blocks.py               # curl 真接口
    .venv/Scripts/python.exe scripts/check_overview_blocks.py --json <file> # 对快照判
    .venv/Scripts/python.exe scripts/check_overview_blocks.py --selftest     # 控制组正例+反例

退出码：0 = 7/7 有源；1 = 有块缺源或缺字段；2 = 接口不可达/快照不可读（无法判定）
"""
from __future__ import annotations

import argparse
import json
import sys
import urllib.request
from pathlib import Path

BLOCKS = [
    "ov-advice", "ov-events", "ov-event-analysis", "ov-strategy-run",
    "ov-strategy-brief", "ov-market", "ov-market-analysis",
]
DEFAULT_URL = "http://127.0.0.1:8877/api/overview"


def _fetch(url: str, timeout: float = 8.0):
    try:
        with urllib.request.urlopen(url, timeout=timeout) as r:
            return json.loads(r.read().decode("utf-8")), None
    except Exception as exc:  # noqa: BLE001
        return None, f"接口不可达 {url}: {exc}"


def judge(doc: dict) -> tuple[int, list[str], dict]:
    """返回 (exit_code, 问题列表, 摘要)。"""
    problems: list[str] = []
    if not isinstance(doc, dict):
        return 2, ["顶层不是 JSON 对象"], {}
    data = doc.get("data")
    if not isinstance(data, dict):
        return 2, ["缺 data 字段"], {}
    src = data.get("sources")
    if not isinstance(src, dict) or not isinstance(src.get("blocks"), dict):
        return 2, ["缺 data.sources.blocks"], {}
    blocks = src["blocks"]

    detail = {}
    for bid in BLOCKS:
        b = blocks.get(bid)
        if not isinstance(b, dict):
            problems.append(f"{bid}: 缺块声明（sources.blocks 无此 id）")
            detail[bid] = {"status": "missing", "reason": "缺块声明"}
            continue
        reason = []
        source = b.get("source")
        fields = b.get("fields")
        status = b.get("status")
        if not source or not str(source).strip():
            reason.append("缺 source")
        if not isinstance(fields, list) or not fields:
            reason.append("缺 fields")
        if str(status).lower() != "ok":
            reason.append(f"status={status!r}（非 ok）")
        sp = b.get("source_path")
        if isinstance(sp, str) and sp.strip():
            p = Path(sp)
            if p.is_absolute() and not p.exists():
                reason.append(f"source_path 不存在: {sp}")
        if reason:
            problems.append(f"{bid}: missing + 指名 → {'; '.join(reason)}")
            detail[bid] = {"status": "missing", "reason": "; ".join(reason)}
        else:
            detail[bid] = {"status": "ok", "source": str(source)[:60], "fields": len(fields or [])}

    mb = data.get("missing_blocks")
    if isinstance(mb, list) and mb:
        problems.append(f"接口自报 missing_blocks 非空: {mb}")

    ok = sum(1 for v in detail.values() if v.get("status") == "ok")
    summary = {
        "count": len(BLOCKS), "ok": ok,
        "missing": len(BLOCKS) - ok,
        "missing_blocks_field": mb,
        "detail": detail,
    }
    return (0 if not problems else 1), problems, summary


def _selftest() -> int:
    """控制组：正例全绿、反例（改名 source）必须红并指名。"""
    ok_doc = {
        "data": {
            "missing_blocks": [],
            "sources": {"blocks": {
                b: {"label": b, "source": f"src/{b}", "fields": ["f1"],
                    "status": "ok", "updated_at": "2026-12-03T00:00:00"}
                for b in BLOCKS
            }},
        }
    }
    code, probs, summ = judge(ok_doc)
    assert code == 0 and summ["ok"] == 7, f"正例应 7/7 绿，实得 code={code} ok={summ['ok']}"

    bad_doc = json.loads(json.dumps(ok_doc))
    bad_doc["data"]["sources"]["blocks"]["ov-market"]["source"] = ""  # 模拟源改名后被抹掉
    code, probs, summ = judge(bad_doc)
    assert code == 1, "反例必须判红"
    assert any("ov-market" in p and "缺 source" in p for p in probs), f"反例必须点名 ov-market 缺 source: {probs}"
    assert summ["missing"] == 1, f"反例缺块数应为 1，实得 {summ['missing']}"

    # 反例2：status 非 ok
    bad2 = json.loads(json.dumps(ok_doc))
    bad2["data"]["sources"]["blocks"]["ov-advice"]["status"] = "stale"
    code, probs, summ = judge(bad2)
    assert code == 1 and any("ov-advice" in p and "非 ok" in p for p in probs), f"status 反例失败: {probs}"

    print("[SELFTEST] 控制组通过：正例 7/7 绿 / source 缺失反例红且指名 / status 非 ok 反例红")
    return 0


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--url", default=DEFAULT_URL)
    ap.add_argument("--json", dest="json_file", default=None, help="对本地快照文件判据")
    ap.add_argument("--selftest", action="store_true")
    ap.add_argument("--out", default=None, help="把判据输出写 JSON（存证）")
    args = ap.parse_args()

    if args.selftest:
        return _selftest()

    if args.json_file:
        p = Path(args.json_file)
        try:
            doc = json.loads(p.read_text(encoding="utf-8-sig"))
        except Exception as exc:  # noqa: BLE001
            print(f"[FAIL] 快照不可读: {exc}", file=sys.stderr)
            return 2
        src_note = f"快照 {p}"
    else:
        doc, err = _fetch(args.url)
        if err:
            print(f"[FAIL] {err}", file=sys.stderr)
            return 2
        src_note = args.url

    code, problems, summary = judge(doc)
    verdict = "PASS" if code == 0 else "FAIL"
    print(f"=== check_overview_blocks · {verdict} ===")
    print(f"来源: {src_note}")
    print(f"七块: {summary.get('ok', 0)}/{summary.get('count', 0)} 有源 / 缺 {summary.get('missing', '?')}")
    print(f"missing_blocks 字段: {summary.get('missing_blocks_field')}")
    for bid, v in summary.get("detail", {}).items():
        mark = "OK" if v["status"] == "ok" else "MISS"
        print(f"  [{mark:4}] {bid}: {v.get('reason') or (str(v.get('source','')) + ' fields=' + str(v.get('fields')))}")
    for p in problems:
        print(f"  [问题] {p}")
    if args.out:
        Path(args.out).write_text(
            json.dumps({"verdict": verdict, "exit": code, "source": src_note,
                        "summary": summary, "problems": problems},
                       ensure_ascii=False, indent=1),
            encoding="utf-8")
    return code


if __name__ == "__main__":
    raise SystemExit(main())
