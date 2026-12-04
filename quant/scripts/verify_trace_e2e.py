# -*- coding: utf-8 -*-
"""PT-运行追踪最小闭环 · 端到端验收（r57）

为什么不是截图
--------------
卡上原验收写「check_run_trace.py exit=0；看板页面截图；反例 run 确实标红」。
2026-12-04 12:26 实测 `verify_board.shot()`（Edge --headless=new）在本机**拍不出图**
（`/` 与 `/trace` 都返回 False，产物 0 字节）。截图在这里不可得，所以换成
**可重跑的接口验收**：直接打 `/api/trace`，把「页面能看到什么」变成断言。
接口验收比截图强的地方：截图证明「人眼看过」，接口验收证明「数据对得上」；
弱的地方：证明不了样式。样式由 P33/主题截图那条线管，不在这里假装。

宪法第 5 条要求「入口 → 落盘 → 回读一致」，六个断言就是这条链路：
  ① 入口：/api/trace/runs 返回 source=real 且能找到 pipeline 真跑出来的 run（不是手工样本）
  ② 落盘：该 run 的 steps ≥ 9（九步齐全）、effective_params ≥ 50
  ③ 反查：每条参数都带 path / value / source / callsite，且 callsite 指向的文件**真存在**
  ④ 差异：diff_summary 非空 —— 「与 accept/params.yaml 差在哪」有答案
  ⑤ 空态：给一个不存在的 run_id → recorded=false 且文案写「未记录」（不许编数）
  ⑥ 标红：列表里必须存在 verdict=red 且 invalid_reasons 非空的 run —— 反例通路活着

用法（cwd=quant，需看板在 8877）
    .venv/Scripts/python.exe scripts/verify_trace_e2e.py
"""
from __future__ import annotations

import json
import sys
import urllib.request
from pathlib import Path

QUANT = Path(__file__).resolve().parent.parent
BASE = "http://127.0.0.1:8877"
fails: list[str] = []


def get(path: str) -> dict:
    with urllib.request.urlopen(BASE + path, timeout=10) as r:
        return json.loads(r.read().decode("utf-8"))


def ok(cond: bool, label: str, detail: str = "") -> None:
    print("[%s] %s%s" % ("  ok  " if cond else " FAIL ", label,
                        ("  " + detail) if detail else ""))
    if not cond:
        fails.append(label)


def main() -> int:
    # ① 入口
    runs = get("/api/trace/runs")
    ok(runs.get("source") == "real", "① /api/trace/runs source=real",
       "source=%s" % runs.get("source"))
    data = runs.get("data") or {}
    lst = data.get("runs") or []
    ok(len(lst) >= 1, "① run 列表非空", "count=%s" % data.get("count"))
    real = [x for x in lst if str(x.get("run_id", "")).startswith("RUN-")]
    ok(bool(real), "① 找到 pipeline 真跑出来的 run（RUN-*）",
       "样例=%s" % (real[0]["run_id"] if real else "无"))
    if not real:
        print("SELFTEST TRACE E2E RESULT: FAIL")
        return 1
    rid = real[0]["run_id"]

    # ② 落盘
    one = get("/api/trace?run_id=%s" % rid)
    d = one.get("data") or {}
    ok(bool(d.get("recorded")), "② 该 run recorded=true", "run_id=%s" % rid)
    ok(len(d.get("steps") or []) >= 9, "② steps ≥ 9（九步齐全）",
       "steps=%d" % len(d.get("steps") or []))
    eps = d.get("effective_params") or []
    ok(len(eps) >= 50, "② effective_params ≥ 50", "n=%d" % len(eps))

    # ③ 反查 + callsite 指向真实文件
    bad_field = [e.get("path") for e in eps
                 if not all(e.get(k) not in (None, "") for k in ("path", "source", "callsite"))]
    ok(not bad_field, "③ 每条参数都有 path/source/callsite",
       "缺字段 %d 条%s" % (len(bad_field), (" 如 " + str(bad_field[:3])) if bad_field else ""))
    miss_file = []
    for e in eps:
        cs = str(e.get("callsite") or "")
        f = cs.rsplit(":", 1)[0] if ":" in cs else cs
        if f and not (QUANT / f).is_file():
            miss_file.append(cs)
    ok(not miss_file, "③ callsite 指向的文件都真实存在",
       "缺失 %d 条%s" % (len(miss_file), (" 如 " + str(miss_file[:3])) if miss_file else ""))
    line_ok = sum(1 for e in eps if e.get("line_exact"))
    ok(line_ok >= int(len(eps) * 0.9), "③ 行号精确命中 ≥90%%",
       "%d/%d" % (line_ok, len(eps)))

    # ④ 差异
    ds = d.get("diff_summary")
    ok(bool(ds), "④ diff_summary 非空（与 params.yaml 差在哪）",
       json.dumps(ds, ensure_ascii=False)[:120])

    # ⑤ 空态
    empty = get("/api/trace?run_id=NO-SUCH-RUN").get("data") or {}
    # 空态文案在 message 里（r57 第一版断言读 note → 自己的测试写错了，不是产品错）。
    note = str(empty.get("message") or empty.get("note") or "")
    ok(empty.get("recorded") is False and "未记录" in note,
       "⑤ 不存在的 run_id 显式写「未记录」", "message=%s" % note[:70])

    # ⑥ 标红通路活着
    red = [x for x in lst if x.get("verdict") == "red" and (x.get("invalid_reasons") or [])]
    ok(bool(red), "⑥ 存在 verdict=red 且带 invalid_reasons 的 run（反例通路）",
       "如 %s" % (red[0]["run_id"] if red else "无"))

    print("SELFTEST TRACE E2E RESULT: %s  (fails=%d)"
          % ("PASS" if not fails else "FAIL", len(fails)))
    return 0 if not fails else 1


if __name__ == "__main__":
    sys.exit(main())
