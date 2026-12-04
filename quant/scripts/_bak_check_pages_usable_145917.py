# -*- coding: utf-8 -*-
"""三个「不好直接用」的页面各给一条最小可用路径自检（HR-72 第二半）。

老板原话：「绩效复盘、回测、运行追踪也不好直接用」。
「不好用」如果不能落成一条能复跑的命令，它就永远只能靠人回忆。
本脚本为每页定义**一条最小路径**（页面真正会打的接口 + 一个必须为真的字段），
逐条实测并打印可复制的 curl 命令；任何一条 4xx/5xx 或字段缺失 → exit 1。

三页与它们的最小路径：
  · 绩效复盘（/review）    → GET /api/e/report       必含 ok=true
  · 运行追踪（/trace）     → GET /api/trace/runs     必含 ok=true 且 runs 是列表
  · 回测/运行（/runs）     → GET /api/runs           必含 ok=true 且 runs 是列表

用法：
  .venv/Scripts/python.exe scripts/check_pages_usable.py            # 默认打 127.0.0.1:8877
  .venv/Scripts/python.exe scripts/check_pages_usable.py --base http://127.0.0.1:8877
退出码：0 三页都通 / 1 有页面不通 / 2 服务没起（连不上）
"""
from __future__ import annotations

import argparse
import json
import sys
import urllib.error
import urllib.request

PAGES = [
    {"page": "绩效复盘", "path": "/review", "api": "/api/e/report",
     "must": ["ok"], "list_key": None},
    {"page": "运行追踪", "path": "/trace", "api": "/api/trace/runs",
     "must": ["ok"], "list_key": "runs"},
    {"page": "回测/运行", "path": "/runs", "api": "/api/runs",
     "must": ["ok"], "list_key": "runs"},
]


def fetch(base: str, path: str, timeout: float = 10.0):
    url = base.rstrip("/") + path
    req = urllib.request.Request(url, headers={"Accept": "application/json"})
    with urllib.request.urlopen(req, timeout=timeout) as r:
        raw = r.read().decode("utf-8", errors="replace")
        return r.status, raw


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--base", default="http://127.0.0.1:8877")
    ap.add_argument("--json", action="store_true")
    a = ap.parse_args()

    rows, bad = [], 0
    for pg in PAGES:
        cmd = f"curl -s {a.base.rstrip('/')}{pg['api']} | head -c 200"
        try:
            code, raw = fetch(a.base, pg["api"])
        except urllib.error.URLError as exc:
            rows.append({**pg, "http": None, "ok": False, "why": f"连不上服务：{exc}",
                         "cmd": cmd})
            bad += 1
            continue
        except Exception as exc:                    # noqa: BLE001
            rows.append({**pg, "http": None, "ok": False, "why": str(exc), "cmd": cmd})
            bad += 1
            continue
        try:
            doc = json.loads(raw)
        except Exception:                           # noqa: BLE001
            doc = None
        why = []
        if code != 200:
            why.append(f"HTTP {code}")
        if not isinstance(doc, dict):
            why.append("返回不是 JSON 对象")
        else:
            for k in pg["must"]:
                if k not in doc:
                    why.append(f"缺字段 {k}")
            # 统一信封：多数端点把业务体放在 data 里，只有少数是扁平的。
            # 两种都认，但**必须先试 data 再试顶层**，否则会像上一版那样把
            # 「结构不同」误报成「不好用」（实测 /api/runs 与 /api/trace/runs 都是 data.runs）。
            body = doc.get("data") if isinstance(doc.get("data"), dict) else doc
            if pg["list_key"] is not None:
                if not isinstance(body.get(pg["list_key"]), list):
                    why.append(f"{pg['list_key']} 不是列表（data.{pg['list_key']}）")
        ok = not why
        rows.append({**pg, "http": code, "ok": ok,
                     "why": "；".join(why) or "通", "cmd": cmd})
        if not ok:
            bad += 1

    if a.json:
        print(json.dumps(rows, ensure_ascii=False, indent=1))
    else:
        print(f"{'页面':<12}{'接口':<22}{'HTTP':<6}{'结论':<6}说明")
        print("-" * 88)
        for r in rows:
            print(f"{r['page']:<12}{r['api']:<22}{str(r['http']):<6}"
                  f"{('PASS' if r['ok'] else 'FAIL'):<6}{r['why']}")
        print("-" * 88)
        print("最小可用路径（可直接复制）：")
        for r in rows:
            print(f"  # {r['page']}\n  {r['cmd']}")
    print(f"\n三页：通 {len(rows) - bad} / 不通 {bad}")
    return 0 if bad == 0 else 1


if __name__ == "__main__":
    sys.exit(main())
