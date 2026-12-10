# -*- coding: utf-8 -*-
"""干预指令队列：8 态状态机 + 冷却 + 重复校验 + 额度 + 全局锁（P-E §六）。

状态机（非法跃迁一律拒绝，不留"手工改库"的余地）：

    pending → cooling → verifying → approved → applying → applied → verified
                                         ↘ rejected                ↘ rolled_back
                     ↘ expired（>24h 未处理）

铁律（代码级）：
  * `source_channel` 缺失 → ValueError（不许默认值）；
  * `source_channel ∈ {ocr_screenshot, manual_external}` → **PermissionError**（E_OCR_CANNOT_TRIGGER）；
  * 只允许「改权重 / 启停 / 改阈值 / 加移黑名单」；`force_liquidate`、改买卖逻辑、改因子表达式 → PermissionError；
  * 没有 reason 的降权 → ValueError；
  * 全局锁开启 → 自动通道一律不生成（信号不受影响，见 run_daily 的 lock 自证）。
"""
from __future__ import annotations

import json
from datetime import datetime, timedelta

from e import store
from e.config import CFG
from e.store import iso, sha

STATES = ("pending", "cooling", "verifying", "approved", "applying",
          "applied", "verified", "rejected", "rolled_back", "expired")

TRANSITIONS = {
    "pending": {"cooling", "expired"},
    "cooling": {"verifying", "expired"},
    "verifying": {"approved", "rejected", "expired"},
    "approved": {"applying", "rejected", "expired"},
    "applying": {"applied"},
    "applied": {"verified", "rolled_back"},
    "verified": {"rolled_back"},
    "rejected": set(),
    "rolled_back": set(),
    "expired": set(),
}

HUMAN_ONLY = {"approved", "rejected", "rolled_back"}   # 必须人工点


class QueueError(ValueError):
    pass


class LockActiveError(PermissionError):
    """全局人工锁生效时试图自动调参。"""


class OcrCannotTriggerError(PermissionError):
    """OCR / 人工外部记录试图生成干预指令。"""


# ---------------------------------------------------------------- 护栏
def lock_get(conn) -> dict:
    return store.lock_get(conn)


def lock_set(conn, on: bool, reason: str = "", operator: str = "") -> dict:
    return store.lock_set(conn, on, reason, operator)


def assert_unlocked(conn, what: str = "自动调参") -> None:
    st = lock_get(conn)
    if st["global"]:
        raise LockActiveError(
            f"E_GLOBAL_LOCK: 全局人工锁生效中（{st.get('reason') or '未写原因'}），"
            f"{what}已冻结；信号与交易不受影响")


def _params_hash(action: str, params: dict) -> str:
    return sha(action + "|" + json.dumps(params, sort_keys=True, ensure_ascii=False))


def _recent(conn, sql: str, account: str, params: tuple) -> list:
    return conn.execute(sql, params).fetchall()


def cooldown_ok(conn, account: str, strategy_id: str, action: str,
                now: datetime | None = None) -> tuple[bool, str]:
    """同策略同类干预 4 小时内最多 1 次（P-E §6.2）。"""
    now = now or store.now_utc()
    since = (now - timedelta(hours=CFG.COOLDOWN_HOURS)).isoformat()
    row = conn.execute(
        "SELECT COUNT(*) n FROM interventions WHERE account=? AND strategy_id=? "
        "AND action=? AND created_at>=? AND state NOT IN ('rejected','expired')",
        (account, strategy_id, action, since)).fetchone()
    if row["n"]:
        return False, f"冷却期未过（{CFG.COOLDOWN_HOURS}h 内已有同类干预 {row['n']} 条）"
    return True, ""


def duplicate_ok(conn, account: str, strategy_id: str, action: str, params: dict,
                 now: datetime | None = None) -> tuple[bool, str]:
    """同参数组合 24 小时内只允许 1 次。"""
    now = now or store.now_utc()
    since = (now - timedelta(hours=CFG.DEDUP_WINDOW_HOURS)).isoformat()
    ph = _params_hash(action, params)
    row = conn.execute(
        "SELECT COUNT(*) n FROM interventions WHERE account=? AND strategy_id=? "
        "AND action=? AND params_json=? AND created_at>=? "
        "AND state NOT IN ('rejected','expired')",
        (account, strategy_id, action, json.dumps(params, ensure_ascii=False, sort_keys=True),
         since)).fetchone()
    if row["n"]:
        return False, f"参数组合 {ph} 在 {CFG.DEDUP_WINDOW_HOURS}h 内已提交过"
    return True, ""


def quota_ok(conn, account: str, now: datetime | None = None) -> tuple[bool, str]:
    now = now or store.now_utc()
    day = now.date().isoformat()
    row = conn.execute(
        "SELECT COUNT(*) n FROM interventions WHERE account=? AND substr(created_at,1,10)=? "
        "AND state NOT IN ('rejected','expired')", (account, day)).fetchone()
    if row["n"] >= CFG.MAX_AUTO_PER_DAY:
        return False, f"今日自动干预额度已用尽（{row['n']}/{CFG.MAX_AUTO_PER_DAY}）"
    return True, ""


