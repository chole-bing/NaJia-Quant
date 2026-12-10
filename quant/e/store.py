# -*- coding: utf-8 -*-
"""e.db 存储层（sqlite）：成交 / 干预队列 / 冷却 / 快照索引 / 账户状态。

账户隔离是**硬约束**（P-E §四）：本模块只提供带 `account` 的读写出口，
所有 SQL 都经 `_query` 单点校验——`SELECT ... FROM trades` 之类的语句
只要没带 `account` 条件就抛 PermissionError，不给「先写后补」留口子。
"""
from __future__ import annotations

import hashlib
import json
import sqlite3
from datetime import datetime, timezone
from pathlib import Path

from e.config import ALL_CHANNELS, CFG, DB_PATH

TRADE_COLS = [
    "trade_id", "account", "source_channel", "trade_date", "symbol", "symbol_name",
    "side", "qty", "price", "amount", "fee", "strategy_id", "factor_ids", "deal_no",
    "raw_hash", "dedup_group", "dedup_status", "shadowed_by", "valuation_source",
    # 内部编号 07（整改 2 收口）：逐笔 order_id 来源必须落库，否则「标了但查不到」。
    # 取值只有四种，不许留 NULL（NULL = 没人知道来源，等于没标）：
    #   contract              有 order_id（来自 order_trace / 契约）
    #   unavailable           软通道（csv_export / ocr_screenshot）当前无来源
    #   not_scanned           写库时没经过 guard（trade_date < since 或直接调 API）
    #   backfill_unavailable  迁移前的历史行（本列加列前就在库里）
    "order_id_source",
    # 内部编号 01（2026-12-01）：成交定性。取值只有三种，由 dedup 结论派生，不许手填：
    #   filled      真成交（参与账户态与净值）
    #   suppressed  风控该拦没拦的废单（只可能出现在重放账户，且必须带 suppress_gate）
    #   shadowed    重复来源（同一笔交易的其他通道记录，不是成交）
    "status",
    "created_at",
]

#: order_id_source 的合法取值（写库前单点校验，拼写错会当场抛而不是静默入库）
ORDER_ID_SOURCES = ("contract", "trace_lookup", "unavailable", "not_scanned", "backfill_unavailable")

