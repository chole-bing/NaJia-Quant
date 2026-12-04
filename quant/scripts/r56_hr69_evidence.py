# -*- coding: utf-8 -*-
"""r56 · 给 HR-69 补一条**真跑出来的** runtime 证据（不改 applied 布尔、不改历史证据）。

为什么做这个（第 56 轮，P26 抓到）
--------------------------------
P26 报：`HR-69(no_cmd,scope=None)` 属于 bad 三档却没声明 decision_only，
且不在 `ruling_evidence_55.json` 的 bad_ids 里。

查证结论：HR-69 的功能**其实是好的**——`gen_param_docs.py --check` exit=0（69/69 覆盖），
`/api/params/six?path=chain.t_low` 六段全有。问题只在证据**存成了叙述**
（`evidence.measured` + `evidence.repro` 两段中文），而 `applied_evidence_lib`
只认 cmd/exit/out 三元组，于是被判 no_cmd。

两种修法：
  A. 直接标 `applied_scope=decision_only` —— 省事，但那是**把做好的事说成没做**；
  B. 当场重跑两条命令，把 (cmd, out, exit) 原样补进 evidence —— 这才是事实。
本脚本走 B，并且：
  · 先备份 human_rulings.json 到 E:\\_NAJIA_ARCHIVE；
  · 走 ledger_io 的跨进程锁 + 原子写；
  · 写完回读校验，回读不一致 exit=1。

用法：python scripts/r56_hr69_evidence.py [--dry-run]
"""
from __future__ import annotations

import json
import shutil
import subprocess
import sys
from datetime import datetime
from pathlib import Path

QUANT = Path(__file__).resolve().parents[1]
PY = str(QUANT / ".venv" / "Scripts" / "python.exe")
RULINGS = QUANT / "state" / "loop" / "human_rulings.json"
ARCHIVE = Path("E:/_NAJIA_ARCHIVE")
TARGET = "HR-69"

sys.path.insert(0, str(QUANT))
from scripts.ledger_io import update_json  # noqa: E402

CMDS = [
    ("gen_param_docs --check（参数文档与真源一致）",
     [PY, "scripts/gen_param_docs.py", "--check"], QUANT),
    ("/api/params/six chain.t_low（参数六段接口现场取）",
     [PY, "-c",
      "import urllib.request,json;"
      "d=json.load(urllib.request.urlopen('http://127.0.0.1:8877/api/params/six?path=chain.t_low',timeout=15));"
      "s=d['data']['segments'];"
      "print('ok=',d['ok'],'source=',d['source'],'segments=',len(s));"
      "print('keys=',[x['key'] for x in s])"], QUANT),
]


def run(cmd: list[str], cwd: Path) -> tuple[int, str]:
    p = subprocess.run(cmd, cwd=str(cwd), capture_output=True, text=True,
                       encoding="utf-8", errors="replace")
    out = (p.stdout or "") + (p.stderr or "")
    return p.returncode, out.strip()


def main() -> int:
    dry = "--dry-run" in sys.argv
    if not RULINGS.is_file():
        print("[FATAL] 缺 %s" % RULINGS)
        return 1

    triples = []
    bad = 0
    for title, cmd, cwd in CMDS:
        rc, out = run(cmd, cwd)
        print("[%s] %s → exit=%d" % ("OK" if rc == 0 else "FAIL", title, rc))
        print("      " + out.replace("\n", "\n      ")[:600])
        if rc != 0:
            bad += 1
        triples.append({"what": title,
                        "cmd": " ".join(cmd) if len(" ".join(cmd)) < 300 else cmd[0] + " -c <inline>",
                        "exit": rc, "out": out[:800]})
    if bad:
        print("[ABORT] 有 %d 条命令没跑通 —— 不许把失败当证据写进台账" % bad)
        return 1

    doc = json.loads(RULINGS.read_text(encoding="utf-8-sig"))
    hit = [r for r in doc.get("rulings", []) if r.get("id") == TARGET]
    if not hit:
        print("[FATAL] 台账里没有 %s" % TARGET)
        return 1

    now = datetime.now().astimezone().isoformat(timespec="seconds")
    payload = {"at": now, "by": "自动化 r56 · scripts/r56_hr69_evidence.py",
               "why": "P26 判 no_cmd：原证据是叙述体（measured/repro），不是 cmd+exit+out 三元组",
               "runtime_r56": triples}
    print("\n即将写入 %s.evidence.runtime_r56（%d 条命令，全 exit=0）" % (TARGET, len(triples)))
    if dry:
        print("[dry-run] 不写盘")
        return 0

    ARCHIVE.mkdir(parents=True, exist_ok=True)
    bak = ARCHIVE / ("human_rulings_before_r56_%s.json"
                     % datetime.now().strftime("%Y%m%dT%H%M%S"))
    shutil.copy2(RULINGS, bak)
    print("[backup] %s" % bak)

    def mutate(d):
        for r in d.get("rulings", []):
            if r.get("id") == TARGET:
                ev = r.get("evidence")
                if not isinstance(ev, dict):
                    ev = {"legacy": ev}
                ev["runtime_r56"] = triples
                ev["runtime_r56_at"] = now
                r["evidence"] = ev
                r["last_checked_round"] = 56

    update_json(RULINGS, mutate, round_no=56, actor="r56_hr69_evidence")

    back = json.loads(RULINGS.read_text(encoding="utf-8-sig"))
    row = [r for r in back["rulings"] if r.get("id") == TARGET][0]
    got = row.get("evidence", {}).get("runtime_r56") or []
    ok = len(got) == len(triples) and all(x.get("exit") == 0 for x in got)
    print("[readback] runtime_r56 条数=%d / exit 全 0=%s → %s"
          % (len(got), all(x.get("exit") == 0 for x in got), "PASS" if ok else "FAIL"))
    print("RESULT: %s" % ("PASS" if ok else "FAIL"))
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main())
