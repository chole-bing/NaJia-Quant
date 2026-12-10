# -*- coding: utf-8 -*-
"""指令表（order_trace）契约字段单点实现（M3 / 内部编号 03 / 内部编号 01）。

契约来源：
  06-契约-D网关-v3 §6.3   order_id / side / valid_until / audit_id / created_at + reason_trace
  09-契约-统一Schema §4   order_id=O<yyyymmdd>-<四位序号>；valid_until=t+1 开盘后失效；
                          audit_id=A<yyyymmdd>-<序号>；reason_trace 逐条记来源

设计约束：
  * **只增列不重建表**（e/e.db 是唯一账本，见 00 §七）。
  * 迁移幂等：重复调用 `ensure_schema` / `backfill` 不报错、不改行数、不重复写 audit_log。
  * 落库前逐行校验：五字段 + reason_trace 缺一即抛 `TraceContractError`（不是记日志继续）。
  * 历史行没有 factor 来源时写 `{"backfill_unavailable": true, "why": ...}`，**不许留 NULL**。
"""
from __future__ import annotations

import hashlib
import json
import re
import sqlite3
from datetime import date, datetime, timedelta, timezone
from pathlib import Path

QUANT = Path(__file__).resolve().parents[1]
PARAMS = QUANT / "accept" / "params.yaml"

#: 契约六字段（side/created_at 原有，其余 M3 补齐）
ORDER_FIELDS = ("order_id", "side", "valid_until", "audit_id", "created_at", "reason_trace")
#: 缺一即抛的必填集（side 允许买/卖但不可空；reason_trace 必须是非空 JSON 串）
REQUIRED = ORDER_FIELDS
NEW_COLUMNS = ("order_id", "valid_until", "audit_id", "reason_trace", "operator")


#: 内部编号 01 / D内部编号 01(B)：自该交易日起，新成交必须带 order_id（历史 2026-11-19 及以前
#: 已冻结为 backfill_unavailable，见 scripts/backfill_trace_unavailable.py，不追溯）
NEW_TRADE_ORDER_ID_SINCE = "2026-11-26"

#: 内部编号 02 / 整改 2（2026-11-26）：把「缺 order_id 即整批不落库」按通道分级。
#:  * paper：驱动通道，order_id 可由 order_trace 派生 → **硬失败**（保持 D内部编号 01-B 原意）
#:  * csv_export / ocr_screenshot：真实通道，当前**没有 order_id 来源** → 标记 + 告警，
#:    不整批中断；逐笔标 `order_id_source='unavailable'`，并在日更结果里输出告警计数
#:  * 其它/未知通道：按硬失败处理（不许因为通道没登记就静默放行）
HARD_ORDER_ID_CHANNELS = ("paper",)
SOFT_ORDER_ID_CHANNELS = ("csv_export", "ocr_screenshot")

#: 软通道补齐 order_id 来源的最后期限。**到期未补齐 → 必须恢复硬失败**
#: （把该通道从 SOFT 移到 HARD，并同步本常量与脚本）。
ORDER_ID_SOFT_DEADLINE = "2026-12-31"


class TraceContractError(ValueError):
    """指令落库前的契约校验失败（缺字段 / 空值）。"""


#: 内部编号 B02（2026-11-27 改）：operator 四值枚举。写入侧只许这四个值，统计侧才能聚合。
#:   manual / strategy / ui = **写入口显式传进来的**真实来源
#:   unknown_legacy        = 来源未提供（历史行、或写入口没带 operator）
#: 复核判词（第 内部轮次）：「把 reason 里含『人工执行』当成人工单，是把不知道写成知道」。
#: 因此**不再按 reason 文本推断**：没有显式入参就记 unknown_legacy，并在 reason_trace
#: 里写 `operator_source='unspecified'`，让下游一眼看出「这条不是查出来的」。
OPERATORS = ("manual", "strategy", "ui", "unknown_legacy")
DEFAULT_OPERATOR = "unknown_legacy"
REAL_OPERATORS = ("manual", "strategy", "ui")


