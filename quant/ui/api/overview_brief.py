"""总览研判：当日快照 → dsh `brief` 技能 → 总览页卡片。

## 这条链此前断在哪

`dsh-plugin/njquant-board/skills.json` 里早有 `brief` 技能（label「总览研判」，
extraSystem「语气偏向风控优先：先说风险，再说机会」），`state/context_brief.md`
也存在 —— 但那是**人工写的项目状态简报**，不是当日行情研判；而且全项目没有任何
代码把「当日快照」喂给 brief，也没有代码把 brief 的产出读回来看板。

所以三个环节全缺：**取快照 / 发请求 / 读结果**。本模块补齐这三个。

## 为什么复用 ask.py 的文件工单协议，而不自己开一套

`ui/api/ask.py` 已经把「看板 → dsh」做成磁盘单向三态协议（`<id>.json` 看板写、
`<id>.answer.json` dsh 写），并验证过可用。dsh 没有对外 HTTP 入口，磁盘是唯一
不需要 dsh 配合的接口。研判只是「带 skill=brief 的工单」，没有理由另造一套。

> 换句话说：本模块是 ask 协议的**特化调用方**，不是第二套通道。

## 三段

1. `snapshot(as_of)` —— 从 `overview_today.build_real()` 抽精华，带 sha256。
   缺字段不抛，记进 `missing`，让研判知道「哪些数据没有」。
2. `request(as_of)` —— 写工单（幂等：当日已有 pending/done 就复用，不重复建）。
3. `result(as_of)` —— 读 dsh 回写的答案；没有则 `status=absent`，卡片显式提示待生成。

## 明确不做的事

- **不自己调模型**。看板进程里没有模型凭据，也不该有；研判必须经 dsh。
- **不在拿不到答案时编一段话**。`absent` 就显示 absent。

## 用法

```python
from api import overview_brief as ob
data = ob.attach(overview_data)          # 挂到 /api/overview 的 analysis 字段
ob.request(as_of="2026-11-18")           # 生成工单（幂等）
ob.result(as_of="2026-11-18")            # 读结论
```
"""

from __future__ import annotations

import hashlib
import json
import re
from datetime import datetime
from pathlib import Path
from typing import Any, Dict, List, Optional

try:  # 包内导入（服务进程）
    from api import ask as ask_api
except ImportError:  # 直接跑脚本时的兜底
    import ask as ask_api  # type: ignore

PROJ = Path(__file__).resolve().parents[2]
ASK_DIR = PROJ / "state" / "ask"
CACHE_DIR = PROJ / "state" / "brief"

SKILL = "brief"

#: 研判输出的硬性结构。dsh 若给不出这个结构，卡片降级为原文展示（不猜）。
WANT_FIELDS = ("verdict", "risks", "chances", "actions", "confidence", "missing_data")


# ────────────────────────── 快照 ──────────────────────────


def _dig(d: Any, *keys, default=None):
    """安全取嵌套字段。任何一层缺失都返回 default，不抛。"""
    cur = d
    for k in keys:
        if isinstance(cur, dict) and k in cur:
            cur = cur[k]
        elif isinstance(cur, list) and isinstance(k, int) and -len(cur) <= k < len(cur):
            cur = cur[k]
        else:
            return default
    return cur


