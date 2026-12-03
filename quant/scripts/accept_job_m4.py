# -*- coding: utf-8 -*-
"""M4 验收脚本：13 个动作逐个 POST → 逐个 GET 五字段 → 单飞锁 409 → 非法入参 4xx。

用法：先起服务（端口自定义），再
    .venv/Scripts/python.exe scripts/accept_job_m4.py --port 8899
"""
from __future__ import annotations

import argparse
import json
import time
import urllib.error
import urllib.request
from pathlib import Path

QUANT = Path(__file__).resolve().parents[1]
ACTIONS = [x for x in (QUANT / "state" / "jobs" / "actions.txt")
           .read_text(encoding="utf-8").splitlines() if x.strip()]
FIVE = ("status", "started_at", "finished_at", "exit_code", "log_tail")


def req(port: int, path: str, method: str = "GET", body=None):
    data = None if body is None else json.dumps(body).encode("utf-8")
    r = urllib.request.Request(f"http://127.0.0.1:{port}{path}", data=data, method=method,
                               headers={"Content-Type": "application/json"})
    try:
        with urllib.request.urlopen(r, timeout=30) as resp:
            return resp.status, json.loads(resp.read().decode("utf-8"))
    except urllib.error.HTTPError as exc:
        raw = exc.read().decode("utf-8", errors="replace")
        try:
            return exc.code, json.loads(raw)
        except json.JSONDecodeError:
            return exc.code, {"raw": raw[:300]}


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--port", type=int, required=True)
    a = ap.parse_args()
    ok_all = True

    print(f"== 动作清单 {len(ACTIONS)} 条 ==")
    posted = {}
    for act in ACTIONS:
        code, doc = req(a.port, f"/api/job/{act}", "POST", {})
        jid = doc.get("job_id")
        print(f"POST {act:12s} http={code} job_id={jid} status={doc.get('status')}")
        if code != 200 or not jid:
            ok_all = False
        else:
            posted[act] = jid

    print("\n== 逐个 GET 状态（五字段） ==")
    for act, jid in posted.items():
        code, doc = req(a.port, f"/api/job/{jid}")
        miss = [k for k in FIVE if k not in doc]
        print(f"GET  {act:12s} http={code} job={jid} 缺={miss or '无'} "
              f"status={doc.get('status')} exit={doc.get('exit_code')}")
        if code != 200 or miss:
            ok_all = False

    print("\n== 单飞锁：同一 action 连发两次 POST ==")
    first = next(iter(posted)) if posted else "c/mode"
    c1, d1 = req(a.port, f"/api/job/{first}", "POST", {})
    c2, d2 = req(a.port, f"/api/job/{first}", "POST", {})
    print(f"第一次 http={c1} job_id={d1.get('job_id')} status={d1.get('status')}")
    print(f"第二次 http={c2} error_code={d2.get('error_code')} job_id={d2.get('job_id')}")
    if c2 != 409:
        # 第一个作业可能已经跑完（很快），此时第二次是合法的 200；补一个长作业再试
        c3, d3 = req(a.port, "/api/job/a/run", "POST", {})
        c4, d4 = req(a.port, "/api/job/a/run", "POST", {})
        print(f"控制组长作业 http={c3} job_id={d3.get('job_id')}")
        print(f"控制组第二次 http={c4} error_code={d4.get('error_code')}")
        if c4 != 409:
            ok_all = False

    print("\n== 非法入参必须 4xx ==")
    c5, d5 = req(a.port, "/api/job/z/unknown", "POST", {})
    print(f"非法 action http={c5} error_code={d5.get('error_code')}")
    c6, d6 = req(a.port, "/api/job/a/task?date=2999-01-01", "POST", {})
    print(f"未来日期   http={c6} error_code={d6.get('error_code')}")
    c7, d7 = req(a.port, "/api/job/a/task?date=2026-13-40", "POST", {})
    print(f"非法日期   http={c7} error_code={d7.get('error_code')}")
    for c in (c5, c6, c7):
        if not (400 <= c < 500):
            ok_all = False

    print("\nRESULT:", "PASS" if ok_all else "FAIL")
    return 0 if ok_all else 1


if __name__ == "__main__":
    raise SystemExit(main())
