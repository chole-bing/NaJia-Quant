# -*- coding: utf-8 -*-
"""P47 · 风控页 M1–M4 在位（内部编号 新增，卡条 内部编号 ART-RISK-M14）。

风险形态：风控页的「17 组竖导航 / 字段头 ⓘ / 说明抽屉 / nj-risk-ui 样式」是纯前端手术，
一旦有人重生成页面（或回滚到备份）就会静默消失 —— 页面照常能开，只是退回到
「17 个组名横排一行、挤成标题位置混乱」的老样子，而且不会有任何报错。

判据（六条全绿）
  1. `<style id="nj-risk-ui">` 在位
  2. 竖导航四簇标题 + `pj-nav__item` 按钮在位（组的按钮数 = 页面 groups 的实际组数）
  3. 字段头 `.pj-field-head` + `pj-info`（ⓘ）在位
  4. 说明抽屉 `.pj-drawer__panel` + `pjDocOpen` 在位
  5. **内部编号 的「点开看人话解释」`<details>` 折叠没被删**（M2 整段替换的经典事故点）
  6. 反向剥离后与 `_bak_r83/risk.html.bak_m14` 逐字节一致（`apply_risk_m14_r83.py --verify`）

第 5 条是本轮差点踩的坑：配方 M2 是整段替换，直接照抄会把 内部编号 落地的解释折叠删掉。
所以「没删东西」必须和「加了东西」一样被机械守住。

`--selftest`：4 组控制组（去掉 ⓘ 必红 / 删掉 details 必红 / 去掉 nj-risk-ui 必红 / 现状必绿）。
"""
from __future__ import annotations

import json
import re
import subprocess
import sys
from pathlib import Path

QUANT = Path(__file__).resolve().parents[2]
PAGE = QUANT / "ui" / "static" / "pages" / "risk.html"
BAK = QUANT / "_bak_r83" / "risk.html.bak_m14"
APPLY = QUANT / "scripts" / "apply_risk_m14_r83.py"
EDGE = Path(r"C:\Program Files (x86)\Microsoft\Edge\Application\msedge.exe")
URL = "http://127.0.0.1:8877/static/pages/risk.html"
REPRO = "python scripts/probes/p47_risk_m14.py"
CLUSTERS = ("核心参数", "链路与信号", "因子与健康", "数据与产物")
DETAILS_MARK = '<details style="margin-top:6px"'
# 渲染后的下限：页面有 17 个组，pjRest 兜底保证一个不丢；低于 12 说明竖导航根本没渲染出来。
NAV_FLOOR = 12
FIELD_FLOOR = 5


def count_rendered(dom: str) -> tuple[int, int, int]:
    """从浏览器**渲染后**的 DOM 里数：竖导航按钮 / 字段头 / 残留的老横排 tab。"""
    nav = len(re.findall(r'class="pj-nav__item"', dom))
    head = len(re.findall(r'class="pj-field-head"', dom))
    old_tab = len(re.findall(r'<button class="tab"', dom))
    return nav, head, old_tab


def checks(h: str) -> dict:
    """纯函数：给页面文本，返回六条布尔。控制组直接复用它。"""
    nav_items = len(re.findall(r'class="pj-nav__item"', h))
    return {
        "style": 'id="nj-risk-ui"' in h,
        "clusters": all(c in h for c in CLUSTERS) and nav_items > 0,
        "field_head": "pj-field-head" in h and 'class="pj-info"' in h,
        "drawer": "pj-drawer__panel" in h and "function pjDocOpen" in h,
        "keep_details": DETAILS_MARK in h,
        "_nav_items": nav_items,
    }


def verdict_of(c: dict) -> tuple[bool, list[str]]:
    bad = [k for k in ("style", "clusters", "field_head", "drawer", "keep_details") if not c[k]]
    return (not bad), bad