def snapshot(as_of: Optional[str] = None) -> Dict[str, Any]:
    """把当日看板数据压成一份研判用的快照。缺什么记进 `missing`，不编。"""
    try:
        from api import overview_today as ot
    except ImportError:
        import overview_today as ot  # type: ignore

    raw = ot.build_real(as_of) if as_of else ot.build_real()
    missing: List[str] = []

    def take(label: str, value: Any) -> Any:
        if value is None or value == "" or value == [] or value == {}:
            missing.append(label)
            return None
        return value

    snap: Dict[str, Any] = {
        "as_of": take("as_of", raw.get("as_of") or raw.get("today")),
        "snapshot_at": datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
        "pnl": take("pnl", raw.get("pnl")),
        "strategy": take("strategy", raw.get("strategy")),
        "market": take("market", raw.get("market")),
        "events": take("events", raw.get("events")),
        "flow": take("flow", raw.get("flow")),
        # build_real() 不含 kpi / freshness —— 前者是前端拼的，后者由 server 层
        # 调 api.freshness 算。研判必须知道「数据滞后几天」，所以这里自己算。
        "freshness": take("freshness", _freshness()),
    }

    # 闸门/发单/告警：从 d/out 取，比 overview 的聚合更接近源头
    gate = _gate_facts(snap["as_of"])
    snap["gate"] = take("gate", gate)

    snap["missing"] = missing
    blob = json.dumps(_strip_volatile(snap), ensure_ascii=False, sort_keys=True)
    snap["snapshot_sha256"] = hashlib.sha256(blob.encode("utf-8")).hexdigest()[:16]
    return snap


def _freshness() -> Optional[Dict[str, Any]]:
    """数据新鲜度。优先用 api.freshness 的真实现，取不到返回 None（记进 missing）。"""
    try:
        try:
            from api import freshness as fresh
        except ImportError:
            import freshness as fresh  # type: ignore
        out = fresh.build()
        return out if isinstance(out, dict) else None
    except Exception:
        return None


def _strip_volatile(snap: Dict[str, Any]) -> Dict[str, Any]:
    """算 sha 时剔除时间戳类字段，否则同一份数据每次 sha 都不同，缓存永远失效。"""
    out = {k: v for k, v in snap.items() if k not in ("snapshot_at", "snapshot_sha256", "missing")}
    return out


def _gate_facts(as_of: Optional[str]) -> Optional[Dict[str, Any]]:
    """从 d/out 读当日闸门事实：池子规模、停牌剔除、双源校验、发单数、告警数。

    ⚠ `orders_<date>.csv` 是**全池清单**（436 行），不是发单清单。
    真实发单数要数 `emitted == True` 的行（2026-11-18 实测：True 5 / False 431）。
    CSV 带 UTF-8 BOM，必须用 `utf-8-sig` 读，否则第一列名变成 `\\ufeffdate`。
    """
    if not as_of:
        return None
    key = str(as_of).replace("-", "")
    alert_p = PROJ / "d" / "out" / f"alerts_{key}.json"
    order_p = PROJ / "d" / "out" / f"orders_{key}.csv"
    if not alert_p.exists():
        return None
    try:
        a = json.loads(alert_p.read_text(encoding="utf-8"))
    except Exception:
        return None
    cs = a.get("cross_section") or {}

    n_rows = 0
    n_emitted = 0
    emitted_known = False
    if order_p.exists():
        try:
            import csv as _csv
            with open(order_p, "r", encoding="utf-8-sig", newline="") as f:
                for row in _csv.DictReader(f):
                    n_rows += 1
                    v = str(row.get("emitted", "")).strip().lower()
                    if v in ("true", "1", "y", "yes", "是"):
                        n_emitted += 1
                        emitted_known = True
                    elif v in ("false", "0", "n", "no", "否"):
                        emitted_known = True
        except Exception:
            pass

    return {
        "pool_size": cs.get("pool_size"),
        "suspended_removed": cs.get("suspended_removed"),
        "cross_check_status": cs.get("cross_check_status"),
        "cross_check_route": cs.get("cross_check_route"),
        "cross_check_checked": cs.get("cross_check_checked"),
        "cross_check_fields": cs.get("cross_check_fields"),
        "cross_check_dropped": cs.get("cross_check_dropped_rows"),
        "n_alerts": len(a.get("alerts") or []),
        "n_series": len(a.get("series") or []),
        # 全池行数 vs 真实发单数，两个都给，避免把 436 当成「发了 436 单」
        "orders_rows": n_rows or None,
        "n_orders": n_emitted if emitted_known else None,
        "emitted_known": emitted_known,
        "data_source": cs.get("data_source"),
    }


# ────────────────────────── 提示词 ──────────────────────────


