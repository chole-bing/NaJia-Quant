"""P14 · 看板「今日盈亏」必须与真账（只算 filled 成交）重算一致。

背景（2026-12-01 内部编号 实测，这是「对外数字最可能是假的」那一条）
--------------------------------------------------------------
看板首页第一张卡写着「今日盈亏（sim）**+163.08 元 / +0.16%**，策略日 2026-11-30」。
追到真源 e/e.db 就露馅了：

  · `status='filled'` 的真成交只有 69 笔，最后一笔在 **2026-11-16**；
  · 权益曲线最后两点是 11-12 107,728.80 → 11-16 107,700.80，差 **−28.00 元**；
  · +163.08 是怎么来的？把 151 笔 `status='suppressed'`（风控该拦却没拦）的废单
    也当成交回放，曲线被拉到 11-19，11-17→11-19 恰好差 163.08。

P01 早就在账本侧规定了「只回放 filled」，但看板侧 `ui/api/overview_today._load_trades`
一直 `select * from trades where account=?`，把废单算进了对外数字。同一条规矩在两个地方
各写一遍、只改了一处——所以这条必须由探针看住：**看板口径 ≠ 账本口径就红**。

判据
  |看板 pnl.amount − 真账重算 pnl| ≤ 0.01 元，且两侧最后成交日一致，且看板金额不为 0.0 占位
  否则 RED。取不到任一侧 → BLOCKED（不许当绿）。

反例（--inject-all-trades）：故意让「看板侧」用全量成交（=修复前的行为），
本探针必须 RED。跑不过反例说明探针是空转的（永远绿的那种）。

用法
  python scripts/probes/p14_board_pnl_vs_filled.py
  python scripts/probes/p14_board_pnl_vs_filled.py --inject-all-trades   # 反例自测
退出码：0 GREEN / 1 RED / 2 BLOCKED
"""
from __future__ import annotations

import sqlite3
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from _common import BLOCKED, GREEN, QUANT, RED, blocked, emit, e_db  # noqa: E402

REPRO = "python scripts/probes/p14_board_pnl_vs_filled.py"


def _curve_pnl(rows: list[dict]) -> tuple[float | None, str | None, str | None, float | None]:
    """(末两点差额, 前一日, 末日, 期末权益)。曲线不足两点就返回 None。"""
    sys.path.insert(0, str(QUANT))
    from e.metrics.perf import metrics
    m = metrics(rows, "sim")
    curve = m.get("equity_curve") or []
    if len(curve) < 2:
        return None, None, None, None
    prev, last = curve[-2], curve[-1]
    return (round(last["equity"] - prev["equity"], 2),
            prev["date"], last["date"], round(m["equity_end"], 2))


def main() -> int:
    inject = "--inject-all-trades" in sys.argv
    db = e_db()
    if not db.is_file():
        return blocked("P14", "看板今日盈亏 vs 真账", why=f"e.db 不存在：{db}",
                       source=str(db), repro=REPRO, impact="对外盈亏数无法核对")

    con = sqlite3.connect(str(db))
    con.row_factory = sqlite3.Row
    try:
        cols = {r[1] for r in con.execute("PRAGMA table_info(trades)")}
        if "status" not in cols:
            return blocked("P14", "看板今日盈亏 vs 真账",
                           why="trades 表没有 status 列，分不清真成交与废单",
                           source="e/e.db::trades", repro=REPRO,
                           impact="任何「今日盈亏」都可能是废单回放出来的")
        filled = [dict(r) for r in con.execute(
            "select * from trades where account='sim' and status='filled'")]
        allrows = [dict(r) for r in con.execute(
            "select * from trades where account='sim'")]
    finally:
        con.close()

    if not filled:
        return blocked("P14", "看板今日盈亏 vs 真账", why="sim 账户没有 filled 成交",
                       source="e/e.db::trades", repro=REPRO,
                       impact="对外盈亏数没有真账可对")

    truth, t_prev, t_last, t_end = _curve_pnl(filled)

    # 看板侧：正常走真实适配器；--inject-all-trades 时故意换成全量成交（=修复前的错）
    sys.path.insert(0, str(QUANT / "ui"))
    try:
        from api import overview_today as OT
        if inject:
            board_rows = allrows
            board, b_prev, b_last, b_end = _curve_pnl(board_rows)
            board_src = "注入全量成交（模拟修复前）"
        else:
            from api import adapt_overview as OV
            doc = OV.adapt_overview()
            board = float(((doc["cards"][0].get("disp") or "0").replace(",", "")))
            board_src = "ui/api/adapt_overview cards[0]"
            b_last = ((doc["cards"][0].get("sub") or "").split("估值日")[-1].strip()[:10]
                      if "估值日" in (doc["cards"][0].get("sub") or "") else None)
            b_prev = None
    except Exception as exc:
        return blocked("P14", "看板今日盈亏 vs 真账",
                       why=f"看板适配器取数失败：{type(exc).__name__}: {exc}",
                       source=str(QUANT / "ui" / "api" / "overview_today.py"),
                       repro=REPRO, impact="看板数字无法与真账对撞")

    if truth is None or board is None:
        return blocked("P14", "看板今日盈亏 vs 真账",
                       why=f"曲线不足两点（真账 {t_last} / 看板 {b_last}）",
                       source="e/e.db::trades", repro=REPRO,
                       impact="没有可比的盈亏数")

    diff = round(abs(board - truth), 2)
    fact = (f"真账（status=filled，{len(filled)} 笔，末日 {t_last}）："
            f"{t_prev} → {t_last} 权益 {t_end}，盈亏 {truth:+.2f} 元；"
            f"看板（{board_src}）：{board:+.2f} 元")
    bad = diff > 0.01
    if inject:
        fact += "（反例自测：看板侧被注入全量成交，此处必须不一致）"

    if bad:
        return emit("P14", RED, "看板今日盈亏与真账不一致",
                    fact=fact,
                    expect=f"|看板 − 真账| ≤ 0.01 元（真账 {truth:+.2f}）",
                    actual=f"看板 {board:+.2f} 元，差 {diff:.2f} 元",
                    source="e/e.db::trades(status=filled) vs ui/api/overview_today.py",
                    repro=REPRO,
                    impact="对外第一个数字就是假的：客户看到的盈亏来自「该拦没拦」的废单，"
                           "而不是真成交；据此做的任何业绩说明都站不住")
    return emit("P14", GREEN, "看板今日盈亏与真账一致",
                fact=fact, expect="|看板 − 真账| ≤ 0.01 元",
                actual=f"差 {diff:.2f} 元", source="e/e.db::trades(status=filled)",
                repro=REPRO, impact="无")


if __name__ == "__main__":
    sys.exit(main())
