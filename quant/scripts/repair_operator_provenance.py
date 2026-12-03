# -*- coding: utf-8 -*-
"""R21-B02 修复：把「推断出来的」operator 降为 unknown_legacy（第 26 轮复核后补）。

用法（在 quant\\ 下）：
    python scripts/repair_operator_provenance.py            # 只报数
    python scripts/repair_operator_provenance.py --apply    # 真改库

判据（可复算，不看 reason 文本）：reason_trace.operator_source != 'input' → 不是真实来源。
改动前请先备份 e/e.db（本轮备份路径见 state/operator_repair.json 的 backup 字段）。
幂等：--apply 连跑两次，第二次 repaired=0。
"""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

if __package__ in (None, ""):
    sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from e import order_contract as OC
from e import store

OUT = OC.QUANT / "state" / "operator_repair.json"


def snapshot(conn) -> dict:
    dist = {r[0]: r[1] for r in conn.execute(
        "SELECT operator,count(*) FROM order_trace WHERE decision='place' GROUP BY operator")}
    return {
        "place_total": conn.execute(
            "SELECT count(*) FROM order_trace WHERE decision='place'").fetchone()[0],
        "place_operator_dist": dist,
        "place_operator_null": conn.execute(
            "SELECT count(*) FROM order_trace WHERE decision='place' AND operator IS NULL"
        ).fetchone()[0],
    }


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--apply", action="store_true")
    ap.add_argument("--backup", default="")
    a = ap.parse_args()
    conn = store.connect(str(OC.QUANT / "e" / "e.db"))
    before = snapshot(conn)
    res = OC.repair_operator_provenance(conn) if a.apply else {
        "place_total": before["place_total"], "repaired": 0, "kept_input": None,
        "still_null": before["place_operator_null"]}
    after = snapshot(conn)
    payload = {"applied": bool(a.apply), "backup": a.backup,
               "generated_at": OC.datetime.now(OC.timezone.utc).replace(
                   microsecond=0).isoformat(),
               "before": before, "repair": res, "after": after}
    OUT.parent.mkdir(parents=True, exist_ok=True)
    hist = []
    if OUT.exists():                       # 保留历次执行（幂等复跑要留痕，不覆盖首跑）
        try:
            hist = json.loads(OUT.read_text(encoding="utf-8")).get("runs") or []
        except ValueError:
            hist = []
    hist.append({"generated_at": payload["generated_at"], "applied": payload["applied"],
                 "before": before, "repair": res, "after": after})
    payload["runs"] = hist
    OUT.write_text(json.dumps(payload, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(json.dumps({k: payload[k] for k in ("applied", "backup", "before", "repair", "after")},
                     ensure_ascii=False, indent=1))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
