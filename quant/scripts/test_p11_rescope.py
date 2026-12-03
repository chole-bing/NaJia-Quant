# -*- coding: utf-8 -*-
"""P11 改判据的控制组（元规则 39：改判据必须能证明红灯还在）。

背景
----
r48 把 P11 从 v1「dry 超期即红」改成 v2「有书面裁定时，查行为是否被擅改 + 替代控制是否在位」。
改判据最危险的地方不是改错，是**改完之后红灯再也不亮**——那样等于把警报器拆了还留着壳。
所以这里把每一条能触发红的路径都造出来跑一遍：

  ① 没有「保持 dry」裁定 + dry 311 日          → 必须 RED（v1 判据仍然有效）
  ② 有裁定 + f_dry_run 出现 False（擅自转正）  → 必须 RED
  ③ 有裁定 + 档位只剩 3 档                     → 必须 RED
  ④ 有裁定 + 相邻档位差 25pp（>MAX_GAP 0.20）  → 必须 RED
  ⑤ 有裁定 + untested 档位没写理由              → 必须 RED
  ⑥ 有裁定 + 全部合规                          → 必须 GREEN（否则探针永远不会绿）
  ⑦ 没有裁定 + dry 30 日                       → 必须 GREEN（v1 的未超期分支）

跑法：.venv/Scripts/python.exe scripts/test_p11_rescope.py
退出码：0 全过 / 1 有组不符
"""
from __future__ import annotations

import json
import os
import subprocess
import sys
import tempfile
from pathlib import Path

import pandas as pd

QUANT = Path(__file__).resolve().parents[1]
PROBE = QUANT / "scripts" / "probes" / "p11_f_dry_expiry.py"
PY = sys.executable
FD = QUANT / "d" / "out" / "f_daily.parquet"
RUL = QUANT / "state" / "loop" / "human_rulings.json"
THR = QUANT / "d" / "gate" / "exposure_throttle.json"

PASS = 0
FAIL = 0


def ok(name: str, cond: bool, extra: str = "") -> None:
    global PASS, FAIL
    if cond:
        PASS += 1
        print(f"[PASS] {name}" + (f" — {extra}" if extra else ""))
    else:
        FAIL += 1
        print(f"[FAIL] {name}" + (f" — {extra}" if extra else ""))


