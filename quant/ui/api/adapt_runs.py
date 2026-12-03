# -*- coding: utf-8 -*-
"""运行记录与测试集守卫：`GET /api/runs`。

为什么要有这个文件
------------------
2026-11-20 用户提出：「我需要每次运行和运行到哪一步都可以在看板上看出来」。
核查后现状是三个缺口：

1. `state/pipeline/<as_of>.json` 每步结束都原子写（执行前先落 `running`），
   但只有**最新一份**被 `/api/overview` 读走 —— 能看到「今天跑到第几步」，
   看不到「上一次跑成什么样」，也没有任何历史列表。
2. `accept/check.py` 的结果落在 `accept/_last_check.json`，只有
   `/api/admin/inspect` 读它，且只给文件存在性 + 分组计数，
   **C 组逐条（C1–C5）没有出口** → C1 的访问日志一旦被写，页面不会有任何变化。
3. `data/_test/_LOCK.json` 与 `_access_log.jsonl` 除了 `scripts/audit/check_c_group.py`
   没有任何 UI 消费方 → 「测试集被读过」要等下次跑完 accept 才间接可见。

本文件把这三样拼成一个只读接口。全部直读磁盘，不新增计算、不缓存、不猜。

数据来源
--------
| 键 | 来源 | 口径 |
|---|---|---|
| `runs[]` | `state/pipeline/*.json`（排除 `.acceptD.json`），按日期倒序取最近 10 | 每份的九步状态 / 耗时 / 错误 |
| `accept` | `accept/_last_check.json` | A–F 分组计数 + **C 组 C1–C5 逐条** |
| `guard` | `data/_test/_LOCK.json` + `_access_log.jsonl` | 锁状态 / 开锁次数 / 访问日志条数 |

读不到的一律 `None` 并写进 `missing_blocks` + `missing_reason`，**不填 0 冒充**。
"""
from __future__ import annotations

import json
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

QUANT = Path(__file__).resolve().parents[2]
PIPE_DIR = QUANT / "state" / "pipeline"
ACCEPT = QUANT / "accept" / "_last_check.json"   # 仅在 resolve 失败时兜底显示


def _resolve_accept():
    """最新的一份验收结果。见 accept/lastcheck.py：本机不允许覆盖已有文件，
    标准名可能被拒写而落到 _last_check_<时间戳>.json，只认标准名会读到旧数据。"""
    try:
        from accept.lastcheck import resolve as _r
    except ImportError:
        import sys as _sys
        if str(QUANT) not in _sys.path:
            _sys.path.insert(0, str(QUANT))
        from accept.lastcheck import resolve as _r
    return _r()
TEST_DIR = QUANT / "data" / "_test"
LOCK = TEST_DIR / "_LOCK.json"
ACCESS_LOG = TEST_DIR / "_access_log.jsonl"

MAX_RUNS = 10

_LABEL = {"ok": "完成", "fail": "失败", "error": "失败", "skipped": "跳过",
          "running": "进行中", "pending": "待跑"}


# ------------------------------------------------------------------ 运行记录
def _one_run(p: Path) -> Optional[Dict[str, Any]]:
    """一份 state/pipeline/<as_of>.json → 一行运行摘要（含逐步骤）。"""
    try:
        d = json.loads(p.read_text(encoding="utf-8"))
    except Exception:                                    # noqa: BLE001
        return None
    steps = d.get("steps") or []
    rows: List[Dict[str, Any]] = []
    for i, s in enumerate(steps, 1):
        st = str(s.get("status") or "")
        ms = s.get("duration_ms")
        rows.append({
            "stage": "S{0}".format(i),
            "key": str(s.get("key") or ""),
            "name": str(s.get("name") or s.get("key") or ""),
            "status": st,
            "status_label": _LABEL.get(st, st or "未知"),
            "duration_s": round(float(ms) / 1000.0, 1) if ms is not None else None,
            "rows": s.get("rows"),
            "error": (str(s["error"])[:160] if s.get("error") else None),
        })

    ok = sum(1 for r in rows if r["status"] == "ok")
    bad = [r for r in rows if r["status"] in ("fail", "error")]
    cur = next((r for r in rows if r["status"] == "running"), None)
    nxt = next((r for r in rows if r["status"] in ("", "pending")), None)

    if cur is not None:
        progress = "进行中：{0} {1}".format(cur["stage"], cur["name"])
    elif bad:
        progress = "停在 {0} {1}（{2}）".format(bad[0]["stage"], bad[0]["name"],
                                              bad[0]["status_label"])
    elif rows and ok == len(rows):
        progress = "九步全部完成（{0}/{0}）".format(ok)
    elif rows:
        progress = "已完成 {0}/{1}，下一步 {2}".format(
            ok, len(rows), nxt["stage"] if nxt else "—")
    else:
        progress = "无步骤记录"

    return {
        "as_of": str(d.get("as_of") or p.stem),
        "updated_at": str(d.get("updated_at") or ""),
        "steps_total": len(rows),
        "ok": ok,
        "bad": len(bad),
        "progress": progress,
        "tone": "bad" if bad else ("warn" if cur else "ok"),
        "steps": rows,
        "source": str(p.relative_to(QUANT)),
    }


