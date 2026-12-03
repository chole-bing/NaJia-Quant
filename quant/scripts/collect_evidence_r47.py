# coding: utf-8
"""R47 · 证据采集（每条都现跑，记 cmd + 真实 exit + 输出尾部）。

规矩（承接 r45/r46 的教训）：
  · 不许把「我上一条命令的输出」抄进证据——那是回忆，不是证据；
  · 每条必须有 exit code；超时/异常也如实记，不写成 OK；
  · 采集器只读，不改业务代码、不改产物（唯一写入是 evidence 文件本身）。

本轮证据围绕 5 个交付批：
  LEAK-*      研发输入切分点隔离（MC-C3-LEAK 关闭）
  CUTOVER-*   切分点单真源 + 回退有声（engine 三处 + data_root）
  BOARD-*     看板失败登记带时效 + 三处口径统一（BOARD-STALE-FAILREG 关闭）
  LOG-*       限流登记写失败不再静默
  FULL-*      全量验收 / 探针 / 失联

用法：python scripts/collect_evidence_r47.py [--write]
"""
from __future__ import annotations

import json
import subprocess
import sys
from pathlib import Path

QUANT = Path(__file__).resolve().parents[1]
PY = str(QUANT / ".venv" / "Scripts" / "python.exe")
SD = QUANT / "state" / "loop"


def run(cid: str, argv: list[str], timeout: int = 300, cwd: Path | None = None) -> dict:
    try:
        r = subprocess.run(argv, cwd=str(cwd or QUANT), capture_output=True, text=True,
                           encoding="utf-8", errors="replace", timeout=timeout)
        out = (r.stdout + r.stderr).strip()
        rc = r.returncode
    except subprocess.TimeoutExpired:
        out, rc = f"TIMEOUT after {timeout}s", 124
    except Exception as exc:                                # noqa: BLE001
        out, rc = f"{type(exc).__name__}: {exc}", 125
    tail = "\n".join(out.splitlines()[-14:])
    return {"id": cid, "cmd": " ".join(str(a) for a in argv), "exit": rc, "out": tail}


# 反例：把审计 tape 复制回研发输入目录 → P16 必须 RED → 再还原
LEAK_COUNTEREX = r"""
import os, shutil, subprocess, sys
Q = os.getcwd(); tape = os.path.join(Q, 'b/_ledger/_audit/bars.csv')
dst = os.path.join(Q, 'b/_ledger/bars.csv')
shutil.copyfile(tape, dst)
try:
    r = subprocess.run([sys.executable, 'scripts/probes/p16_dev_input_isolation.py'],
                       capture_output=True, text=True, encoding='utf-8', errors='replace')
    out = r.stdout + r.stderr
    verdict = [l for l in out.splitlines() if '"verdict"' in l]
    actual = [l for l in out.splitlines() if '"actual"' in l]
    print('注入后 verdict:', verdict[0].strip() if verdict else '?')
    print('注入后 actual :', actual[0].strip()[:140] if actual else '?')
    print('注入后 exit   :', r.returncode)
finally:
    os.unlink(dst)
    print('已还原 removed=', not os.path.exists(dst))
"""

# 限流登记写失败必须喊一声（真跑：把当天日志路径做成**目录**，open(...,'a') 必炸）
LOG_WARN = r"""
import io, os, sys, contextlib, tempfile
from datetime import datetime
from pathlib import Path
sys.path.insert(0, '.')
from d.sources import base
tmp = Path(tempfile.mkdtemp(prefix='rl_'))
# _record_limit 写的是 RATE_DIR/<YYYY-MM-DD>.jsonl，把这个文件名做成目录 → open 必抛
victim = tmp / (datetime.now().strftime('%Y-%m-%d') + '.jsonl')
victim.mkdir()
orig = base.RATE_DIR
base._LOG_WRITE_WARNED = False
err = io.StringIO()
try:
    base.RATE_DIR = tmp
    with contextlib.redirect_stderr(err):
        base._record_limit('simx', {'gap_actual': 1.0}, 0.5, 0.1)
        # 第二次：不能再喊（只喊一次）
        base._record_limit('simx', {'gap_actual': 1.0}, 0.5, 0.1)
finally:
    base.RATE_DIR = orig
msg = err.getvalue()
print('stderr 有告警 :', '限流登记写入失败' in msg)
print('只喊一次标记  :', base._LOG_WRITE_WARNED)
print('告警次数(应为1):', msg.count('限流登记写入失败'))
print('告警首行      :', msg.strip().splitlines()[0][:170] if msg.strip() else '(空)')
"""

