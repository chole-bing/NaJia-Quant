# -*- coding: utf-8 -*-
"""A 屏「挖掘任务」真产物适配：`GET /api/a/tasks`。

真源与口径
----------
任务列表 = `ledger.duckdb` 里出现过的 run（trials.run_id 分组），
外加 `runs/<RUN_ID>/params_lock_audit.json` 的锁参记录：

    used_backtests ← 该 run 的 trial 行数（**排除 is_dryrun**，dryrun 不入正式统计）
    round          ← max(round_no)
    locked_at      ← params_lock_audit.json 的 params_locked_at
    created_at     ← min(trials.created_at)
    status         ← 有任一 round 的 n_passed_all > 0 才是 official，否则 draft

为什么不用 stub 里的 T-20261116-01 那种任务号
--------------------------------------------
A 侧从没有「任务表」这个产物：`engine/` 里没有 task 概念，落盘的是 run + trial
（`runs/RUN-00x/` 与 ledger.trials）。硬编任务号会让"第 3 个任务在第几轮"永远
和账本对不上。这里按账本原样列 run，宁可比页面文案朴素。

budget.total 给 None 而不是 300：真实产物里没有"本轮预算 300 次回测"这个字段
（300 只在 stubs 里出现过），presenter 会把 None 显示成「暂无」。
"""
from __future__ import annotations

import json
from datetime import datetime
from pathlib import Path
from typing import Any, Dict, List, Optional

QUANT = Path(__file__).resolve().parents[2]
LEDGER = QUANT / "ledger.duckdb"
RUNS = QUANT / "runs"

_ROLE_LABEL = {"formal": "正式统计", "repro-verification": "复现校验", "explore": "探索期"}


def _read_json(path: Path) -> Optional[Dict[str, Any]]:
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except Exception:
        return None
    return data if isinstance(data, dict) else None


def _iso(v: Any) -> Optional[str]:
    if v is None:
        return None
    if isinstance(v, datetime):
        return v.strftime("%Y-%m-%d %H:%M:%S")
    return str(v).replace("T", " ")[:19]


def _from_ledger() -> Optional[Dict[str, Dict[str, Any]]]:
    if not LEDGER.is_file():
        return None
    try:
        import duckdb
    except ImportError:
        return None
    try:
        con = duckdb.connect(str(LEDGER), read_only=True)
        try:
            rows = con.execute(
                "select run_id, count(*) as n, count(*) filter (where is_dryrun) as n_dry, "
                "max(round_no) as max_round, min(created_at) as first_at "
                "from trials group by run_id order by run_id").fetchall()
        finally:
            con.close()
    except Exception:
        return None
    out: Dict[str, Dict[str, Any]] = {}
    for run_id, n, n_dry, max_round, first_at in rows:
        out[str(run_id)] = {
            "n_trials": int(n or 0),
            "n_dry": int(n_dry or 0),
            "max_round": int(max_round or 0),
            "first_at": _iso(first_at),
        }
    return out or None


def _from_rounds() -> Dict[str, Dict[str, Any]]:
    """账本读不动时的退路：直接数 runs/<RUN>/rounds/round_*.json。"""
    out: Dict[str, Dict[str, Any]] = {}
    if not RUNS.is_dir():
        return out
    for rd in sorted(p for p in RUNS.iterdir() if p.is_dir()):
        files = sorted(rd.glob("rounds/round_*.json"))
        if not files:
            out[rd.name] = {"n_trials": 0, "n_dry": 0, "max_round": 0, "first_at": None}
            continue
        n = 0
        max_round = 0
        for f in files:
            d = _read_json(f) or {}
            n += int(d.get("n_trials") or 0)
            max_round = max(max_round, int(d.get("round_no") or 0))
        out[rd.name] = {"n_trials": n, "n_dry": 0, "max_round": max_round, "first_at": None}
    return out


def _passed_all(run_dir: Path) -> Optional[int]:
    """已跑完的轮里有几条通过全部闸门；没有 rounds 产物 → None（不是 0）。"""
    files = sorted(run_dir.glob("rounds/round_*.json"))
    if not files:
        return None
    best = 0
    for f in files:
        d = _read_json(f) or {}
        best = max(best, int(d.get("n_passed_all") or 0))
    return best