def normalize_operator(value: object) -> str:
    """只认显式传入的 operator；没给就是 `unknown_legacy`，绝不猜。

    * 显式值合法 → 原样返回（大小写/空白归一）
    * 未给 / 非法 → `unknown_legacy`（写入口须在 reason_trace 里标注来源未提供）
    * **不接受 reason 参数**：文本不是来源。此前按「reason 含人工执行」判 manual，
      把 15 条历史行填成 manual，复核判为伪造留痕（第 内部轮次 内部编号 B02）。
    """
    v = str(value if value is not None else "").strip().lower()
    return v if v in OPERATORS else DEFAULT_OPERATOR


def operator_source(value: object) -> str:
    """来源标注：显式合法值 → `input`；否则 → `unspecified`（写进 reason_trace）。"""
    v = str(value if value is not None else "").strip().lower()
    return "input" if v in OPERATORS else "unspecified"


# ---------------------------------------------------------------- 派生
def params_hash() -> str:
    """accept/params.yaml 的 sha256（与 M1 唯一真源逐字节一致）。缺文件即抛。"""
    if not PARAMS.exists():
        raise FileNotFoundError(f"参数真源不存在：{PARAMS}")
    return hashlib.sha256(PARAMS.read_bytes()).hexdigest()


def _next_business_day(d: str) -> str:
    """t+1（跳过周末；节假日由 valid_until 的「开盘后失效」语义兜底）。"""
    dt = date.fromisoformat(d)
    nxt = dt + timedelta(days=1)
    while nxt.weekday() >= 5:
        nxt += timedelta(days=1)
    return nxt.isoformat()


def valid_until_for(trade_date: str) -> str:
    """t+1 开盘时刻（09:30 +08:00），过期不执行（09 §4）。"""
    return f"{_next_business_day(trade_date)}T09:30:00+08:00"


def order_id_for(trade_date: str, seq: int) -> str:
    return f"O{trade_date.replace('-', '')}-{seq:04d}"


def assign_order_ids(rows: list[dict]) -> dict[tuple, str]:
    """按 (trade_date, strategy_id, symbol, side, decision) 排序派生 order_id。

    同一批数据重跑必得同一 id（幂等）；序号在每个 trade_date 内从 0001 起。
    """
    keys = sorted({(r.get("account") or "", r["trade_date"], r.get("strategy_id") or "",
                    r.get("symbol") or "", r.get("side") or "", r.get("decision") or "")
                   for r in rows},
                  key=lambda k: (k[1], k[0], k[2], k[3], k[4], k[5]))
    out: dict[tuple, str] = {}
    per_date: dict[str, int] = {}
    for k in keys:
        per_date[k[1]] = per_date.get(k[1], 0) + 1
        out[k] = order_id_for(k[1], per_date[k[1]])
    return out


def _first_factor(f_factors: str | None) -> str | None:
    if not f_factors:
        return None
    parts = [p for p in re.split(r"[,;|\s]+", str(f_factors).strip()) if p]
    return parts[0] if parts else None


_UNSET = object()


def build_reason_trace(row: dict, *, phash: str | None = None,
                       operator: object = _UNSET) -> str:
    """撮合入口生成结构化 reason_trace（JSON 字符串，落库用）。

    五键恒在；无因子来源时 factor_id/factor_value 为 null 并标 degraded，
    **不编值**。历史回填用 `backfill_reason_trace` 走 backfill_unavailable 分支。

    operator 两个键（内部编号 B02）：`operator` 落实际值，`operator_source` 标 `input` /
    `unspecified` —— 后者就是「来源未提供」，下游统计时不得把它当真实来源。
    `operator` 参数收的是**调用方原始入参**（可能为 None / 非法值），来源标注按它判；
    不传则取 row 上的原始值。
    """
    stamp = row.get("created_at") or datetime.now(timezone.utc).replace(
        microsecond=0).isoformat()
    fid = _first_factor(row.get("f_factors"))
    raw_op = row.get("operator") if operator is _UNSET else operator
    payload = {
        "factor_id": fid,
        "factor_value": None if row.get("s_final") in (None, "") else float(row["s_final"]),
        "rule_id": f"{row.get('decision') or 'place'}:{row.get('fill_status') or 'pending'}",
        "params_hash": phash or params_hash(),
        "decided_at": stamp,
        "operator": normalize_operator(raw_op),
        "operator_source": operator_source(raw_op),
    }
    if payload["operator_source"] == "unspecified":
        payload["operator_note"] = "来源未提供（写入口未传 operator）→ unknown_legacy"
    if fid is None:
        payload["degraded"] = True
        payload["degraded_why"] = "no_factor_source"
    return json.dumps(payload, ensure_ascii=False, sort_keys=True)


