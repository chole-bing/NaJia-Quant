# -*- coding: utf-8 -*-
"""内部编号 13 对拍窗口边界断言（内部编号 dev-A 收尾）。

可复跑命令：
    .venv/Scripts/python.exe b/check_compare_window.py

判定：b.batch._load_bars()（Q9 对拍的判定窗口）末日期必须 ≤ 切分点
（d.data_root.cutover_date()，唯一真源 data/_split.yaml）。
越过切分点 = 判定落在测试集 = exit 1。
"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))


def main() -> int:
    from b.batch import _load_bars
    from d import data_root as dr

    cap = "".join(c for c in str(dr.cutover_date()) if c.isdigit())[:8]
    try:
        _env, dates = _load_bars()
    except Exception as exc:                              # noqa: BLE001
        # 数据文件本身越界（如 bars.csv 冒充 research，693 行 > 切分点）会在
        # _load_bars 源头硬门抛 BarsConfigError——同样算窗口越界，归一到 exit 1。
        print(f"FAIL | _load_bars 源头硬门拦截：{type(exc).__name__}: "
              f"{str(exc)[:160]} → exit 1")
        return 1
    if not dates:
        print("FAIL | 对拍窗口为空，无从断言 → exit 1")
        return 1
    d8 = ["".join(c for c in d if c.isdigit())[:8] for d in dates]
    beyond = sum(1 for d in d8 if d > cap)
    print(f"对拍窗口：first={dates[0]} last={dates[-1]} n={len(dates)} 切分点={cap}")
    if beyond:
        print(f"FAIL | {beyond}/{len(d8)} 根越界（末日期 {dates[-1]} > 切分点）"
              f"→ 判定落在测试集 → exit 1")
        return 1
    print("PASS | 窗口末日期 ≤ 切分点 → exit 0")
    return 0


if __name__ == "__main__":
    sys.exit(main())
