# -*- coding: utf-8 -*-
"""FUNC-05 / R32-B5：对拍分数与验收边界（Q9≥0.90 + 三条硬约束）的差值定位。

复跑当前对拍（r36 R16-13 窗口修正后：bars_research.csv tail(250)，
2022-12-21..2023-12-29，≤ 切分点），并逐字段分解与边界的差距来源。
历史 0.992（窗口修正前对拍）仅存于 terminal_reason.json 的 numbers.consistency；
当前盘上 06_compare.json 的 consistency = 0.982474（窗口修正后重跑值）。

可复跑命令：
    .venv/Scripts/python.exe b/compare_gap_r36.py
只读，不落盘任何 state（不改 work/*/state.json）。
"""
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

ITEM = "1d3da57179f7"


def main() -> int:
    import pandas as pd

    from b import batch as B
    from b.verify import compare as C

    it = B.Item(ITEM, ITEM, "X3", B.WORK / ITEM)
    rdir = Path((it.dir / "05_result_dir.txt").read_text(encoding="utf-8").strip())
    rep = B._do_compare(it, rdir)

    print("=" * 72)
    print("【复跑当前精确值】r36 窗口修正后（bars_research.csv tail(250)）")
    print(f"  n_bars={rep['n_bars']} window 首日={rep['signals'][0]['date']} "
          f"末日={rep['signals'][-1]['date']}")
    for d in ("buy", "sell"):
        s = rep["by_direction"][d]
        print(f"  [{d}] consistency={s['consistency']} "
              f"consistency_on_union={s['consistency_on_union']} "
              f"recall={s['recall']} false_pos={s['false_pos']} "
              f"orig_days={s['orig_signal_days']} strat_days={s['strat_signal_days']} "
              f"verdict={s['verdict']}")
    print(f"  门禁用（取差侧 {rep['direction']}）：consistency={rep['consistency']} "
          f"verdict={rep['verdict']}")
    print(f"  reason={rep['reason']}")

    # 与验收边界的精确差值（Q9 边界 = 0.90，accept/check.py:815 + compare.py:28）
    print("=" * 72)
    print("【与验收边界差值】边界：consistency≥0.90 / recall≥0.90 / false_pos≤0.10 / orig_days≥30")
    for d in ("buy", "sell"):
        s = rep["by_direction"][d]
        gaps = []
        if s["consistency"] < 0.90:
            gaps.append(f"consistency 差 {0.90 - s['consistency']:.6f}")
        if s["recall"] < 0.90:
            gaps.append(f"recall 差 {0.90 - s['recall']:.6f}")
        if s["false_pos"] > 0.10:
            gaps.append(f"false_pos 超 {s['false_pos'] - 0.10:.6f}")
        if s["orig_signal_days"] < 30:
            gaps.append(f"orig_days 缺 {30 - s['orig_signal_days']} 天")
        print(f"  [{d}] {'; '.join(gaps) if gaps else '全部达标'}")

    # 逐字段分解：consistency = (both + neither)/n；缺口由 missed/extra 逐日贡献
    print("=" * 72)
    print("【字段级分解】每 1 天不一致 = 拉低 consistency 1/n_bars = "
          f"{1.0 / rep['n_bars']:.6f}")
    for d in ("buy", "sell"):
        s = rep["by_direction"][d]
        print(f"  [{d}] consistency=({s['orig_signal_days']}-{s['consistency_on_union'] * s['union_days']:.0f}漏+"
              f"{s['strat_signal_days']}-{s['consistency_on_union'] * s['union_days']:.0f}多+"
              f"{rep['n_bars']}-{s['union_days']}双空)/{rep['n_bars']}")

    # 样本级定位：门禁侧被漏掉的日期（orig=1, strat=0）
    missed = [x["date"] for x in rep["signals"] if x["orig_signal"] and not x["strat_signal"]]
    extra = [x["date"] for x in rep["signals"] if x["strat_signal"] and not x["orig_signal"]]
    print("=" * 72)
    print(f"【样本级定位·门禁侧 {rep['direction']}】")
    print(f"  missed_by_strategy（原公式触发、策略漏）{len(missed)} 天: {missed}")
    print(f"  extra_by_strategy（策略多触发）{len(extra)} 天: {extra}")

    # 历史对照：0.992 的来历（terminal_reason.json，250 天窗口）
    print("=" * 72)
    tr = json.loads((it.dir / "terminal_reason.json").read_text(encoding="utf-8"))
    n = tr["numbers"]
    print("【历史 0.992 来历】（b/work/1d3da57179f7/terminal_reason.json，250 天窗口，"
          "R16-13 修复前 = tail(250) 落在测试段）")
    print(f"  n_bars={n['n_bars']} orig={n['orig_signal_days']} strat={n['strat_signal_days']} "
          f"both={n['both']} neither={n['neither']} missed={n['missed_by_strategy']} "
          f"→ consistency={n['consistency']} recall={n['recall']}")
    print(f"  分解：(both {n['both']} + neither {n['neither']}) / {n['n_bars']} = "
          f"{(n['both'] + n['neither']) / n['n_bars']:.6f}；"
          f"3 次漏 2 次贡献 2/250 = {2 / 250:.6f} 的扣分")
    print(f"  FAIL 判据字段：gates.orig_days_ok=False（{n['orig_signal_days']}<30）、"
          f"gates.recall_ok=False（{n['recall']:.3f}<0.90）——不是 consistency 不达 0.90")

    # 算子/字段嫌疑：emit_warnings 与 signal_map
    st = it.load()
    print("=" * 72)
    print("【算子/字段证据】")
    print(f"  signal_map: buy_vars={st['signal_map']['buy_vars']} "
          f"sell_vars={st['signal_map']['sell_vars']} combine={st['signal_map']['combine']}")
    for w in st.get("emit_warnings", []):
        print(f"  emit_warning: {w}")
    print(f"  MIN_ORIG_DAYS={C.MIN_ORIG_DAYS} RECALL_MIN={C.RECALL_MIN} "
          f"FALSE_POS_MAX={C.FALSE_POS_MAX} THRESH_OFFICIAL={C.THRESH_OFFICIAL}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
