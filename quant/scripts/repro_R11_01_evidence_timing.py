"""R11-01 复现：evidence 落盘时刻不得早于它所声称已完成改动的文件。

用法（在 quant 下）：
    .venv\\Scripts\\python.exe scripts\\repro_R11_01_evidence_timing.py \
        --evidence state/loop/evidence_10.json --watched ../交付包 --since 2026-11-25T05:00

判据：若存在 watched 目录下 mtime > evidence.mtime 且 mtime >= since 的文件，
则该 evidence 属于「先写证据、后落地」→ 退出码 2。
"""
import argparse
import datetime as dt
import os
import sys


def parse_args():
    ap = argparse.ArgumentParser()
    ap.add_argument("--evidence", required=True)
    ap.add_argument("--watched", required=True)
    ap.add_argument("--since", default="1970-01-01T00:00")
    return ap.parse_args()


def main():
    a = parse_args()
    ev = os.path.abspath(a.evidence)
    if not os.path.isfile(ev):
        print("[FAIL] evidence 不存在:", ev)
        return 2
    ev_mtime = dt.datetime.fromtimestamp(os.path.getmtime(ev))
    since = dt.datetime.fromisoformat(a.since)
    watched = os.path.abspath(a.watched)
    newer = []
    for dp, _, fn in os.walk(watched):
        for f in fn:
            if not f.lower().endswith((".md", ".py", ".json")):
                continue
            fp = os.path.join(dp, f)
            m = dt.datetime.fromtimestamp(os.path.getmtime(fp))
            if m > ev_mtime and m >= since:
                newer.append((m.isoformat(sep=" "), fp))
    print("evidence :", ev_mtime.isoformat(sep=" "))
    print("watched  :", watched, "since", since.isoformat(sep=" "))
    print("candidates newer than evidence:", len(newer))
    for m, fp in sorted(newer)[:10]:
        print("  ", m, fp)
    if newer:
        print("[FAIL] 先写证据、后落地：", len(newer), "个被改动文件晚于 evidence 落盘")
        return 2
    print("[PASS] evidence 不早于 watched 内任何改动文件")
    return 0


if __name__ == "__main__":
    sys.exit(main())
