# -*- coding: utf-8 -*-
"""轮次两账对齐（HR-124 选项 A）。

老板原话：「以 result_*.json 为准，产物是事实、状态是缓存。」
落实三件事：
  ① loop_state.round 对齐到 max(result_*.json 编号)；
  ② 新增一致性闸门 G31（accept/_loop_gate.py），不等即红；
  ③ next_run_at 不再作为判活依据（字段留着，但打上不维护标记）。

为什么要有脚本而不是手改：
  第 54 轮起这个数字就一直落后（54 vs 实际 56），靠人记得对齐，就一定会再漂。
  脚本 + 闸门 = 漂了当场红。

用法：
  python scripts/align_loop_round.py --check   # 只读比对，不等退 1
  python scripts/align_loop_round.py --write   # 对齐并写盘（自动备份）
"""
from __future__ import annotations

import argparse
import glob
import io
import json
import re
import shutil
from datetime import datetime
from pathlib import Path

QUANT = Path(__file__).resolve().parents[1]
STATE = QUANT / "state" / "loop" / "loop_state.json"
ARCHIVE = Path("E:/_NAJIA_ARCHIVE")


def max_result_round() -> int | None:
    nums = []
    for p in glob.glob(str(QUANT / "state" / "loop" / "result_*.json")):
        m = re.match(r".*result_(\d+)\.json$", p)
        if m:
            nums.append(int(m.group(1)))
    return max(nums) if nums else None


def load_state() -> dict:
    return json.load(io.open(STATE, encoding="utf-8-sig"))


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--check", action="store_true", help="只读比对")
    ap.add_argument("--write", action="store_true", help="对齐并写盘")
    a = ap.parse_args(argv)

    if not a.check and not a.write:
        print("用法：--check（只读）或 --write（对齐）")
        return 2

    st = load_state()
    cur = st.get("round")
    mx = max_result_round()
    if mx is None:
        print("[BLOCKED] state/loop 下没有任何 result_*.json → 无法判定，不许当一致")
        return 2

    if cur == mx:
        print(f"[OK] 两账一致：loop_state.round={cur} / max(result)= {mx}")
        return 0

    if a.check:
        print(f"[FAIL] 两账不一致：loop_state.round={cur} / max(result)={mx}"
              f"（差 {mx - cur:+d}）→ 跑 --write 对齐")
        return 1

    # --write
    ARCHIVE.mkdir(parents=True, exist_ok=True)
    bak = ARCHIVE / f"loop_state_bak_align_{datetime.now():%Y%m%d_%H%M%S}.json"
    shutil.copy2(STATE, bak)
    now = datetime.now().astimezone().isoformat(timespec="seconds")
    st["round"] = mx
    st["round_align"] = {
        "at": now,
        "by": "scripts/align_loop_round.py --write（HR-124 选项 A）",
        "from": cur,
        "to": mx,
        "why": "以 result_*.json 为准：产物是事实，loop_state 是缓存",
        "missing_note": ("result_54.json 从未产出（该轮无产物），属历史账缺失，不补造；"
                         "对齐只认已有产物的最大编号"),
        "policy": "以后每轮收尾由本脚本对齐，并由闸门 G31 守护，不许手填",
    }
    st["next_run_at_note"] = (
        "该字段自 2026-11-30 起不再维护（值停在 2026-11-30T20:05:04）。"
        "判自动化是否活着只认 heartbeat_at 与产物 mtime；调度真实状态以自动化平台为准。"
        "（HR-124 ③）"
    )
    st["updated_at"] = now
    STATE.write_text(json.dumps(st, ensure_ascii=False, indent=1), encoding="utf-8")
    print(f"[OK] 已对齐 loop_state.round {cur} → {mx}；备份 {bak.name}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