# ---------------------------------------------------------------- 入队
def enqueue(conn, *, account: str, strategy_id: str, action: str, params: dict,
            source_channel: str | None, reason: str, trigger: str = "",
            now: datetime | None = None) -> dict:
    """生成一条待审批干预指令。

    返回值 {'status': 'queued'|'suppressed', 'id', 'reason'} —— suppressed 表示被护栏拦下，
    每次拦下都会写 audit_log，不允许静默丢弃。
    """
    # ① 通道（最重要，先于一切判断：OCR 必须无条件抛错）
    if not source_channel:
        raise QueueError("E_CHANNEL_REQUIRED: 干预记录必须带 source_channel（不许默认值）")
    if source_channel in CFG.OCR_CHANNELS:
        raise OcrCannotTriggerError(
            "E_OCR_CANNOT_TRIGGER: 该通道永久不可生成干预指令"
            f"（source_channel={source_channel}）")
    if source_channel not in CFG.DRIVING_CHANNELS:
        raise QueueError(f"非法 source_channel：{source_channel!r}")
    # ② 动作白名单
    if action in CFG.FORBIDDEN_ACTIONS:
        raise PermissionError(f"E_ACTION_FORBIDDEN: 禁止自动执行 {action}（P-E §6.1 / 禁止清单 3、4）")
    if action not in CFG.AUTO_ACTIONS:
        raise QueueError(f"未知动作 {action!r}（允许 {CFG.AUTO_ACTIONS}）")
    # ③ 原因
    if not reason or not str(reason).strip():
        raise QueueError("E_REASON_REQUIRED: 没有原因不许降权（P-E 禁止清单 5）")
    if store.get_strategy(conn, account, strategy_id) == {}:
        store.ensure_strategy(conn, account, strategy_id)

    now = now or store.now_utc()
    # ④ 全局锁 / 对账锁（信号照常，只冻结自动调参）
    lk = lock_get(conn)
    if lk["global"]:
        store.audit(conn, account, "suppressed_lock", strategy_id,
                    {"action": action, "reason": reason})
        return {"status": "suppressed", "id": None,
                "reason": "全局人工锁生效中：不生成新指令（信号与交易照常）"}
    if lk["reconcile"]:
        store.audit(conn, account, "suppressed_reconcile", strategy_id,
                    {"action": action, "reason": reason})
        return {"status": "suppressed", "id": None,
                "reason": "对账未通过（reconcile_lock）：paper 与 csv 持仓差异超阈，"
                          "暂停自动干预，等人工确认（P-E §五 T-17）"}
    # ⑤ 冷却 / 重复 / 额度
    for ok, why in (cooldown_ok(conn, account, strategy_id, action, now),
                    duplicate_ok(conn, account, strategy_id, action, params, now),
                    quota_ok(conn, account, now)):
        if not ok:
            store.audit(conn, account, "suppressed_guard", strategy_id,
                        {"action": action, "why": why})
            return {"status": "suppressed", "id": None, "reason": why}

    iid = "IV-" + sha(f"{account}|{strategy_id}|{action}|{now.isoformat()}|{trigger}", 12)
    hist = [{"state": "pending", "at": iso(now), "operator": "", "note": "规则生成"}]
    conn.execute(
        "INSERT INTO interventions(id,account,strategy_id,action,params_json,source_channel,"
        "trigger,reason,state,state_hist,created_at,cooling_until,expire_at) "
        "VALUES(?,?,?,?,?,?,?,?,?,?,?,?,?)",
        (iid, account, strategy_id, action,
         json.dumps(params, ensure_ascii=False, sort_keys=True), source_channel,
         trigger, reason, "pending", json.dumps(hist, ensure_ascii=False), iso(now),
         (now + timedelta(hours=CFG.COOLDOWN_HOURS)).isoformat(),
         (now + timedelta(hours=CFG.EXPIRE_HOURS)).isoformat()))
    conn.commit()
    conn.execute("INSERT OR REPLACE INTO cooldowns(account,strategy_id,action,params_hash,last_at) "
                 "VALUES(?,?,?,?,?)",
                 (account, strategy_id, action, _params_hash(action, params), iso(now)))
    conn.commit()
    store.audit(conn, account, "enqueue", iid,
                {"action": action, "params": params, "channel": source_channel})
    return {"status": "queued", "id": iid, "reason": reason}


# ---------------------------------------------------------------- 状态机
def get(conn, account: str, iid: str) -> dict | None:
    row = conn.execute("SELECT * FROM interventions WHERE account=? AND id=?",
                       (account, iid)).fetchone()
    if row is None:
        return None
    d = dict(row)
    d["params"] = json.loads(d["params_json"])
    d["state_hist"] = json.loads(d["state_hist"])
    d["effect"] = json.loads(d["effect_json"]) if d.get("effect_json") else None
    return d


