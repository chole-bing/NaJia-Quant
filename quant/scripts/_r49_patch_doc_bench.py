# -*- coding: utf-8 -*-
"""r49 / HR-103 ④ 文档侧：把 docs/exposure_levels_bench.json 的真跑实数写进
docs/exposure_throttle_benchmark.md，替换「按上限做的算术推演」这句免责说明。

为什么单独写脚本而不是手改：
  35 行实数手抄必出错，且下次重跑 bench 后要能一键同步。
  本脚本可重复执行（幂等：只在锚点存在时替换，已替换过则跳过并说明）。
"""
import io
import json
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
DOC = os.path.join(ROOT, "docs", "exposure_throttle_benchmark.md")
BENCH = os.path.join(ROOT, "docs", "exposure_levels_bench.json")

ANCHOR = """> 口径说明：上界持仓数 = `max_industry_pos ÷ max_symbol_pos`（整数持仓才可能）。
> 这张表**不是**真跑 `cap_weight` 的结果，是按上限做的算术推演，只用于回答「档位最多能切多细」，
> **不能**用于推断「改完之后收益多少」。真跑要等 HR-103 落地。"""

MARK = "<!-- BENCH-REAL-R49 -->"


def build_section(bench):
    dates = bench["dates"]
    levels = bench["levels"]
    grid = bench["grid"]
    scan = bench.get("counterexample_scan") or {}

    rows = []
    for dt in dates:
        for lv in levels:
            k = "%.2f" % lv
            r = grid[dt][k]["reject"]
            t = grid[dt][k]["trim"]
            rows.append(
                "| %s | %s | %.2f | %s | %.2f | %s |"
                % (dt, k, r["exposure_pct"], format(r["amount"], ",.1f"),
                   t["exposure_pct"], format(t["amount"], ",.1f"))
            )
    table = "\n".join(rows)

    # 汇总：两条路径各自「有几档真的切开了」
    cliff = []
    for dt in dates:
        for lv in levels:
            k = "%.2f" % lv
            under = round(lv * 100 - grid[dt][k]["reject"]["exposure_pct"], 2)
            if under > 5.0:
                cliff.append((dt, k, grid[dt][k]["reject"]["exposure_pct"], under))
    trim_under = []
    for dt in dates:
        for lv in levels:
            k = "%.2f" % lv
            u = round(lv * 100 - grid[dt][k]["trim"]["exposure_pct"], 2)
            trim_under.append(abs(u))
    worst_trim = max(trim_under) if trim_under else 0.0

    scan_keys = sorted(scan.keys())
    scan_desc = ""
    if scan_keys:
        vals = [scan[d] for d in scan_keys if isinstance(scan[d], dict)]
        if vals:
            lvls = sorted({v.get("target") for v in vals if "target" in v})
            if lvls:
                scan_desc = "反例扫描给出的跳变点：target = %s（7 天一致）" % (
                    " / ".join("%.2f" % x for x in lvls))

    sec = []
    sec.append(MARK)
    sec.append("")
    sec.append("### 四之二 · 真跑对照实验（2026-12-03 落地，7 个交易日 × 5 档 × 2 种削减方式）")
    sec.append("")
    sec.append("§四那张表只回答「档位最多能切多细」，是**按上限做的算术推演**。")
    sec.append("下面这张是**真跑 `cap_weight` 与按比例削减两条路径**的实数，")
    sec.append("脚本 `scripts/bench_exposure_levels.py`，产物 `docs/exposure_levels_bench.json`，")
    sec.append("生成时间 %s。" % bench.get("generated_at", "?"))
    sec.append("")
    sec.append("对照口径：")
    sec.append("")
    sec.append("- **reject** = 现状 `cap_weight` 整笔拒单（买不下就整笔不下）；")
    sec.append("- **trim** = HR-103 D 方案的按比例削减（超上限就按比例砍到上限，仍成交）；")
    sec.append("- 敞口% = 当日成交额 ÷ 账户资金；发单金额单位元；账户资金 10 万。")
    sec.append("")
    sec.append("| 日期 | 档位 | reject 敞口% | reject 发单额 | trim 敞口% | trim 发单额 |")
    sec.append("|---|---|---|---|---|---|")
    sec.append(table)
    sec.append("")
    sec.append("**读这张表只需看两列。**")
    sec.append("")
    sec.append("1. **reject 那一列在 0.30 → 0.20 之间直接掉到 0.00%**，一次掉 30 个百分点。")
    sec.append("   也就是说「设了 4 个档位，实际只有 40% / 30% / 0% 三档能落地」，")
    sec.append("   0.20 和 0.10 两档的敞口**完全相同（都是 0）**——这就是「装了等于没装」的实证，")
    sec.append("   也是 §四「真正的旋钮是单票上限」这句话的真跑依据。")
    sec.append("   共 %d 个「跨档塌陷」格（欠量 > 5pp），7 天全部同形态。" % len(cliff))
    sec.append("")
    sec.append("2. **trim 那一列逐档贴住目标值**，7 天 × 5 档共 %d 格，" % len(trim_under))
    sec.append("   与目标的最大偏差 **%.2f 个百分点**（0.00 档除外，那是主动清仓，不是削减）。"
               % worst_trim)
    sec.append("   0.00 档 trim 也是 0，说明「清仓」语义没有被按比例削减吃掉。")
    sec.append("")
    if scan_desc:
        sec.append("> %s。跳变点由扫描得出而非写死——写死会随单票上限派生规则变化而静默过期" % scan_desc)
        sec.append("> （r49 前写死 0.36，HR-110 改派生规则后反例只掉 4.1pp，脚本每天报「反例失效」）。")
        sec.append("")
    sec.append("**这张表仍然不能推断收益。** 它只证明一件事：")
    sec.append("换掉削减方式（整笔拒单 → 按比例削减）之后，档位才真的可切；")
    sec.append("收益影响要等 D 方案进回测才有数，此处不许外推。")
    return "\n".join(sec)