SCHEMA = """
CREATE TABLE IF NOT EXISTS trades (
  trade_id        TEXT PRIMARY KEY,
  account         TEXT NOT NULL,
  source_channel  TEXT NOT NULL,
  trade_date      TEXT NOT NULL,
  symbol          TEXT NOT NULL,
  symbol_name     TEXT,
  side            TEXT NOT NULL,
  qty             REAL NOT NULL,
  price           REAL NOT NULL,
  amount          REAL NOT NULL,
  fee             REAL NOT NULL DEFAULT 0,
  strategy_id     TEXT NOT NULL,
  factor_ids      TEXT,
  deal_no         TEXT,
  raw_hash        TEXT,
  dedup_group     TEXT,
  dedup_status    TEXT NOT NULL DEFAULT 'kept',
  shadowed_by     TEXT,
  status          TEXT NOT NULL DEFAULT 'filled',
  suppress_gate   TEXT,
  valuation_source TEXT,
  order_id_source TEXT,
  created_at      TEXT NOT NULL,
  UNIQUE (trade_id)
);
CREATE INDEX IF NOT EXISTS ix_trades_acct_date ON trades(account, trade_date);
CREATE INDEX IF NOT EXISTS ix_trades_acct_strat ON trades(account, strategy_id);

CREATE TABLE IF NOT EXISTS interventions (
  id              TEXT PRIMARY KEY,
  account         TEXT NOT NULL,
  strategy_id     TEXT NOT NULL,
  action          TEXT NOT NULL,
  params_json     TEXT NOT NULL,
  source_channel  TEXT NOT NULL,
  trigger         TEXT,
  reason          TEXT NOT NULL,
  state           TEXT NOT NULL,
  state_hist      TEXT NOT NULL DEFAULT '[]',
  created_at      TEXT NOT NULL,
  cooling_until   TEXT,
  expire_at       TEXT,
  approved_by     TEXT,
  approved_at     TEXT,
  applied_at      TEXT,
  verified_at     TEXT,
  rolled_back_at  TEXT,
  rollback_reason TEXT,
  snapshot_path   TEXT,
  effect_json     TEXT
);
CREATE INDEX IF NOT EXISTS ix_iv_acct_state ON interventions(account, state);

CREATE TABLE IF NOT EXISTS cooldowns (
  account      TEXT NOT NULL,
  strategy_id  TEXT NOT NULL,
  action       TEXT NOT NULL,
  params_hash  TEXT NOT NULL,
  last_at      TEXT NOT NULL,
  PRIMARY KEY (account, strategy_id, action, params_hash)
);

CREATE TABLE IF NOT EXISTS e_state (
  key   TEXT PRIMARY KEY,
  value TEXT NOT NULL,
  updated_at TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS strategy_state (
  account       TEXT NOT NULL,
  strategy_id   TEXT NOT NULL,
  weight_coeff  REAL NOT NULL DEFAULT 1.0,
  enabled       INTEGER NOT NULL DEFAULT 1,
  thresholds    TEXT NOT NULL DEFAULT '{}',
  block_buy     TEXT NOT NULL DEFAULT '[]',
  listed_at     TEXT,
  broken_at     TEXT,
  resumed_at    TEXT,
  resumed_by    TEXT,
  updated_at    TEXT NOT NULL,
  PRIMARY KEY (account, strategy_id)
);

CREATE TABLE IF NOT EXISTS snapshot_index (
  snap_id    TEXT PRIMARY KEY,
  account    TEXT NOT NULL,
  path       TEXT NOT NULL,
  created_at TEXT NOT NULL,
  payload_hash TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS order_trace (
  account      TEXT NOT NULL,
  trade_date   TEXT NOT NULL,
  strategy_id  TEXT NOT NULL,
  symbol       TEXT NOT NULL,
  symbol_name  TEXT,
  order_id     TEXT NOT NULL,
  valid_until  TEXT NOT NULL,
  audit_id     TEXT NOT NULL,
  reason_trace TEXT NOT NULL,
  operator     TEXT,
  side         TEXT,
  decision     TEXT NOT NULL,
  reason       TEXT,
  s0           REAL,
  s_final      REAL,
  top_layer    TEXT,
  events       TEXT,
  f_factors    TEXT,
  qty          REAL,
  fill_date    TEXT,
  fill_price   REAL,
  fill_status  TEXT,
  created_at   TEXT NOT NULL,
  PRIMARY KEY (account, trade_date, strategy_id, symbol, side, decision)
);

CREATE TABLE IF NOT EXISTS audit_log (
  id        INTEGER PRIMARY KEY AUTOINCREMENT,
  account   TEXT NOT NULL,
  ts        TEXT NOT NULL,
  kind      TEXT NOT NULL,
  ref       TEXT,
  detail    TEXT
);
"""


def now_utc() -> datetime:
    return datetime.now(timezone.utc).replace(microsecond=0)


def iso(dt: datetime | None = None) -> str:
    return (dt or now_utc()).isoformat()


def sha(text: str, n: int = 16) -> str:
    return hashlib.sha256(text.encode("utf-8")).hexdigest()[:n]


def connect(path: Path | str | None = None) -> sqlite3.Connection:
    p = Path(path or CFG.DB_PATH)
    if str(p) == ":memory:":
        conn = sqlite3.connect(":memory:")
    else:
        p.parent.mkdir(parents=True, exist_ok=True)
        conn = sqlite3.connect(str(p))
    conn.row_factory = sqlite3.Row
    conn.executescript(SCHEMA)
    # 内部编号 07：既有库增列（幂等，照 e/order_contract.ensure_schema 的写法）
    ensure_trades_schema(conn)
    # 内部编号 06=A（内部编号③）：strategy_state 补 excluded_reason/excluded_at（幂等）
    ensure_strategy_state_schema(conn)
    # M3：既有库增列 + 唯一索引 + 非空触发器（幂等；不重建表）
    from e.order_contract import ensure_schema
    ensure_schema(conn)
    conn.commit()
    return conn


