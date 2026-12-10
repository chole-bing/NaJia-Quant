# -*- coding: utf-8 -*-
r"""每日主流程（一键）：三通道入账 → 去重 → 绩效/归因 → verdict → 干预建议 → 复盘。

用法（在 quant\ 下）：
  python -m e.run_daily --date 2026-11-16 --account sim
  python -m e.run_daily --date 2026-11-16 --account sim --source fixtures
  python -m e.run_daily --date 2026-11-16 --account sim --demo-verdicts   # 4 档 verdict 演示
  python -m e.run_daily --lock on --reason "人工冻结" --operator 用户      # 全局锁
  python -m e.run_daily --lock status

产物：e/out/health_report.json（+ 每账户副本 + meta）、e/out/daily_review.md、
      e/out/interventions.json、e/e.db、e/snapshots/*.json
"""
from __future__ import annotations

import argparse
import json
import shutil
import sys
from datetime import datetime, timezone
from pathlib import Path

if __package__ in (None, ""):     # 允许 python e/run_daily.py 直接跑
    sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from e import review as R
from e import store
from e.config import CFG, FIXTURE_DIR
from e.ingest import csv_parser, dedup, ocr, paper
from e.ingest.account_state import load_state
from e.intervene import queue as Q
from e.intervene import rules as RU
from e.metrics import attribution as AT
from e.metrics import health as H
from e.metrics import perf as P


# ---------------------------------------------------------------- 交易日历
def trading_calendar(date_end: str | None = None) -> list[str]:
    """用基准 ETF 的真实行情日期当交易日历（只读）；取不到就退回库里的成交日。"""
    book = paper.PriceBook(use_parquet=False)
    series, _ = book.book_for(CFG.BASELINE_SYMBOL)
    days = sorted(d for d in series if not date_end or d <= date_end)
    return days


# ---------------------------------------------------------------- demo 数据（构造）
# 图案里 W=盈利一笔、L=亏损一笔；末尾的连亏决定 verdict。
# 长度限制：2×len(图案) ≤ 上线日到报告日之间的交易日数（否则会造出「早于上线日的成交」）。
DEMO_SPEC = {
    "P20260803-A-0001": "WWL" * 11,               # healthy：33 笔，赢多亏少、无连续亏损
    "P20260803-B-0002": "W" * 18 + "LL",          # watch：末尾连亏 2 笔
    "P20260803-C-0003": "W" * 16 + "LLLL",        # degraded：末尾连亏 4 笔
    "P20260803-A-0004": "W" * 13 + "L" * 7,       # broken：末尾连亏 7 笔
}
DEMO_LISTED_AT = "2026-08-03"


def demo_trades(account: str, date: str, calendar: list[str]) -> list[dict]:
    """确定性地构造 4 个策略的历史成交（用于 verdict 四档演示；源头标 constructed_demo）。

    成交日一律落在 [DEMO_LISTED_AT, date] 窗口内——不允许出现「早于上线日的成交」，
    否则 health 的样本天数与成交序列会互相矛盾。
    """
    window = [d for d in calendar if DEMO_LISTED_AT <= d <= date]
    out = []
    for sid, pat in DEMO_SPEC.items():
        n = len(pat)
        need = 2 * n
        if len(window) < need:
            raise RuntimeError(
                f"交易日窗口只有 {len(window)} 天，构造 {sid} 需要 {need} 天；"
                f"请把 --date 往后挪或缩短 demo 图案")
        days = window[-need:]
        for i, res in enumerate(pat):
            buy_d, sell_d = days[2 * i], days[2 * i + 1]
            sell_px = 1.05 if res == "W" else 0.97
            qty = 1000.0
            for side, d, px in (("buy", buy_d, 1.0), ("sell", sell_d, sell_px)):
                amount = qty * px
                out.append({
                    "account": account, "source_channel": "paper", "trade_date": d,
                    "symbol": "sh510050", "symbol_name": "上证50ETF",
                    "side": side, "qty": qty, "price": px, "amount": round(amount, 2),
                    "fee": max(round(amount * CFG.COMMISSION_RATE, 2), CFG.MIN_COMMISSION),
                    "strategy_id": sid, "factor_ids": "F_breadth",
                    "deal_no": f"DEMO-{sid}-{i}-{side}",
                    "valuation_source": "constructed_demo",
                })
    return out


# ---------------------------------------------------------------- 入账
def _fixture_files(date: str) -> tuple[list[Path], list[Path], list[Path]]:
    orders = sorted(f for f in FIXTURE_DIR.glob("orders_*.csv")
                    if f.stem.replace("orders_", "") <= date.replace("-", ""))
    csvs = sorted(FIXTURE_DIR.glob("broker_*.csv"))
    ocrs = sorted(FIXTURE_DIR.glob("ocr_*.txt"))
    return orders, csvs, ocrs