def adapt_a_tasks(_params: Optional[Dict[str, Any]] = None) -> Dict[str, Any]:
    stats = _from_ledger()
    source = "ledger.duckdb:trials"
    if stats is None:
        stats = _from_rounds()
        source = "runs/*/rounds/round_*.json（账本不可读，退化为轮次产物）"

    run_dirs = sorted(p for p in RUNS.iterdir() if p.is_dir()) if RUNS.is_dir() else []
    if not stats and not run_dirs:
        return {
            "_unavailable": True,
            "reason": "既没有 ledger.duckdb 的 trials，也没有 runs/*/ 目录：A 侧尚未开跑",
            "tasks": [], "budget": {"total": None, "used": 0, "left": None},
            "as_of": None,
            "_adapter": "ledger.duckdb + runs/（均无数据）",
        }

    order = list(stats.keys()) + [p.name for p in run_dirs if p.name not in stats]
    tasks: List[Dict[str, Any]] = []
    used_total = 0
    for rid in order:
        s = stats.get(rid) or {"n_trials": 0, "n_dry": 0, "max_round": 0, "first_at": None}
        run_dir = RUNS / rid
        audit = _read_json(run_dir / "params_lock_audit.json") or {}
        passed = _passed_all(run_dir) if run_dir.is_dir() else None

        used = max(0, int(s["n_trials"]) - int(s["n_dry"]))
        used_total += used
        role = audit.get("role")
        name = "{0} · {1}".format(rid, _ROLE_LABEL[role]) if role in _ROLE_LABEL else rid

        bits = ["账本 trials {0} 条".format(s["n_trials"])]
        if s["n_dry"]:
            bits.append("其中 dryrun {0} 条（不入正式统计）".format(s["n_dry"]))
        if passed is None:
            bits.append("无 rounds 结论产物（n_passed_all 未知，按 draft 呈现）")
        else:
            bits.append("{0} 条通过全部闸门".format(passed))
        if audit.get("a6_satisfied") is not None:
            bits.append("A6 锁参核验 {0}".format("通过" if audit["a6_satisfied"] else "未通过"))

        tasks.append({
            "id": rid,
            "name": name,
            "strategy_type": None,                 # A 模块按因子挖，无策略类型
            "role": role,
            "status": "official" if (passed or 0) > 0 else "draft",
            "created_at": s.get("first_at") or _iso(audit.get("first_trial_created_at")),
            "locked_at": _iso(audit.get("params_locked_at")),
            "progress": {
                "round": s["max_round"] or None,
                "total": None,                     # 真实产物里没有"总轮数"这个设定
                "used_backtests": used,
                "budget": None,
            },
            "note": "；".join(bits),
            # HR-72：每行先给「为什么不能点」，别等点了才 409。
            # 三个动作的锁状态都查（run 是老板最常点的那个）。
            **_action_states(),
        })

    return {
        "_source": "real",
        "as_of": datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
        "tasks": tasks,
        "budget": {"total": None, "used": used_total, "left": None},
        "note": "任务 = 账本里的 run；used_backtests 不含 dryrun；"
                "预算总额无真实字段，显示「暂无」",
        "_adapter": source,
    }

def _action_states() -> Dict[str, Any]:
    """查 a/run 与 a/stop 的锁状态，转成列表每行可直接显示的两字段。"""
    out: Dict[str, Any] = {"actions": [], "blocked_reason": None, "clickable": True}
    try:
        from api import jobs as J
    except Exception:                                            # noqa: BLE001
        return out
    for act in ("a/run", "a/stop"):
        try:
            st = J.preflight(act)
        except Exception as exc:                                 # noqa: BLE001
            out["actions"].append({"action": act, "state": "unknown",
                                   "blocked_reason": "锁状态读不出：{0}".format(exc)})
            continue
        out["actions"].append(st)
        if act == "a/run" and st.get("blocked_reason"):
            out["blocked_reason"] = st["blocked_reason"]
            out["clickable"] = st.get("state") == "stale"       # 陈旧锁点了会自动释放
    return out
