"""P-A · 试验账本（DuckDB）。

铁律（P-A 卡 §五 + P0）：
  `trials` 行数 = N_trials，这是 DSR 唯一的分母来源。不许另算、不许估算、不许模型自报。
  `trials` 与 `results` 必须 1:1；dryrun 不算 trial（但记 is_dryrun=true）。
  编译失败 / expr_hash 重复 / 跑崩无结果 —— 都不算 trial。

T-14 断电安全的写法（Runner 是先算后写，不能单事务）：
  1. BEGIN; INSERT trials (status='pending'); COMMIT
  2. 回测
  3. BEGIN; INSERT results; UPDATE trials SET status='done'; COMMIT
  启动时扫描 status='pending' 且超过 1 小时 → 删除该 trial（不是补算），记入 _qa_report.md。
  A1 检查口径：count(trials where status='done') == count(results)。
"""
from __future__ import annotations

import json
import uuid
from datetime import datetime, timedelta, timezone
from pathlib import Path

import duckdb
import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
DEFAULT_PATH = ROOT / "ledger.duckdb"

TRIAL_COLS = ("trial_id", "run_id", "round_no", "expr_hash", "expr", "params_json",
              "start_date", "end_date", "snapshot_id", "is_dryrun", "created_at", "status",
              "params_locked_at")
RESULT_COLS = ("trial_id", "ic_mean", "rank_ic_mean", "icir", "sharpe", "mdd",
               "turnover", "trades", "cost_adj_ret")
VERDICT_COLS = ("trial_id", "gate_id", "passed", "value", "threshold", "reason")

PENDING_STALE_HOURS = 1


def utcnow() -> str:
    return datetime.now(timezone.utc).astimezone().isoformat(timespec="seconds")


