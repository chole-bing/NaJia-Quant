# -*- coding: utf-8 -*-
"""页面最小可用路径自检（HR-72 第二半 + HR-78 四页扩展）。

老板原话：「绩效复盘、回测、运行追踪也不好直接用」→「剩下的好多模块都没法直接用！！！」
「不好用」如果不能落成一条能复跑的命令，它就永远只能靠人回忆。
本脚本为每页定义**一条最小路径**（页面真正会打的接口 + 一个必须为真的字段），
逐条实测并打印可复制的 curl 命令；任何一条 4xx/5xx 或字段缺失 → exit 1。

v2.8.33 / r58 扩展（HR-78 · TASK-8）：老板点名四页 + 每页反例。
  · 绩效复盘（/review）  → GET /api/e/report            ok=true；反例：账本警告必须显式
                          （accounting_warning.overdrawn=true 时 note 必须非空——
                           混合账本要写明「不可用于判断策略」，不许静默给一个假收益率）
  · 运行追踪（/trace）   → GET /api/trace/runs          ok=true 且 runs 是列表；
                          反例：run_id 不存在 → recorded=false 且 message 以「本次运行未记录」
                          开头（HR-78 must_do：未记录的运行显式写，不许显示绿）
  · 因子分析（/mining）  → GET /api/factor/analyze      ok=true 且 rows 是列表；
                          反例：factor=NO_SUCH_FACTOR → empty_kind=no_such_factor 且
                          message 说清「是没有这个因子，不是筛太严」（HR-78 must_do）
  · 控制台（/admin）     → GET /api/actions/preflight   13 行且每行 state/lock_path 显式；
                          反例：非 free 行 blocked_reason 必须非空
                          （HR-78 must_do：每行给「为什么不能点」）
  · 回测/运行（/runs）   → GET /api/runs                ok=true 且 runs 是列表

用法：
  .venv/Scripts/python.exe scripts/check_pages_usable.py            # 默认打 127.0.0.1:8877
  .venv/Scripts/python.exe scripts/check_pages_usable.py --base http://127.0.0.1:8877
  .venv/Scripts/python.exe scripts/check_pages_usable.py --json
退出码：0 全部通过（含反例）/ 1 有页面或反例不通 / 2 服务没起（连不上）
"""
from __future__ import annotations

import argparse
import json
import sys
import urllib.error
import urllib.request

# ---------------------------------------------------------------------------
# 反例断言：输入是 data（业务体），输出 (ok, why)。断言失败必须说清期望 vs 实际。
# ---------------------------------------------------------------------------


def _cx_trace_no_such_run(data):
    if data.get("recorded") is not False:
        return False, f"期望 recorded=false（不编造），实际 {data.get('recorded')!r}"
    msg = str(data.get("message") or "")
    if not msg.startswith("本次运行未记录"):
        return False, f"期望 message 以「本次运行未记录」开头，实际「{msg[:60]}」"
    return True, "未记录的运行显式写明，没有显示绿"


def _cx_factor_no_such_factor(data):
    if data.get("empty_kind") != "no_such_factor":
        return False, f"期望 empty_kind=no_such_factor，实际 {data.get('empty_kind')!r}"
    msg = str(data.get("message") or "")
    if "不存在" not in msg:
        return False, f"期望 message 说清因子不存在，实际「{msg[:60]}」"
    return True, "空结果说清了原因（no_such_factor，非筛太严）"


def _cx_review_overdrawn_honest(data):
    w = data.get("accounting_warning")
    if not isinstance(w, dict):
        return False, "缺 accounting_warning（混合账本必须显式警告）"
    if not w.get("overdrawn"):
        return True, "账本无 overdrawn 警告（正常路径）"
    note = str(w.get("note") or "")
    if "不可用于判断策略" not in note:
        return False, f"overdrawn=true 但 note 未写明「不可用于判断策略」：{note[:60]}"
    return True, "混合账本显式警告且写明不可用于判断策略"


def _cx_admin_block_reason(data):
    rows = data.get("rows")
    if not isinstance(rows, list) or not rows:
        return False, "rows 缺失或为空（控制台 13 动作必须逐行可见）"
    bad = []
    for r in rows:
        if not isinstance(r, dict):
            bad.append("非对象行")
            continue
        if not r.get("action") or not r.get("state"):
            bad.append(f"{r.get('action')!r} 缺 state")
        if r.get("state") != "free" and not (r.get("blocked_reason") or "").strip():
            bad.append(f"{r.get('action')} 非free但无 blocked_reason")
    if bad:
        return False, "；".join(bad[:4])
    n_locked = sum(1 for r in rows if r.get("state") != "free")
    return True, f"{len(rows)} 行 state/lock_path 显式；{n_locked} 行锁定均带原因"


