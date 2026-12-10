# -*- coding: utf-8 -*-
"""下发：快照 → 改权重/启停/阈值/黑名单 → 验证生效 → 可回滚（P-E §6.3）。

铁律：
  * **没有快照不许 apply**（禁止清单 8）；
  * 未验证生效不许标 applied，最终状态必须到 verified（禁止清单 12）；
  * 全局锁生效时拒绝一切自动下发（只冻结调参，不影响信号）；
  * 只动 `strategy_state` 里的权重 / 启停 / 阈值 / 黑名单 —— 绝不碰买卖逻辑。
"""
from __future__ import annotations

import json
from datetime import datetime

from . import queue as Q
from e import store
from e.config import CFG
from e.store import iso, sha

ACTION_FIELDS = {
    "adjust_weight": "weight_coeff",
    "enable": "enabled",
    "disable": "enabled",
    "set_threshold": "thresholds",
    "block_buy": "block_buy",
}


class ApplyError(RuntimeError):
    pass


def take_snapshot(conn, account: str, now: datetime | None = None) -> dict:
    """把该账户当前生效配置全量写一份快照（`snapshots/{timestamp}.json`）。"""
    now = now or store.now_utc()
    CFG.SNAPSHOT_DIR.mkdir(parents=True, exist_ok=True)
    strategies = {s["strategy_id"]: {
        "weight_coeff": s["weight_coeff"], "enabled": s["enabled"],
        "thresholds": json.loads(s["thresholds"]), "block_buy": json.loads(s["block_buy"]),
        "listed_at": s["listed_at"], "broken_at": s["broken_at"],
        "resumed_at": s["resumed_at"],
    } for s in store.all_strategies(conn, account)}
    payload = {
        "account": account,
        "created_at": iso(now),
        "strategies": strategies,
        "config_keys": ["WARMUP_MIN_TRADING_DAYS", "IR_WINDOW_NEAR", "IR_WINDOW_FAR",
                        "CONSEC_WATCH", "CONSEC_DEGRADED", "CONSEC_BROKEN",
                        "MDD_WATCH", "MDD_DEGRADED", "MDD_BROKEN", "IR_SLIP",
                        "WEIGHT_COEFF", "WEIGHT_STEP"],
        "config": {k: getattr(CFG, k) for k in (
            "WARMUP_MIN_TRADING_DAYS", "IR_WINDOW_NEAR", "IR_WINDOW_FAR",
            "CONSEC_WATCH", "CONSEC_DEGRADED", "CONSEC_BROKEN",
            "MDD_WATCH", "MDD_DEGRADED", "MDD_BROKEN", "IR_SLIP",
            "WEIGHT_COEFF", "WEIGHT_STEP")},
    }
    body = json.dumps(payload, ensure_ascii=False, sort_keys=True, indent=2)
    h = sha(body, 16)
    path = CFG.SNAPSHOT_DIR / f"{now.strftime('%Y%m%dT%H%M%SZ')}_{account}_{h}.json"
    path.write_text(body, encoding="utf-8")
    snap_id = f"SNAP-{now.strftime('%Y%m%dT%H%M%SZ')}-{account}-{h}"
    conn.execute("INSERT OR REPLACE INTO snapshot_index(snap_id,account,path,created_at,"
                 "payload_hash) VALUES(?,?,?,?,?)",
                 (snap_id, account, str(path), iso(now), h))
    conn.commit()
    store.audit(conn, account, "snapshot", snap_id, {"path": str(path), "hash": h})
    return {"snap_id": snap_id, "path": str(path), "hash": h, "payload": payload}


def _write_params(conn, account: str, strategy_id: str, action: str, params: dict) -> None:
    st = store.get_strategy(conn, account, strategy_id)
    if not st:
        raise ApplyError(f"策略不存在：{strategy_id}")
    if action == "adjust_weight":
        w = float(params["weight_coeff"])
        if not (CFG.WEIGHT_FLOOR <= w <= CFG.WEIGHT_CEIL):
            raise ApplyError(f"权重越界：{w}")
        if w <= 0.0:
            # 内部编号 06=A（内部编号③ / 内部编号 内部编号 06-BROKEN-WEIGHT-SEMANTICS）：
            # 0 =「明确排除」，不许无说明的 0.0 —— 必须写非空 excluded_reason 并落库，
            # 看板据此红标；这是机器闸，不是纪律要求。
            reason = str(params.get("excluded_reason") or "").strip()
            if not reason:
                raise ApplyError(
                    "E_EXCLUDED_REASON_REQUIRED: 权重置 0 属「明确排除」"
                    "（内部编号 06=A / 内部编号③），必须写非空 excluded_reason，不许无说明的 0.0")
            store.update_strategy(conn, account, strategy_id, weight_coeff=w,
                                  excluded_reason=reason, excluded_at=iso())
        else:
            # 回升（R4 / 人工恢复）：排除状态随之解除（0 与非 0 语义互斥）
            store.update_strategy(conn, account, strategy_id, weight_coeff=w,
                                  excluded_reason=None, excluded_at=None)
    elif action in ("enable", "disable"):
        store.update_strategy(conn, account, strategy_id,
                              enabled=1 if action == "enable" else 0)
    elif action == "set_threshold":
        cur = json.loads(st["thresholds"])
        cur.update({k: v for k, v in params.items() if k != "note"})
        store.update_strategy(conn, account, strategy_id,
                              thresholds=json.dumps(cur, ensure_ascii=False, sort_keys=True))
    elif action == "block_buy":
        sym = params.get("symbol")
        if not sym:
            raise ApplyError("block_buy 需要 symbol")
        cur = set(json.loads(st["block_buy"]))
        cur.add(sym) if params.get("add", True) else cur.discard(sym)
        store.update_strategy(conn, account, strategy_id,
                              block_buy=json.dumps(sorted(cur), ensure_ascii=False))
    else:
        raise ApplyError(f"不支持的动作：{action}")