def backfill_reason_trace(row: dict, phash: str) -> tuple[str, bool]:
    """历史行 reason_trace：可回填 → 降级结构；不可回填 → backfill_unavailable。

    返回 (json_text, backfillable)。
    """
    stamp = row.get("created_at") or ""
    fid = _first_factor(row.get("f_factors"))
    if fid:
        return json.dumps({
            "factor_id": fid,
            "factor_value": None,
            "rule_id": "backfill:f_factors",
            "params_hash": phash,
            "decided_at": stamp,
            "degraded": True,
            "degraded_why": "history_no_weight_no_value",
        }, ensure_ascii=False, sort_keys=True), True
    return json.dumps({
        "backfill_unavailable": True,
        "why": "no_factor_source" if not row.get("f_factors") else "unparsable_factor",
        "decided_at": stamp,
        "params_hash": phash,
    }, ensure_ascii=False, sort_keys=True), False


def next_order_ids(conn: sqlite3.Connection, rows: list[dict]) -> dict[tuple, str]:
    """新写入批次的 order_id：已在库的行复用，新行取该交易日当前最大序号 + 1。

    与回填共用 `order_id_for`；同一批数据重跑（行已存在）必得同一 id。
    """
    def key(r):
        return (r.get("account") or "", r["trade_date"], r.get("strategy_id") or "",
                r.get("symbol") or "", r.get("side") or "", r.get("decision") or "")

    out: dict[tuple, str] = {}
    dates = sorted({r["trade_date"] for r in rows})
    for d in dates:
        existing = {tuple(r[:5]): r[5] for r in conn.execute(
            "SELECT account,trade_date,strategy_id,symbol,side,decision,order_id FROM order_trace "
            "WHERE trade_date=?", (d,)).fetchall()}
        used = {v for v in existing.values() if v}
        seqs = [int(v.split("-")[1]) for v in used
                if re.fullmatch(r"O\d{8}-\d{4}", str(v))]
        nxt = max(seqs, default=0) + 1
        pending = sorted({key(r) for r in rows if r["trade_date"] == d} - set(existing))
        for k in pending:
            while order_id_for(d, nxt) in used:
                nxt += 1
            out[k] = order_id_for(d, nxt)
            used.add(out[k])
            nxt += 1
        out.update({k: v for k, v in existing.items() if v})
    return out


# ------------------------------------------------- 内部编号 / 内部编号：成交侧反查回填
#: 反查键（老板 2026-12-10 裁定 A 原文口径）：账户 · 信号日 · 策略 · 标的 · 方向 · 决策。
#: `decision` 缺省按 place 匹配（成交只可能来自「发单」决策；skip 行不会产生成交）。
LOOKUP_KEY = ("account", "signal_date", "strategy_id", "symbol", "side", "decision")
DEFAULT_FILL_DECISION = "place"


class OrderIdLookupError(TraceContractError):
    """反查不到 / 反查多义 → **不许猜**，按硬失败处理（内部编号 A 的反例控制组）。"""


def lookup_order_id(conn: sqlite3.Connection, *, account: str, signal_date: str,
                    strategy_id: str, symbol: str, side: str,
                    decision: str | None = None) -> str:
    """按六元键反查 order_trace 的 order_id。

    * 恰一条 → 返回该 id
    * 0 条 → 抛 `OrderIdLookupError`（reason=lookup_miss）
    * 多条且 id 不唯一 → 抛 `OrderIdLookupError`（reason=lookup_ambiguous）
      —— 「两条候选挑一条」就是编造订单号，宁可硬失败。
    * 多条但 id 相同（历史重复行）→ 视为唯一，返回该 id（幂等重跑场景）。
    """
    dec = (decision or DEFAULT_FILL_DECISION).strip()
    rows = conn.execute(
        "SELECT order_id FROM order_trace WHERE account=? AND trade_date=? "
        "AND IFNULL(strategy_id,'')=? AND symbol=? AND side=? AND IFNULL(decision,'')=?",
        (account, signal_date, strategy_id or "", symbol, side, dec)).fetchall()
    ids = {str(r[0]).strip() for r in rows if str(r[0] or "").strip()}
    if not ids:
        raise OrderIdLookupError(
            f"E_ORDER_ID_LOOKUP_MISS: {account}/{signal_date}/{strategy_id}/{symbol}/"
            f"{side}/{dec} 在 order_trace 查不到 order_id（不许猜、不许留空放行）")
    if len(ids) > 1:
        raise OrderIdLookupError(
            f"E_ORDER_ID_LOOKUP_AMBIGUOUS: {account}/{signal_date}/{strategy_id}/{symbol}/"
            f"{side}/{dec} 命中多个 order_id {sorted(ids)}（多义即硬失败）")
    return ids.pop()