def list_by_state(conn, account: str, states: tuple[str, ...]) -> list[dict]:
    marks = ",".join("?" * len(states))
    rows = conn.execute(
        f"SELECT * FROM interventions WHERE account=? AND state IN ({marks}) "
        f"ORDER BY created_at", (account, *states)).fetchall()
    out = []
    for r in rows:
        d = dict(r)
        d["params"] = json.loads(d["params_json"])
        d["state_hist"] = json.loads(d["state_hist"])
        d["effect"] = json.loads(d["effect_json"]) if d.get("effect_json") else None
        out.append(d)
    return out


def transition(conn, account: str, iid: str, to: str, *, operator: str = "",
               note: str = "", now: datetime | None = None,
               allow_expired: bool = False) -> dict:
    """状态跃迁（唯一入口）。非法跃迁 / 缺人工 operator 一律拒绝。"""
    if to not in STATES:
        raise QueueError(f"未知状态 {to!r}")
    cur = get(conn, account, iid)
    if cur is None:
        raise QueueError(f"指令不存在：{iid}")
    src = cur["state"]
    if to not in TRANSITIONS[src]:
        raise QueueError(f"E_ILLEGAL_TRANSITION: {src} → {to} 不允许（{iid}）")
    if to in HUMAN_ONLY and not operator:
        raise PermissionError(f"E_HUMAN_REQUIRED: {src} → {to} 必须由人工操作并写 operator")
    if to == "approved" and src == "verifying":
        # 冷却期必须真的走完（不许跳过）
        due = cur.get("cooling_until")
        if due and (now or store.now_utc()) < datetime.fromisoformat(due):
            raise QueueError(f"E_COOLDOWN_NOT_ELAPSED: 冷却到 {due} 之后才能批准")
    if to == "verified":
        if not cur.get("effect"):
            raise QueueError("E_EFFECT_UNVERIFIED: 未验证生效不许标 verified")
        if cur.get("state") != "applied":
            raise QueueError("E_ILLEGAL_TRANSITION: verified 只能从 applied 来（禁止清单 12）")

    now = now or store.now_utc()
    hist = cur["state_hist"] + [{"state": to, "at": iso(now), "operator": operator, "note": note}]
    col = {
        "approved": "approved_at", "applied": "applied_at",
        "verified": "verified_at", "rolled_back": "rolled_back_at",
    }.get(to)
    sql = "UPDATE interventions SET state=?, state_hist=?"
    params = [to, json.dumps(hist, ensure_ascii=False)]
    if col:
        sql += f", {col}=?"
        params.append(iso(now))
    if to == "approved":
        sql += ", approved_by=?"
        params.append(operator)
    if to == "rolled_back":
        sql += ", rollback_reason=?"
        params.append(note)
    sql += " WHERE account=? AND id=?"
    params += [account, iid]
    conn.execute(sql, tuple(params))
    conn.commit()
    store.audit(conn, account, f"transition:{to}", iid, {"from": src, "operator": operator})
    return get(conn, account, iid)


def expire_stale(conn, account: str, now: datetime | None = None) -> list[dict]:
    """pending/cooling/verifying/approved 超 24h 未处理 → expired（自动）。"""
    now = now or store.now_utc()
    out = []
    for st in ("pending", "cooling", "verifying", "approved"):
        for iv in list_by_state(conn, account, (st,)):
            due = iv.get("expire_at")
            if due and now >= datetime.fromisoformat(due):
                try:
                    out.append(transition(conn, account, iv["id"], "expired",
                                          note=f"超过 {CFG.EXPIRE_HOURS}h 未处理", now=now))
                except QueueError:
                    pass
    return out


def tick(conn, account: str, now: datetime | None = None) -> dict:
    """推进时间相关状态（自动）：pending→cooling；冷却到期→verifying；超时→expired。"""
    now = now or store.now_utc()
    moved = {"cooling": [], "verifying": [], "expired": []}
    for iv in list_by_state(conn, account, ("pending",)):
        moved["cooling"].append(transition(conn, account, iv["id"], "cooling", now=now,
                                           note="进入冷却").copy())
    for iv in list_by_state(conn, account, ("cooling",)):
        due = iv.get("cooling_until")
        if due and now >= datetime.fromisoformat(due):
            moved["verifying"].append(transition(conn, account, iv["id"], "verifying",
                                                 now=now, note="冷却结束，进入三重校验"))
    exp = expire_stale(conn, account, now)
    moved["expired"] = [e["id"] for e in exp]
    return {k: [x["id"] if isinstance(x, dict) else x for x in v] for k, v in moved.items()}


def approve(conn, account: str, iid: str, operator: str, note: str = "",
            now: datetime | None = None) -> dict:
    """人工批准（唯一能把指令推进到 approved 的入口）。"""
    if not operator:
        raise PermissionError("E_HUMAN_REQUIRED: 批准必须写 operator")
    return transition(conn, account, iid, "approved", operator=operator, note=note, now=now)


def reject(conn, account: str, iid: str, operator: str, note: str = "") -> dict:
    if not operator:
        raise PermissionError("E_HUMAN_REQUIRED: 拒绝必须写 operator")
    return transition(conn, account, iid, "rejected", operator=operator, note=note)
