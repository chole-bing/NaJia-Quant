# -*- coding: utf-8 -*-
"""事件层自证：衰减、补录历史、复发、封顶、倒挂拒绝。

审计点名的坑（§6.2）：**"最后一次出现"必须按 effective_date 算，不是录入顺序**。
人工补录一条三个月前的历史事件时，如果按 CSV 行序取"最后一行"，会把衰减天数清零，
E_score 被凭空拉低。

用法：python -m d.events.selftest
"""
from __future__ import annotations

import pandas as pd

from .resolve import CAP_RATIO, DAILY, LEVELS, RECUR, W_L, load_events, resolve


def _mk(rows: list[dict]) -> pd.DataFrame:
    df = pd.DataFrame(rows)
    df["effective_date"] = pd.to_datetime(df["effective_date"])
    return df


def check_order_independent() -> list[str]:
    """行序打乱不影响结果（证明读的是 effective_date 不是行序）。"""
    base = [
        {"event_id": "A1", "theme_id": "t1", "level": "L1", "w_base": 0.5,
         "scope": "market", "symbols": "", "effective_date": "2026-11-10", "note": ""},
        {"event_id": "A2", "theme_id": "t1", "level": "L1", "w_base": 0.6,
         "scope": "market", "symbols": "", "effective_date": "2026-11-16", "note": ""},
    ]
    a = resolve(_mk(base), "2026-11-16")
    b = resolve(_mk(list(reversed(base))), "2026-11-16")
    assert abs(a["e_score"] - b["e_score"]) < 1e-9, (a["e_score"], b["e_score"])
    # 手算：0.5×1.0 + 0.6×0.8 = 0.98 → 封顶 0.48 → 1−0.48×0.4 = 0.808
    assert abs(a["levels"]["L1"]["sum_w"] - 0.48) < 1e-9
    assert abs(a["e_score"] - 0.808) < 1e-9
    return [f"行序无关：正序/倒序 E_score 都是 {a['e_score']:.4f} ✓（手算 0.808）"]


def check_backfill_history() -> list[str]:
    """补录一条更早的历史事件：最后一次仍是 11-16，衰减天数不被清零。"""
    rows = [
        {"event_id": "B1", "theme_id": "t2", "level": "L1", "w_base": 0.4,
         "scope": "market", "symbols": "", "effective_date": "2026-11-16", "note": ""},
        # 后补的历史事件：日期更早，且在 CSV 里排在后面
        {"event_id": "B0", "theme_id": "t2", "level": "L1", "w_base": 0.4,
         "scope": "market", "symbols": "", "effective_date": "2026-08-16", "note": "补录"},
    ]
    res = resolve(_mk(rows), "2026-11-20")
    theme = res["levels"]["L1"]["themes"][0]
    assert theme["last_date"] == "2026-11-16", theme["last_date"]
    assert theme["days"] == 4, theme["days"]
    assert abs(theme["items"][0]["daily"] - DAILY ** 4) < 1e-9
    return [f"补录历史事件：最后一次仍是 {theme['last_date']}（距 {theme['days']} 天）"
            f"→ 0.9^4={DAILY**4:.4f} ✓，不会被后补事件清零"]


def check_recurrence() -> list[str]:
    """同 theme 第 3 次出现 → 0.8^2 = 0.64。"""
    rows = [{"event_id": f"C{i}", "theme_id": "t3", "level": "L2", "w_base": 0.2,
             "scope": "market", "symbols": "", "effective_date": d, "note": ""}
            for i, d in enumerate(("2026-11-01", "2026-11-10", "2026-11-16"), start=1)]
    res = resolve(_mk(rows), "2026-11-16")
    items = res["levels"]["L2"]["themes"][0]["items"]
    assert abs(items[0]["recur"] - 1.0) < 1e-9
    assert abs(items[1]["recur"] - RECUR) < 1e-9
    assert abs(items[2]["recur"] - RECUR ** 2) < 1e-9, items[2]["recur"]
    return [f"复发衰减：n=1/2/3 → 1.0 / {RECUR} / {RECUR**2} ✓"]


def check_cap() -> list[str]:
    """单主题封顶 ≤ W_Lx × 1.2。"""
    rows = [{"event_id": f"D{i}", "theme_id": "t4", "level": "L1", "w_base": 0.9,
             "scope": "market", "symbols": "", "effective_date": "2026-11-16", "note": ""}
            for i in range(1, 4)]
    res = resolve(_mk(rows), "2026-11-16")
    theme = res["levels"]["L1"]["themes"][0]
    assert abs(theme["cap"] - W_L["L1"] * CAP_RATIO) < 1e-9
    assert theme["effective"] <= theme["cap"] + 1e-9
    assert theme["raw"] > theme["cap"]
    return [f"封顶：原始 {theme['raw']:.2f} → 封顶 {theme['cap']:.2f}"
            f"（W_L1×{CAP_RATIO}）✓"]


