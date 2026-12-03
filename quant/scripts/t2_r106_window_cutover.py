"""R1-06 复现/回归：kh 回测窗口终点必须从切分配置派生，越界必须拒绝。

裁定 DR6-03 = A：默认 end 恒取切分点，任何来源越界都抛 ContractGap，无绕过开关。

跑法：cd quant; .venv\\Scripts\\python.exe scripts\\t2_r106_window_cutover.py
"""
from __future__ import annotations

import sys
from pathlib import Path

sys.path.insert(0, ".")

from b import batch as B  # noqa: E402
from d import data_root as DR  # noqa: E402

fails: list[str] = []


def check(name: str, cond: bool, detail: str = "") -> None:
    print(f"{'PASS' if cond else 'FAIL'} {name}" + (f"  [{detail}]" if detail and not cond else ""))
    if not cond:
        fails.append(name)


def main() -> int:
    cap = DR.cutover_date().replace("-", "")
    print(f"切分点 cutover_date={DR.cutover_date()} → 上限 {cap}（来源 {DR.cutover_source().get('source')}）")

    # 1) 无 bars 的默认档：end 必须等于切分点，不许再是 20241231
    s, e, src = B._resolve_backtest_window(None, None, [])
    print(f"默认档: start={s} end={e} source={src}")
    check("无 bars 默认 end = 切分点", e == cap, f"end={e} cap={cap}")
    check("默认 end 不越过切分点", e <= cap, f"end={e}")
    check("默认窗口来源标注来自切分点", "cutover" in src, src)

    # 2) cli 显式越界 end 必须拒绝
    err = None
    try:
        B._resolve_backtest_window("20200101", "20241231", [])
    except B.ContractGap as x:
        err = str(x)
    print("越界 cli end 报错：", (err or "<未抛错>")[:200])
    check("越界 cli end 抛 ContractGap", err is not None)

    # 3) bars.csv 越界也必须拒绝（不许只有 cli 档被管）
    err2 = None
    try:
        B._resolve_backtest_window(None, None, ["2020-01-02", "2024-12-31"])
    except B.ContractGap as x:
        err2 = str(x)
    check("bars.csv 越界抛 ContractGap", err2 is not None)

    # 4) 合法窗口正常返回
    s2, e2, src2 = B._resolve_backtest_window("20200101", "20231229", [])
    check("合法 end 正常返回", (s2, e2, src2) == ("20200101", "20231229", "cli"),
          f"{s2},{e2},{src2}")

    # 5) 源码扫描：两处旧站点不许再出现写死的 20241231
    for f in ("b/batch.py", "b/translate/emit_kh.py"):
        txt = Path(f).read_text(encoding="utf-8")
        check(f"{f} 无写死 20241231", "20241231" not in txt)

    print(f"\n{'OK' if not fails else 'FAILED'}: {len(fails)} 条断言未通过")
    return 0 if not fails else 1


if __name__ == "__main__":
    sys.exit(main())