def build_prompt(snap: Dict[str, Any]) -> str:
    """把快照变成给 `brief` 技能的请求。

    ⚠ **prompt 里不放数据**。数据走 `context.snapshot`（`ask.MAX_CONTEXT` 6000 字符，
    实测快照 5031 装得下），prompt 只放任务与约束。

    原因：`ask.MAX_QUESTION` 是 2000 字符。早先把快照整个塞进 prompt 会长到 6957，
    工单直接被 `ask.create()` 拒绝 —— 而且拒绝信息还被包成 "error"，看起来像 dsh 挂了。
    分工原则：**question 说「做什么」，context 装「依据什么」**。
    """
    missing = snap.get("missing") or []
    miss_line = ("、".join(missing)) if missing else "无"
    as_of = snap.get("as_of")

    return f"""对 {as_of} 做当日研判。快照数据在 context.snapshot（含 pnl / strategy / market / events / flow / freshness / gate）。

【数据完整性】缺失字段：{miss_line}

【硬约束】
1. 数字只许引用快照，不许估算、不许补充快照里没有的数。
2. 顺序固定：**先说风险**，再说机会。
3. 以下信号必须写进 risks，一条都不许略过：
   - freshness.lag_trading_days > 0（数据滞后）
   - gate.cross_check_status 不是 ok，或 gate.cross_check_dropped > 0
   - gate.suspended_removed > 0（有标的因停牌被剔除）
   - gate.cross_check_fields 不含 amount（成交额未对拍）
4. confidence：缺失字段非空、或数据滞后 >0 时，最高只能给 medium。
5. missing_data：复述上面缺失字段；没有就空数组。不许为了好看填 high。

【输出】只输出一个 JSON 对象，不要 markdown 代码块、不要前后解释：
{{"verdict":"≤40字结论","risks":[{{"level":"高|中|低","text":"..."}}],"chances":[{{"level":"高|中|低","text":"..."}}],"actions":["..."],"confidence":"high|medium|low","missing_data":[]}}"""


# ────────────────────────── 工单 ──────────────────────────


def _iter_tickets() -> List[Dict[str, Any]]:
    """遍历所有工单，返回 (工单, answer路径) 列表。按 mtime 倒序。"""
    if not ASK_DIR.exists():
        return []
    out = []
    for p in sorted(ASK_DIR.glob("*.json"), key=lambda x: x.stat().st_mtime, reverse=True):
        if p.name.endswith(".answer.json"):
            continue
        try:
            t = json.loads(p.read_text(encoding="utf-8"))
        except Exception:
            continue
        t["_path"] = str(p)
        out.append(t)
    return out


def _answer_of(ticket: Dict[str, Any]) -> Optional[Dict[str, Any]]:
    p = Path(ticket["_path"]).with_suffix(".answer.json")
    if not p.exists():
        return None
    try:
        a = json.loads(p.read_text(encoding="utf-8"))
    except Exception:
        return None
    a["_path"] = str(p)
    return a


def _same_day(ticket: Dict[str, Any], as_of: str) -> bool:
    ctx = ticket.get("context") or {}
    return (ticket.get("skill") == SKILL) and (str(ctx.get("as_of") or "") == str(as_of))