def check_level_inversion_rejected() -> list[str]:
    """W_Lx 倒挂必须拒绝启动（§6.3）。"""
    import os
    import tempfile
    from pathlib import Path

    import d.events.resolve as R

    old = dict(R.W_L)
    fd, path = tempfile.mkstemp(suffix=".csv")
    os.close(fd)
    try:
        with open(path, "w", encoding="utf-8") as f:
            f.write("event_id,theme_id,level,w_base,scope,symbols,effective_date,note\n")
            f.write("X1,t,L0,0.1,market,,2026-11-16,\n")
        R.W_L.update({"L0": 0.10, "L1": 0.40})       # 倒挂：L0 < L1
        rejected = False
        try:
            R.load_events(Path(path))
        except ValueError as e:
            rejected = "倒挂" in str(e)
        assert rejected, "W_Lx 倒挂没有被拒绝"
    finally:
        R.W_L.clear()
        R.W_L.update(old)
        os.unlink(path)
    return ["W_Lx 倒挂（L0=0.10 < L1=0.40）→ load_events 抛 ValueError ✓"]


def check_no_event_day() -> list[str]:
    rows = [{"event_id": "F1", "theme_id": "t", "level": "L1", "w_base": 0.5,
             "scope": "market", "symbols": "", "effective_date": "2026-11-16", "note": ""}]
    res = resolve(_mk(rows), "2026-11-01")
    assert res["e_score"] == 1.0 and not res["levels"]
    return ["无事件日：E_score=1.0 且 levels 为空（不从乘积里写 1）✓"]


def check_same_day_stable() -> list[str]:
    """同日同 theme 多事件必须与行序无关（event_id 做 tiebreaker）。"""
    rows = [
        {"event_id": "S1", "theme_id": "t5", "level": "L1", "w_base": 0.5,
         "scope": "market", "symbols": "", "effective_date": "2026-11-16", "note": ""},
        {"event_id": "S2", "theme_id": "t5", "level": "L1", "w_base": 0.6,
         "scope": "market", "symbols": "", "effective_date": "2026-11-16", "note": ""},
    ]
    a = resolve(_mk(rows), "2026-11-16")
    b = resolve(_mk(list(reversed(rows))), "2026-11-16")
    raw_a = a["levels"]["L1"]["themes"][0]["raw"]
    raw_b = b["levels"]["L1"]["themes"][0]["raw"]
    assert abs(raw_a - raw_b) < 1e-9, f"同日行序影响结果：{raw_a} vs {raw_b}"
    assert abs(raw_a - 0.98) < 1e-9, raw_a   # S1(n=1) 先：0.5 + 0.6×0.8
    return [f"同日同 theme 行序无关：正序/倒序 raw 都是 {raw_a:.4f} ✓（0.5+0.6×0.8）"]


def check_example_filter() -> list[str]:
    """example_ 前缀必须默认被过滤，否则会给所有标的静默打折。"""
    from .resolve import EVENTS_CSV
    ex_path = EVENTS_CSV.parent / "manual.example.csv"
    if not ex_path.exists():
        return ["示例文件不存在，跳过"]
    df_all = load_events(ex_path, allow_example=True)
    df_def = load_events(ex_path)
    assert len(df_all) == 3, len(df_all)
    assert len(df_def) == 0, len(df_def)
    return [f"示例过滤：manual.example.csv {len(df_all)} 条 → 默认过滤后 {len(df_def)} 条 ✓"]


def check_reprint_keeps_earliest() -> list[str]:
    """同 event_id 转载合并保留 effective_date 最早的一条（不是 CSV 首个）。"""
    import os
    import tempfile
    from pathlib import Path

    rows = [
        ("T1", "2026-11-16", "转载"),   # CSV 里先出现，但日期更晚
        ("T1", "2026-11-01", "原始"),
    ]
    fd = tempfile.NamedTemporaryFile("w", suffix=".csv", delete=False, encoding="utf-8")
    try:
        fd.write("event_id,theme_id,level,w_base,scope,symbols,effective_date,note\n")
        for eid, d, note in rows:
            fd.write(f"{eid},t6,L1,0.4,market,,{d},{note}\n")
        fd.close()
        df = load_events(Path(fd.name))
        assert len(df) == 1, len(df)
        kept = str(df.iloc[0]["effective_date"])[:10]
        assert kept == "2026-11-01", kept
    finally:
        os.unlink(fd.name)
    return ["转载合并保留 effective_date 最早的一条（11-01，不是先出现的 11-16）✓"]


def main() -> int:
    checks = [check_order_independent, check_backfill_history, check_recurrence,
              check_cap, check_level_inversion_rejected, check_no_event_day,
              check_same_day_stable, check_example_filter, check_reprint_keeps_earliest]
    for fn in checks:
        for line in fn():
            print("  " + line)
    # manual.csv 现在是「只有表头」的正式表
    from .resolve import EVENTS_CSV
    df = load_events(EVENTS_CSV)
    assert len(df) == 0, f"manual.csv 应为空表头，实际 {len(df)} 条"
    print("  manual.csv 只有表头（0 条事件）✓，示例在 manual.example.csv")
    print("自证通过")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