class Ledger:
    def __init__(self, path: Path | str = DEFAULT_PATH):
        self.path = Path(path)
        self.path.parent.mkdir(parents=True, exist_ok=True)
        self.conn = duckdb.connect(str(self.path))
        self._init_schema()
        self.recovered: list[str] = []

    # ------------------------------------------------------------ schema
    def _init_schema(self) -> None:
        c = self.conn
        c.execute("""
            CREATE TABLE IF NOT EXISTS trials (
                trial_id     VARCHAR PRIMARY KEY,
                run_id       VARCHAR NOT NULL,
                round_no     INTEGER NOT NULL,
                expr_hash    VARCHAR NOT NULL,
                expr         VARCHAR NOT NULL,
                params_json  VARCHAR,
                start_date   DATE,
                end_date     DATE,
                snapshot_id  VARCHAR,
                is_dryrun    BOOLEAN DEFAULT FALSE,
                created_at   TIMESTAMP,
                status       VARCHAR DEFAULT 'pending',
                params_locked_at VARCHAR
            )
        """)
        # T1（2026-11-18）：老库已存在，CREATE TABLE IF NOT EXISTS 不会补列 → 显式补。
        # DuckDB 2.0.0 支持 ADD COLUMN IF NOT EXISTS，重复执行幂等。
        c.execute("ALTER TABLE trials ADD COLUMN IF NOT EXISTS params_locked_at VARCHAR")
        c.execute("""
            CREATE TABLE IF NOT EXISTS results (
                trial_id     VARCHAR PRIMARY KEY,
                ic_mean      DOUBLE,
                rank_ic_mean DOUBLE,
                icir         DOUBLE,
                sharpe       DOUBLE,
                mdd          DOUBLE,
                turnover     DOUBLE,
                trades       DOUBLE,
                cost_adj_ret DOUBLE
            )
        """)
        c.execute("""
            CREATE TABLE IF NOT EXISTS verdicts (
                trial_id  VARCHAR NOT NULL,
                gate_id   VARCHAR NOT NULL,
                passed    BOOLEAN,
                value     DOUBLE,
                threshold VARCHAR,
                reason    VARCHAR
            )
        """)
        # ruling_8 DR8-01=C：RETIRED（passed=NULL/value=NULL）与 FAIL 必须能分开，
        # 否则「没对象可比对」在账本里长得跟「判过且通过」一样。
        c.execute("ALTER TABLE verdicts ADD COLUMN IF NOT EXISTS status VARCHAR")
        # ruling_11 D内部编号 04=A：G8 必须记下「跟谁比的」与「两侧数组指纹」。
        # 没有这两列时，两条不同比对对象的 rho 到 16 位完全相同也无法判定是自比对。
        c.execute("ALTER TABLE verdicts ADD COLUMN IF NOT EXISTS compared_factor_id VARCHAR")
        c.execute("ALTER TABLE verdicts ADD COLUMN IF NOT EXISTS self_sha12 VARCHAR")
        c.execute("ALTER TABLE verdicts ADD COLUMN IF NOT EXISTS other_sha12 VARCHAR")
        c.execute("CREATE INDEX IF NOT EXISTS idx_trials_hash ON trials(expr_hash)")
        c.execute("CREATE INDEX IF NOT EXISTS idx_trials_round ON trials(run_id, round_no)")

    # ------------------------------------------------------- 断电恢复
    def recover_stale(self) -> list[str]:
        """启动时扫描 pending 超 1 小时的 trial → 删除（不是补算）。"""
        cutoff = datetime.now().astimezone() - timedelta(hours=PENDING_STALE_HOURS)
        rows = self.conn.execute(
            "SELECT trial_id, created_at FROM trials WHERE status='pending'").fetchall()
        stale = [tid for tid, ts in rows if ts is not None and _as_aware(ts) < cutoff]
        if stale:
            self.conn.execute(
                f"DELETE FROM trials WHERE trial_id IN ({','.join(['?']*len(stale))})", stale)
            self.conn.execute(
                f"DELETE FROM results WHERE trial_id IN ({','.join(['?']*len(stale))})", stale)
        self.recovered = stale
        return stale

    # ------------------------------------------------------------ 读写
    def exists_hash(self, expr_hash: str, run_id: str | None = None) -> bool:
        """同一 expr_hash 是否已计入 trial（去重用）。"""
        if run_id:
            q = "SELECT count(*) FROM trials WHERE expr_hash=? AND run_id=?"
            return self.conn.execute(q, [expr_hash, run_id]).fetchone()[0] > 0
        return self.conn.execute(
            "SELECT count(*) FROM trials WHERE expr_hash=?", [expr_hash]).fetchone()[0] > 0

    def begin_trial(self, *, run_id: str, round_no: int, expr: str, expr_hash: str,
                    params: dict | None = None, start_date=None, end_date=None,
                    snapshot_id: str | None = None, dryrun: bool = False) -> str:
        """第 1 步：写 pending 行（单独事务）。"""
        tid = f"T-{uuid.uuid4().hex[:12]}"
        self.conn.execute(
            "INSERT INTO trials (trial_id, run_id, round_no, expr_hash, expr, params_json,"
            " start_date, end_date, snapshot_id, is_dryrun, created_at, status)"
            " VALUES (?,?,?,?,?,?,?,?,?,?,?,'pending')",
            [tid, run_id, round_no, expr_hash, expr,
             json.dumps(params or {}, ensure_ascii=False, sort_keys=True),
             _as_date(start_date), _as_date(end_date), snapshot_id, bool(dryrun), utcnow()],
        )
        return tid

    def finish_trial(self, trial_id: str, metrics: dict) -> None:
        """第 3 步：写 results 并置 done（同一事务）。"""
        c = self.conn
        c.execute("BEGIN TRANSACTION")
        try:
            c.execute(
                "INSERT INTO results (trial_id, ic_mean, rank_ic_mean, icir, sharpe, mdd,"
                " turnover, trades, cost_adj_ret) VALUES (?,?,?,?,?,?,?,?,?)",
                [trial_id, *[metrics.get(k) for k in RESULT_COLS[1:]]],
            )
            c.execute("UPDATE trials SET status='done' WHERE trial_id=?", [trial_id])
            c.execute("COMMIT")
        except Exception:
            c.execute("ROLLBACK")
            raise

    def write_verdicts(self, trial_id: str, verdicts: list) -> None:
        """verdicts 可重复覆盖同一 trial（先删后写，天然保证一 trial 一门一条）。"""
        c = self.conn
        c.execute("DELETE FROM verdicts WHERE trial_id=?", [trial_id])
        for v in verdicts:
            d = v.as_dict() if hasattr(v, "as_dict") else v
            p = d.get("passed")
            det = d.get("detail") or {}
            c.execute(
                "INSERT INTO verdicts (trial_id, gate_id, passed, value, threshold, reason, status,"
                " compared_factor_id, self_sha12, other_sha12)"
                " VALUES (?,?,?,?,?,?,?,?,?,?)",
                [trial_id, d["gate_id"], None if p is None else bool(p),
                 None if d.get("value") is None else float(d["value"]),
                 str(d.get("threshold", "")), str(d.get("reason", "")),
                 str(d.get("status", "ACTIVE")),
                 None if det.get("compared_factor_id") in (None, "") else str(det["compared_factor_id"]),
                 None if det.get("self_sha12") in (None, "") else str(det["self_sha12"]),
                 None if det.get("other_sha12") in (None, "") else str(det["other_sha12"])],
            )

    # ------------------------------------------------------------ 查询
    def count_trials(self, run_id: str | None = None, done_only: bool = True) -> int:
        q = "SELECT count(*) FROM trials WHERE 1=1"
        p: list = []
        if run_id:
            q += " AND run_id=?"
            p.append(run_id)
        if done_only:
            q += " AND status='done'"
        return int(self.conn.execute(q, p).fetchone()[0])

    def count_results(self, run_id: str | None = None) -> int:
        if run_id:
            q = ("SELECT count(*) FROM results r JOIN trials t USING(trial_id)"
                 " WHERE t.run_id=?")
            return int(self.conn.execute(q, [run_id]).fetchone()[0])
        return int(self.conn.execute("SELECT count(*) FROM results").fetchone()[0])

    def a1_check(self, run_id: str | None = None) -> dict:
        """A1：done trials == results，且不允许残留 pending。"""
        done = self.count_trials(run_id, done_only=True)
        results = self.count_results(run_id)
        pending = self.conn.execute(
            "SELECT count(*) FROM trials WHERE status='pending'"
            + (" AND run_id=?" if run_id else ""),
            ([run_id] if run_id else [])).fetchone()[0]
        return {
            "run_id": run_id,
            "trials_done": done,
            "results": results,
            "pending": int(pending),
            "ok": done == results and pending == 0,
        }

    def trials_df(self, run_id: str | None = None) -> pd.DataFrame:
        q = "SELECT * FROM trials"
        p: list = []
        if run_id:
            q += " WHERE run_id=?"
            p.append(run_id)
        return self.conn.execute(q + " ORDER BY created_at", p).df()

    def results_df(self, run_id: str | None = None) -> pd.DataFrame:
        q = ("SELECT r.*, t.expr, t.round_no, t.run_id FROM results r "
             "JOIN trials t USING(trial_id)")
        p: list = []
        if run_id:
            q += " WHERE t.run_id=?"
            p.append(run_id)
        return self.conn.execute(q + " ORDER BY t.created_at", p).df()

    def verdicts_df(self, run_id: str | None = None) -> pd.DataFrame:
        q = "SELECT v.* FROM verdicts v"
        p: list = []
        if run_id:
            q += " JOIN trials t USING(trial_id) WHERE t.run_id=?"
            p.append(run_id)
        return self.conn.execute(q, p).df()

    def mark_params_locked(self, run_id: str, ts: str | None = None) -> str:
        """锁定参数时间戳。写入后不可变（重复调用直接返回首次值）。

        T1（2026-11-18）：A6 要的证据形态是「params_locked_at 早于首条 trial」，
        所以调用点必须在**首条 trial 开跑之前**（P0 §2.1：不许边跑边调参）。
        晚于首条 trial 再补写，A6 会如实判 FAIL —— 这是记录事实，不是绕过判据。
        """
        ts = ts or datetime.now().isoformat(timespec="seconds")
        cur = self.conn.execute(
            "SELECT params_locked_at FROM trials WHERE run_id=? LIMIT 1", [run_id]
        ).fetchone()
        if cur is None:
            # run_id 在 trials 里一行都没有 → 锁写不进去。拒绝静默返回 ts：
            # 那会让调用方以为「参数已锁定」，而账本里查不到任何记录。
            raise ValueError(f"run_id={run_id} 不在 trials 表，无法锁参（拒绝静默成功）")
        if cur[0]:
            return cur[0]                      # 已锁，不可覆盖
        self.conn.execute(
            "UPDATE trials SET params_locked_at=? WHERE run_id=?", [ts, run_id]
        )
        return ts

    def dsr_denominator(self, run_id: str | None = None) -> int:
        """DSR 的分母：只数 done 的 trial。"""
        return self.count_trials(run_id, done_only=True)

    def close(self) -> None:
        self.conn.close()


# ------------------------------------------------------------ helpers ----

def _as_aware(ts) -> datetime:
    t = pd.Timestamp(ts).to_pydatetime()
    return t if t.tzinfo else t.astimezone()


def _as_date(v):
    if v is None:
        return None
    return pd.Timestamp(v).date()


if __name__ == "__main__":
    import sys
    led = Ledger(sys.argv[1] if len(sys.argv) > 1 else DEFAULT_PATH)
    stale = led.recover_stale()
    print(f"ledger: {led.path}")
    if stale:
        print(f"  清理 stale pending: {len(stale)} 条 → {stale}（应记入 _qa_report.md）")
    print(f"  trials(done) = {led.count_trials()}")
    print(f"  results      = {led.count_results()}")
    print(f"  A1 检查      = {led.a1_check()}")
    led.close()