# ---------------------------------------------------------------- 迁移（幂等）
def _trade_cols(conn: sqlite3.Connection) -> list[str]:
    return [r[1] for r in conn.execute("pragma table_info(trades)")]


def ensure_strategy_state_schema(conn: sqlite3.Connection) -> dict:
    """内部编号 06=A（内部编号③ / 内部编号 内部编号 06-BROKEN-WEIGHT-SEMANTICS）：
    strategy_state 补 `excluded_reason` / `excluded_at` 两列。

    「0=明确排除」的落点：broken 包权重置 0 时必须写排除原因（不许无说明的 0.0），
    原因与时间就落在这两列，看板据此红标。照 ensure_trades_schema 的写法：
    先 pragma 查列，缺才 ALTER；**连跑两次结果必须一致**（第二次 added=[]）。
    """
    cols = [r[1] for r in conn.execute("pragma table_info(strategy_state)")]
    added = []
    if "excluded_reason" not in cols:
        conn.execute("ALTER TABLE strategy_state ADD COLUMN excluded_reason TEXT")
        added.append("excluded_reason")
    if "excluded_at" not in cols:
        conn.execute("ALTER TABLE strategy_state ADD COLUMN excluded_at TEXT")
        added.append("excluded_at")
    conn.commit()
    after = [r[1] for r in conn.execute("pragma table_info(strategy_state)")]
    return {"added": added, "cols": after}


def ensure_trades_schema(conn: sqlite3.Connection) -> dict:
    """给既有 trades 表补 `order_id_source`，并把历史行标成 backfill_unavailable。

    照 `e/order_contract.ensure_schema` 的做法：先 pragma 查列，缺才 ALTER；
    回填只碰 NULL 行。**连跑两次结果必须一致**（第二次 added=[]、backfilled=0）。
    """
    before = _trade_cols(conn)
    added = []
    if "order_id_source" not in before:
        conn.execute("ALTER TABLE trades ADD COLUMN order_id_source TEXT")
        added.append("order_id_source")
    # 历史行：加列那一刻它们的来源确实无法追溯，标 backfill_unavailable 而不是留 NULL
    cur = conn.execute(
        "UPDATE trades SET order_id_source='backfill_unavailable' "
        "WHERE order_id_source IS NULL")
    backfilled = cur.rowcount or 0

    # 内部编号 01（2026-12-01）：status 列 —— 区分「真成交 / 被风控拦掉 / 重复来源」。
    # 没有它时账户态只能拿全量流水硬算，sim 账户就是穿仓（现金 −203,465.85、sh512880 −800）。
    # 补列后按已存的 dedup 结论先做一次定性（kept→filled，其余→shadowed），
    # 风控拦截（suppressed）由 scripts/apply_suppression.py 单独重放后覆盖。
    if "status" not in before:
        conn.execute("ALTER TABLE trades ADD COLUMN status TEXT")
        added.append("status")
    if "suppress_gate" not in before:
        conn.execute("ALTER TABLE trades ADD COLUMN suppress_gate TEXT")
        added.append("suppress_gate")
    cur = conn.execute(
        "UPDATE trades SET status = CASE WHEN dedup_status='kept' THEN 'filled' ELSE 'shadowed' END "
        "WHERE status IS NULL OR status=''")
    status_backfilled = cur.rowcount or 0

    conn.commit()
    return {"added": added, "backfilled": backfilled, "status_backfilled": status_backfilled,
            "cols": _trade_cols(conn)}


# ---------------------------------------------------------------- 单点 SQL 出口
def _query(conn: sqlite3.Connection, sql: str, account: str, params: tuple = ()):
    """所有读都必须带 account 作用域。缺条件 = 直接拒绝（P-E §四）。"""
    if account not in CFG.ACCOUNTS:
        raise ValueError(f"非法 account：{account!r}（只允许 {CFG.ACCOUNTS}）")
    low = sql.lower()
    if ("from trades" in low or "from interventions" in low) and "account" not in low:
        raise PermissionError(
            f"E_ACCOUNT_SCOPE_REQUIRED: 跨账户查询被拒绝 -> {sql.strip()[:120]}")
    return conn.execute(sql, (account, *params))