CASES: list[tuple[str, list[str], int]] = [
    # ── LEAK：研发输入切分点隔离 ─────────────────────────────────────────
    ("LEAK-CUTOFF", [PY, "scripts/check_bars_cutoff.py"], 180),
    ("LEAK-PROBE", [PY, "scripts/probes/p16_dev_input_isolation.py"], 300),
    ("LEAK-COUNTEREX", [PY, "-c", LEAK_COUNTEREX], 300),
    # ── CUTOVER：单真源 + 回退有声 ──────────────────────────────────────
    ("CUTOVER-TRIO", [PY, "-c",
                      "import sys;sys.path.insert(0,'.')\n"
                      "from d import data_root as dr\n"
                      "from engine import panel as EP, pool as EPOOL\n"
                      "t={'data_root':dr.cutover_date(),"
                      "'panel.TRAIN_END':str(EP.TRAIN_END.date()),"
                      "'pool.OUT_END':str(EPOOL.OUT_END.date())}\n"
                      "print('三处切分点:',t)\n"
                      "print('同源:',len(set(t.values()))==1)\n"
                      "print('来源:',dr.cutover_source().get('source'))"], 120),
    ("CUTOVER-FALLBACK", [PY, "scripts/selftest_cutover_fallback.py"], 180),
    # ── BOARD：失败登记带时效 + 三处口径统一 ────────────────────────────
    ("BOARD-JOBHIST-SELFTEST", ["node", "scripts/selftest_job_history.mjs"], 180),
    ("BOARD-LASTBYACTION", [PY, "-c",
                            "import sys,json;sys.path.insert(0,'ui');sys.path.insert(0,'.')\n"
                            "from api import jobs\n"
                            "d=jobs.last_by_action()\n"
                            "print('actions',len(d))\n"
                            "for a in ('a/run','b/package'):\n"
                            "    r=d.get(a) or {}\n"
                            "    print(a,r.get('status_effective'),'fail_count',r.get('fail_count'),"
                            "'last_ok',r.get('last_success_at'))"], 120),
    ("BOARD-ONE-TRUTH", [PY, "-c",
                         "import sys;sys.path.insert(0,'scripts');sys.path.insert(0,'.')\n"
                         "import verify_board as vb\n"
                         "jobs,_=vb.job_status()\n"
                         "reg=vb.failed_action_details()\n"
                         "a=[k for k,v in jobs.items() if v=='failed']\n"
                         "b=sorted(reg)\n"
                         "print('job_status 判 failed:',a)\n"
                         "print('failure_register   :',b)\n"
                         "print('两处一致:',a==b)\n"
                         "print('a/run 最近一次:',jobs.get('a/run'))\n"
                         "for k,v in sorted(reg.items()):\n"
                         "    print(' register',k,'age_h=%.1f'%(v.get('age_hours') or -1),"
                         "'stale',v.get('stale'))"], 180),
    ("BOARD-VERIFY", [PY, "scripts/verify_board.py", "--round", "47"], 600),
    # ── LOG：限流登记不再静默 ──────────────────────────────────────────
    ("LOG-NO-SILENT", [PY, "-c", LOG_WARN], 120),
    # ── FULL：全量 ─────────────────────────────────────────────────────
    ("FULL-CHECK-42", [PY, "accept/check.py", "--all"], 900),
    ("FULL-PROBES", [PY, "scripts/run_probes.py", "--round", "47"], 400),
    ("FULL-LOST", [PY, "scripts/check_lost_issues.py"], 180),
    # ── 里程碑 M-B / M-C（元规则 37：只认 cmd + exit，不许手填） ─────────
    ("M-B-TRACE", [PY, "scripts/check_run_trace.py"], 180),
    ("M-C-PKG", [PY, "-m", "c.verify_pkg", "--all"], 400),
]


def main(argv: list[str]) -> int:
    items = []
    for cid, cmd, t in CASES:
        row = run(cid, cmd, t)
        items.append(row)
        last = row["out"].splitlines()[-1][:100] if row["out"] else ""
        print(f"{cid:<24} exit={row['exit']:<4} {last}")
    doc = {"round": 47, "generated_by": "scripts/collect_evidence_r47.py（现跑）",
           "items": items}
    if "--write" in argv:
        (SD / "evidence_r47.json").write_text(
            json.dumps(doc, ensure_ascii=False, indent=1), encoding="utf-8")
        print(f"\n已写 {SD / 'evidence_r47.json'}（{len(items)} 条）")
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
