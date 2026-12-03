# -*- coding: utf-8 -*-
"""P16 · 研发输入的切分点隔离（r47 固化，元规则 35）。

背景（MC-C3-LEAK，挂了 3 轮）：
  `accept/check.py` 的 C3 从 r43 起一直报「研发输入含切分点之后的日期：
  b/_ledger/bars.csv×693」。逐条查下来是两件事叠在一起：
    ① **真**：`b/_ledger/bars.csv`（1225 行，693 行晚于 2023-12-29）虽然早就不被
       `b.batch._load_bars` 读了（R1-07 改读 bars_research.csv，缺则 raise），
       但文件仍留在研发输入目录里 —— 下一个人写代码就可能读到它。
    ② **假**：C3 还顺带把 `.py` 里注释/docstring 的历史日期算成「写死回测区间」，
       215 处逐条看下去全是夹具样本与裁定说明。
  r47 的修法是把①物理解决（tape 移入 `_ledger/_audit/`，检查器 skip `_audit`），
  把②改准（只扫字符串字面量 + 分「夹具 / 生产」两档）。本探针把这两条钉死，
  免得下次谁再把 bars.csv 挪回来或把 ASTR 逻辑改回全文正则。

四查（只认事实不认声明）：
  1. 研发输入目录 `b/_ledger/*.csv`（不含 `_audit/`）里含 OHLCV 的行情 csv
     不得有 date > cutover 的行。
  2. 审计 tape `b/_ledger/_audit/bars.csv` 必须还在，且行数/越界行数与记忆一致
     （证据不许被「清理」掉）。
  3. 反例：把越界数据喂给 `b.batch._load_bars` 必须抛 BarsConfigError
     （隔离门是硬拦，不是告警）。
  4. 切分点单真源：`d.data_root.cutover_date()` / `engine.panel.TRAIN_END` /
     `engine.pool.OUT_END` 三者必须相等。r47 前 panel/pool 写死 2023-12-31
     （比真源晚 2 天，虽因周末无数交易日而没造成实际泄漏，但改 yaml 时会静默泄漏）。
"""
from __future__ import annotations

import csv
import io
import os
import sys
import tempfile

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))))
from scripts.probes._common import BLOCKED, GREEN, RED, emit  # noqa: E402

QUANT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
LEDGER = os.path.join(QUANT, "b", "_ledger")
AUDIT_TAPE = os.path.join(LEDGER, "_audit", "bars.csv")
REPRO = ".venv/Scripts/python.exe scripts/probes/p16_dev_input_isolation.py"


def _d8(x) -> str:
    return "".join(ch for ch in str(x) if ch.isdigit())[:8]


def _quote_csv_stats(path: str, cap8: str):
    """返回 (是否行情csv, 总行数, 越界行数, 最晚日期)。读不到按行情算（保守）。"""
    try:
        with io.open(path, encoding="utf-8-sig", errors="ignore", newline="") as fh:
            rows = list(csv.reader(fh))
    except Exception:                                       # noqa: BLE001
        return True, 0, 0, ""
    if not rows:
        return True, 0, 0, ""
    cols = [c.strip().lower() for c in rows[0]]
    if sum(1 for c in ("open", "high", "low", "close") if c in cols) < 2:
        return False, len(rows) - 1, 0, ""
    body = [r for r in rows[1:] if r and r[0].strip()]
    over = sum(1 for r in body if _d8(r[0]) > cap8)
    last = max((r[0] for r in body), default="")
    return True, len(body), over, last


