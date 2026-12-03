# -*- coding: utf-8 -*-
"""HR-92 / G28 收口三步：记通过时刻 → 登记闸门后写入 → 复跑并写 regate（任意轮次）。

为什么另起一个文件（2026-12-03 第 53 轮实测）
------------------------------------------
G28 的判据是「闸门通过后若再改产物，必须复跑闸门并写 regate」。它读两个东西：
`loop_state.gate_passed_at` 与 `loop_state.post_gate_writes`。而**维护这两个字段的
脚本是 `scripts/r49_close_round.py`，路径与轮次全写死在 49**：

    G49 = SD / "gate_49.json"          # ← 只认 49
    subprocess.run([PY, GATE, "--round", "49"])   # ← 只跑 49

于是第 50 轮起，这条路径根本用不了：`post_gate_writes` 永远是空数组，G28 读到空就报
「之后无写入 → PASS 对应的是最新快照」。**G28 从此变成一句永远成立的空话**，
而它本该防的正是「PASS 验的是已不存在的快照」这件事（HR-92 的原始事故）。

所以：判据不动，把账本维护工具改成轮次无关的，并且让 P24 探针盯着
「gate_passed_at 是否落在本轮窗口内」「有写入是否就一定有更晚的 regate」。

用法（cwd=quant）
-----------------
    .venv/Scripts/python.exe scripts/close_round_postwrite.py --round 53 --record-pass
    .venv/Scripts/python.exe scripts/close_round_postwrite.py --round 53 --after-write state/loop/report_53-driver.md
    .venv/Scripts/python.exe scripts/close_round_postwrite.py --round 53 --regate
"""
from __future__ import annotations

import argparse
import io
import json
import subprocess
import sys
from datetime import datetime, timedelta, timezone
from pathlib import Path

QUANT = Path(__file__).resolve().parent.parent
SD = QUANT / "state" / "loop"
PY = str(QUANT / ".venv" / "Scripts" / "python.exe")
ST = SD / "loop_state.json"
GATE = QUANT / "accept" / "_loop_gate.py"
TZ = timezone(timedelta(hours=8))


def now() -> str:
    return datetime.now(TZ).isoformat(timespec="seconds")


def load(p: Path) -> dict:
    return json.load(io.open(p, encoding="utf-8-sig")) if p.is_file() else {}


def dump(p: Path, doc: dict) -> None:
    json.dump(doc, io.open(p, "w", encoding="utf-8", newline="\n"),
              ensure_ascii=False, indent=1)


def current_round() -> int:
    return int(load(ST).get("round") or 0)


def run_gate(nn: int, out_json: bool) -> tuple[int, str]:
    cmd = [PY, str(GATE), "--round", str(nn)]
    if out_json:
        cmd += ["--json", str(SD / f"gate_{nn}.json")]
    p = subprocess.run(cmd, cwd=str(QUANT), capture_output=True, text=True,
                       encoding="utf-8", errors="replace")
    lines = ((p.stdout or "") + (p.stderr or "")).strip().splitlines()
    summary = next((x for x in reversed(lines) if x.startswith("GATE RESULT")),
                   lines[-1] if lines else "")
    return p.returncode, summary


def record_pass(nn: int) -> int:
    # 护栏：自己先跑一遍闸门，用它自己的退出码决定能不能记。
    # 一个假的通过时刻会让之后所有 G28 对账都建立在错前提上，且事后看不出来。
    code, summary = run_gate(nn, out_json=True)
    if code != 0:
        print("[REFUSE] 闸门 exit=%d，%s → 不许记通过时刻" % (code, summary))
        return 1
    st = load(ST)
    old_gp, old_pgw = st.get("gate_passed_at"), st.get("post_gate_writes")
    st["gate_passed_at"] = now()
    st["post_gate_writes"] = []
    st[f"round{nn}_gate_note"] = (
        "r%d 收口：gate_passed_at 由 %s 更新为 %s；post_gate_writes 原 %d 条已清空"
        % (nn, old_gp, st["gate_passed_at"], len(old_pgw or [])))
    dump(ST, st)
    print("[OK] gate_passed_at = %s（原 %s）" % (st["gate_passed_at"], old_gp))
    print("     post_gate_writes 清空（原 %d 条）" % len(old_pgw or []))
    return 0


def after_write(nn: int, files: list[str]) -> int:
    st = load(ST)
    pgw = st.get("post_gate_writes") if isinstance(st.get("post_gate_writes"), list) else []
    ts = now()
    for f in files:
        pgw.append({"at": ts, "round": nn, "file": f,
                    "what": "闸门通过后的收口写入（%s）" % f})
    st["post_gate_writes"] = pgw
    dump(ST, st)
    print("[OK] post_gate_writes 追加 %d 条（现 %d 条）：%s" % (len(files), len(pgw), ts))
    return 0


def regate(nn: int) -> int:
    gp = SD / f"gate_{nn}.json"
    # 先把已有 regate 读出来：闸门自己会整份重写 gate_<NN>.json（它不知道 regate 这回事），
    # 不先读就会把历史冲掉——实测第一次接上通路时，「先红后绿」只剩下了绿的那条。
    old_reg = load(gp).get("regate")
    old_reg = old_reg if isinstance(old_reg, list) else []
    code, summary = run_gate(nn, out_json=True)
    doc = load(gp)
    reg = old_reg + [{"at": now(), "exit_code": code, "summary": summary}]
    doc["regate"] = reg
    dump(gp, doc)
    print("[OK] 复跑闸门 exit=%d" % code)
    print("     %s" % summary)
    print("     regate 已追加进 %s（现 %d 条，含此前 %d 条）"
          % (gp.name, len(reg), len(old_reg)))
    return code


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--round", type=int, default=None)
    ap.add_argument("--record-pass", action="store_true")
    ap.add_argument("--regate", action="store_true")
    ap.add_argument("--after-write", nargs="+", default=None,
                    help="把闸门通过后的写入登记进 post_gate_writes（可给多个文件）")
    a = ap.parse_args()
    nn = a.round if a.round is not None else current_round()
    if not nn:
        print("[FATAL] 取不到轮次：loop_state.round 为空且未给 --round")
        return 2
    if a.after_write:
        return after_write(nn, a.after_write)
    if a.record_pass:
        return record_pass(nn)
    if a.regate:
        return regate(nn)
    print("用法：--round NN --record-pass | --after-write <file...> | --regate")
    return 2


if __name__ == "__main__":
    sys.exit(main())