def request(as_of: str, force: bool = False) -> Dict[str, Any]:
    """为 `as_of` 生成（或复用）一份研判工单。

    幂等规则（避免点一次生成一堆）：
      - 当日已有 answer        → 直接返回 status=done（不再新建）
      - 当日已有 pending 工单  → 复用该 id
      - force=True             → 无视上面两条，新建一份
    """
    snapshot_data = snapshot(as_of)

    if not force:
        for t in _iter_tickets():
            if not _same_day(t, as_of):
                continue
            ans = _answer_of(t)
            if ans and ans.get("status") == "done":
                return {"ok": True, "reused": True, "status": "done",
                        "ticket_id": t.get("id"), "as_of": as_of,
                        "note": "当日研判已存在，未重复生成"}
            if t.get("status") == "pending":
                return {"ok": True, "reused": True, "status": "pending",
                        "ticket_id": t.get("id"), "as_of": as_of,
                        "note": "当日已有待处理工单，未重复生成"}

    prompt = build_prompt(snapshot_data)
    context = {
        "as_of": as_of,
        "snapshot_sha256": snapshot_data.get("snapshot_sha256"),
        "source": "overview_brief",
        "want_format": list(WANT_FIELDS),
        "snapshot": _strip_volatile(snapshot_data),
    }
    try:
        ticket = ask_api.create(question=prompt, context=context, skill=SKILL)
    except Exception as exc:
        return {"ok": False, "status": "error", "as_of": as_of,
                "error": f"{type(exc).__name__}: {exc}"}
    return {"ok": True, "reused": False, "status": "pending",
            "ticket_id": ticket.get("id"), "as_of": as_of,
            "snapshot_missing": snapshot_data.get("missing") or [],
            "note": "工单已写入 state/ask/，等 dsh 消费"}


_JSON_BLOCK = re.compile(r"\{[\s\S]*\}", re.M)


def _parse_answer(text: str) -> Optional[Dict[str, Any]]:
    """尽量从 dsh 的回答里抠出 JSON。抠不出返回 None（卡片降级为原文）。"""
    if not text:
        return None
    t = text.strip()
    # 去掉 ```json ``` 围栏
    t = re.sub(r"^```(?:json)?\s*", "", t)
    t = re.sub(r"\s*```$", "", t)
    for cand in (t, *_JSON_BLOCK.findall(t)):
        try:
            obj = json.loads(cand)
        except Exception:
            continue
        if isinstance(obj, dict) and ("verdict" in obj or "risks" in obj):
            return obj
    return None


def result(as_of: str) -> Dict[str, Any]:
    """读当日研判结论。没有就返回 status=absent，不编造。"""
    best: Optional[Dict[str, Any]] = None
    for t in _iter_tickets():
        if not _same_day(t, as_of):
            continue
        ans = _answer_of(t)
        if not ans:
            continue
        if ans.get("status") != "done":
            best = best or {"status": "failed", "ticket_id": t.get("id"),
                            "error": ans.get("error") or "dsh 处理失败"}
            continue
        text = ans.get("answer") or ""
        parsed = _parse_answer(text)
        out: Dict[str, Any] = {
            "status": "done",
            "ticket_id": t.get("id"),
            "as_of": as_of,
            "finished_at": ans.get("finished_at"),
            "model": ans.get("model") or t.get("model") or "",
            "structured": parsed is not None,
            "analysis": parsed,
            "raw": text if parsed is None else None,
            "snapshot_sha256": (t.get("context") or {}).get("snapshot_sha256"),
            "want_format": (t.get("context") or {}).get("want_format"),
        }
        # 校验：结构化输出缺字段时显式标出，不静默当成完整
        if parsed:
            lack = [f for f in WANT_FIELDS if f not in parsed]
            out["missing_fields"] = lack
        return out

    # 没有 done 的，看有没有 pending
    for t in _iter_tickets():
        if _same_day(t, as_of) and t.get("status") == "pending":
            return {"status": "pending", "ticket_id": t.get("id"), "as_of": as_of,
                    "note": "工单已提交，等待 dsh 消费（需 dsh 在运行）"}
    if best:
        return best
    return {"status": "absent", "as_of": as_of,
            "note": "当日尚未生成研判。点「生成研判」会把快照写成工单交给 dsh。"}


