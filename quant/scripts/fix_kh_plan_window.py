# -*- coding: utf-8 -*-
"""R24-10：把已出包里的 `kh_plan.backtest.end_time` 收到切分点以内（一次性的存量修复）。

背景：模板 `c/templates/*.yaml` 的 backtest.end_time 写着 20241231，而切分点是
2023-12-29。`c/kh_plan.from_slots` 现在会按 `data/_split.yaml` 截断（源头已治），
但**已经生成**的 9 份 kh_plan.json 里仍留着越界窗口，验收集 C2 因此红。

本脚本只改 `backtest.end_time` 一个值，并把「原来要多少 / 实际给多少 / 切分点出处」
写进同文件的 `window_clamped` 段（键名不含 end_time，避免被 C2 的 END_RE 再抓一次）。
幂等：再跑一次 changed=0。**不重建包、不动 package.json、不动 strategy.py**。

用法（quant/ 下）：
  .venv\\Scripts\\python.exe scripts/fix_kh_plan_window.py --dry-run
  .venv\\Scripts\\python.exe scripts/fix_kh_plan_window.py
"""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

QUANT = Path(__file__).resolve().parents[1]
if str(QUANT) not in sys.path:
    sys.path.insert(0, str(QUANT))

from c import kh_plan as KP  # noqa: E402


def fix_one(p: Path, *, dry: bool = False) -> dict:
    plan = json.loads(p.read_text(encoding="utf-8"))
    bt = plan.get("backtest") or {}
    before = str(bt.get("end_time") or "")
    if not before:
        return {"file": str(p.relative_to(QUANT)), "skipped": "no backtest.end_time"}
    cut, src = KP.cutover()
    norm = before.replace("-", "")
    if norm <= cut:
        return {"file": str(p.relative_to(QUANT)), "before": before, "after": before,
                "changed": False}
    bt["end_time"] = cut
    plan["backtest"] = bt
    plan["window_clamped"] = {"requested": norm, "applied": cut, "cutover_source": src,
                              "reason": "R24-10 / B-4：kh 默认窗口吃测试段"}
    KP.validate_window(plan)                       # 写完必须过校验
    if not dry:
        p.write_text(json.dumps(plan, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    return {"file": str(p.relative_to(QUANT)), "before": before, "after": cut,
            "changed": True, "cutover": cut, "cutover_source": src}


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description="把存量 kh_plan 的 end_time 收到切分点以内")
    ap.add_argument("--dry-run", action="store_true")
    ap.add_argument("--json", action="store_true")
    a = ap.parse_args(argv)
    files = sorted(QUANT.glob("c/packages/*/kh_plan.json"))
    rows = [fix_one(p, dry=a.dry_run) for p in files]
    changed = [r for r in rows if r.get("changed")]
    out = {"scanned": len(files), "changed": len(changed), "dry_run": a.dry_run,
           "files": rows}
    if a.json:
        print(json.dumps(out, ensure_ascii=False, indent=2))
    else:
        for r in rows:
            print(f"{'CHG' if r.get('changed') else '   '} {r['file']} "
                  f"{r.get('before')} → {r.get('after')}")
        print(f"扫描 {len(files)} 份，改动 {len(changed)} 份"
              f"{'（dry-run 未落盘）' if a.dry_run else ''}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