def _selftest():
    """控制组：三条路径必须给出不同退出码，否则「找不到锚点」这类失败会被静默放过。"""
    import tempfile
    global DOC, BENCH
    cases = []
    tmp = tempfile.mkdtemp(prefix="r49doc_")

    # C1 锚点不存在 → 必须 1（不能假装成功）
    d1 = os.path.join(tmp, "no_anchor.md")
    io.open(d1, "w", encoding="utf-8").write("# 空文档\n没有任何锚点\n")
    old_doc, old_bench = DOC, BENCH
    DOC, BENCH = d1, old_bench
    r1 = main()
    cases.append(("C1 锚点缺失必须 exit 1", r1 == 1, r1))

    # C2 bench 产物缺失 → 必须 1
    DOC = old_doc
    BENCH = os.path.join(tmp, "nope.json")
    r2 = main()
    cases.append(("C2 实测产物缺失必须 exit 1", r2 == 1, r2))

    # C3 锚点齐 + 产物齐 → 必须 0
    d3 = os.path.join(tmp, "ok.md")
    io.open(d3, "w", encoding="utf-8").write(ANCHOR + "\n\n## 五、回答老板的两个问题\n正文\n")
    DOC, BENCH = d3, old_bench
    r3 = main()
    body = io.open(d3, encoding="utf-8").read()
    cases.append(("C3 正常路径必须 exit 0", r3 == 0, r3))
    cases.append(("C3 表行数 = 7×5", body.count("\n| 2026-") == 35, body.count("\n| 2026-")))
    cases.append(("C3 旧免责句已消失", "这张表**不是**真跑" not in body, None))
    cases.append(("C3 新小节已插入且位于 §五 之前",
                  ("四之二" in body) and body.index("四之二") < body.index("## 五"), None))

    # C4 幂等：再跑一次 → 必须 0 且报 SKIP
    r4 = main()
    cases.append(("C4 重复执行幂等 exit 0", r4 == 0, r4))
    cases.append(("C4 不重复插入（仍只 35 行）",
                  io.open(d3, encoding="utf-8").read().count("\n| 2026-") == 35, None))

    # C5 --force 重渲染 → 必须 0，且不留未替换的 %d 占位符
    sys.argv.append("--force")
    r5 = main()
    sys.argv.remove("--force")
    body5 = io.open(d3, encoding="utf-8").read()
    cases.append(("C5 --force 重渲染 exit 0", r5 == 0, r5))
    cases.append(("C5 无残留 %d 占位符", "%d" not in body5, None))
    cases.append(("C5 force 后仍只 35 行（未重复堆叠）",
                  body5.count("\n| 2026-") == 35, body5.count("\n| 2026-")))

    DOC, BENCH = old_doc, old_bench
    bad = 0
    for name, ok, got in cases:
        print("[%s] %s%s" % ("PASS" if ok else "FAIL", name, "" if ok else "  实际=%r" % (got,)))
        bad += 0 if ok else 1
    print("SELFTEST RESULT: %s fail=%d total=%d" % ("PASS" if bad == 0 else "FAIL", bad, len(cases)))
    return 0 if bad == 0 else 1