def resolve_fill_order_ids(conn: sqlite3.Connection, records: list[dict], *,
                           channels: tuple[str, ...] = HARD_ORDER_ID_CHANNELS,
                           since: str = NEW_TRADE_ORDER_ID_SINCE) -> dict:
    """把成交侧（fills）缺的 order_id 按六元键反查回填；查不到仍保持空 → guard 硬失败。

    只动 `source_channel in channels` 且 `trade_date >= since` 的记录；已带 order_id 的
    一律不覆盖（上游契约优先）。回填成功的记 `order_id_source='trace_lookup'`，
    与 `contract`（上游直传）区分开，事后可 SQL 数出「这批号是查出来的」。
    """
    resolved, missed, skipped = [], [], []
    for r in records:
        d = str(r.get("trade_date") or "")
        if not d or d < since:
            continue
        if str(r.get("order_id") or "").strip():
            continue
        if str(r.get("source_channel") or "") not in channels:
            continue
        # 反查键用**信号日**（委托日），不是成交日：T+1 开盘成交时 trade_date=次日，
        # 而 order_trace 记的是下单当日。用成交日去查必然 miss（实测 2/4 漏）。
        sig = str(r.get("signal_date") or d)
        try:
            oid = lookup_order_id(
                conn, account=str(r.get("account") or ""), signal_date=sig,
                strategy_id=str(r.get("strategy_id") or ""),
                symbol=str(r.get("symbol") or ""), side=str(r.get("side") or ""))
        except OrderIdLookupError as e:
            missed.append({"record": f"{d}/{r.get('symbol')}/{r.get('side')}", "why": str(e)})
            continue
        r["order_id"] = oid
        r["order_id_source"] = "trace_lookup"
        resolved.append({"record": f"{d}/{r.get('symbol')}/{r.get('side')}", "order_id": oid})
    return {"resolved": resolved, "missed": missed, "skipped": skipped,
            "n_resolved": len(resolved), "n_missed": len(missed)}


# ---------------------------------------------------------------- 校验
def require_order_id(records: list[dict], since: str = NEW_TRADE_ORDER_ID_SINCE) -> int:
    """内部编号 01/D内部编号 01(B)：trade_date>=since 的新成交缺 order_id 即抛，返回校验笔数。

    只看「新成交」；since 之前的历史不追溯（已冻结在 trace_backfill_unavailable）。
    在写库之前调用，缺一笔就整批不落库。
    """
    checked, missing = 0, []
    for r in records:
        d = str(r.get("trade_date") or "")
        if not d or d < since:
            continue
        checked += 1
        if not str(r.get("order_id") or "").strip():
            missing.append(f"{d}/{r.get('symbol')}/{r.get('side')}/{r.get('deal_no') or '-'}")
    if missing:
        raise TraceContractError(
            f"E_ORDER_CONTRACT_VIOLATION: {since} 起新成交必须带 order_id，"
            f"{len(missing)}/{checked} 笔缺失（例：{'; '.join(missing[:5])}）；"
            f"契约 06 §6.3 / 09 §4")
    return checked


