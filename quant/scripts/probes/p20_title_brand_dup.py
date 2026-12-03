"""P20 · 页面标题不许重复品牌名（HR-67 must_do 第 3 条的机器守卫）。

为什么有这条（2026-12-03 第 53 轮实测，人工发现的 bug）
------------------------------------------------------
老板 HR-67 原话：「DSH EAC 出现两次观感不好」。裁定 must_do 第 3 条写死：
「页面 title 从「总览 · 纳佳量化工作台」改为「总览」；品牌名全页面出现次数 ≤1」。

第 53 轮实测：**只有 overview.html 改过，另外 9 个页面全部没改**。
浏览器标签上写着「参数台 · 纳佳量化工作台」，左侧栏又写着「纳佳量化工作台」，
同一个名字在一屏里出现两次 —— 老板说的「观感不好」就是它。
params.html 更彻底：title 一次 + 侧栏一次 = 页面源里出现 2 次。

为什么不能靠人记
----------------
这是纯外观约定，不影响任何接口，所以任何功能测试都发现不了它。
改一次以后，只要有人新加一个页面、或从别的页面复制骨架，就会把品牌后缀又带回来
—— 它会缓慢复发，而每次复发都不会报错。所以必须有一条机器守卫。

判据（三条，全绿才 GREEN）
--------------------------
  1. 每个页面的 <title> 不许包含品牌名「纳佳量化工作台」；
  2. 每个页面 HTML 源内品牌名出现次数 ≤1（唯一允许的那 1 次是侧栏 .brand__name）；
  3. 页面 <title> 不许为空、不许只剩分隔符（防止第 1 条被「删成空」糊弄过去）。

为什么判据 3 是必须的
--------------------
只写「不许含品牌名」，那把 title 整体删掉、或改成「· 」也能过。
判据 3 把「改短名」和「删掉」区分开：要求的是**短名**，不是**没有名字**。

口径：只读静态文件，不起服务，避免端口未起时假 BLOCKED。
"""
from __future__ import annotations

import io
import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from _common import BLOCKED, GREEN, QUANT, RED, blocked, emit  # noqa: E402

REPRO = "python scripts/probes/p20_title_brand_dup.py"
BRAND = "纳佳量化工作台"
PAGES = QUANT / "ui" / "static" / "pages"


def _scan() -> list:
    rows = []
    for p in sorted(PAGES.glob("*.html")):
        src = io.open(p, encoding="utf-8", errors="ignore").read()
        m = re.search(r"<title>([^<]*)</title>", src)
        title = (m.group(1) if m else "").strip()
        rows.append({
            "page": p.name,
            "title": title,
            "has_title_tag": bool(m),
            "brand_in_title": BRAND in title,
            "brand_count": src.count(BRAND),
        })
    return rows


def main() -> int:
    if not PAGES.is_dir():
        return blocked("P20", "页面目录不存在，无法判定",
                       source=str(PAGES), repro=REPRO)

    rows = _scan()
    if not rows:
        return blocked("P20", "页面目录下没有任何 .html，无法判定",
                       source=str(PAGES), repro=REPRO)

    bad_title = [r for r in rows if r["brand_in_title"]]
    bad_count = [r for r in rows if r["brand_count"] > 1]
    bad_empty = [r for r in rows
                 if (not r["has_title_tag"])
                 or (not r["title"])
                 or (not re.sub(r"[·\-—|/\s]", "", r["title"]))]

    checks = [
        ("① title 不含品牌名", not bad_title,
         "违规 {0} 页：{1}".format(
             len(bad_title),
             ", ".join("{0}「{1}」".format(r["page"], r["title"]) for r in bad_title[:6]) or "无")),
        ("② 页面内品牌名 ≤1 次", not bad_count,
         "超限 {0} 页：{1}".format(
             len(bad_count),
             ", ".join("{0}={1}次".format(r["page"], r["brand_count"]) for r in bad_count[:6]) or "无")),
        ("③ title 是短名（非空、非纯分隔符）", not bad_empty,
         "异常 {0} 页：{1}".format(
             len(bad_empty),
             ", ".join("{0}「{1}」".format(r["page"], r["title"]) for r in bad_empty[:6]) or "无")),
    ]

    failed = [c for c in checks if not c[1]]
    fact = "；".join("{0} → {1}（{2}）".format(c[0], "ok" if c[1] else "FAIL", c[2])
                     for c in checks)
    titles = ", ".join("{0}={1}".format(r["page"].replace(".html", ""), r["title"])
                       for r in rows)

    if failed:
        return emit("P20", RED, "页面标题重复品牌名（老板 HR-67「出现两次观感不好」）",
                    fact=fact,
                    expect="title 只写短名（如「参数台」），品牌名全页最多出现 1 次（侧栏）",
                    actual="全量 title：" + titles,
                    source="quant/ui/static/pages/*.html 的 <title> 与正文品牌名计数",
                    repro=REPRO,
                    impact="浏览器标签与侧栏同时出现同一品牌名，老板原话「观感不好」；"
                           "此缺陷不影响任何接口，功能测试永远发现不了，只能靠本探针")
    return emit("P20", GREEN, "页面标题只写短名，品牌名全页最多 1 次",
                fact=fact,
                expect="title 不含品牌名；页面源内品牌名 ≤1；title 非空",
                actual="共 {0} 个页面全部合规".format(len(rows)),
                source="quant/ui/static/pages/*.html",
                repro=REPRO,
                impact="无：标签栏与侧栏不再重复，长标题也不再被浏览器截断")


if __name__ == "__main__":
    sys.exit(main())