def _verified(conn, account: str, strategy_id: str, action: str, params: dict) -> dict:
    st = store.get_strategy(conn, account, strategy_id)
    if action == "adjust_weight":
        ok = abs(float(st["weight_coeff"]) - float(params["weight_coeff"])) < 1e-9
        actual = st["weight_coeff"]
    elif action in ("enable", "disable"):
        want = 1 if action == "enable" else 0
        ok = int(st["enabled"]) == want
        actual = st["enabled"]
    elif action == "set_threshold":
        cur = json.loads(st["thresholds"])
        ok = all(cur.get(k) == v for k, v in params.items() if k != "note")
        actual = cur
    elif action == "block_buy":
        cur = json.loads(st["block_buy"])
        ok = params["symbol"] in cur
        actual = cur
    else:
        ok, actual = False, None
    return {"verified": bool(ok), "actual": actual, "checked_at": iso()}


def apply(conn, account: str, iid: str, now: datetime | None = None) -> dict:
    """下发一条已批准指令：approved → applying → applied → verified。"""
    iv = Q.get(conn, account, iid)
    if iv is None:
        raise ApplyError(f"指令不存在：{iid}")
    if iv["state"] != "approved":
        raise ApplyError(f"E_NOT_APPROVED: 只能下发 approved 指令，当前 {iv['state']}")
    Q.assert_unlocked(conn, "自动下发")     # 全局锁：自动调参停止

    snap = take_snapshot(conn, account, now)   # 禁止清单 8：没有快照不许 apply
    iv = Q.transition(conn, account, iid, "applying", note="快照已生成，开始下发", now=now)
    _write_params(conn, account, iv["strategy_id"], iv["action"], iv["params"])
    eff = _verified(conn, account, iv["strategy_id"], iv["action"], iv["params"])
    conn.execute("UPDATE interventions SET effect_json=?, snapshot_path=? WHERE account=? AND id=?",
                 (json.dumps(eff, ensure_ascii=False), snap["path"], account, iid))
    conn.commit()
    if not eff["verified"]:
        raise ApplyError(f"E_EFFECT_UNVERIFIED: 下发后读回不一致 {eff}（停在 applying，需人工处置）")
    Q.transition(conn, account, iid, "applied", note=f"生效已验证 {eff['actual']}", now=now)
    iv = Q.transition(conn, account, iid, "verified", note="读回一致，验证通过", now=now)
    return {"id": iid, "state": iv["state"], "effect": eff, "snapshot": snap["path"],
            "strategy_id": iv["strategy_id"], "action": iv["action"],
            "params": iv["params"]}


def rollback(conn, account: str, iid: str, operator: str, reason: str) -> dict:
    """回滚：读最近一份快照覆盖回去（人工操作）。"""
    if not operator:
        raise PermissionError("E_HUMAN_REQUIRED: 回滚必须写 operator")
    if not reason:
        raise ValueError("E_REASON_REQUIRED: 回滚必须写原因")
    iv = Q.get(conn, account, iid)
    if iv is None:
        raise ApplyError(f"指令不存在：{iid}")
    if iv["state"] not in ("applied", "verified"):
        raise ApplyError(f"E_NOT_ROLLBACKABLE: 只有 applied/verified 能回滚，当前 {iv['state']}")
    path = iv.get("snapshot_path")
    if not path:
        raise ApplyError("E_NO_SNAPSHOT: 该指令没有快照，拒绝回滚（数据不可信）")
    payload = json.loads(open(path, encoding="utf-8").read())
    restored = {}
    for sid, cfg in payload["strategies"].items():
        if not store.get_strategy(conn, account, sid):
            continue
        store.update_strategy(conn, account, sid,
                              weight_coeff=cfg["weight_coeff"], enabled=cfg["enabled"],
                              thresholds=json.dumps(cfg["thresholds"], ensure_ascii=False),
                              block_buy=json.dumps(cfg["block_buy"], ensure_ascii=False))
        restored[sid] = cfg["weight_coeff"]
    iv2 = Q.transition(conn, account, iid, "rolled_back", operator=operator,
                      note=f"{reason}（快照 {path}）")
    return {"id": iid, "state": iv2["state"], "restored": restored, "snapshot": path,
            "operator": operator, "reason": reason}
