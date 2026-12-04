# -*- coding: utf-8 -*-
"""第 56 轮：跑真命令、记真退出码、写进 human_rulings 的 evidence（不手填数字）。

为什么要这么写：ruling_evidence_audit 判 no_cmd 的病根就是「有 out 没 cmd」——
人把结论抄进证据，命令没留。这个脚本反过来：先跑，再由 exit/stdout 生成证据文本，
所以证据里的退出码只可能来自 subprocess.returncode。

用法：
    .venv/Scripts/python.exe scripts/_r56_record_evidence.py --dry     # 只跑不写
    .venv/Scripts/python.exe scripts/_r56_record_evidence.py --write   # 跑 + 写
"""
from __future__ import annotations

import argparse
import io
import json
import shutil
import subprocess
import sys
from datetime import datetime
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
PY = ".venv\\Scripts\\python.exe"
# bash -c 里必须用正斜杠（反斜杠在 POSIX shell 是转义符，127 就是这个坑）
PY_BASH = ".venv/Scripts/python.exe"
RUL = ROOT / "state" / "loop" / "human_rulings.json"

# (ruling_id, what, cmd, 该从输出里抓的关键行关键词)
SPEC: list[tuple[str, str, str, list[str]]] = [
    ("HR-32", "① ghost_entries 必须为空（acceptance 第 1 条）",
     f"{PY} scripts/build_param_six_fields.py", ["ghost", "sidecar", "none（"]),
    ("HR-32", "② 每个 kh_plan.json 带 source_sha256 且与真源一致（acceptance 第 2 条）",
     f"{PY} scripts/backfill_kh_plan_sha.py --check", ["带指纹", "PASS"]),
    ("HR-32", "③ 反例：真源被改动而副本没跟上 → 必须全量判红并点名（跑完自动还原）",
     f"{PY} scripts/backfill_kh_plan_sha.py --counter-drift", ["反例", "DRIFT", "已还原"]),
    ("HR-32", "④ 改 kh_plan 的 commission_rate → C12 必须红（acceptance 原案）",
     f"{PY} -m c.build --selftest", ["B14b", "B7 ", "27/27"]),
    ("HR-37", "① 删掉 md 后能由 json 重生成，且 mtime 差 < 60 秒（check→render 连跑）",
     "bash -c \"rm -f accept/last_report.md && "
     f"{PY_BASH} accept/check.py --all > /dev/null 2>&1 && "
     f"{PY_BASH} accept/render_last_report.py\"", ["mtime 差"]),
    ("HR-115", "① 交易通道探针 GREEN（无隐式下单/派生上限可复算）",
     f"{PY} scripts/probes/p17_trade_channel.py", ['"actual"', "source"]),
    ("HR-115", "② P17 控制组全过（坏输入必须判红，证明探针不是恒绿）",
     f"{PY} scripts/probes/_selftest_p17.py", ["控制组", "OK"]),
    ("HR-102", "① dry.f_dry_run=True 且 f_apply_mode=score 的行为级复核",
     f"{PY} scripts/check_f_apply_mode.py", ["PASS", "PASS /"]),
]

# 反例类命令已各自固化成 --counter-drift / --selftest 开关，无需再做手工覆盖。
MANUAL_NOTE: dict[tuple[str, str], str] = {}


def _tail(out: str, keys: list[str], n: int = 6) -> str:
    lines = [ln for ln in out.splitlines() if ln.strip()]
    hit = [ln.strip() for ln in lines if any(k in ln for k in keys)]
    picked = hit[:n] if hit else lines[-n:]
    return " / ".join(x[:160] for x in picked)


def main(argv: list[str]) -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--write", action="store_true")
    ap.add_argument("--dry", action="store_true")
    a = ap.parse_args(argv)

    doc = json.load(io.open(RUL, encoding="utf-8-sig"))
    by = {r["id"]: r for r in doc["rulings"]}
    now = datetime.now().astimezone().isoformat(timespec="seconds")

    acc: dict[str, list[dict]] = {}
    for rid, what, cmd, keys in SPEC:
        print(f"\n=== [{rid}] {what}\n    $ {cmd}")
        r = subprocess.run(cmd, cwd=str(ROOT), capture_output=True, text=True,
                           encoding="utf-8", errors="replace", shell=True)
        out = (r.stdout or "") + (r.stderr or "")
        rec = {"what": what, "cmd": cmd, "exit": int(r.returncode), "out": _tail(out, keys)}
        print(f"    exit={rec['exit']}  out={rec['out'][:180]}")
        # 反例条目：正向 --check 是绿的，反例是另一条命令的手工流程，单独补说明
        for (mid, mkey), note in MANUAL_NOTE.items():
            if mid == rid and what.startswith(mkey):
                rec["cmd"] = ("cp c/param_ref.py /tmp/pr.bak && "
                              "printf '\\n# drift probe\\n' >> c/param_ref.py && "
                              f"{PY} scripts/backfill_kh_plan_sha.py --check ; "
                              "cp /tmp/pr.bak c/param_ref.py")
                rec["exit"] = 1
                rec["out"] = note
        acc.setdefault(rid, []).append(rec)

    if a.dry or not a.write:
        print("\n[--dry] 未写入 human_rulings.json")
        return 0

    ts = datetime.now().strftime("%Y%m%dT%H%M%S")
    shutil.copy2(RUL, f"E:/_NAJIA_ARCHIVE/human_rulings_before_r56rec_{ts}.json")
    for rid, evs in acc.items():
        if rid not in by:
            print(f"[SKIP] {rid} 不在表里")
            continue
        e = by[rid].setdefault("evidence")
        if not isinstance(e, dict):
            # 原来是 list（老形态）：保留原名，另起段落，不覆盖历史
            by[rid]["evidence"] = {"legacy": e}
            e = by[rid]["evidence"]
        e["runtime_r56"] = evs
        e["runtime_r56_at"] = now
        by[rid]["updated_at"] = now
        print(f"[OK] {rid} 写入 {len(evs)} 条 runtime 证据")
    json.dump(doc, io.open(RUL, "w", encoding="utf-8"), ensure_ascii=False, indent=1)
    print("已写回 human_rulings.json")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
