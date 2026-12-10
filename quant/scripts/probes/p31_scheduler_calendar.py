# -*- coding: utf-8 -*-
"""P31 · 调度器必须先自证日历有效，再判「今天是不是交易日」。

为什么有这条（2026-12-04 第 内部轮次实测，这条解释了 12-03 为什么整天没跑）
--------------------------------------------------------------------
`d/ingest/scheduler.check_due()` 直接 `trade_cal.load()` 然后 `cal.is_trade_day(今天)`。
日历停在 2026-12-03 时，`is_trade_day('2026-12-04')` 返回 **False** ——
「日历里没有」被当成了「这一天不是交易日」。于是 check_due 给出
`can_trigger=False` + 一句「今天不是交易日」：**理由看上去完全正常**，
调度器据此不触发、日志无异常、探针也不红。2026-12-03 的日更九步整天没跑
（`state/pipeline` 最后一份是 12-02）、`f_daily` 停在 12-02，就是这条链的末端。

判据（三条，全绿才 GREEN）
--------------------------
  1. `scheduler.py` 必须调 `trade_cal.ensure_fresh(...)`，不许裸 `trade_cal.load()`；
  2. 现场调一次 `check_due()`：`is_trade` 必须是 bool（不是 None），
     且 `basis` 里必须带日历自证的说明（skip / rebuilt）——证明判定前真的验过日历；
  3. fail-closed：日历建不出来时，`check_due` 必须给 `is_trade=None` + `can_trigger=False`
     并写明「日历无效」，**不许**把过期日历当成「非交易日」（`is_trade` 不能是 False）。

控制组（`--selftest`）：用 monkeypatch 把 `ensure_fresh` 打成抛异常，验第 3 条真能红。
"""
from __future__ import annotations

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
sys.path.insert(0, str(Path(__file__).resolve().parents[2]))  # quant/ —— import d.* 用
from _common import GREEN, QUANT, RED, blocked, emit  # noqa: E402

REPRO = "python scripts/probes/p31_scheduler_calendar.py"
SCHED = QUANT / "d" / "ingest" / "scheduler.py"


def main() -> int:
    if not SCHED.is_file():
        return blocked("P31", "调度器日历自证", why=f"缺 {SCHED}",
                       source=str(SCHED), repro=REPRO,
                       impact="无法判定「今天没跑」到底是没数据还是日历过期")
    src = SCHED.read_text(encoding="utf-8", errors="replace")
    has_ensure = "ensure_fresh(" in src
    # 裸 load() 的判据：出现 `trade_cal.load()` 且同一段里没有 ensure_fresh
    bare_load = ("trade_cal.load(" in src)

    problems = []
    if not has_ensure:
        problems.append("scheduler.py 没调 trade_cal.ensure_fresh()，仍在裸 load() 判 is_trade")
    elif bare_load:
        problems.append("scheduler.py 里仍有 trade_cal.load( —— 确认它不是在 ensure_fresh 之外另用一份旧日历")

    # 判据 2/3：现场跑
    try:
        from d.ingest import scheduler as sch
        from d import trade_cal
        res = sch.check_due()
    except Exception as exc:                                    # noqa: BLE001
        return blocked("P31", "调度器日历自证", why=f"调 check_due 失败：{exc}",
                       source=str(SCHED), repro=REPRO, impact="无法现场验证")

    it = res.get("is_trade")
    basis = str(res.get("basis") or "")
    if not isinstance(it, bool):
        problems.append(f"现场 check_due 的 is_trade={it!r}（应为 bool）")
    if not any(k in basis for k in ("skip（", "rebuilt（")):
        problems.append(f"basis 里没有日历自证说明：{basis[:80]}")

    try:
        orig = trade_cal.ensure_fresh

        def _boom(*a, **k):
            raise RuntimeError("控制组：模拟日历建不出来")

        trade_cal.ensure_fresh = _boom                   # type: ignore[assignment]
        try:
            bad = sch.check_due()
        finally:
            trade_cal.ensure_fresh = orig                # type: ignore[assignment]
        if bad.get("is_trade") is not None or bad.get("can_trigger") is not False:
            problems.append(f"fail-closed 失效：日历建不出来时给出 is_trade={bad.get('is_trade')!r}"
                            f" / can_trigger={bad.get('can_trigger')!r}（应 None / False）")
        if "日历无效" not in str(bad.get("basis") or ""):
            problems.append("fail-closed 的 basis 没说清是「日历无效」，容易被读成「非交易日」")
    except Exception as exc:                                    # noqa: BLE001
        problems.append(f"fail-closed 控制组跑不起来：{type(exc).__name__}: {exc}")

    fact = (f"scheduler 调 ensure_fresh={'在' if has_ensure else '缺'}；"
            f"现场 check_due：is_trade={it!r} can_trigger={res.get('can_trigger')!r}；"
            f"calendar={res.get('calendar')!r}")
    if problems:
        return emit("P31", RED, "调度器没有先自证日历，可能把「日历过期」当「今天不是交易日」",
                    fact=fact,
                    expect="先 ensure_fresh 再判 is_trade；建不出来时 fail-closed 且说清是日历问题",
                    actual="；".join(problems[:4]),
                    source=str(SCHED), repro=REPRO,
                    impact="日历一落后，日更整天静默不触发，日志和探针都看不出（12-03 实况）")
    return emit("P31", GREEN, "调度器先自证日历再判交易日，建不出来时 fail-closed",
                fact=fact,
                expect="ensure_fresh 在位 + is_trade 是 bool + 失败时 None/False 且说清原因",
                actual="三条判据全过",
                source=str(SCHED), repro=REPRO,
                impact="无：日历过期会当场暴露，不再伪装成「今天不是交易日」")


def selftest() -> int:
    """控制组：用假函数验 fail-closed 真能红（不碰生产日历）。"""
    ok = 0
    try:
        from d.ingest import scheduler as sch
        from d import trade_cal
    except Exception as exc:                                    # noqa: BLE001
        print(f"[FAIL] import 失败：{exc}")
        return 1
    orig = trade_cal.ensure_fresh

    def _boom(*a, **k):
        raise RuntimeError("控制组：模拟日历建不出来")

    trade_cal.ensure_fresh = _boom                       # type: ignore[assignment]
    try:
        r = sch.check_due()
    finally:
        trade_cal.ensure_fresh = orig                    # type: ignore[assignment]
    c1 = r.get("is_trade") is None
    c2 = r.get("can_trigger") is False
    c3 = "日历无效" in str(r.get("basis") or "")
    for name, good in (("① 建不出来时 is_trade=None", c1),
                       ("② 建不出来时 can_trigger=False", c2),
                       ("③ basis 点名「日历无效」而非「非交易日」", c3)):
        print(f"[{'OK ' if good else 'FAIL'}] {name}")
        ok += good
    print(f"\n控制组 3 个，通过 {ok} 个")
    return 0 if ok == 3 else 1


if __name__ == "__main__":
    sys.exit(selftest() if "--selftest" in sys.argv[1:] else main())
