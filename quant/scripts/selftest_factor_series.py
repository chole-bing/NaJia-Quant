# -*- coding: utf-8 -*-
"""factor/series 端到端自测（r58 · 宪法 8：发现 bug 必须固化成探针）。

背景（R58-FACTOR-SERIES-500）：
    /api/factor/series 自上线以来**从未成功过一次**——server 统一 `fn(params, payload)`
    调用约定，而 series 原签名是 `series(factor, window, horizon, tail)`，
    params dict 被当成 factor 收下 → `factor not in f.columns` 抛
    TypeError: unhashable type: 'dict'（实测 HTTP 500）。
    r58 修复为 analyze() 同款拆参约定。本自测固化三条判据，防回退：

  ① 正常路径：f_total 出真实行（date/factor_value/fwd_return/counted）+ provenance 双真源；
  ② 不存在的因子：ok=false + 明确说「f_daily 无列」（不编造）；
  ③ 缺参：ok=false + 给出可执行的下一步（示例 URL）。

判据走**离线路径**（直接调 factor_api.series，不经 HTTP）——HTTP 层的接线由
check_pages_usable.py 的五页自检覆盖；两层合起来才是完整闭环。
退出码：0 全过 / 1 有失败。
"""
from __future__ import annotations

import sys
from pathlib import Path

QUANT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(QUANT))

ok = bad = 0


def _check(name: str, cond: bool, detail: str = "") -> None:
    global ok, bad
    if cond:
        ok += 1
        print(f"[  ok  ] {name}")
    else:
        bad += 1
        print(f"[ FAIL ] {name}：{detail}")


def main() -> int:
    from ui.api import factor_api

    # ① 正常路径：f_total（yaml_default 常驻列）
    d = factor_api.series({"factor": "f_total", "window": 120, "tail": 5})
    _check("①a f_total ok=true", d.get("ok") is True, f"ok={d.get('ok')!r} msg={d.get('message')!r}")
    rows = d.get("rows") or []
    _check("①b 出真实行（5 行）", len(rows) == 5, f"rows={len(rows)}")
    if rows:
        r0 = rows[0]
        _check("①c 行字段齐全", all(k in r0 for k in ("date", "factor_value", "fwd_return", "counted")),
               f"keys={list(r0.keys())[:8]}")
    src = d.get("src") or {}
    _check("①d provenance 双真源", "f_daily" in str(src.get("factor")) and "sh000300" in str(src.get("return")),
           f"src={src}")

    # ② 不存在的因子：诚实报错，不编造
    d2 = factor_api.series({"factor": "R58_SELFTEST_NO_SUCH_FACTOR"})
    _check("②a NO_SUCH_FACTOR ok=false", d2.get("ok") is False, f"ok={d2.get('ok')!r}")
    _check("②b 说清无列", "无列" in str(d2.get("message") or ""), f"msg={d2.get('message')!r}")

    # ③ 缺参：给可执行下一步
    d3 = factor_api.series({})
    _check("③a 缺参 ok=false", d3.get("ok") is False, f"ok={d3.get('ok')!r}")
    _check("③b 给示例 URL", "factor=f_total" in str(d3.get("message") or ""), f"msg={d3.get('message')!r}")

    print(f"\n合计 PASS {ok} / FAIL {bad}")
    return 0 if bad == 0 else 1


if __name__ == "__main__":
    sys.exit(main())