def scan_order_id(records: list[dict], *, since: str = NEW_TRADE_ORDER_ID_SINCE,
                  hard_channels: tuple[str, ...] = HARD_ORDER_ID_CHANNELS,
                  soft_channels: tuple[str, ...] = SOFT_ORDER_ID_CHANNELS) -> dict:
    """按通道分级扫描「缺 order_id」；**只报告，不抛**（内部编号 02 / 整改 2）。

    返回：
      checked       真被检查的笔数（trade_date >= since）
      missing_hard  必须硬失败的笔（paper / 未知通道 / 缺 trade_date 之外的非法态）
      missing_soft  可降级为标记+告警的笔（csv_export / ocr_screenshot）
      warnings      软告警笔数（= len(missing_soft)）
    副作用：给命中软通道的记录就地写 `order_id_source='unavailable'`，带 order_id 的
    写 `'contract'`（内部编号 07 起由 `store.TRADE_COLS` 真正落进 trades 表，可 SQL 查）。
    """
    checked = 0
    missing_hard: list[dict] = []
    missing_soft: list[dict] = []
    for r in records:
        d = str(r.get("trade_date") or "")
        if not d or d < since:
            continue
        checked += 1
        if str(r.get("order_id") or "").strip():
            r["order_id_source"] = "contract"
            continue
        ch = str(r.get("source_channel") or "")
        tag = f"{d}/{r.get('symbol')}/{r.get('side')}/{r.get('deal_no') or '-'}"
        if ch in hard_channels:
            missing_hard.append({"channel": ch, "record": tag})
        elif ch in soft_channels:
            r["order_id_source"] = "unavailable"
            missing_soft.append({"channel": ch, "record": tag})
        else:
            # 未登记的通道不许静默放行 → 硬失败
            missing_hard.append({"channel": ch or "<empty>", "record": tag,
                                 "why": "unknown_channel"})
    return {"checked": checked, "missing_hard": missing_hard,
            "missing_soft": missing_soft, "warnings": len(missing_soft),
            "since": since, "hard_channels": list(hard_channels),
            "soft_channels": list(soft_channels),
            "soft_deadline": ORDER_ID_SOFT_DEADLINE}


def guard_new_trades(records: list[dict], *, since: str = NEW_TRADE_ORDER_ID_SINCE,
                     hard_channels: tuple[str, ...] = HARD_ORDER_ID_CHANNELS,
                     soft_channels: tuple[str, ...] = SOFT_ORDER_ID_CHANNELS) -> dict:
    """写库前的分级 guard：硬通道缺 order_id → 抛；软通道缺 → 返回告警计数。

    **完全不带 order_id 的批次不会被静默放过**：未知通道一律硬失败；
    软通道的每一笔都有 `warnings` 计数并应由调用方落盘/记审计。
    """
    rep = scan_order_id(records, since=since, hard_channels=hard_channels,
                        soft_channels=soft_channels)
    if rep["missing_hard"]:
        ex = "; ".join(x["record"] for x in rep["missing_hard"][:5])
        raise TraceContractError(
            f"E_ORDER_CONTRACT_VIOLATION: {since} 起驱动/未知通道新成交必须带 order_id，"
            f"{len(rep['missing_hard'])}/{rep['checked']} 笔硬失败（例：{ex}）；"
            f"契约 06 §6.3 / 09 §4")
    return rep


def check_row(row: dict) -> None:
    """落库前硬校验：六字段缺一/空即抛（带 order_id 与缺失字段名）。"""
    missing = []
    for f in REQUIRED:
        v = row.get(f)
        if v is None or (isinstance(v, str) and not v.strip()):
            missing.append(f)
    if missing:
        raise TraceContractError(
            f"E_ORDER_CONTRACT_VIOLATION: order_id={row.get('order_id')!r} 缺字段 {missing}；"
            f"契约 06 §6.3 / 09 §4 要求五字段+reason_trace 非空")
    try:
        obj = json.loads(row["reason_trace"])
    except (TypeError, ValueError) as e:
        raise TraceContractError(
            f"E_ORDER_TRACE_NOT_JSON: order_id={row.get('order_id')!r} reason_trace 不是 JSON（{e}）")
    if not isinstance(obj, dict) or not obj:
        raise TraceContractError(
            f"E_ORDER_TRACE_EMPTY: order_id={row.get('order_id')!r} reason_trace 为空对象")


# ---------------------------------------------------------------- 迁移（幂等）
def _cols(conn: sqlite3.Connection) -> set[str]:
    return {r[1] for r in conn.execute("pragma table_info(order_trace)")}