def _write(conn: sqlite3.Connection, sql: str, params: tuple = ()):
    cur = conn.execute(sql, params)
    conn.commit()
    return cur


# ---------------------------------------------------------------- 成交
def upsert_trades(conn: sqlite3.Connection, records: list[dict]) -> int:
    """写入去重后的成交（含被 shadow 的行，审计用）。records 必须每条带 account/channel。"""
    stamp = iso()
    rows = []
    for r in records:
        ch = r.get("source_channel")
        if not ch:
            raise ValueError("E_CHANNEL_REQUIRED: 成交记录缺 source_channel（不许默认值）")
        if ch not in ALL_CHANNELS:
            raise ValueError(f"非法 source_channel：{ch!r}")
        if r.get("account") not in CFG.ACCOUNTS:
            raise ValueError(f"非法 account：{r.get('account')!r}")
        src = r.get("order_id_source") or "not_scanned"
        if src not in ORDER_ID_SOURCES:
            raise ValueError(f"非法 order_id_source：{src!r}（只允许 {ORDER_ID_SOURCES}）")
        amount = float(r["qty"]) * float(r["price"])
        fee = float(r.get("fee", 0.0))
        tid = r.get("trade_id") or sha("|".join([
            r["account"], ch, r["trade_date"], r["symbol"], r["side"],
            f"{float(r['qty']):.4f}", f"{float(r['price']):.4f}",
            r.get("deal_no", "") or "",
        ]))
        r = {**r, "trade_id": tid, "amount": amount, "fee": fee,
             "order_id_source": src,
             # status 由 dedup 结论派生，**不接受调用方手填**：写进来的是「重复来源」
             # 就不能被当成成交（否则账户态把同一笔交易算三遍）。
             "status": "filled" if (r.get("dedup_status") or "kept") == "kept" else "shadowed",
             "created_at": r.get("created_at") or stamp}
        rows.append(tuple(r.get(c) for c in TRADE_COLS))
    with conn:
        conn.executemany(
            f"INSERT OR REPLACE INTO trades ({','.join(TRADE_COLS)}) "
            f"VALUES ({','.join('?' * len(TRADE_COLS))})", rows)
    return len(rows)


def get_trades(conn: sqlite3.Connection, account: str, status: str | None = "kept",
               start: str | None = None, end: str | None = None) -> list[dict]:
    sql = "SELECT * FROM trades WHERE account = ?"
    params: list = []
    if status:
        sql += " AND dedup_status = ?"
        params.append(status)
    if start:
        sql += " AND trade_date >= ?"
        params.append(start)
    if end:
        sql += " AND trade_date <= ?"
        params.append(end)
    sql += " ORDER BY trade_date, symbol, side"
    return [dict(r) for r in _query(conn, sql, account, tuple(params)).fetchall()]


def trade_counts(conn: sqlite3.Connection, account: str) -> dict:
    rows = _query(conn, "SELECT source_channel, dedup_status, COUNT(*) n FROM trades "
                        "WHERE account = ? GROUP BY source_channel, dedup_status",
                  account).fetchall()
    out: dict = {"by_channel": {}, "kept": 0, "shadowed": 0, "total": 0}
    for r in rows:
        out["by_channel"].setdefault(r["source_channel"], {})[r["dedup_status"]] = r["n"]
        out[r["dedup_status"] if r["dedup_status"] in ("kept", "shadowed") else "total"] = \
            out.get(r["dedup_status"], 0) + r["n"]
        out["total"] += r["n"]
    return out


# ---------------------------------------------------------------- 全局锁 / 状态
def state_set(conn: sqlite3.Connection, key: str, value) -> None:
    _write(conn, "INSERT OR REPLACE INTO e_state(key,value,updated_at) VALUES(?,?,?)",
           (key, json.dumps(value, ensure_ascii=False), iso()))


def state_get(conn: sqlite3.Connection, key: str, default=None):
    row = conn.execute("SELECT value FROM e_state WHERE key = ?", (key,)).fetchone()
    return default if row is None else json.loads(row["value"])


