"""校验决策页「12 条待补参数」与真源清册逐条对得上（PARAMS-PAGE-GAP）。

为什么要有这个脚本：`docs/param_ui_gap.md` 里那句「40 项缺口」就是被
`src_only[:40]` 截断出来的假数，挂了好几轮没人发现——**页面上的数必须能与真源逐条对账**，
否则决策页给人的是错觉。本脚本只做一件事：把页面里写的路径/现值/区间，
逐条拿去和 `docs/param_ui_gap.md` 的「建议补入口」那 12 行比，差一个数就红。

比的时候只比**数值**（0.10 与 0.1 视为同一个数），不比写法：
页面上给人看的「现值 −0.03｜区间 −0.08–−0.01」用的是排版用的负号 U+2212，
清册里是 ASCII 连字符，两者不是同一个字符但表达同一个数。

另加两条硬规矩（老板裁定前就成立，不依赖他选哪个选项）：
  · `events.w_min` 在页面上必须是**默认不勾且恒不可保存**——它的现值 0.0 语义是
    「未设置（unset: true）」，把它做成可填入口等于让人替 06 定值。
  · 回执里必须带 `never_editable` 与 `locked_untouched`，否则前端漏传时无从追溯。

跑法：`.venv\\Scripts\\python.exe scripts\\check_param_page.py [--page 路径]`
退出码：0 = 全对上；1 = 有差异（差异逐条打印）。
"""
from __future__ import annotations

import argparse
import re
import sys
from pathlib import Path

QUANT = Path(__file__).resolve().parents[1]
PAGE = QUANT / "state" / "loop" / "decision_48c-params.html"
GAP = QUANT / "docs" / "param_ui_gap.md"

# 「现值 0.10｜区间 0.05–0.20」/「现值 21 条｜区间 5–260」/「现值 −0.03｜区间 −0.08–−0.01」
_ITEM = re.compile(
    r'name="p"\s+value="(?P<path>[^"]+)"[^>]*>.*?'
    r'现值\s*(?P<cur>[-−]?[\d.]+)\s*[^｜|<]*[｜|]\s*区间\s*(?P<rng>[^<]+)',
    re.S,
)


def _num(txt: str) -> float | None:
    t = txt.replace("−", "-").replace("–", "-").replace("—", "-").strip()
    m = re.match(r"^-?\d+(?:\.\d+)?$", t)
    return float(t) if m else None


def _range(txt: str) -> tuple[float | None, float | None]:
    t = txt.replace("−", "-").replace("–", "-").replace("—", "-")
    parts = [p for p in t.split("-") if p.strip()]          # 负数会把 '-' 切碎，下面补救
    nums = re.findall(r"-?\d+(?:\.\d+)?", t)
    if len(nums) < 2:
        return None, None
    return float(nums[0]), float(nums[1])


def page_items(html: str) -> dict[str, tuple[float | None, tuple[float | None, float | None], str]]:
    out = {}
    for m in _ITEM.finditer(html):
        out[m.group("path")] = (_num(m.group("cur")), _range(m.group("rng")), m.group("rng").strip())
    return out


def gap_items(md: str) -> dict[str, tuple[float | None, tuple[float | None, float | None]]]:
    out = {}
    for line in md.splitlines():
        c = [x.strip() for x in line.split("|")]
        if len(c) >= 10 and c[1].isdigit() and "建议补入口" in line:
            out[c[2].strip("`")] = (_num(c[4]), _range(c[6]))
    return out


