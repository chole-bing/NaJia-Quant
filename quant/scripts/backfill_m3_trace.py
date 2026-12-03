# -*- coding: utf-8 -*-
"""M3 历史回填：order_id / valid_until / audit_id / reason_trace / operator。

用法（在 quant\\ 下）：python scripts/backfill_m3_trace.py
幂等：连跑两次行数不变、不重复插 audit_log。
产物：quant/state/order_trace_backfill.json（五个计数必须齐全）。
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

if __package__ in (None, ""):
    sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from e import order_contract as OC
from e import store

OUT = OC.QUANT / "state" / "order_trace_backfill.json"


def main() -> int:
    conn = store.connect(str(OC.QUANT / "e" / "e.db"))
    st = OC.backfill(conn)
    payload = {
        "generated_at": OC.datetime.now(OC.timezone.utc).replace(microsecond=0).isoformat(),
        "table": "order_trace",
        "why_order_trace": "清单原文写 orders，实测 e/e.db 无 orders 表；真表为 order_trace（1342 行）",
        "total": st["total"],
        "filled": st["filled"],
        "backfill_unavailable": st["backfill_unavailable"],
        "audit_null": st["audit_null"],
        "manual_orders": st["manual_orders"],
        "derived_fields_filled": st["derived_fields_filled"],
        "still_empty": st["still_empty"],
        "unique_order_id_gap": st["unique_order_id_gap"],
        "params_hash": st["params_hash"],
        "five_numbers": {
            "total_rows": st["total"],
            "backfillable_structured": st["filled"],
            "unavailable": st["backfill_unavailable"],
            "newly_derivable_fields": st["derived_fields_filled"],
            "still_empty": st["still_empty"],
        },
    }
    OUT.parent.mkdir(parents=True, exist_ok=True)
    OUT.write_text(json.dumps(payload, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(json.dumps(payload["five_numbers"], ensure_ascii=False))
    print(f"total={payload['total']} filled={payload['filled']} "
          f"unavailable={payload['backfill_unavailable']} audit_null={payload['audit_null']} "
          f"manual_orders={payload['manual_orders']} unique_gap={payload['unique_order_id_gap']}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