def lock_get(conn: sqlite3.Connection) -> dict:
    return {"global": bool(state_get(conn, "global_lock", False)),
            "reconcile": bool(state_get(conn, "reconcile_lock", False)),
            "reason": state_get(conn, "global_lock_reason", ""),
            "set_at": state_get(conn, "global_lock_at", "")}


def lock_set(conn: sqlite3.Connection, on: bool, reason: str = "", operator: str = "") -> dict:
    state_set(conn, "global_lock", bool(on))
    state_set(conn, "global_lock_reason", reason)
    state_set(conn, "global_lock_at", iso() if on else "")
    audit(conn, "-" if on else "-", "global_lock", reason or operator,
          {"on": bool(on), "operator": operator})
    return lock_get(conn)


def audit(conn: sqlite3.Connection, account: str, kind: str, ref: str, detail: dict) -> None:
    _write(conn, "INSERT INTO audit_log(account,ts,kind,ref,detail) VALUES(?,?,?,?,?)",
           (account, iso(), kind, ref, json.dumps(detail, ensure_ascii=False, default=str)))


# ---------------------------------------------------------------- 策略账户状态
def ensure_strategy(conn: sqlite3.Connection, account: str, strategy_id: str,
                    listed_at: str | None = None) -> dict:
    row = conn.execute("SELECT * FROM strategy_state WHERE account=? AND strategy_id=?",
                       (account, strategy_id)).fetchone()
    if row is None:
        _write(conn, "INSERT INTO strategy_state(account,strategy_id,listed_at,updated_at) "
                     "VALUES(?,?,?,?)", (account, strategy_id, listed_at, iso()))
        row = conn.execute("SELECT * FROM strategy_state WHERE account=? AND strategy_id=?",
                           (account, strategy_id)).fetchone()
    elif listed_at and not row["listed_at"]:
        _write(conn, "UPDATE strategy_state SET listed_at=?, updated_at=? "
                     "WHERE account=? AND strategy_id=?",
               (listed_at, iso(), account, strategy_id))
        row = conn.execute("SELECT * FROM strategy_state WHERE account=? AND strategy_id=?",
                           (account, strategy_id)).fetchone()
    return dict(row)


def get_strategy(conn: sqlite3.Connection, account: str, strategy_id: str) -> dict:
    row = conn.execute("SELECT * FROM strategy_state WHERE account=? AND strategy_id=?",
                       (account, strategy_id)).fetchone()
    return dict(row) if row else {}


def all_strategies(conn: sqlite3.Connection, account: str) -> list[dict]:
    return [dict(r) for r in _query(
        conn, "SELECT * FROM strategy_state WHERE account = ? ORDER BY strategy_id",
        account).fetchall()]


def update_strategy(conn: sqlite3.Connection, account: str, strategy_id: str, **kw) -> None:
    if not kw:
        return
    cols = ", ".join(f"{k}=?" for k in kw)
    vals = list(kw.values()) + [iso(), account, strategy_id]
    _write(conn, f"UPDATE strategy_state SET {cols}, updated_at=? "
                 f"WHERE account=? AND strategy_id=?", tuple(vals))


def mark_broken(conn: sqlite3.Connection, account: str, strategy_id: str) -> None:
    st = get_strategy(conn, account, strategy_id)
    if st and not st.get("broken_at"):
        update_strategy(conn, account, strategy_id, broken_at=iso(), resumed_at=None,
                        resumed_by=None)


def resume_strategy(conn: sqlite3.Connection, account: str, strategy_id: str,
                    operator: str) -> None:
    """broken → 人工恢复（唯一解除途径，禁止自动回升）。"""
    if not operator:
        raise PermissionError("E_HUMAN_REQUIRED: broken 恢复必须写 operator（人工）")
    update_strategy(conn, account, strategy_id, resumed_at=iso(), resumed_by=operator)
    audit(conn, account, "resume_broken", strategy_id, {"operator": operator})


def is_broken_locked(conn: sqlite3.Connection, account: str, strategy_id: str) -> bool:
    """broken 且未被人工恢复 → 仍锁在 broken（指标恢复也不许自升）。"""
    st = get_strategy(conn, account, strategy_id)
    return bool(st.get("broken_at")) and not st.get("resumed_at")