def ensure_schema(conn: sqlite3.Connection) -> dict:
    """给既有 order_trace 增列 + 唯一索引 + 非空触发器。可重复执行。"""
    before = _cols(conn)
    added = []
    for col in NEW_COLUMNS:
        if col not in before:
            conn.execute(f"ALTER TABLE order_trace ADD COLUMN {col} TEXT")
            added.append(col)
    conn.execute("CREATE UNIQUE INDEX IF NOT EXISTS ux_order_trace_order_id "
                 "ON order_trace(order_id)")
    # 触发器：新插入/更新不许把六字段写成空（历史行已由回填清零，见 state json）
    cond = " OR ".join([f"NEW.{f} IS NULL OR TRIM(NEW.{f})=''" for f in REQUIRED])
    conn.execute("DROP TRIGGER IF EXISTS trg_order_trace_required_ins")
    conn.execute("DROP TRIGGER IF EXISTS trg_order_trace_required_upd")
    conn.execute(
        f"CREATE TRIGGER trg_order_trace_required_ins BEFORE INSERT ON order_trace "
        f"WHEN {cond} BEGIN SELECT RAISE(ABORT, 'E_ORDER_CONTRACT_VIOLATION: insert 缺字段'); END")
    conn.execute(
        f"CREATE TRIGGER trg_order_trace_required_upd BEFORE UPDATE ON order_trace "
        f"WHEN {cond} BEGIN SELECT RAISE(ABORT, 'E_ORDER_CONTRACT_VIOLATION: update 缺字段'); END")
    conn.commit()
    return {"added": added, "cols": sorted(_cols(conn))}


def audit_row_and_id(conn: sqlite3.Connection, account: str, order_id: str, detail: dict) -> str:
    """先写 audit_log（幂等：同 ref 已存在则复用），再回填 A 号。"""
    row = conn.execute("SELECT id FROM audit_log WHERE kind='order_trace' AND ref=?",
                       (order_id,)).fetchone()
    if row is None:
        cur = conn.execute(
            "INSERT INTO audit_log(account,ts,kind,ref,detail) VALUES(?,?,?,?,?)",
            (account, datetime.now(timezone.utc).replace(microsecond=0).isoformat(),
             "order_trace", order_id, json.dumps(detail, ensure_ascii=False, default=str)))
        rid = cur.lastrowid
    else:
        rid = row[0]
    d = order_id[1:9]          # Oyyyymmdd-xxxx → yyyymmdd
    return f"A{d}-{rid:04d}"