def build(tmp: Path, *, dry_days: int, days: int = 311, flip: bool = False,
          levels=None, keep_ruling: bool = True, keep_release: bool = True):
    """造一份 f_daily / rulings / throttle 副本，返回三个路径。"""
    src = pd.read_parquet(FD)
    src = src.tail(days).copy().reset_index(drop=True)
    n = len(src)
    src["f_dry_run"] = True
    if flip:
        src.loc[n // 2, "f_dry_run"] = False     # 中途有人切了一次
    src["f_raw"] = 1.0
    src["f_total"] = 1.0
    # 前 dry_days 天标成「已压低」
    cut = max(0, min(dry_days, n))
    src.loc[: cut - 1, "f_raw"] = 0.9
    fd = tmp / "f_daily.parquet"
    src.to_parquet(fd, index=False)

    rul = json.loads(RUL.read_text(encoding="utf-8-sig"))
    if not keep_ruling:
        rul["rulings"] = [r for r in rul.get("rulings", [])
                          if r.get("decision_id") != "DEC49-F-APPLY-MODE"]
    if not keep_release:
        # 剥离 HR-111「解除 dry」裁定（v2.8.29 后它是更新的裁定，探针会走 2b
        # 分支只查替代控制）。测「擅改行为」分支必须回到 HR-102 语境。
        rul["rulings"] = [r for r in rul.get("rulings", []) if r.get("id") != "HR-111"]
    rp = tmp / "human_rulings.json"
    rp.write_text(json.dumps(rul, ensure_ascii=False), encoding="utf-8")

    thr = json.loads(THR.read_text(encoding="utf-8"))
    if levels is not None:
        thr["levels"] = levels
    tp = tmp / "exposure_throttle.json"
    tp.write_text(json.dumps(thr, ensure_ascii=False), encoding="utf-8")
    return fd, rp, tp


def run(fd: Path, rp: Path, tp: Path) -> tuple[int, dict]:
    env = dict(os.environ, NAJIA_FDAILY=str(fd), NAJIA_RULINGS=str(rp), NAJIA_THROTTLE=str(tp))
    p = subprocess.run([PY, str(PROBE)], capture_output=True, text=True, env=env)
    try:
        doc = json.loads(p.stdout)
    except Exception:
        doc = {}
    return p.returncode, doc


GOOD_LEVELS = [
    {"level": "L4", "f_raw_at": 1.0, "exposure": 0.4, "tested": True},
    {"level": "L3", "f_raw_at": 0.9, "exposure": 0.3, "tested": True},
    {"level": "L2", "f_raw_at": 0.85, "exposure": 0.2, "tested": True},
    {"level": "L1", "f_raw_at": 0.8, "exposure": 0.1, "tested": False,
     "untested_reason": "311 日零触发"},
]
THREE_LEVELS = GOOD_LEVELS[:3]
JUMP_LEVELS = [
    # HR-114：MAX_GAP 登记为 0.20（λ 档 L4→L3 差 0.20 属合规）；违反样例须 > 0.20。
    # L3 0.3 → L2 0.05，相邻差 0.25 > MAX_GAP → 必须 RED。
    {"level": "L4", "f_raw_at": 1.0, "exposure": 0.4, "tested": True},
    {"level": "L3", "f_raw_at": 0.9, "exposure": 0.3, "tested": True},
    {"level": "L2", "f_raw_at": 0.85, "exposure": 0.05, "tested": True},
    {"level": "L1", "f_raw_at": 0.8, "exposure": 0.0, "tested": False,
     "untested_reason": "311 日零触发"},
]
UNLABELED = [
    {"level": "L4", "f_raw_at": 1.0, "exposure": 0.4, "tested": True},
    {"level": "L3", "f_raw_at": 0.9, "exposure": 0.3, "tested": True},
    {"level": "L2", "f_raw_at": 0.85, "exposure": 0.2, "tested": True},
    {"level": "L1", "f_raw_at": 0.8, "exposure": 0.1, "tested": False},
]


def main() -> int:
    if not FD.is_file():
        print(f"[BLOCKED] 缺 {FD}")
        return 1
    with tempfile.TemporaryDirectory() as td:
        tmp = Path(td)

        rc, d = run(*build(tmp, dry_days=311, keep_ruling=False))
        ok("① 无「保持 dry」裁定 + dry 311 日 → RED", rc == 1,
           f"rc={rc} branch={(d.get('facts') or {}).get('branch')}")

        rc, d = run(*build(tmp, dry_days=311, flip=True, keep_release=False))
        ok("② 有裁定(无HR-111解除) + f_dry_run 出现 False → RED（擅改行为）", rc == 1,
           f"rc={rc} branch={(d.get('facts') or {}).get('branch')}")

        rc, d = run(*build(tmp, dry_days=311, levels=THREE_LEVELS))
        ok("③ 有裁定 + 档位仅 3 档 → RED", rc == 1,
           f"rc={rc} actual={str(d.get('result', {}).get('actual') or d.get('actual'))[:40]}")

        rc, d = run(*build(tmp, dry_days=311, levels=JUMP_LEVELS))
        ok("④ 有裁定 + 相邻档位差 25pp（>MAX_GAP 0.20）→ RED", rc == 1, f"rc={rc}")

        rc, d = run(*build(tmp, dry_days=311, levels=UNLABELED))
        ok("⑤ 有裁定 + untested 未写理由 → RED", rc == 1, f"rc={rc}")

        rc, d = run(*build(tmp, dry_days=311, levels=GOOD_LEVELS))
        ok("⑥ 有裁定 + 全部合规 → GREEN", rc == 0, f"rc={rc}")

        rc, d = run(*build(tmp, dry_days=30, days=60, keep_ruling=False))
        ok("⑦ 无裁定 + dry 30 日（未超期）→ GREEN", rc == 0, f"rc={rc}")

    print(f"\n合计 PASS {PASS} / FAIL {FAIL}")
    return 0 if FAIL == 0 else 1


if __name__ == "__main__":
    sys.exit(main())