def attach(data: Optional[Dict[str, Any]], as_of: Optional[str] = None,
           auto: bool = False) -> Dict[str, Any]:
    """挂到 /api/overview 的 `analysis` 字段。

    `auto=True` 时若当日无结论且无工单，则自动生成一份工单（供定时任务用）。
    默认 auto=False：不在用户没点的时候偷偷往 state/ask/ 里塞东西。

    ⚠ 定位日期必须优先用 `today.as_of`（`overview_today` 挂上的真实结构），
    不能用顶层 `as_of` —— `/api/overview` 走 stub 兜底时，顶层 as_of 是 stub 里
    写死的旧日期（实测 2026-11-16），而真实数据在 `today` 里（2026-11-18）。
    取错层会让研判卡去查一个根本没有数据的日期，然后如实显示「未生成」，
    看起来像功能没做。
    """
    out = dict(data or {})

    def _str(v):
        return v if isinstance(v, str) and v.strip() else None

    day = (as_of or _str((out.get("today") or {}).get("as_of") if isinstance(out.get("today"), dict) else None)
           or _str(out.get("as_of")) or _str(out.get("today")))
    if not day:
        out["analysis"] = {"status": "absent", "note": "拿不到 as_of，无法定位研判"}
        return out
    a = result(day)
    if auto and a.get("status") == "absent":
        req = request(day)
        if req.get("ok"):
            a = {"status": "pending", "ticket_id": req.get("ticket_id"),
                 "as_of": day, "note": "已自动生成工单，等待 dsh 消费"}
    out["analysis"] = a
    return out


def history(limit: int = 10) -> List[Dict[str, Any]]:
    """最近若干条研判（按 as_of 倒序），用于「历史研判」列表。"""
    seen: Dict[str, Dict[str, Any]] = {}
    for t in _iter_tickets():
        if t.get("skill") != SKILL:
            continue
        day = str((t.get("context") or {}).get("as_of") or "")
        if not day or day in seen:
            continue
        seen[day] = result(day)
    return [seen[k] for k in sorted(seen, reverse=True)][:limit]


# ────────────────────────── HTTP 适配 ──────────────────────────


def handle_get(params: Optional[Dict[str, Any]] = None) -> Dict[str, Any]:
    """GET /api/overview/analysis?as_of=YYYY-MM-DD

    不带 as_of 时返回当日（按权威日历的应收日），并附上历史列表。
    """
    p = params or {}
    day = (p.get("as_of") or "").strip()
    if not day:
        try:
            from api import freshness as fresh
        except ImportError:
            import freshness as fresh  # type: ignore
        try:
            day = str(fresh.build().get("last_trade_date") or "")
        except Exception:
            day = ""
    if not day:
        return {"status": "absent", "note": "无法确定 as_of，请显式传 ?as_of=", "history": []}
    out = result(day)
    out["history"] = history(10)
    return out


def handle_request(params: Optional[Dict[str, Any]] = None,
                   payload: Optional[Dict[str, Any]] = None) -> Dict[str, Any]:
    """POST /api/overview/analysis/request  {"as_of": "...", "force": false}

    生成工单交给 dsh 的 `brief` 技能。幂等：当日已有结论或待处理工单时不重复建。
    """
    p = payload or {}
    q = params or {}
    day = str(p.get("as_of") or q.get("as_of") or "").strip()
    if not day:
        return {"ok": False, "error": "缺少 as_of"}
    return request(day, force=bool(p.get("force")))