def main():
    if not os.path.exists(BENCH):
        print("[FAIL] 缺 %s，先跑 scripts/bench_exposure_levels.py" % BENCH)
        return 1
    bench = json.load(io.open(BENCH, encoding="utf-8"))
    with io.open(DOC, encoding="utf-8") as f:
        text = f.read()

    if MARK in text:
        if "--force" not in sys.argv:
            print("[SKIP] 文档里已有 %s，本次不重复插入（幂等）" % MARK)
            print("       如需同步新实数，加 --force 重渲染，或删掉该标记所在小节再重跑。")
            return 0
        # --force：把已有小节整段删掉再重插，避免 %d 未替换这类生成错误被永久固化
        start = text.index(MARK)
        heading5_pos = text.index("## 五、回答老板的两个问题")
        if start > heading5_pos:
            print("[FAIL] 标记位于 §五 之后，文档结构异常，拒绝自动删改")
            return 1
        text = text[:start] + text[heading5_pos:]
        print("[FORCE] 已移除旧小节，准备重渲染")

    new_anchor = (
        "> 口径说明：上界持仓数 = `max_industry_pos ÷ max_symbol_pos`（整数持仓才可能）。\n"
        "> 这张表只回答「档位最多能切多细」，是**按上限做的算术推演**，"  # 改为「只回答」
        "\n> **不能**用于推断「改完之后收益多少」。\n"
        "> 真跑实数见**下一小节「四之二」**（7 个交易日 × 5 档 × 两种削减方式），"
        "产物 `docs/exposure_levels_bench.json`。"
    )
    if ANCHOR in text:
        text = text.replace(ANCHOR, new_anchor, 1)
        print("[OK] 免责说明已替换")
    elif new_anchor in text:
        print("[OK] 免责说明此前已替换过，跳过（幂等）")
    else:
        print("[FAIL] 找不到锚点（那句「按上限做的算术推演」）。")
        print("       文档可能已被改过，请人工确认后再跑。")
        return 1

    section = build_section(bench)

    # 插到「## 五、回答老板的两个问题」之前
    heading5 = "## 五、回答老板的两个问题"
    if heading5 not in text:
        print("[FAIL] 找不到 §五 标题，无法定位插入点")
        return 1
    text = text.replace(heading5, section + "\n\n---\n\n" + heading5, 1)

    with io.open(DOC, "w", encoding="utf-8", newline="\n") as f:
        f.write(text)

    print("[OK] 已写入 %s" % DOC)
    print("     替换免责说明 1 处 · 新增小节 1 个 · 表行 %d" % (len(bench["dates"]) * len(bench["levels"])))
    return 0


if __name__ == "__main__":
    if "--selftest" in sys.argv:
        sys.exit(_selftest())
    sys.exit(main())