# ---------------------------------------------------------------- 回填
def backfill(conn: sqlite3.Connection) -> dict:
    """历史 1342 行回填：order_id / valid_until / audit_id / reason_trace / operator。

    幂等：已填的行不再改写，不重复插 audit_log；返回计数表（含 backfill_unavailable）。
    """
    phash = params_hash()
    ensure_schema(conn)
    rows = [dict(r) for r in conn.execute(
        "SELECT rowid,* FROM order_trace ORDER BY trade_date,strategy_id,symbol,side,decision"
    ).fetchall()]
    ids = assign_order_ids(rows)
    stats = {"total": len(rows), "filled": 0, "backfill_unavailable": 0,
             "audit_null": 0, "manual_orders": 0, "derived_fields_filled": 0,
             "still_empty": 0}
    with conn:
        for r in rows:
            key = (r["account"] or "", r["trade_date"], r["strategy_id"] or "",
                   r["symbol"] or "", r["side"] or "", r["decision"] or "")
            oid = r.get("order_id") or ids[key]
            vu = r.get("valid_until") or valid_until_for(r["trade_date"])
            rt, fillable = (r.get("reason_trace"), True) if r.get("reason_trace") else \
                backfill_reason_trace(r, phash)
            aid = r.get("audit_id") or audit_row_and_id(
                conn, r["account"], oid,
                {"backfill": True, "trade_date": r["trade_date"], "symbol": r["symbol"],
                 "side": r["side"], "decision": r["decision"]})
            op = normalize_operator(r.get("operator"))   # 内部编号 B02：不猜，没来源即 unknown_legacy
            conn.execute(
                "UPDATE order_trace SET order_id=?, valid_until=?, audit_id=?, reason_trace=?, "
                "operator=? WHERE rowid=?",
                (oid, vu, aid, rt, op, r["rowid"]))
            stats["derived_fields_filled"] += 1
    # 终态复核（直接读库，不用内存计数）
    stats["audit_null"] = conn.execute(
        "SELECT count(*) FROM order_trace WHERE audit_id IS NULL OR audit_id=''").fetchone()[0]
    stats["still_empty"] = conn.execute(
        "SELECT count(*) FROM order_trace WHERE reason_trace IS NULL OR reason_trace=''"
    ).fetchone()[0]
    stats["unique_order_id_gap"] = conn.execute(
        "SELECT count(*)-count(distinct order_id) FROM order_trace").fetchone()[0]
    # 计数一律从库里复核（不依赖本次是否首次回填，保证连跑两次数字一致）
    unavail = 0
    for (rt,) in conn.execute("SELECT reason_trace FROM order_trace").fetchall():
        try:
            if json.loads(rt or "{}").get("backfill_unavailable"):
                unavail += 1
        except ValueError:
            unavail += 1
    stats["backfill_unavailable"] = unavail
    stats["manual_orders"] = conn.execute(
        "SELECT count(*) FROM order_trace WHERE operator='manual'").fetchone()[0]
    stats["unknown_legacy_orders"] = conn.execute(
        "SELECT count(*) FROM order_trace WHERE operator='unknown_legacy'").fetchone()[0]
    stats["real_source_orders"] = conn.execute(
        "SELECT count(*) FROM order_trace WHERE operator IN (?,?,?)", REAL_OPERATORS).fetchone()[0]
    stats["place_operator_null"] = conn.execute(
        "SELECT count(*) FROM order_trace WHERE decision='place' AND operator IS NULL"
    ).fetchone()[0]
    stats["params_hash"] = phash
    stats["filled"] = stats["total"] - unavail - stats["still_empty"]
    return stats


def repair_operator_provenance(conn: sqlite3.Connection) -> dict:
    """把「不是写入口显式传进来的」operator 全部降为 unknown_legacy（内部编号 B02）。

    判据只有一个，可查可复算：**reason_trace 里 operator_source != 'input'** 就不是真实来源。
    历史上（11-26 回填时 operator 列才建出来）所有值是「缺省推断」产物：
      * 15 条 reason 含「人工执行」→ 被填成 manual（复核判为伪造留痕）
      * 22 条 reason 是策略口吻 → 被填成 strategy（同样是推断，不是输入）
    两者都改回 unknown_legacy，并在 reason_trace 里补 operator/operator_source 标注，
    使「来源未提供」这件事写进数据本身，而不是只写在报告里。

    幂等：第二次调用改动 0 行。返回 {"place_total","repaired","kept_input","still_null"}。
    """
    rows = [dict(r) for r in conn.execute(
        "SELECT rowid,trade_date,symbol,side,reason,operator,reason_trace FROM order_trace "
        "WHERE decision='place'").fetchall()]
    repaired = kept = 0
    with conn:
        for r in rows:
            try:
                trace = json.loads(r.get("reason_trace") or "{}")
            except ValueError:
                trace = {}
            if trace.get("operator_source") == "input":
                kept += 1
                continue
            if (r.get("operator") == DEFAULT_OPERATOR
                    and trace.get("operator_source") in ("unspecified", "unspecified_legacy")):
                kept += 1          # 已经降级过（幂等：连跑不重复计数）
                continue
            trace["operator"] = DEFAULT_OPERATOR
            trace["operator_source"] = "unspecified_legacy"
            trace["operator_note"] = ("历史回填产物，无写入侧来源记录 → unknown_legacy"
                                      if r.get("operator") else "来源未提供")
            conn.execute(
                "UPDATE order_trace SET operator=?, reason_trace=? WHERE rowid=?",
                (DEFAULT_OPERATOR, json.dumps(trace, ensure_ascii=False, sort_keys=True),
                 r["rowid"]))
            repaired += 1
    return {
        "place_total": len(rows),
        "repaired": repaired,
        "kept_input": kept,
        "still_null": conn.execute(
            "SELECT count(*) FROM order_trace WHERE decision='place' AND operator IS NULL"
        ).fetchone()[0],
    }