def ingest_all(date: str, account: str, source: str = "auto",
               csv_path: str | None = None, ocr_path: str | None = None,
               orders_path: str | None = None, db: str | None = None) -> dict:
    """三通道入账（paper 驱动 / csv 校验 / ocr 审计），返回记录与统计。

    账户状态（现金/持仓）只从 `db` 指向的账本只读推导，多份 orders 文件共用同一个
    state（逐笔累加）；风控在 `paper.simulate` 内部强制生效（M2/内部编号 01）。
    """
    real = paper.discover_orders()
    use_d = bool(real) and source in ("auto", "d_out")
    if orders_path:
        order_files = [Path(orders_path)]
    elif use_d:
        order_files = [f for f in real
                       if f.stem.replace("orders_", "") <= date.replace("-", "")]
    else:
        order_files, _, _ = _fixture_files(date)

    fills, traces, skips = [], [], []
    # 账本只读推导一次，整批（可能多份 orders 文件）共用，逐笔更新
    state = load_state(account, db)
    for f in order_files:
        orders = paper.load_orders(f, account)
        fl, sk, tr = paper.simulate(orders, account, state=state)
        for t in tr:
            t["orders_file"] = f.name
        fills.extend(fl)
        traces.extend(tr)
        skips.extend(sk)

    _, fixture_csvs, fixture_ocrs = _fixture_files(date)
    csv_files = [Path(csv_path)] if csv_path else (fixture_csvs if not use_d else [])
    ocr_files = [Path(ocr_path)] if ocr_path else (fixture_ocrs if not use_d else [])
    csv_recs, csv_meta = [], []
    for f in csv_files:
        recs, skipped = csv_parser.load(f, account)
        csv_recs.extend(recs)
        csv_meta.append({"file": str(f), "parsed": len(recs), "skipped": skipped[:5]})
    ocr_recs, ocr_meta = [], []
    for f in ocr_files:
        recs, meta = ocr.read(f, account, trade_date=None)
        ocr_recs.extend(recs)
        ocr_meta.append(meta)

    all_recs = fills + csv_recs + ocr_recs
    all_recs, dedup_report = dedup.dedup(all_recs, account=account)
    return {
        "date": date, "account": account,
        "source": "d_out" if use_d else "fixtures",
        "orders_files": [str(f) for f in order_files],
        "records": all_recs, "fills": fills, "traces": traces, "skips": skips,
        "dedup": dedup_report, "csv_meta": csv_meta, "ocr_meta": ocr_meta,
        "counts": {"paper": len(fills), "csv": len(csv_recs), "ocr": len(ocr_recs),
                   "kept": dedup_report["kept"]},
    }


def _guard_new_trades(conn, records: list[dict], *, out_dir: Path, date: str,
                      account: str) -> dict:
    """内部编号 01 / D内部编号 01(B) + 内部编号 02（2026-11-26 分级）：新成交 order_id 校验。

    * **paper**（驱动通道，order_id 由 order_trace 派生）缺 order_id → 抛
      `TraceContractError`，整批不落库（保持 D内部编号 01-B 原意）。
    * **csv_export / ocr_screenshot**（真实通道，当前无 order_id 来源）→ **标记 + 告警**：
      逐笔 `order_id_source='unavailable'`，不整批中断；告警计数落
      `guard_new_trades.json` + `audit_log(kind=order_id_guard_warn)` + 日更 digest。
    * **未知通道** → 硬失败（不许因未登记就静默放行）。

    升级期限见 `e/order_contract.py::ORDER_ID_SOFT_DEADLINE`（2026-12-31）：
    到期仍未补齐 order_id 来源的通道，必须从 SOFT 移入 HARD 恢复硬失败。
    历史（2026-11-19 及以前）不追溯，已冻结在 trace_backfill_unavailable 旁表。
    """
    from e import order_contract as OC
    rep = OC.guard_new_trades(records)

    # 内部编号 / P48：接线「成交物理守卫」——把 trade_dedup 从死代码接成真调用方（元规则 47）。
    # 只读检测（负持仓 / 缺单号 / 重复 ingest）落盘告警，**不硬拦、不改账本**：
    # 软通道无单号合法、历史脏数据属 L3 待老板裁决，硬拦会误伤正常日更。
    try:
        from e import trade_dedup as TD
        _cols = "account,trade_date,symbol,side,qty,price,status,deal_no,dedup_status"
        _existing = [dict(zip(_cols.split(","), row))
                     for row in conn.execute(f"SELECT {_cols} FROM trades")]
        _phys = TD.guard_physics(_existing, records, account=account)
        (out_dir / "trade_physics_guard.json").write_text(
            json.dumps({"date": date, "account": account, **_phys},
                       ensure_ascii=False, indent=2), encoding="utf-8")
        store.audit(conn, account, "trade_physics_guard",
                    date, {k: _phys[k] for k in ("negative", "null_deal_no", "duplicates", "stats")})
        if not _phys["ok"]:
            print(f"[WARN] trade_physics_guard: 负持仓={_phys['negative']} "
                  f"缺单号={len(_phys['null_deal_no'])} 重复={len(_phys['duplicates'])} "
                  f"（只读告警，见 trade_physics_guard.json；修复待老板裁决）", file=sys.stderr)
        rep["trade_physics"] = _phys
    except Exception as _e:  # 守卫自身故障不许吞，也不许中断日更：记进报告
        (out_dir / "trade_physics_guard.json").write_text(
            json.dumps({"date": date, "account": account, "error": str(_e),
                        "ok": None}, ensure_ascii=False, indent=2), encoding="utf-8")
        print(f"[WARN] trade_physics_guard 自身异常：{_e}", file=sys.stderr)

    if rep["warnings"]:
        payload = {
            "date": date, "account": account,
            "since": rep["since"], "checked": rep["checked"],
            "warnings": rep["warnings"],
            "soft_channels": rep["soft_channels"],
            "soft_deadline": rep["soft_deadline"],
            "marked": rep["missing_soft"],
        }
        (out_dir / "guard_new_trades.json").write_text(
            json.dumps(payload, ensure_ascii=False, indent=2), encoding="utf-8")
        store.audit(conn, account, "order_id_guard_warn", date, payload)
        print(f"[WARN] order_id_guard: {rep['warnings']}/{rep['checked']} 笔缺 order_id "
              f"（软通道 {rep['soft_channels']}，已标记 order_id_source=unavailable；"
              f"须在 {rep['soft_deadline']} 前补齐来源，否则恢复硬失败）", file=sys.stderr)
    return rep