def main() -> int:
    try:
        from d import data_root
    except Exception as exc:                                # noqa: BLE001
        return emit("P16", BLOCKED, "研发输入切分点隔离",
                    fact=f"无法判定：d.data_root 不可导入（{type(exc).__name__}: {exc}）",
                    expect="可导入", actual="导入失败", source="d/data_root.py",
                    repro=REPRO, impact="切分点阈值不可得，隔离与否无从判断")

    cap = data_root.cutover_date()
    cap8 = _d8(cap)
    cap_src = (data_root.cutover_source() or {}).get("source")
    facts = {"cutover": cap, "cutover_source": cap_src}
    red = []

    # ---- 1. 研发出目录不得有越界行情 csv ----
    stray = []
    scanned = 0
    for name in sorted(os.listdir(LEDGER)) if os.path.isdir(LEDGER) else []:
        p = os.path.join(LEDGER, name)
        if not (os.path.isfile(p) and name.lower().endswith(".csv")):
            continue
        is_quote, n, over, last = _quote_csv_stats(p, cap8)
        if not is_quote:
            continue
        scanned += 1
        if over:
            stray.append(f"{name}×{over}（最晚 {last}）")
    facts["quote_csv_scanned"] = scanned
    facts["stray_files"] = len(stray)
    if stray:
        red.append("研发出目录仍有越界行情 csv：" + "; ".join(stray))

    # ---- 2. 审计 tape 必须还在（证据不许被清理） ----
    if not os.path.isfile(AUDIT_TAPE):
        red.append(f"审计 tape 丢失：{AUDIT_TAPE} 不存在（HR-01 要求原样保留）")
        facts["audit_tape_rows"] = None
    else:
        is_quote, n, over, last = _quote_csv_stats(AUDIT_TAPE, cap8)
        facts["audit_tape_rows"] = n
        facts["audit_tape_over"] = over
        facts["audit_tape_last"] = last
        if n < 1000:
            red.append(f"审计 tape 只剩 {n} 行（应为 1225 行）——被截断或覆盖过")
        if over == 0:
            red.append(f"审计 tape 越界行数为 0（应为 693）——文件已被改写，审计证据失真")

    # ---- 3. 反例：越界数据喂给 loader 必须抛 BarsConfigError ----
    gate = {"raised": None, "detail": ""}
    try:
        from b import batch as B

        tmp = tempfile.mkdtemp(prefix="p16_", dir=os.environ.get("TEMP") or None)
        evil = os.path.join(tmp, "bars_research.csv")
        src = AUDIT_TAPE if os.path.isfile(AUDIT_TAPE) else None
        if src is None:
            gate["detail"] = "无审计 tape 可造反例"
            red.append("反例无法构造：审计 tape 缺失")
        else:
            io.open(evil, "w", encoding="utf-8", newline="").write(
                io.open(src, encoding="utf-8-sig").read())
            orig = B.LEDGER
            try:
                B.LEDGER = type(orig)(tmp)
                try:
                    B._load_bars(tail_n=250)
                    gate["raised"] = False
                except Exception as exc:                    # noqa: BLE001
                    gate["raised"] = type(exc).__name__ == "BarsConfigError"
                    gate["detail"] = f"{type(exc).__name__}: {str(exc)[:120]}"
            finally:
                B.LEDGER = orig
                for f in os.listdir(tmp):
                    os.unlink(os.path.join(tmp, f))
                os.rmdir(tmp)
    except Exception as exc:                                # noqa: BLE001
        gate["detail"] = f"{type(exc).__name__}: {exc}"
        red.append(f"反例构造异常：{gate['detail']}")
    facts["loader_raises_on_over"] = gate["raised"]
    if gate["raised"] is False:
        red.append("隔离门是假绿：越界数据喂给 _load_bars 没有抛 BarsConfigError")

    # ---- 4. 切分点单真源 ----
    trio = {}
    try:
        from engine import panel as EP
        from engine import pool as EPOOL

        trio = {"data_root": cap,
                "engine.panel.TRAIN_END": str(EP.TRAIN_END.date()),
                "engine.pool.OUT_END": str(EPOOL.OUT_END.date())}
    except Exception as exc:                                # noqa: BLE001
        red.append(f"engine 切分点不可读：{type(exc).__name__}: {exc}")
    facts["cutover_trio"] = trio
    if trio and len(set(trio.values())) != 1:
        red.append("切分点不止一个真源：" + ", ".join(f"{k}={v}" for k, v in trio.items()))

    if red:
        return emit("P16", RED, "研发输入的切分点隔离",
                    fact=f"切分点 {cap}（来源 {cap_src}）；研发出目录扫描 {scanned} 个行情 csv；"
                         f"越界文件 {len(stray)} 个；隔离门抛错={gate['raised']}；"
                         f"三处切分点={trio}",
                    expect="研发出目录无越界行情 csv + 审计 tape 1225 行/693 越界 + "
                           "loader 对越界抛错 + 三处切分点相等",
                    actual="不满足：" + " ｜ ".join(red),
                    source="b/_ledger/、b/_ledger/_audit/bars.csv、b/batch.py:631、engine/panel.py:43",
                    repro=REPRO, impact="研发输入吃了测试段 → 回测/对拍结论全是作弊数据，"
                                        "出包与看板的「已验证」全部失效", facts=facts)

    return emit("P16", GREEN, "研发输入的切分点隔离",
                fact=f"切分点 {cap}（来源 {cap_src}）；研发出目录 {scanned} 个行情 csv 全在"
                     f"切分点之内；审计 tape {facts.get('audit_tape_rows')} 行 / "
                     f"{facts.get('audit_tape_over')} 行越界（原样保留）；"
                     f"越界数据喂 loader 抛 {gate['detail'].split(':')[0] or 'BarsConfigError'}；"
                     f"三处切分点同为 {cap}",
                expect="研发出目录无越界行情 csv + 审计 tape 原样 + loader 硬拦 + 切分点单真源",
                actual="全部满足",
                source="b/_ledger/、b/_ledger/_audit/bars.csv、b/batch.py:631、engine/panel.py:43",
                repro=REPRO, impact="—", facts=facts)


if __name__ == "__main__":
    raise SystemExit(main())
