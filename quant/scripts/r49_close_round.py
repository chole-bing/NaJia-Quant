# -*- coding: utf-8 -*-
"""HR-92 / G28：闸门通过后推进轮次的收口动作，必须留痕并复跑闸门。

问题现场（r49 实测）
------------------
`loop_state.gate_passed_at` 还是 **r48** 的 2026-12-02T18:28:55，
`post_gate_writes` 里 4 条也全是 r48 的写入。于是 G28 一直在拿 r48 的账
去核 r49 的 gate_49.json（那里当然没有 regate）——两边说的不是同一件事。

本脚本按 HR-92 的顺序做三件事：
  1. 把 gate_passed_at 更新为本轮闸门最近一次通过的时刻；
  2. post_gate_writes 重置为**本轮**通过之后的写入（不许留上一轮的账）；
  3. 复跑闸门，并把结果追加进 gate_49.json 的 `regate` 数组（不只打印在终端）。

用法（cwd=quant，按 gate → loop_state → gate → regate 的顺序）：
    .venv/Scripts/python.exe scripts/r49_close_round.py --record-pass   # 记录通过时刻
    .venv/Scripts/python.exe scripts/r49_close_round.py --regate        # 复跑并写 regate
"""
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
G49 = SD / "gate_49.json"
TZ = timezone(timedelta(hours=8))


def now():
    return datetime.now(TZ).isoformat(timespec="seconds")


def record_pass():
    # 护栏：自己跑一遍闸门，用**它自己的退出码**决定能不能记。
    # 不去猜 gate_49.json 放在哪（r49 实测猜错了路径，护栏静默失效）。
    # 我差点在 09:20 记下 gate_passed_at，而那一刻闸门正因 G24 判 FAIL——
    # 一个假的通过时刻会让之后所有 G28 对账都建立在错前提上，且事后看不出来。
    p = subprocess.run([PY, str(GATE), "--round", "49"], cwd=str(QUANT),
                       capture_output=True, text=True, encoding="utf-8", errors="replace")
    lines = ((p.stdout or "") + (p.stderr or "")).strip().splitlines()
    summary = next((x for x in reversed(lines) if x.startswith("GATE RESULT")), "")
    if p.returncode != 0:
        print("[REFUSE] 闸门 exit=%d，%s → 不许记通过时刻" % (p.returncode, summary))
        print("         先让闸门真通过，再来记；否则 G28 的对账前提就是假的")
        return 1

    st = json.load(io.open(ST, encoding="utf-8-sig"))
    old_gp = st.get("gate_passed_at")
    old_pgw = st.get("post_gate_writes")
    st["gate_passed_at"] = now()
    st["post_gate_writes"] = []          # 上一轮的账清掉，否则 G28 拿错年份对账
    st["round49_gate_note"] = (
        "r49 收口：gate_passed_at 由 r48 的 %s 更新为 %s；"
        "post_gate_writes 原为 r48 的 %d 条写入，属跨轮混账，已清空"
        % (old_gp, st["gate_passed_at"], len(old_pgw or [])))
    json.dump(st, io.open(ST, "w", encoding="utf-8", newline="\n"),
              ensure_ascii=False, indent=1)
    print("[OK] gate_passed_at = %s（原 %s）" % (st["gate_passed_at"], old_gp))
    print("     post_gate_writes 清空（原 %d 条属 r48）" % len(old_pgw or []))
    return 0


def regate():
    p = subprocess.run([PY, str(GATE), "--round", "49"], cwd=str(QUANT),
                       capture_output=True, text=True, encoding="utf-8", errors="replace")
    out = ((p.stdout or "") + (p.stderr or "")).strip().splitlines()
    summary = next((x for x in reversed(out) if x.startswith("GATE RESULT")), out[-1] if out else "")
    doc = json.load(io.open(G49, encoding="utf-8-sig")) if G49.is_file() else {}
    reg = doc.get("regate") if isinstance(doc.get("regate"), list) else []
    reg.append({"at": now(), "exit_code": p.returncode, "summary": summary})
    doc["regate"] = reg
    json.dump(doc, io.open(G49, "w", encoding="utf-8", newline="\n"),
              ensure_ascii=False, indent=1)
    print("[OK] 复跑闸门 exit=%d" % p.returncode)
    print("     %s" % summary)
    print("     regate 已追加进 gate_49.json（现 %d 条）" % len(reg))
    return p.returncode


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--record-pass", action="store_true")
    ap.add_argument("--regate", action="store_true")
    ap.add_argument("--after-write", default=None,
                    help="把某次 post-gate 写入登记进 post_gate_writes（文件名）")
    args = ap.parse_args()

    if args.after_write:
        st = json.load(io.open(ST, encoding="utf-8-sig"))
        pgw = st.get("post_gate_writes") if isinstance(st.get("post_gate_writes"), list) else []
        pgw.append({"at": now(), "file": args.after_write,
                    "what": "闸门通过后的收口写入（%s）" % args.after_write})
        st["post_gate_writes"] = pgw
        json.dump(st, io.open(ST, "w", encoding="utf-8", newline="\n"),
                  ensure_ascii=False, indent=1)
        print("[OK] post_gate_writes 追加 %s（现 %d 条）" % (args.after_write, len(pgw)))
        return 0
    if args.record_pass:
        return record_pass()
    if args.regate:
        return regate()
    print("用法：--record-pass | --regate | --after-write <file>")
    return 2


if __name__ == "__main__":
    sys.exit(main())