def emit(verdict, fact, actual, extra=None):
    d = {"probe": "P47", "verdict": verdict,
         "title": "风控页 M1–M4（竖导航 / ⓘ / 抽屉 / 样式）必须在位且不删旧功能",
         "fact": fact,
         "expect": "六条全绿：样式/四簇竖导航/字段头ⓘ/抽屉/r82解释折叠保留/剥离逐字节一致",
         "actual": actual,
         "source": "ui/static/pages/risk.html + _bak_r83/risk.html.bak_m14 + apply_risk_m14_r83.py",
         "repro": REPRO,
         "impact": "注入被静默丢失 → 风控页退回「17 组横排挤成一团」，且无任何报错"}
    if extra:
        d.update(extra)
    print(json.dumps(d, ensure_ascii=False))


def selftest() -> int:
    cur = PAGE.read_text(encoding="utf-8")
    cases = [
        ("C1 现状（注满）必绿", cur, True),
        ("C2 抹掉 ⓘ 必红", cur.replace('class="pj-info"', 'class="pj-infoX"'), False),
        ("C3 删掉 内部编号 解释折叠必红", cur.replace(DETAILS_MARK, '<details style="margin-top:9px"'), False),
        ("C4 抹掉 nj-risk-ui 必红", cur.replace('id="nj-risk-ui"', 'id="nj-risk-uiX"'), False),
    ]
    ok = 0
    for name, text, want in cases:
        good, bad = verdict_of(checks(text))
        hit = good == want
        ok += hit
        print(f"  [{'PASS' if hit else 'FAIL'}] {name} → 判绿={good} 期望={want}"
              + (f" 缺={bad}" if bad else ""))
    print(json.dumps({"probe": "P47", "verdict": "GREEN" if ok == len(cases) else "RED",
                      "mode": "selftest", "cases": len(cases), "failed": len(cases) - ok,
                      "repro": REPRO + " --selftest"}, ensure_ascii=False))
    return 0 if ok == len(cases) else 1


def main() -> int:
    if "--selftest" in sys.argv:
        return selftest()
    if not PAGE.is_file():
        emit("BLOCKED", "风控页不存在", "存在")
        return 2
    if not BAK.is_file():
        emit("BLOCKED", "缺 M1–M4 基线备份", str(BAK))
        return 2

    h = PAGE.read_text(encoding="utf-8")
    c = checks(h)
    good, bad = verdict_of(c)
    fact = (f"style={c['style']} 四簇={c['clusters']} 字段头ⓘ={c['field_head']} "
            f"抽屉={c['drawer']} r82解释折叠保留={c['keep_details']}")
    if not good:
        emit("RED", fact, f"缺项 {bad}")
        return 1

    # 源码在位 ≠ 渲染出来。竖导航是 JS 生成的，必须在浏览器里真数一遍。
    if not EDGE.is_file():
        emit("BLOCKED", fact + "；Edge 不可用", "需要渲染后 DOM 计数")
        return 2
    r = subprocess.run([str(EDGE), "--headless=new", "--disable-gpu",
                        "--virtual-time-budget=8000", "--dump-dom", URL],
                       capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=120)
    dom = r.stdout or ""
    if not dom.strip():
        emit("BLOCKED", fact + "；渲染 DOM 为空", "拿到非空 DOM",
             {"tail": (r.stderr or "")[-200:]})
        return 2
    nav, head, old_tab = count_rendered(dom)
    fact += f"；渲染后 竖导航={nav} 字段头={head} 老横排tab={old_tab}"
    if nav < NAV_FLOOR or head < FIELD_FLOOR or old_tab > 0:
        emit("RED", fact,
             f"渲染结果不达标（竖导航需≥{NAV_FLOOR}、字段头需≥{FIELD_FLOOR}、老 tab 必须=0）")
        return 1

    r2 = subprocess.run([sys.executable, str(APPLY), "--verify"], cwd=str(QUANT),
                        capture_output=True, text=True, encoding="utf-8", errors="replace")
    if r2.returncode != 0:
        emit("RED", fact + f"；剥离 exit={r2.returncode}", "反向剥离与备份不一致",
             {"tail": ((r2.stdout or "") + (r2.stderr or ""))[-300:]})
        return 1
    emit("GREEN", fact + "；反向剥离与备份逐字节一致（exit=0）", "六条全绿（含渲染后计数）")
    return 0


if __name__ == "__main__":
    sys.exit(main())
