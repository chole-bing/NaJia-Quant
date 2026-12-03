# -*- coding: utf-8 -*-
"""文档 vs 实测产物 一致性机检（HR-103 ④ 交付侧）。

问题：docs/exposure_throttle_benchmark.md 里那张 35 行实数表是脚本生成的，
      但生成之后如果 bench 重跑、或有人手改了表格，文档就会静默漂移。
      此前 r49 已经踩过同类坑（写死 0.36 的反例静默过期）。

做法：解析 md 表格 → 与 docs/exposure_levels_bench.json 逐格比对，
      任一格不匹配即 FAIL 并打印「日期/档位/字段 文档值 vs 产物值」。

控制组（--selftest）：
  C1 原样 → 必须 0
  C2 有人手改一个数字（39.82 → 39.83）→ 必须 1，且报出该格
  C3 有人删掉一行 → 必须 1，且报「行数不符」
  C4 有人把 trim 与 reject 两列对调 → 必须 1
"""
import io
import json
import os
import re
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
DOC = os.path.join(ROOT, "docs", "exposure_throttle_benchmark.md")
BENCH = os.path.join(ROOT, "docs", "exposure_levels_bench.json")

ROW = re.compile(
    r"^\|\s*(\d{4}-\d{2}-\d{2})\s*\|\s*([\d.]+)\s*\|\s*([\d.]+)\s*\|\s*([\d,.]+)\s*"
    r"\|\s*([\d.]+)\s*\|\s*([\d,.]+)\s*\|\s*$"
)


def parse(doc_text):
    rows = []
    for ln in doc_text.splitlines():
        m = ROW.match(ln.strip())
        if m:
            d, lv, rp, ra, tp, ta = m.groups()
            rows.append({
                "date": d,
                "level": "%.2f" % float(lv),
                "reject_pct": float(rp),
                "reject_amt": float(ra.replace(",", "")),
                "trim_pct": float(tp),
                "trim_amt": float(ta.replace(",", "")),
            })
    return rows


def compare(doc_rows, bench, doc_text=""):
    diffs = []
    grid = bench["grid"]
    want_n = len(bench["dates"]) * len(bench["levels"])
    if len(doc_rows) != want_n:
        diffs.append("行数不符：文档 %d 行，产物应为 %d 行（%d 日 × %d 档）"
                     % (len(doc_rows), want_n, len(bench["dates"]), len(bench["levels"])))
    for r in doc_rows:
        g = grid.get(r["date"], {}).get(r["level"])
        if g is None:
            diffs.append("%s / %s：产物里没有这一格" % (r["date"], r["level"]))
            continue
        rj, tr = g["reject"], g["trim"]
        checks = [
            ("reject 敞口%", r["reject_pct"], round(rj["exposure_pct"], 2), 0.005),
            ("reject 发单额", r["reject_amt"], round(rj["amount"], 1), 0.05),
            ("trim 敞口%", r["trim_pct"], round(tr["exposure_pct"], 2), 0.005),
            ("trim 发单额", r["trim_amt"], round(tr["amount"], 1), 0.05),
        ]
        for name, dv, jv, tol in checks:
            if abs(dv - jv) > tol:
                diffs.append("%s / %s / %s：文档 %.2f vs 产物 %.2f"
                             % (r["date"], r["level"], name, dv, jv))
    # 产物时间戳必须写进文档：否则表格是「哪一次跑出来的」就说不清，
    # bench 重跑后文档会静默指向旧产物（与「写死 0.36 静默过期」同一类漂移）
    stamp = bench.get("generated_at")
    if stamp and stamp not in doc_text:
        diffs.append("时间戳不符：文档未写产物 generated_at=%s（说明文档指向的是旧一次 bench）" % stamp)
    seen = {(r["date"], r["level"]) for r in doc_rows}
    for d in bench["dates"]:
        for lv in bench["levels"]:
            k = "%.2f" % lv
            if (d, k) not in seen:
                diffs.append("%s / %s：产物有、文档缺" % (d, k))
    return diffs


def _selftest():
    doc = io.open(DOC, encoding="utf-8").read()
    bench = json.load(io.open(BENCH, encoding="utf-8"))
    rows = parse(doc)
    cases = []

    d0 = compare(rows, bench, doc)
    cases.append(("C1 文档原样必须一致", not d0, d0[:3]))

    # C2 改一个数字
    bad = doc.replace("| 2026-11-16 | 0.40 | 39.82 |", "| 2026-11-16 | 0.40 | 39.83 |", 1)
    d2 = compare(parse(bad), bench, bad)
    cases.append(("C2 手改一个敞口数必须被抓出",
                  any("39.83" in x for x in d2), d2[:2]))

    # C3 删一行
    lines = doc.splitlines()
    idx = next(i for i, l in enumerate(lines) if ROW.match(l.strip()))
    del lines[idx]
    d3 = compare(parse("\n".join(lines)), bench, "\n".join(lines))
    cases.append(("C3 删一行必须报行数不符",
                  any("行数不符" in x for x in d3), d3[:2]))

    # C4 两列对调（模拟改表头口径却没改数）
    swapped = doc.replace("| 2026-11-30 | 0.20 | 0.00 | 0.0 | 20.00 | 19,923.0 |",
                          "| 2026-11-30 | 0.20 | 20.00 | 19,923.0 | 0.00 | 0.0 |", 1)
    d4 = compare(parse(swapped), bench, swapped)
    cases.append(("C4 两列对调必须被抓出", len(d4) >= 2, d4[:3]))

    # C5 表格数据全对、但时间戳指向旧产物 → 必须被抓出
    stamp = bench.get("generated_at", "")
    stale = doc.replace(stamp, "2026-01-01T00:00:00", 1) if stamp else doc
    d5 = compare(parse(stale), bench, stale)
    cases.append(("C5 时间戳指向旧产物必须被抓出",
                  any("时间戳不符" in x for x in d5) and len(d5) == 1, d5[:2]))

    bad_n = 0
    for name, ok, got in cases:
        print("[%s] %s%s" % ("PASS" if ok else "FAIL", name, "" if ok else "  实际=%r" % (got,)))
        bad_n += 0 if ok else 1
    print("SELFTEST RESULT: %s fail=%d total=%d" % ("PASS" if bad_n == 0 else "FAIL", bad_n, len(cases)))
    return 0 if bad_n == 0 else 1


def main():
    doc = io.open(DOC, encoding="utf-8").read()
    bench = json.load(io.open(BENCH, encoding="utf-8"))
    rows = parse(doc)
    diffs = compare(rows, bench, doc)
    print("文档表 %d 行 ｜ 产物 %d 日 × %d 档 = %d 格"
          % (len(rows), len(bench["dates"]), len(bench["levels"]),
             len(bench["dates"]) * len(bench["levels"])))
    if diffs:
        print("RESULT: FAIL 差异 %d 处" % len(diffs))
        for x in diffs[:20]:
            print("  - " + x)
        if len(diffs) > 20:
            print("  …（共 %d 处，此处只列前 20）" % len(diffs))
        return 1
    print("RESULT: PASS 文档 35 行与 docs/exposure_levels_bench.json 逐格一致")
    return 0


if __name__ == "__main__":
    if "--selftest" in sys.argv:
        sys.exit(_selftest())
    sys.exit(main())