def _write_traces(conn, account: str, traces: list[dict], date: str) -> int:
    """写指令表：先逐行补契约字段并校验，全批通过才落库（缺一即抛，整批回滚）。

    M3 / 内部编号 03：五字段 + reason_trace 由 e.order_contract 单点生成；
    校验失败抛 TraceContractError，不做「记日志继续」。
    """
    from e import order_contract as OC

    phash = OC.params_hash()
    stamp = OC.datetime.now(OC.timezone.utc).replace(microsecond=0).isoformat()
    prepared = []
    for t in traces:
        row = {**t, "account": account, "created_at": stamp}
        row["valid_until"] = OC.valid_until_for(row["trade_date"])
        # 内部编号 B02（内部轮次复核后改）：operator **只取调用方显式传入的字段**；没给 →
        # unknown_legacy，并把「来源未提供」写进 reason_trace（不再按 reason 文本猜）。
        raw_op = row.get("operator")
        row["operator"] = OC.normalize_operator(raw_op)
        row["reason_trace"] = OC.build_reason_trace(row, phash=phash, operator=raw_op)
        prepared.append(row)
    ids = OC.next_order_ids(conn, prepared) if prepared else {}
    for row in prepared:
        k = (account, row["trade_date"], row.get("strategy_id") or "", row.get("symbol") or "",
             row.get("side") or "", row.get("decision") or "")
        row["order_id"] = ids.get(k)
    # 内部编号：**重跑同一天不许覆盖指令历史**。INSERT OR REPLACE 会把旧行的
    # fill_status / order_id 换成这次重算的值，于是同一笔在 trades 里是 filled、
    # 在 order_trace 里变成 suppressed（内部编号 实测：11-30 两天互相矛盾）。
    # 已存在的键一律保留原行，只补新键；被跳过的条数如实返回，不静默。
    def _key(r):
        return (account, r["trade_date"], r.get("strategy_id") or "", r.get("symbol") or "",
                r.get("side") or "", r.get("decision") or "")

    existing = {(r[0], r[1], r[2] or "", r[3], r[4], r[5] or "") for r in conn.execute(
        "SELECT account,trade_date,strategy_id,symbol,side,IFNULL(decision,'') "
        "FROM order_trace WHERE trade_date=?", (date,)).fetchall()}
    fresh, kept = [], 0
    for r in prepared:
        if _key(r) in existing:
            kept += 1
        else:
            fresh.append(r)
    prepared = fresh
    if kept:
        print(f"[trace] 已存在 {kept} 条同日同键指令 → 保留原行不覆盖（重跑不许改历史）")
    n = 0
    with conn:
        for row in prepared:                  # audit_log 先写，拿回 A 号（事务内，失败同批回滚）
            row["audit_id"] = OC.audit_row_and_id(conn, account, row["order_id"], {
                "source": "run_daily", "trade_date": row["trade_date"],
                "strategy_id": row.get("strategy_id"), "symbol": row.get("symbol"),
                "side": row.get("side"), "decision": row.get("decision")})
        for row in prepared:                  # 全批校验，任一失败即整批回滚
            OC.check_row(row)
        for row in prepared:
            conn.execute(
                "INSERT OR REPLACE INTO order_trace(account,trade_date,strategy_id,symbol,"
                "symbol_name,side,decision,reason,s0,s_final,top_layer,events,f_factors,qty,"
                "fill_date,fill_price,fill_status,created_at,order_id,valid_until,audit_id,"
                "reason_trace,operator) "
                "VALUES(?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)",
                (account, row.get("trade_date"), row.get("strategy_id"), row.get("symbol"),
                 row.get("symbol_name"), row.get("side"), row.get("decision"),
                 row.get("reason"), row.get("s0"), row.get("s_final"), row.get("top_layer"),
                 row.get("events"), row.get("f_factors"), row.get("qty"), row.get("fill_date"),
                 row.get("fill_price"), row.get("fill_status"), stamp, row["order_id"],
                 row["valid_until"], row["audit_id"], row["reason_trace"],
                 row.get("operator")))
            n += 1
    return n


