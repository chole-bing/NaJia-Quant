# -*- coding: utf-8 -*-
"""R23-02 / 整改 2b 控制组：`order_contract.guard_new_trades` 的四条判定必须真会红/绿。

A. paper 批次缺 order_id        → 必须抛 TraceContractError（硬失败的**红**证明）
B. csv_export 批次缺 order_id   → 不抛；warnings=2；逐笔 order_id_source=unavailable
C. 全带 order_id 的混合批次      → 不抛；warnings=0；checked=3（不误杀的**绿**证明）
D. 未知通道缺 order_id           → 必须抛（证明不会因未登记就静默放行）

用法：.venv\\Scripts\\python.exe scripts/selftest_guard_new_trades.py
退出码：全绿 = 0；任一不符 = 1。
"""
from __future__ import annotations

import sys
from pathlib import Path

QUANT = Path(__file__).resolve().parents[1]
if str(QUANT) not in sys.path:
    sys.path.insert(0, str(QUANT))

from e import order_contract as OC  # noqa: E402


def _rec(ch: str, i: int, *, oid: str | None = None) -> dict:
    r = {"trade_date": "2026-11-26", "source_channel": ch, "symbol": f"sh5100{i:02d}",
         "side": "buy", "deal_no": f"D{i}", "account": ""}
    if oid is not None:
        r["order_id"] = oid
    return r


def main() -> int:
    fails = []

    # A：paper 缺 order_id → 必须抛
    try:
        OC.guard_new_trades([_rec("paper", 1)])
        fails.append("A 未抛错：paper 缺 order_id 应硬失败")
        a = "未抛"
    except OC.TraceContractError as e:
        a = f"抛 TraceContractError（{str(e)[:40]}…）"

    # B：csv_export 缺 order_id → 不抛 + 标记 + 告警
    try:
        recs = [_rec("csv_export", 2), _rec("csv_export", 3)]
        rep = OC.guard_new_trades(recs)
        b = (f"warnings={rep['warnings']} checked={rep['checked']} "
             f"marks={[r.get('order_id_source') for r in recs]}")
        if not (rep["warnings"] == 2 and rep["checked"] == 2
                and all(r.get("order_id_source") == "unavailable" for r in recs)):
            fails.append("B 不符：软通道应 2 笔告警并逐笔标记 unavailable")
    except Exception as e:  # noqa: BLE001  该分支必须不抛
        b = f"意外抛错 {type(e).__name__}: {e}"
        fails.append("B 抛错：软通道不许中断整批")

    # C：全带 order_id → 全放行
    try:
        recs = [_rec("paper", 4, oid="O20261126-0001"),
                _rec("csv_export", 5, oid="O20261126-0002"),
                _rec("ocr_screenshot", 6, oid="O20261126-0003")]
        rep = OC.guard_new_trades(recs)
        c = f"warnings={rep['warnings']} checked={rep['checked']} hard={len(rep['missing_hard'])}"
        if not (rep["warnings"] == 0 and rep["checked"] == 3 and not rep["missing_hard"]):
            fails.append("C 不符：全带 order_id 必须全放行")
    except Exception as e:  # noqa: BLE001
        c = f"意外抛错 {type(e).__name__}: {e}"
        fails.append("C 抛错：全带 order_id 的批次被误杀")

    # D：未知通道缺 order_id → 必须抛
    try:
        OC.guard_new_trades([_rec("wechat_manual", 7)])
        fails.append("D 未抛错：未知通道缺 order_id 应硬失败")
        d = "未抛"
    except OC.TraceContractError:
        d = "抛 TraceContractError"

    print(f"A paper 缺 order_id      : {a}")
    print(f"B csv_export 缺 order_id : {b}")
    print(f"C 全带 order_id          : {c}")
    print(f"D 未知通道缺 order_id    : {d}")
    if fails:
        print("\n[FAIL] " + "; ".join(fails))
        return 1
    print("\n[OK] 四条判定全部符合预期（A/D 会红，B 标记告警，C 全放行）")
    return 0


if __name__ == "__main__":
    sys.exit(main())