def _check(html: str, md: str) -> list[str]:
    """核心判据集中在这一个函数里，自检直接喂改坏的页面给它。"""
    items = page_items(html)
    truth = gap_items(md)
    fails: list[str] = []
    if len(truth) != 12:
        fails.append(f"清册「建议补入口」解析出 {len(truth)} 条，应为 12（清册格式变了或汇总行混进来了）")
    miss = sorted(set(truth) - set(items))
    extra = sorted(set(items) - set(truth))
    if miss:
        fails.append(f"页面漏掉：{miss}")
    if extra:
        fails.append(f"页面多出（清册里不是「建议补入口」）：{extra}")

    for path in sorted(set(truth) & set(items)):
        cur_p, rng_p, raw_p = items[path]
        cur_t, rng_t = truth[path]
        if cur_p is None or cur_t is None or abs(cur_p - cur_t) > 1e-9:
            fails.append(f"{path} 现值 页={cur_p} 册={cur_t}")
        if rng_p != rng_t:
            fails.append(f"{path} 区间 页={rng_p}（原文 {raw_p}） 册={rng_t}")

    # 硬规矩①：events.w_min 必须默认不勾、且被 JS 强制置 false
    if not re.search(r"if\s*\(\s*e\.value\s*===\s*'events\.w_min'\s*\)\s*e\.checked\s*=\s*false", html):
        fails.append("events.w_min 缺少「加载时强制取消勾选」的代码（它 unset=true，不许做成可填入口）")
    # 硬规矩②：回执必须带 never_editable / locked_untouched
    for key in ("never_editable", "locked_untouched", "range_only"):
        if key not in html:
            fails.append(f"回执缺字段 {key}（前端漏传时无从追溯）")
    # 硬规矩③：locked 5 条一条都不许出现在勾选清单里
    for locked in ("cost.INIT_CAPITAL", "cost.MIN_COMMISSION",
                   "anomaly.cusum_k", "anomaly.z_window", "anomaly.drift_n"):
        if f'name="p" value="{locked}"' in html:
            fails.append(f"locked 参数 {locked} 出现在勾选清单里（它只读，不许有入口）")
    return fails


def selftest() -> int:
    """3 组控制组：把页面改坏，判据必须喊出来。不喊 = rubber stamp。"""
    html = PAGE.read_text(encoding="utf-8")
    md = GAP.read_text(encoding="utf-8")
    base = _check(html, md)
    groups = []

    def g(name, mutated, want_kw):
        fs = _check(mutated, md)
        hit = any(want_kw in f for f in fs)
        groups.append((name, not base and hit and bool(fs),
                       f"fails={len(fs)} 命中关键字={hit} base={len(base)}"))

    g("① 改错一个现值（4.0→5.0）", html.replace("现值 4.0", "现值 5.0"), "现值")
    g("② 删掉一条参数", html.replace('name="p" value="signal.min_history"', 'name="x" value="signal.min_history"'), "漏掉")
    g("③ 去掉 events.w_min 的强制取消勾选",
      html.replace("if(e.value==='events.w_min') e.checked=false", ""), "events.w_min")
    g("④ 把 locked 参数塞进勾选清单",
      html.replace('name="p" value="signal.min_history"',
                   'name="p" value="anomaly.cusum_k"').replace(
          'name="x" value="signal.min_history"', 'name="p" value="anomaly.cusum_k"'),
      "locked")
    g("⑤ 回执丢字段", html.replace("never_editable", "neverEdit"), "never_editable")

    ok = sum(1 for _, good, _ in groups if good)
    for name, good, detail in groups:
        print(f"  [{'PASS' if good else 'FAIL'}] {name} | {detail}")
    print(f"\n合计 PASS {ok} / FAIL {len(groups) - ok}（另：未改动的原页面必须无 fails，当前 {len(base)}）")
    return 0 if ok == len(groups) and not base else 1


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--page", default=str(PAGE))
    ap.add_argument("--gap", default=str(GAP))
    ap.add_argument("--selftest", action="store_true", help="用改坏的页面验证判据会喊")
    a = ap.parse_args()
    if a.selftest:
        return selftest()
    page_p, gap_p = Path(a.page), Path(a.gap)
    for p in (page_p, gap_p):
        if not p.is_file():
            print(f"[FAIL] 缺文件：{p}")
            return 1
    html = page_p.read_text(encoding="utf-8")
    fails = _check(html, gap_p.read_text(encoding="utf-8"))
    if fails:
        print(f"[FAIL] {page_p.name} 与真源不一致，共 {len(fails)} 处：")
        for f in fails:
            print("  - " + f)
        return 1
    print(f"[PASS] 页面 {len(page_items(html))} 条 == 清册 {len(gap_items(gap_p.read_text(encoding='utf-8')))} 条，"
          f"现值与区间逐条一致；events.w_min 默认不勾且不可保存；locked 5 条未上台")
    return 0


if __name__ == "__main__":
    sys.exit(main())