# ---------------------------------------------------------------- 干预产物
#: 已下发（含已回滚）的状态。产物里的 `pending` 只装**未终结**指令，
#: 这三种状态必须单独导出，否则界面的「干预账本」看不到任何历史
#: （2026-11-19 之前就是这样：库里 applied 了，产物里永远是 applied 0 条）。
EXECUTED_STATES = ("applied", "verified", "rolled_back")


def _executed_rows(conn, account: str, limit: int = 20) -> list[dict]:
    """从 e.db 读已下发指令（真源），附带当前生效权重，供「回滚后是否复原」核对。"""
    marks = ",".join("?" * len(EXECUTED_STATES))
    rows = conn.execute(
        f"SELECT id,strategy_id,action,params_json,state,source_channel,reason,trigger,"
        f"state_hist,snapshot_path,effect_json,created_at,approved_by,applied_at,"
        f"verified_at,rolled_back_at FROM interventions "
        f"WHERE account=? AND state IN ({marks}) ORDER BY created_at DESC LIMIT ?",
        (account, *EXECUTED_STATES, limit)).fetchall()
    out = []
    for r in rows:
        d = dict(r)
        d["params"] = json.loads(d.pop("params_json") or "{}")
        d["state_hist"] = json.loads(d["state_hist"] or "[]")
        d["effect"] = json.loads(d["effect_json"]) if d.get("effect_json") else None
        d.pop("effect_json", None)
        st = store.get_strategy(conn, account, d["strategy_id"]) or {}
        d["weight_now"] = st.get("weight_coeff")
        out.append(d)
    return out


def _pending_rows(conn, account: str) -> list[dict]:
    """未终结指令 → 产物里的 pending（待审批清单）。"""
    pending = Q.list_by_state(conn, account, ("pending", "cooling", "verifying", "approved"))
    return [{
        "id": iv["id"], "strategy_id": iv["strategy_id"], "action": iv["action"],
        "params": iv["params"], "state": iv["state"], "source_channel": iv["source_channel"],
        "reason": iv["reason"], "trigger": iv["trigger"],
        "created_at": iv["created_at"], "expire_at": iv["expire_at"],
    } for iv in pending]


def export_interventions(conn, account: str, out_dir: Path, date: str, *,
                         ivts: list, sup: list, proposed: int,
                         scan_note: str = "") -> dict:
    """写 e/out/interventions.json（唯一写点，正式产物不许手改）。

    结构：
      pending   —— 未终结指令（待审批清单，界面队列读这里）
      executed  —— 已下发/已回滚指令（干预账本历史，按库实时导出）
    """
    executed = _executed_rows(conn, account)
    payload = {
        "date": date, "account": account, "generated_at": store.iso(),
        "lock": store.lock_get(conn),
        "pending": ivts,
        "executed": executed,
        "counts": {"pending": len(ivts), "proposed": proposed, "suppressed": len(sup),
                   "executed": len(executed)},
        "suppressed": sup,
        "scan_note": scan_note,
    }
    out_dir.mkdir(parents=True, exist_ok=True)
    (out_dir / "interventions.json").write_text(
        json.dumps(payload, ensure_ascii=False, indent=2), encoding="utf-8")
    return payload


# ---------------------------------------------------------------- 主流程
def data_cutoff(conn, account: str) -> str:
    """账本 e/e.db 的数据截止日 = max(trades.trade_date)，YYYY-MM-DD；无成交返回空串。

    内部编号 02：产物日期必须代表「数据截止日」，不许沿用上一份报告的日期。
    """
    row = conn.execute(
        "SELECT max(substr(cast(trade_date as varchar),1,10)) FROM trades WHERE account=?",
        (account,)).fetchone()
    return str(row[0] or "") if row else ""