def selftest(verbose: bool = True) -> tuple:
    """自检。不联网、不依赖 dsh 在线。"""
    passed = failed = 0

    def chk(name, cond, detail=""):
        nonlocal passed, failed
        if cond:
            passed += 1
            verbose and print(f"  PASS {name}" + (f"  [{detail}]" if detail else ""))
        else:
            failed += 1
            verbose and print(f"  FAIL {name}" + (f"  [{detail}]" if detail else ""))

    # 1. 快照能取（真实数据，非空）
    snap = snapshot()
    chk("快照能取到", isinstance(snap, dict) and bool(snap.get("as_of")), str(snap.get("as_of")))
    chk("快照有 sha256", bool(snap.get("snapshot_sha256")), str(snap.get("snapshot_sha256")))
    chk("快照记录缺失清单", "missing" in snap, f"{len(snap.get('missing') or [])} 项缺失")

    # 2. sha 稳定：同一份数据两次算应一致
    s1 = snapshot()
    s2 = snapshot()
    chk("sha 对同数据稳定", s1["snapshot_sha256"] == s2["snapshot_sha256"],
        f"{s1['snapshot_sha256']} vs {s2['snapshot_sha256']}")

    # 3. prompt 含关键约束
    p = build_prompt(snap)
    chk("prompt 含数据完整性段", "数据完整性" in p)
    chk("prompt 要求风险优先", "先说风险" in p)
    chk("prompt 禁止编造", "不许" in p)
    chk("prompt 规定输出字段", all(f in p for f in ("verdict", "risks", "confidence", "missing_data")))

    # 3b. 硬闸门：工单字段长度上限。2026-11-19 踩过 —— 快照塞进 prompt 后 6957 字符，
    #     被 ask.create 拒绝，错误还被包成 "error"，看起来像 dsh 挂了。
    chk("prompt ≤ ask.MAX_QUESTION", len(p) <= ask_api.MAX_QUESTION,
        f"{len(p)}/{ask_api.MAX_QUESTION}")
    ctx_json = json.dumps({"as_of": snap.get("as_of"), "snapshot": _strip_volatile(snap)},
                          ensure_ascii=False)
    chk("context ≤ ask.MAX_CONTEXT", len(ctx_json) <= ask_api.MAX_CONTEXT,
        f"{len(ctx_json)}/{ask_api.MAX_CONTEXT}")

    # 4. JSON 解析容错
    chk("解析裸 JSON", _parse_answer('{"verdict":"a","risks":[]}') is not None)
    chk("解析 ```json 围栏",
        _parse_answer('```json\n{"verdict":"a","risks":[{"level":"高","text":"x"}]}\n```') is not None)
    chk("解析带前后废话", _parse_answer('好，结论如下：\n{"verdict":"a"}\n以上。') is not None)
    chk("非法输入返回 None", _parse_answer("今天天气不错") is None)
    chk("空输入返回 None", _parse_answer("") is None)

    # 5. 无结论时如实返回 absent（不许编）
    r = result("1900-01-01")
    chk("无数据日返回 absent", r.get("status") in ("absent", "pending"), str(r.get("status")))
    chk("absent 时无伪造 analysis", r.get("analysis") is None if r.get("status") == "absent" else True)

    # 6. attach 的日期定位优先级：today.as_of 必须压过顶层 as_of
    #    2026-11-19 踩过 —— /api/overview 走 stub 时顶层 as_of 是写死的旧日期，
    #    取错层会让研判卡查一个没数据的日期，显示「未生成」，像功能没做。
    fake = {"as_of": "1900-01-01", "today": {"as_of": "1900-01-02"}}
    got = attach(fake).get("analysis") or {}
    chk("attach 优先 today.as_of", str(got.get("as_of")) == "1900-01-02",
        f"取到 {got.get('as_of')}（应为 1900-01-02）")
    chk("attach 不因日期错位抛异常", isinstance(got, dict) and bool(got.get("status")),
        str(got.get("status")))

    return passed, failed


if __name__ == "__main__":
    import argparse

    ap = argparse.ArgumentParser(description="总览研判：快照 → dsh brief → 卡片")
    ap.add_argument("--snapshot", action="store_true", help="打印当日快照")
    ap.add_argument("--prompt", action="store_true", help="打印将发给 dsh 的 prompt")
    ap.add_argument("--request", metavar="AS_OF", help="为某日生成工单")
    ap.add_argument("--result", metavar="AS_OF", help="读某日结论")
    ap.add_argument("--selftest", action="store_true")
    args = ap.parse_args()

    if args.snapshot:
        print(json.dumps(snapshot(), ensure_ascii=False, indent=1))
    if args.prompt:
        print(build_prompt(snapshot()))
    if args.request:
        print(json.dumps(request(args.request), ensure_ascii=False, indent=1))
    if args.result:
        print(json.dumps(result(args.result), ensure_ascii=False, indent=1))
    if args.selftest:
        print("== overview_brief 自检 ==")
        p, f = selftest()
        print(f"== {p} PASS / {f} FAIL ==")
        raise SystemExit(0 if f == 0 else 1)