def _runs() -> Tuple[List[Dict[str, Any]], Optional[str]]:
    if not PIPE_DIR.is_dir():
        return [], "state/pipeline 目录不存在（九步还没跑过）"
    # `_` 开头 = 台账/登记文件（_integrity.json 是 HR-56 的历史缺口登记，不是一次运行）。
    # 不排除的话它会被当成 as_of=_integrity、steps=0 的一条假运行，把
    # endpoints_selftest「每份运行都有逐步骤状态」打成红。
    files = sorted((f for f in PIPE_DIR.glob("*.json")
                    if not f.name.endswith(".acceptD.json")
                    and not f.name.startswith("_")), reverse=True)
    if not files:
        return [], "state/pipeline 里没有状态文件（九步还没跑过）"
    out: List[Dict[str, Any]] = []
    for f in files[:MAX_RUNS]:
        one = _one_run(f)
        if one is not None:
            out.append(one)
    if not out:
        return [], "state/pipeline 里的状态文件都不可解析"
    return out, None


# ------------------------------------------------------------------ 验收
def _accept() -> Tuple[Optional[Dict[str, Any]], Optional[str]]:
    path, note = _resolve_accept()
    if path is None:
        return None, note + "（先跑 accept/check.py --all）"
    try:
        d = json.loads(path.read_text(encoding="utf-8"))
    except Exception as exc:                             # noqa: BLE001
        return None, "{0} 不可解析：{1}".format(note, exc)
    res = d.get("results") or []
    # C 组逐条：这是 C1 触发后唯一能看见变化的地方，必须给全（不只给计数）
    # 按 C1..C5 排序：C3 是本地重算的，写在 results 末尾，不排会显示成 C1/C2/C4/C5/C3
    c_group = sorted([{"id": r.get("id"), "status": r.get("status"),
                       "evidence": r.get("evidence")}
                      for r in res if r.get("group") == "C"],
                     key=lambda x: str(x.get("id")))
    tail = [{"id": r.get("id"), "group": r.get("group"), "status": r.get("status"),
             "evidence": r.get("evidence")}
            for r in res if r.get("status") in ("WARN", "FAIL", "BLOCKED")]
    return {
        "generated_at": d.get("generated_at"),
        "summary": d.get("summary") or {},
        "c_group": c_group,
        "not_pass": tail,
        "not_pass_count": len(tail),
        "source": "accept/{0}".format(path.name),
        "source_note": note,
    }, None


# ------------------------------------------------------------------ 测试集守卫
def _guard() -> Tuple[Optional[Dict[str, Any]], Optional[str]]:
    if not LOCK.exists():
        return {"locked": None, "verdict": "无 _LOCK.json：测试集无任何读保护（C4 会 FAIL）",
                "tone": "bad", "access_log_lines": None,
                "source": "data/_test/_LOCK.json（缺失）"}, None
    try:
        d = json.loads(LOCK.read_text(encoding="utf-8"))
    except Exception as exc:                             # noqa: BLE001
        return None, "_LOCK.json 不可解析：{0}".format(exc)

    lines: Optional[int] = None
    if ACCESS_LOG.exists():
        try:
            lines = sum(1 for x in ACCESS_LOG.read_text(encoding="utf-8").splitlines() if x.strip())
        except Exception:                                # noqa: BLE001
            lines = None

    # 判定口径与 C1 一致：有日志且有条目 = 读过；没日志文件但有锁 = 从未读过。
    if lines is None:
        verdict, tone = "无访问日志文件 = 从未被读取（C1 口径）", "ok"
    elif lines == 0:
        verdict, tone = "访问日志存在但 0 条 = 从未被读取", "ok"
    else:
        verdict = "⚠ 测试集被读取过 {0} 次 —— 按 P-Z §3.3 整套结论标记「不可信」".format(lines)
        tone = "bad"

    return {
        "locked": d.get("locked"),
        "max_unlock": d.get("max_unlock"),
        "unlock_count": d.get("unlock_count"),
        "history_count": len(d.get("history") or []),
        "access_log_lines": lines,
        "verdict": verdict,
        "tone": tone,
        "source": "data/_test/_LOCK.json",
    }, None


# ------------------------------------------------------------------ 入口
def adapt_runs(params: Optional[Dict[str, Any]] = None) -> Dict[str, Any]:
    runs, runs_err = _runs()
    acc, acc_err = _accept()
    guard, guard_err = _guard()

    missing: List[str] = []
    reason: Dict[str, str] = {}
    for name, err in (("runs", runs_err), ("accept", acc_err), ("guard", guard_err)):
        if err:
            missing.append(name)
            reason[name] = err

    got = sum(1 for x in (runs, acc, guard) if x)
    source = "real" if not missing else ("partial" if got else "empty")
    return {
        "_source": source,
        "_adapter": "state/pipeline/*.json + accept/_last_check.json + data/_test/_LOCK.json",
        "runs": runs,
        "accept": acc,
        "guard": guard,
        "missing_blocks": missing,
        "missing_reason": reason,
    }