def sync_mirror(conn, account: str) -> dict:
    """把顶层 `e/out/health_report*.json` 对齐到「最新可用切片」，date 取数据截止日。

    改前（2026-11-27 实测）：顶层 date=2026-11-16 而账本末日 2026-11-19，落后 3 天——
    因为顶层只是 11-16 那次日更的 copy，之后没人再写。
    现在：取 e/out/<date>/ 里 <= cutoff 的最新切片为源，copy 后把 date 改写成 cutoff
    （切片日期 == cutoff 时改写是幂等的），并在 meta 里写明 data_cutoff / stale_days。
    """
    cutoff = data_cutoff(conn, account)
    if not cutoff:
        return {"synced": False, "reason": "账本无成交，无法确定数据截止日"}
    slices = []
    for p in sorted(CFG.OUT_DIR.glob("*/health_report.json")):
        d = p.parent.name
        if len(d) == 10 and d[4] == "-" and d <= cutoff:
            slices.append((d, p))
    if not slices:
        return {"synced": False, "reason": f"e/out 下无 <= {cutoff} 的切片"}
    src_date, src = slices[-1]
    rep = json.loads(src.read_text(encoding="utf-8"))
    rep["date"] = cutoff
    for name in ("health_report.json", f"health_report_{account}.json"):
        (CFG.OUT_DIR / name).write_text(
            json.dumps(rep, ensure_ascii=False, indent=2), encoding="utf-8")
    meta_p = CFG.OUT_DIR / "health_report.meta.json"
    meta = {}
    if meta_p.exists():
        try:
            meta = json.loads(meta_p.read_text(encoding="utf-8"))
        except Exception:                                    # noqa: BLE001
            meta = {}
    stale_days = None
    try:
        from datetime import date as _date
        y, m, d = (int(x) for x in cutoff.split("-"))
        stale_days = (_date.today() - _date(y, m, d)).days
    except Exception:                                        # noqa: BLE001
        stale_days = None
    meta.update({
        "date": cutoff,
        "data_cutoff": cutoff,
        "slice_date": src_date,
        "stale_days": stale_days,
        "note": (f"数据截止 {cutoff}：本产物由切片 {src_date} 同步而来；"
                 f"距今天 {stale_days} 天无新成交（不是生成失败）。"
                 if src_date != cutoff else
                 f"数据截止 {cutoff}：切片与截止日一致。"),
    })
    meta_p.write_text(json.dumps(meta, ensure_ascii=False, indent=2), encoding="utf-8")
    return {"synced": True, "cutoff": cutoff, "slice_date": src_date,
            "stale_days": stale_days, "mirror": str(CFG.OUT_DIR / "health_report.json")}


