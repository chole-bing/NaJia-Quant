# -*- coding: utf-8 -*-
"""第 56 轮终局：重算真实工时 → 跑闸门 → 写 regate。

工时口径：起点 = state/loop/automation_fingerprint.json 的 mtime（preflight --write 落盘），
终点 = 本脚本执行时刻。两端都是文件/系统时间，不用估算。
"""
import io
import json
import subprocess
import sys
from datetime import datetime
from pathlib import Path

QUANT = Path(__file__).resolve().parents[1]
SD = QUANT / "state" / "loop"
start = datetime.fromtimestamp((SD / "automation_fingerprint.json").stat().st_mtime).astimezone()
now = datetime.now().astimezone()
elapsed = round((now - start).total_seconds() / 60.0, 1)
src = ("start=%s 的 mtime %s（preflight --write 落盘）→ end=result_56.generated_at %s"
       % ("state/loop/automation_fingerprint.json", start.strftime("%H:%M:%S"), now.strftime("%H:%M:%S")))

p = SD / "result_56.json"
r = json.load(io.open(p, encoding="utf-8-sig"))
r["round_elapsed_min"] = elapsed
r["round_elapsed_src"] = src
r["underload"] = bool(elapsed < 70)
r["generated_at"] = now.isoformat(timespec="seconds")
json.dump(r, io.open(p, "w", encoding="utf-8"), ensure_ascii=False, indent=1)
print("工时 %.1f 分钟 → underload=%s" % (elapsed, r["underload"]))
print(src)

PY = str(QUANT / ".venv" / "Scripts" / "python.exe")
g = subprocess.run([PY, str(QUANT / "accept" / "_loop_gate.py"), "--round", "56",
                    "--json", str(SD / "gate_56.json")],
                   cwd=str(QUANT), capture_output=True, text=True, encoding="utf-8", errors="replace")
out = (g.stdout or "") + (g.stderr or "")
for ln in out.splitlines():
    if ln.startswith("[FAIL]") or ln.startswith("[WARN]") or "GATE RESULT" in ln:
        print(ln)
print("gate exit=%d" % g.returncode)
