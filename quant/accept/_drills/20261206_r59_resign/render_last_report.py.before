#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""HR-37：以 `accept/_last_check.json` 为唯一真源重生成 `accept/last_report.md`。

用法（在 quant\\ 下）：
    python accept/render_last_report.py                 # 默认 json → md
    python accept/render_last_report.py --json X --out Y
    python accept/render_last_report.py --check-fresh    # 只检查 mtime 新旧（闸门 G19 复用）

为什么要有这个入口（老板 2026-11-25 20:24 会签 A「以 json 为准重生成 md」）：
  此前 last_report.md 可以手改，md 的 mtime 与 json 差 7 小时，「告警消失」只说明
  手指对齐了、不说明这一项刚跑过。现在 md **只能**由 json 生成：
    * 渲染逻辑复用 accept/report.py（同一套口径，不另写一份）
    * 人写的摘要放 json 的 `summary_note` 字段；json 里没有则读 `accept/summary_note.md`
      并回填进 json（只写摘要字段，不动 results / summary / 判定）
  闸门侧配套：`accept/_loop_gate.py` 的 G19「md mtime < json mtime 即 FAIL」。
"""
from __future__ import annotations

import argparse
import json
import os
import sys
from datetime import datetime
from pathlib import Path

Q = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(Q / "accept"))

import report as R  # noqa: E402  （同目录脚本，复用同一套渲染口径）

JSON = Q / "accept" / "_last_check.json"
MD = Q / "accept" / "last_report.md"
NOTE_MD = Q / "accept" / "summary_note.md"
FRESH_SEC = 60.0


def _load(p: Path) -> dict:
    if not p.exists():
        raise SystemExit(f"找不到真源：{p}")
    return json.loads(p.read_text(encoding="utf-8"))


def _note(data: dict) -> str:
    n = str(data.get("summary_note") or "").strip()
    if n:
        return n
    if NOTE_MD.exists():
        return NOTE_MD.read_text(encoding="utf-8").strip()
    return ""


def check_fresh(json_p: Path = JSON, md_p: Path = MD) -> tuple[bool, str]:
    """md 比 json 旧（或 md 不存在）→ (False, 说明)；差 < FRESH_SEC 视同一批产物。"""
    if not json_p.exists():
        return True, f"json 不存在（{json_p.name}）→ 本条不适用"
    if not md_p.exists():
        return False, f"{md_p.name} 不存在 → 必须由 {json_p.name} 重生成"
    jt, mt = json_p.stat().st_mtime, md_p.stat().st_mtime
    diff = mt - jt
    if diff < -1e-6 and abs(diff) >= FRESH_SEC:
        return False, (f"{md_p.name} mtime={datetime.fromtimestamp(mt):%Y-%m-%dT%H:%M:%S} "
                       f"早于 {json_p.name} mtime={datetime.fromtimestamp(jt):%Y-%m-%dT%H:%M:%S}"
                       f"（差 {diff:.0f}s）→ 报告比真源旧，必须重生成")
    if abs(diff) >= FRESH_SEC:
        # HR-37 验收原文是「md 与 json 的 mtime 差 < 60 秒」。这里原来写成
        # 「md 不早于 json 就算 PASS，并注一句同一批产物」——237 秒的差也判绿，
        # 而且文案还声称「同一批产物」，属于拿放宽后的判据充当验收原文。
        # 差大于阈值只有一个正当解释：渲染发生在上一次 check 之后，读者看到的是
        # 描述旧一轮检查的报告。那就该判红，让人 check→render 连跑。
        return False, (f"md 与 json mtime 差 {diff:.0f}s ≥ {FRESH_SEC:.0f}s"
                       f"（md={datetime.fromtimestamp(mt):%Y-%m-%dT%H:%M:%S} "
                       f"/ json={datetime.fromtimestamp(jt):%Y-%m-%dT%H:%M:%S}）"
                       f" → 报告不是这批检查的产物，请先 check.py 再 render，不许分开跑")
    return True, f"md 与 json mtime 差 {diff:.1f}s（< {FRESH_SEC:.0f}s，同批产物）"


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--json", default=str(JSON))
    ap.add_argument("--out", default=str(MD))
    ap.add_argument("--check-fresh", action="store_true")
    a = ap.parse_args(argv)
    jp, mp = Path(a.json), Path(a.out)

    if a.check_fresh:
        ok, why = check_fresh(jp, mp)
        print(("PASS " if ok else "FAIL ") + why)
        return 0 if ok else 1

    data = _load(jp)
    note = _note(data)
    if note and not str(data.get("summary_note") or "").strip():
        data["summary_note"] = note          # 回填摘要字段（只加这一个键，不动判定数据）
        jp.write_text(json.dumps(data, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
        print(f"summary_note 已回填进 {jp.name}（来源 {NOTE_MD.name}）")

    # --no-run：本入口只做 json → md，**不许顺手重跑 check.py**（重跑会把真源换掉，
    # 报告就变成「新 json + 旧摘要」的混合体）。
    rc = R.main(["--in", str(jp), "--out", str(mp), "--no-run"])
    if rc != 0:
        return rc

    # R28-13（裁定 A_body_one_denominator）：历史分母不进正文，只在文末附录出现。
    hist = Q / "accept" / "history_note.md"
    if hist.exists():
        tail = hist.read_text(encoding="utf-8").strip()
        if tail:
            with mp.open("a", encoding="utf-8", newline=chr(10)) as fh:
                fh.write(chr(10) * 2 + "---" + chr(10) * 2 + tail + chr(10))
    print(f"grep 摘要命中：涉及 343/342 = {_grep_nums(mp)}")
    print(f"--- mtime json={datetime.fromtimestamp(jp.stat().st_mtime):%H:%M:%S} "
          f"md={datetime.fromtimestamp(mp.stat().st_mtime):%H:%M:%S} "
          f"delta={mp.stat().st_mtime - jp.stat().st_mtime:.1f}s ---")
    ok, why = check_fresh(jp, mp)
    print(("PASS " if ok else "FAIL ") + why)
    return 0 if ok else 1


def _grep_nums(md: Path) -> str:
    if not md.exists():
        return "md 不存在"
    hits = [(i, ln.strip()) for i, ln in enumerate(md.read_text(encoding="utf-8").splitlines(), 1)
            if "343" in ln or "342" in ln]
    return f"{len(hits)} 行；首行 L{hits[0][0]}: {hits[0][1][:80]}" if hits else "0 行"


if __name__ == "__main__":
    try:
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    except Exception:
        pass
    raise SystemExit(main())