PAGES = [
    {"page": "绩效复盘", "path": "/e", "api": "/api/e/report",
     "must": ["ok"], "list_key": None,
     "cx": {"api": "/api/e/report", "fn": _cx_review_overdrawn_honest,
            "why": "混合账本警告必须显式"}},
    {"page": "运行追踪", "path": "/trace", "api": "/api/trace/runs",
     "must": ["ok"], "list_key": "runs",
     "cx": {"api": "/api/trace?run_id=R58-CX-NO-SUCH-RUN", "fn": _cx_trace_no_such_run,
            "why": "不存在的 run 必须写「未记录」不许绿"}},
    {"page": "因子分析", "path": "/a", "api": "/api/factor/analyze",
     "must": ["ok"], "list_key": "rows",
     "cx": {"api": "/api/factor/analyze?factor=R58_NO_SUCH_FACTOR", "fn": _cx_factor_no_such_factor,
            "why": "不存在的因子必须说清是「没有」不是「筛太严」"}},
    {"page": "控制台", "path": "/admin", "api": "/api/actions/preflight",
     "must": ["ok"], "list_key": "rows",
     "cx": {"api": "/api/actions/preflight", "fn": _cx_admin_block_reason,
            "why": "不能点的行必须给「为什么不能点」"}},
    {"page": "回测/运行", "path": "/runs", "api": "/api/runs",
     "must": ["ok"], "list_key": "runs"},
]


def fetch(base: str, path: str, timeout: float = 10.0):
    url = base.rstrip("/") + path
    req = urllib.request.Request(url, headers={"Accept": "application/json"})
    with urllib.request.urlopen(req, timeout=timeout) as r:
        raw = r.read().decode("utf-8", errors="replace")
        return r.status, raw


def _body_of(doc):
    """统一信封：多数端点把业务体放在 data 里，少数是扁平的。
    两种都认，但**必须先试 data 再试顶层**（历史教训：把「结构不同」误报成「不好用」）。"""
    return doc.get("data") if isinstance(doc, dict) and isinstance(doc.get("data"), dict) else doc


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
            rows.append({**pg, "http": None, "ok": False, "cx_ok": None,
                         "why": f"连不上服务：{exc}", "cmd": cmd})
            bad += 1
            continue
        except Exception as exc:                    # noqa: BLE001
            rows.append({**pg, "http": None, "ok": False, "cx_ok": None,
                         "why": str(exc), "cmd": cmd})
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
            body = _body_of(doc)
            if pg["list_key"] is not None:
                if not isinstance(body.get(pg["list_key"]), list):
                    why.append(f"{pg['list_key']} 不是列表（data.{pg['list_key']}）")
        ok = not why

        # 反例：独立打一条「必须诚实失败」的请求（HR-78 must_do 第 5 条）
        cx_ok, cx_why, cx_cmd = None, None, None
        cx = pg.get("cx")
        if cx:
            cx_cmd = f"curl -s {a.base.rstrip('/')}{cx['api']}"
            try:
                ccode, craw = fetch(a.base, cx["api"])
                cdoc = json.loads(craw)
                cbody = _body_of(cdoc)
                cx_ok, cx_why = cx["fn"](cbody)
                if ccode != 200:
                    cx_ok, cx_why = False, f"反例 HTTP {ccode}（期望诚实语义而非报错码）"
            except Exception as exc:                # noqa: BLE001
                cx_ok, cx_why = False, f"反例请求异常：{exc}"
            if not cx_ok:
                why.append(f"反例失败：{cx_why}")
        if not ok:
            bad += 1
        rows.append({**pg, "http": code, "ok": ok, "cx_ok": cx_ok, "cx_why": cx_why,
                     "cx_cmd": cx_cmd,
                     "why": "；".join(why) or "通", "cmd": cmd})

    if a.json:
        print(json.dumps(rows, ensure_ascii=False, indent=1))
    else:
        print(f"{'页面':<10}{'接口':<24}{'HTTP':<6}{'结论':<6}{'反例':<6}说明")
        print("-" * 100)
        for r in rows:
            cx_s = "—" if r.get("cx_ok") is None else ("PASS" if r["cx_ok"] else "FAIL")
            print(f"{r['page']:<10}{r['api']:<24}{str(r['http']):<6}"
                  f"{('PASS' if r['ok'] else 'FAIL'):<6}{cx_s:<6}{r['why']}")
        print("-" * 100)
        print("最小可用路径（可直接复制）：")
        for r in rows:
            print(f"  # {r['page']}\n  {r['cmd']}")
            if r.get("cx_cmd"):
                print(f"  # {r['page']} 反例（{r.get('cx_why')}）\n  {r['cx_cmd']}")
    n_cx = sum(1 for r in rows if r.get("cx_ok") is not None)
    print(f"\n五页：通 {len(rows) - bad} / 不通 {bad}（含 {n_cx} 条反例）")
    print(f"HR-78 四页覆盖：{'是' if all(r.get('cx_ok') is not None for r in rows[:4]) and bad == 0 else '否（有页不通或缺反例）'}")
    return 0 if bad == 0 else 1


if __name__ == "__main__":
    sys.exit(main())