def run(date: str, account: str, *, source: str = "auto", db: str | None = None,
        out: str | None = None, csv_path: str | None = None,
        ocr_path: str | None = None, orders_path: str | None = None,
        demo: bool = False, reconcile: bool | None = None) -> dict:
    if account not in CFG.ACCOUNTS:
        raise ValueError(f"非法 account：{account}")
    if reconcile is None:
        reconcile = bool(CFG.RECONCILE_ENABLED)
    started_at = datetime.now(timezone.utc).astimezone().isoformat(timespec="seconds")
    conn = store.connect(db or CFG.DB_PATH)
    # 内部编号 / D内部编号 04-A：一天一份切片。显式传 out 时用于自检/夹具（不改语义）；
    # 默认产出落到 e/out/<trade_date>/，顶层 e/out/ 只作「最新一份」镜像，
    # 供 ui/api 等既有消费方继续读（不破坏旧路径）。
    dated_dir = CFG.OUT_DIR / date
    out_dir = Path(out) if out else dated_dir
    out_dir.mkdir(parents=True, exist_ok=True)
    prev_report = None
    rep_path = out_dir / "health_report.json"
    if rep_path.exists():
        try:
            prev = json.loads(rep_path.read_text(encoding="utf-8"))
            if prev.get("account") == account:
                prev_report = prev
        except Exception:
            prev_report = None

    # ① 入账
    ing = ingest_all(date, account, source, csv_path, ocr_path, orders_path, db=db)
    recs = list(ing["records"])
    if demo:
        cal_full = trading_calendar(date)
        recs += demo_trades(account, date, cal_full)
        for sid in DEMO_SPEC:
            store.ensure_strategy(conn, account, sid, DEMO_LISTED_AT)
    # 内部编号 / 内部编号 A（老板 2026-12-10 裁定）：顺序改为
    #   ① 先落指令表（order_id 在 _write_traces 里由 next_order_ids 生成）
    #   ② 成交侧按六元键 (account, 信号日, strategy, symbol, side, decision) 反查回填
    #   ③ 再跑守卫（取不到号的仍硬失败，牙齿不松）
    # 守卫失败时回滚本次**新增**的指令行（只删 rowid 大于快照且同日期的行），
    # 保持「守卫不过 → 成交账不前进」的旧语义；历史行与已存在行一律不动。
    _rowid_before = conn.execute(
        "SELECT IFNULL(MAX(rowid),0) FROM order_trace").fetchone()[0]
    _write_traces(conn, account, ing["traces"], date)
    from e import order_contract as _OC
    _look = _OC.resolve_fill_order_ids(conn, recs)
    print(f"[order_id] 反查回填 {_look['n_resolved']} 笔 / 未命中 {_look['n_missed']} 笔"
          f"（未命中由守卫硬拦）")
    try:
        guard = _guard_new_trades(conn, recs, out_dir=out_dir, date=date, account=account)
    except Exception:
        # 按 rowid 回滚本次**全部**新增指令行：一次日更里的 trace 会带 T+1 成交日
        # （信号日与成交日跨日），按 trade_date 过滤会漏删（内部编号 实测踩到），故只认 rowid。
        with conn:
            conn.execute("DELETE FROM order_trace WHERE rowid>?", (_rowid_before,))
        raise
    store.upsert_trades(conn, recs)

    # ② 策略注册（listed_at = 最早信号日）
    first_sig: dict[str, str] = {}
    for t in ing["traces"]:
        sid = t["strategy_id"]
        if t.get("trade_date") and (sid not in first_sig or t["trade_date"] < first_sig[sid]):
            first_sig[sid] = t["trade_date"]
    for sid, d in first_sig.items():
        store.ensure_strategy(conn, account, sid, d)
    # 只有驱动层（paper/csv）的成交才能让一个策略进入健康度判定；
    # 只在 OCR 里出现过的策略不注册——OCR 不参与判定（P-E §2.1）。
    for t in store.get_trades(conn, account):
        if t["source_channel"] in CFG.DRIVING_CHANNELS:
            store.ensure_strategy(conn, account, t["strategy_id"], t["trade_date"])

    # ③ 指标
    kept = store.get_trades(conn, account)
    acct_m = P.metrics(kept, account)
    attr = AT.attribute(kept, account)

    # ④ verdict
    calendar = trading_calendar(date) or sorted({t["trade_date"] for t in kept})
    entries = []
    for s in store.all_strategies(conn, account):
        sid = s["strategy_id"]
        m = P.metrics(kept, account, strategy_id=sid)
        listed = s.get("listed_at") or m["first_trade_date"] or date
        n_days = len([d for d in calendar if listed <= d <= date])
        locked = store.is_broken_locked(conn, account, sid)
        info = H.classify(m, n_days, broken_locked=locked,
                          since_broken=s.get("broken_at"))
        if info["verdict"] == "broken" and not locked:
            store.mark_broken(conn, account, sid)
        prev = None
        if prev_report:
            prev = next((x for x in prev_report.get("strategies", [])
                         if x.get("strategy_id") == sid), None)
        since = H.resolve_since(prev, info["verdict"], date)
        entries.append(H.entry(sid, info, m, since))

    level = H.account_level(acct_m["equity_curve"])
    report = H.build_report(date, account, entries, level)
    rep_path.write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8")
    (out_dir / f"health_report_{account}.json").write_text(
        json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8")
    meta = {
        "generated_at": store.iso(), "date": date, "account": account,
        "data_source": ing["source"], "counts": ing["counts"],
        "constructed_demo": bool(demo), "lock": store.lock_get(conn),
        "order_id_guard": {"since": guard["since"], "checked": guard["checked"],
                           "hard_blocked": len(guard["missing_hard"]),
                           "warnings": guard["warnings"],
                           "soft_channels": guard["soft_channels"],
                           "soft_deadline": guard["soft_deadline"]},
        "ingest_files": {"orders": ing["orders_files"],
                         "csv": ing["csv_meta"], "ocr": ing["ocr_meta"]},
        "note": "health_report.json 严格按 P-E §3.1 字段；本文件是它的来源与方法说明（非 D 依赖）",
        "d_note": ["strategies[].rolling_ir_20d/60d 在 verdict=warmup 时为 null"
                   "（样本不足 20 个交易日，P-E §3.1），D 需按 null 处理",
                   "weight_coeff 是 E 的建议权重（= verdict 表系数）；真正下发生效的权重见 "
                   "strategy_state 表（需人工批准 intervene 指令后才会变）",
                   "account_level.mdd 是该账户全历史最大回撤，exposure 是报告日收盘敞口"],
        "thresholds": {k: getattr(CFG, k) for k in (
            "WARMUP_MIN_TRADING_DAYS", "CONSEC_WATCH", "CONSEC_DEGRADED",
            "CONSEC_BROKEN", "MDD_WATCH", "MDD_DEGRADED", "MDD_BROKEN",
            "IR_SLIP", "WEIGHT_COEFF")},
    }
    (out_dir / "health_report.meta.json").write_text(
        json.dumps(meta, ensure_ascii=False, indent=2), encoding="utf-8")

    # ⑤ 干预建议 → 队列
    today = date
    today_ch: dict[str, int] = {}
    for t in kept:
        if t["trade_date"] >= today:
            today_ch[t["source_channel"]] = today_ch.get(t["source_channel"], 0) + 1
    if not today_ch:   # 当日无成交时，用最近一批成交判断通道
        last = max((t["trade_date"] for t in kept), default=None)
        for t in kept:
            if t["trade_date"] == last:
                today_ch[t["source_channel"]] = today_ch.get(t["source_channel"], 0) + 1

    # 每周强制对账（T-17）：paper 持仓 vs csv 持仓，差异超阈 → 暂停自动干预
    rec = None
    if reconcile:
        all_rows = store.get_trades(conn, account, status=None)
        paper_rows = [t for t in all_rows if t["source_channel"] == "paper"
                      and t["dedup_status"] == "kept"]
        csv_rows = [t for t in all_rows if t["source_channel"] == "csv_export"]
        rec = P.reconcile_rate(paper_rows, csv_rows)
        if not rec["ok"]:
            store.state_set(conn, "reconcile_lock", True)
            store.audit(conn, account, "reconcile_fail", date, rec)

    scanned = RU.scan(conn, account, date, entries, today_ch)
    enq = RU.enqueue_all(conn, scanned)
    ivts = _pending_rows(conn, account)
    sup = [{"id": x.get("id"), "strategy_id": x.get("strategy_id"),
            "reason": x.get("reason")} for x in enq if x.get("status") == "suppressed"]
    sup += [{"strategy_id": x.get("strategy_id"), "reason": x.get("reason")}
            for x in scanned["skipped"]]
    export_interventions(
        conn, account, out_dir, date, ivts=ivts, sup=sup,
        proposed=len(scanned["proposals"]),
        scan_note=(f"本次 {date} 扫描：proposals {len(scanned['proposals'])} 条 / "
                   f"suppressed {len(sup)} 条"))

    # ⑥ 复盘（五节）
    last_sig = max((t["trade_date"] for t in ing["traces"] if t.get("trade_date")),
                   default=None)
    traces_today = [t for t in ing["traces"] if t.get("trade_date") == last_sig]
    raises = [
        "RAISE-01 PTrade 能否导出交割单 CSV（未验）→ csv 通道当前用夹具/人工导入，paper 仍为主线",
        "RAISE-25 截图无手续费列时如何补（E：默认费率补 + 标 unknown），且本机无 OCR 引擎"
        "（pytesseract/tesseract 未装），ocr 通道只能吃旁路文本",
        "RAISE-09 F 因子阈值未校准（dry 期只记录不折减，E 不据此降权）",
        "E-RAISE-A：D 已产出 d/out/orders_*.csv（实测 orders_20231229.csv 437 行），但缺 "
        "side / strategy_id / s0 / s_final 列 → 第 2 节降级为 F 层摘要、方向按 buy 推断；"
        "D 补齐这几列后自动恢复逐标的解释（无需改 E）",
    ]
    ctx = {
        "date": date, "account": account, "generated_at": store.iso(),
        "ingest": ing["counts"], "account_metrics": acct_m, "attribution": attr,
        "baseline": P.baseline_return(CFG.BASELINE_SYMBOL,
                                      acct_m["first_trade_date"], acct_m["last_trade_date"]),
        "entries": entries, "prev_entries": {
            x["strategy_id"]: x for x in (prev_report or {}).get("strategies", [])},
        "traces": traces_today, "fills": [f for f in ing["fills"] if f["trade_date"] == date],
        "d_f": R.d_factors(date), "d_b": R.d_breadth(date),
        "d_alerts": R.d_alerts(date),
        "suspects": R.probe_suspects(),
        "interventions": ivts, "suppressed": sup, "raises": raises,
        "conflicts": [], "lock": store.lock_get(conn), "reconcile": rec,
    }
    if demo:
        ctx["raises"] = [f"⚠ 本次为 verdict 演示：含 4 个构造策略"
                         f"（{', '.join(DEMO_SPEC)}，valuation_source=constructed_demo）"] + raises
    text = R.write(out_dir / "daily_review.md", ctx)

    # 一天一份切片之后，顶层 e/out/ 保留「最新一份」镜像。
    # 只做 copy，不做软链（Windows 无权限时会静默失败）；消费方仍读顶层。
    mirror = []
    if out_dir.resolve() != CFG.OUT_DIR.resolve():
        CFG.OUT_DIR.mkdir(parents=True, exist_ok=True)
        for name in ("health_report.json", f"health_report_{account}.json",
                     "health_report.meta.json", "daily_review.md", "interventions.json",
                     "guard_new_trades.json"):
            src = out_dir / name
            if src.exists():
                shutil.copy2(src, CFG.OUT_DIR / name)
                mirror.append(str(CFG.OUT_DIR / name))

    # 内部编号 02：顶层镜像的 date 必须等于数据截止日（max(trades.trade_date)），
    # 不许留在上一次日更的日期上。显式 out 是自检/夹具路径，不碰顶层镜像。
    if out is None:
        try:
            mirror_sync = sync_mirror(conn, account)
        except Exception as exc:                             # noqa: BLE001
            mirror_sync = {"synced": False, "reason": f"{type(exc).__name__}: {exc}"}
    else:
        mirror_sync = {"synced": False, "reason": "显式 out：不触碰顶层镜像"}

    digest = {
        "date": date, "account": account, "source": ing["source"],
        "ingest": ing["counts"], "dedup": ing["dedup"],
        "verdicts": {e["strategy_id"]: e["verdict"] for e in entries},
        "weights": {e["strategy_id"]: e["weight_coeff"] for e in entries},
        "account_level": level,
        "pending_interventions": len(ivts), "suppressed": len(sup),
        "order_id_guard": {"checked": guard["checked"], "warnings": guard["warnings"],
                           "hard_blocked": len(guard["missing_hard"]),
                           "soft_deadline": guard["soft_deadline"]},
        "order_id_lookup": {"resolved": _look["n_resolved"],
                            "missed": _look["n_missed"],
                            "ids": [x["order_id"] for x in _look["resolved"]][:20]},
        "lock": store.lock_get(conn), "reconcile": rec,
        "out": [str(rep_path), str(out_dir / "daily_review.md"),
                str(out_dir / "interventions.json")],
        "review_chars": len(text),
        "mirror_sync": mirror_sync,
    }
    # M5：日更落盘必须同时产出 d/out/<date>/ 并追加账本，任一步失败即抛（进程 exit≠0）。
    # 只有默认路径（未显式传 out，即真实日更）才记账；显式 out 是自检/夹具路径，不污染账本。
    if out is None:
        from e import ledger as L
        status, frontier = L.run_status(date)
        d_dir = L.write_slice(date, account, out_dir, status, frontier)
        dup = L.has_active_daily(date, account)
        if dup:
            # 内部编号 34 幂等：同 date+account 已有 ok/partial 行则不重复追加
            print(f"LEDGER_SKIP=duplicate date={date} account={account} exists={dup}")
            digest["ledger"] = f"skipped_duplicate:{dup}"
        else:
            L.append_run_row(
                L.new_run_id(account), f"daily-{date}",
                started_at, L._now(), 0, f"d/out/{date}", "e.run_daily",
                json.dumps({"date": date, "account": account, "status": status,
                            "frontier": frontier.get("frontier"),
                            "review_chars": len(text)}, ensure_ascii=False),
                status)
            digest["ledger"] = "appended"
        digest["d_out"] = str(d_dir)
        digest["frontier"] = frontier
        digest["status"] = status
    return digest


# ---------------------------------------------------------------- CLI
def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description="E 屏每日复盘主流程")
    ap.add_argument("--date", default=store.now_utc().date().isoformat())
    ap.add_argument("--account", default=CFG.DEFAULT_ACCOUNT, choices=CFG.ACCOUNTS)
    ap.add_argument("--source", default="auto", choices=("auto", "d_out", "fixtures"))
    ap.add_argument("--csv", dest="csv_path", default=None, help="券商交割单路径")
    ap.add_argument("--ocr", dest="ocr_path", default=None, help="截图或 OCR 旁路文本")
    ap.add_argument("--orders", dest="orders_path", default=None, help="指定 orders CSV")
    ap.add_argument("--db", default=None)
    ap.add_argument("--out", default=None)
    ap.add_argument("--demo-verdicts", action="store_true",
                    help="注入 4 个构造策略，演示 healthy/watch/degraded/broken")
    ap.add_argument("--lock", default=None, choices=("on", "off", "status"))
    ap.add_argument("--reconcile", dest="reconcile", action="store_true", default=None,
                    help="本周强制对账 paper↔csv，差异 >1%% 暂停自动干预（T-17）")
    ap.add_argument("--no-reconcile", dest="reconcile", action="store_false")
    ap.add_argument("--reason", default="")
    ap.add_argument("--operator", default="")
    ap.add_argument("--interventions-only", action="store_true",
                    help="只按 e.db 刷新 e/out/interventions.json（含 executed 历史），"
                         "不重跑入账/健康度/扫描")
    a = ap.parse_args(argv)

    conn = store.connect(a.db or CFG.DB_PATH)
    if a.lock in ("on", "off"):
        if not a.operator:
            print("E_HUMAN_REQUIRED: 全局锁必须写 --operator（人工）", file=sys.stderr)
            return 2
        st = Q.lock_set(conn, a.lock == "on", a.reason, a.operator)
        print(json.dumps({"lock": st}, ensure_ascii=False))
        if a.lock == "on":
            return 0
    elif a.lock == "status":
        print(json.dumps({"lock": store.lock_get(conn)}, ensure_ascii=False))
        return 0

    if a.interventions_only:
        # 只刷新产物，不动库里的业务数据。pending 与 executed 都按库实时导出；
        # 扫描类字段（suppressed / proposed）沿用上一次产物的扫描结论，并在 scan_note 里写明来源。
        out_dir = Path(a.out or CFG.OUT_DIR)
        prev = {}
        prev_p = out_dir / "interventions.json"
        if prev_p.exists():
            try:
                prev = json.loads(prev_p.read_text(encoding="utf-8"))
            except Exception:
                prev = {}
        payload = export_interventions(
            conn, a.account, out_dir, a.date,
            ivts=_pending_rows(conn, a.account),
            sup=prev.get("suppressed") or [],
            proposed=int((prev.get("counts") or {}).get("proposed") or 0),
            scan_note=(f"本次只刷新指令状态（--interventions-only，{store.iso()}）："
                       f"未重跑入账/健康度/扫描；suppressed 与 proposed 沿用 "
                       f"{prev.get('generated_at') or '无上次产物'} 的扫描结论"))
        print(json.dumps({"date": payload["date"], "account": payload["account"],
                          "counts": payload["counts"],
                          "pending_states": [x["state"] for x in payload["pending"]],
                          "executed_states": [x["state"] for x in payload["executed"]],
                          "out": str(out_dir / "interventions.json")},
                         ensure_ascii=False, indent=2))
        return 0

    digest = run(a.date, a.account, source=a.source, db=a.db, out=a.out,
                 csv_path=a.csv_path, ocr_path=a.ocr_path, orders_path=a.orders_path,
                 demo=a.demo_verdicts, reconcile=a.reconcile)
    print(json.dumps(digest, ensure_ascii=False, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
