# -*- coding: utf-8 -*-
"""内部编号 六段覆盖率检查（可冷启动，不依赖 8877 在跑）。

判据（三条，全绿才 exit=0）
--------------------------
  1. 每条参数都能取到 **6 段**（what / input / runtime / output / chain / basis）；
  2. 抽不到的段必须显式 `missing=true` 并带原因，**不许编**；
  3. 两个页面都真的按 path 取真源（params.html / risk.html 各至少一处 `/api/params/six?path=`）。

为什么单独写一个脚本
--------------------
内部编号 的验收是「每条参数都能展开看到六段+箭头图；字段缺失显式标缺，不许编」。
这条以前靠人肉点页面，冷启动（服务没起）就没法验；而元规则 47 要求
「入口 → 落盘 → 回读一致」的端到端命令。本脚本直接调 `ui/api/param_six.get_six`
（与 HTTP 同一函数），因此**服务不必在跑**，结论与页面同源。

用法（cwd=quant）
-----------------
    .venv/Scripts/python.exe scripts/check_param_six_coverage.py
    .venv/Scripts/python.exe scripts/check_param_six_coverage.py --json

退出码：0 全绿 / 1 有缺段未标注或缺页面接线 / 2 读不了真源
"""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

QUANT = Path(__file__).resolve().parents[1]
if str(QUANT) not in sys.path:
    sys.path.insert(0, str(QUANT))

SEGS = ("what", "input", "runtime", "output", "chain", "basis")


def selftest() -> int:
    """控制组：把真源换成夹具，验「少一段」和「标了缺却没写原因」都能判红。"""
    from ui.api import param_six as PS

    real = PS._load_docs

    def run_with(docs):
        PS._load_docs = lambda: docs
        try:
            return main([])
        finally:
            PS._load_docs = real

    cases = []

    # A 正常：一条完整六段
    good = {k: {"name_cn": k, "tier": "free"} for k in ("x.y",)}
    for k in ("x.y",):
        # input 段由 locator/range 现场派生，不写在文档里；这里给足其余五段，
        # 让 input 走「标缺但带原因」的合法路径（这正是真源的形态）。
        good[k].update({"name_cn": "x.y", "meaning": "w", "runtime": "r", "outputs": "o",
                        "chain": "c", "basis": "b"})
    import io
    import contextlib
    buf = io.StringIO()
    with contextlib.redirect_stdout(buf):
        rc_a = run_with(good)
    cases.append(("A 完整六段 → 0", rc_a == 0))

    # B 少一段（input 缺失）→ 必须 1
    bad = json.loads(json.dumps(good))
    bad["x.y"].pop("outputs")
    buf = io.StringIO()
    with contextlib.redirect_stdout(buf):
        rc_b = run_with(bad)
    cases.append(("B 少 outputs 段 → 1", rc_b == 1))

    # C（内部编号 新增）只有运行证据、没有 runtime 文本 → ③ 段必须判缺。
    # 起因：PAMDOC-RUNTIME-GAP 实测 66 条 runtime 为空，而本检查器报「六段齐全 69/69」——
    # 因为 param_six 把「某 run_id 读到某值」的 traces 当成了 runtime 段的内容。
    # 这条控制组专门钉住那个洞：即使有 traces，没有 runtime 文本也必须判缺。
    good2 = json.loads(json.dumps(good))
    good2["x.y"]["runtime"] = ""
    good2["x.y"].pop("runtime_missing_reason", None)
    real_tr = PS._trace_evidence
    PS._trace_evidence = lambda p: [{"run_id": "fake", "value": 1, "source": "s", "callsite": "c"}]
    try:
        PS._load_docs = lambda: good2
        seg = next(s for s in PS.get_six({"path": "x.y"})["segments"] if s["key"] == "runtime")
        ok_c = bool(seg.get("missing"))
    finally:
        PS._trace_evidence = real_tr
        PS._load_docs = real
    cases.append(("C 只有运行证据、无 runtime 文本 → ③ 判缺", ok_c))

    for name, ok in cases:
        print(f"[{'OK ' if ok else 'FAIL'}] {name}")
    print(f"控制组 {len(cases)} 个，通过 {sum(1 for _, o in cases if o)} 个")
    return 0 if all(o for _, o in cases) else 1


def main(argv=None) -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--json", action="store_true")
    ap.add_argument("--selftest", action="store_true")
    a = ap.parse_args(argv)
    if a.selftest:
        return selftest()

    try:
        from ui.api import param_six
    except Exception as exc:                                   # noqa: BLE001
        print(f"[FATAL] 读不了 ui/api/param_six：{type(exc).__name__}: {exc}")
        return 2

    try:
        idx = param_six.get_six({})
    except Exception as exc:                                   # noqa: BLE001
        print(f"[FATAL] 取索引失败：{type(exc).__name__}: {exc}")
        return 2
    paths = [p["path"] for p in idx.get("params") or []]
    if not paths:
        print("[FATAL] 参数索引为空")
        return 2

    short, missing_seg, unlabeled = [], [], []
    for p in paths:
        try:
            d = param_six.get_six({"path": p})
        except Exception as exc:                               # noqa: BLE001
            short.append((p, f"取值失败 {type(exc).__name__}"))
            continue
        segs = d.get("segments") or []
        keys = [s.get("key") for s in segs]
        if len(segs) != 6 or tuple(keys) != SEGS:
            short.append((p, f"segments={len(segs)} keys={keys}"))
        for s in segs:
            if s.get("missing"):
                if not str(s.get("text") or "").strip():
                    unlabeled.append((p, s.get("key")))
                else:
                    missing_seg.append((p, s.get("key")))

    pages = {n: (QUANT / "ui" / "static" / "pages" / n).read_text(encoding="utf-8")
             for n in ("params.html", "risk.html")}
    wiring = {n: ("/api/params/six?path=" in t) for n, t in pages.items()}

    report = {
        "params": len(paths),
        "segments_ok": len(paths) - len(short),
        "short": short,
        "missing_but_labeled": len(missing_seg),
        "missing_unlabeled": unlabeled,
        "pages_wired": wiring,
    }
    if a.json:
        print(json.dumps(report, ensure_ascii=False, indent=1))
    else:
        print(f"参数 {len(paths)} 条；六段齐全 {report['segments_ok']}/{len(paths)}")
        print(f"显式标缺 {len(missing_seg)} 处（明细见 --json）")
        for p, k in missing_seg[:8]:
            print(f"  · 缺 {p} → {k}")
        print(f"页面接线：{wiring}")
        for p, why in short[:8]:
            print(f"  [FAIL] {p} {why}")
        for p, k in unlabeled[:8]:
            print(f"  [FAIL] {p} 的 {k} 段标了 missing 却没写原因（等于编）")

    ok = not short and not unlabeled and all(wiring.values())
    print(f"[{'OK' if ok else 'FAIL'}] 六段覆盖 + 缺段标注 + 两页接线")
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main())
