# -*- coding: utf-8 -*-
r"""E 模块一键自检：P-E §九 七条 + P0 §4.3 第 22 条（自检必须含真实输入）。

用法（在 quant\ 下）：
    python -m e.selftest
退出码 0 = 全过；非 0 = 有条目 FAIL（逐条打印 FAIL 名称）。

所有临时库/产物写在 `%TEMP%`（进程级指向 `E:\_NAJIA_TMP`）下的独立临时目录，**不碰 e/out
交付物与 e/e.db，也不在仓库内留任何 .db**（00 §七：临时文件只写 E:\_NAJIA_TMP）。
"""
from __future__ import annotations

import json
import os
import shutil
import sys
import tempfile
import traceback
from datetime import datetime, timedelta, timezone
from pathlib import Path

if __package__ in (None, ""):
    sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from e import review as R
from e import run_daily as RD
from e import store
from e.config import CFG, FIXTURE_DIR
from e.ingest import dedup, ocr, paper
from e.intervene import apply as A
from e.intervene import queue as Q
from e.intervene import rules as RU
from e.metrics import health as H
from e.metrics import perf as P

TMP = Path(tempfile.gettempdir()) / "_selftest_tmp"   # 占位，main() 里换成本次运行的临时目录
DATE = "2026-11-16"
T0 = datetime(2026, 11, 16, 9, 0, tzinfo=timezone.utc)
RESULTS: list[tuple[str, str, str]] = []


def record(item: str, fn) -> None:
    try:
        ev = fn()
        RESULTS.append((item, "PASS", ev or ""))
        print(f"[PASS] {item} :: {ev}")
    except Exception as e:
        tb = traceback.format_exc(limit=3).strip().splitlines()[-3:]
        RESULTS.append((item, "FAIL", f"{type(e).__name__}: {e}"))
        print(f"[FAIL] {item} :: {type(e).__name__}: {e}")
        for line in tb:
            print(f"       {line}")


# ---------------------------------------------------------------- 构造：10 笔成交
def _ten(account: str, win: bool, start: str = "2026-09-01") -> list[dict]:
    recs = []
    base = datetime.fromisoformat(start)
    for i in range(10):
        d = (base + timedelta(days=i)).date().isoformat()
        sell = 1.05 if win else 0.97
        for tag, side, px in (("b", "buy", 1.0), ("s", "sell", sell)):
            amount = 1000.0 * px
            recs.append({
                "trade_id": f"{account}-{i:02d}-{tag}", "account": account,
                "source_channel": "paper", "trade_date": d,
                "symbol": "sh510050", "symbol_name": "上证50ETF", "side": side,
                "qty": 1000.0, "price": px, "amount": round(amount, 2),
                "fee": max(round(amount * CFG.COMMISSION_RATE, 2), CFG.MIN_COMMISSION),
                "strategy_id": f"STG-{account.upper()}", "factor_ids": "F_breadth",
                "deal_no": f"D-{account}-{i}-{tag}", "valuation_source": "selftest",
            })
    return recs


# ---------------------------------------------------------------- §九-1 三通道
def check_three_channels() -> str:
    db, out = TMP / "t1.db", TMP / "out1"
    dig = RD.run(DATE, "sim", source="fixtures", db=str(db), out=str(out))
    ing = dig["ingest"]
    assert ing == {"paper": 11, "csv": 3, "ocr": 3, "kept": 13}, f"入账/去重笔数不对：{ing}"
    d = dig["dedup"]
    assert d["shadowed"] == 4, f"应 shadow 4 笔（2 csv + 2 ocr），实际 {d['shadowed']}"
    assert d["kept_by_channel"] == {"paper": 11, "csv_export": 1, "ocr_screenshot": 1}, \
        f"各通道保留数不对：{d['kept_by_channel']}"

    conn = store.connect(db)
    rows = [dict(r) for r in conn.execute("SELECT * FROM trades").fetchall()]
    # OCR 不得覆盖 paper/csv：每条 kept 的 OCR 记录，同组里不能有 paper/csv
    for r in rows:
        if r["source_channel"] == "ocr_screenshot" and r["dedup_status"] == "kept":
            same = [x for x in rows if x["dedup_status"] == "kept"
                    and x["trade_date"] == r["trade_date"] and x["symbol"] == r["symbol"]
                    and x["side"] == r["side"] and x["source_channel"] != "ocr_screenshot"]
            assert not same, f"OCR 记录 {r['symbol']} 与驱动层同组却未被覆盖：{same}"
    # 每条 shadowed 必须写明被谁盖掉
    for r in rows:
        if r["dedup_status"] == "shadowed":
            assert r["shadowed_by"], f"shadowed 行缺 shadowed_by：{r['trade_id']}"
            assert r["shadowed_by"].startswith(("paper", "csv_export")), \
                f"被非驱动通道覆盖：{r['shadowed_by']}"
    # 库内计数与返回一致
    cnt = conn.execute("SELECT COUNT(*) n FROM trades WHERE account='sim' "
                       "AND dedup_status='kept'").fetchone()["n"]
    assert cnt == 13, f"库内 kept 应为 13，实际 {cnt}"
    return (f"paper=11 csv=3 ocr=3 → kept=13 shadowed=4 "
            f"（paper 11 / csv 1 / ocr 1），OCR 未覆盖任何驱动记录")


# ---------------------------------------------------------------- §九-2 OCR 拦截
def check_ocr_blocked() -> str:
    conn = store.connect(TMP / "t2.db")
    store.ensure_strategy(conn, "sim", "STG-X")
    hits = []
    for ch in ("ocr_screenshot", "manual_external"):
        try:
            Q.enqueue(conn, account="sim", strategy_id="STG-X", action="adjust_weight",
                      params={"weight_coeff": 0.7}, source_channel=ch,
                      reason="构造测试：OCR 试图驱动干预")
        except PermissionError as e:
            hits.append(f"{ch}→PermissionError({str(e)[:22]}…)")
        else:
            raise AssertionError(f"{ch} 竟然成功入队（必须抛 PermissionError）")
    # ocr.py 自身的纵深防御
    try:
        ocr.to_intervention({"source_channel": "ocr_screenshot"})
    except PermissionError:
        hits.append("ocr.to_intervention→PermissionError")
    else:
        raise AssertionError("ocr.to_intervention 未抛错")
    # 其它硬拦：缺 channel / 空 reasons / 禁止动作
    for kw, exc in (
        (dict(source_channel=None), ValueError),
        (dict(reason=""), ValueError),
        (dict(action="force_liquidate"), PermissionError),
    ):
        base = dict(account="sim", strategy_id="STG-X", action="adjust_weight",
                    params={"weight_coeff": 0.7}, source_channel="paper", reason="x")
        base.update(kw)
        try:
            Q.enqueue(conn, **base)
        except exc:
            pass
        else:
            raise AssertionError(f"{kw} 未被拦下（期望 {exc.__name__}）")
    assert conn.execute("SELECT COUNT(*) n FROM interventions").fetchone()["n"] == 0, \
        "被拦下的记录不应留下指令"
    return "；".join(hits) + "；缺 channel/空理由/force_liquidate 均拒绝，队列 0 条残留"


# ---------------------------------------------------------------- §九-3 账户隔离
def check_account_isolation() -> str:
    conn = store.connect(TMP / "t3.db")
    sim, live = _ten("sim", True), _ten("live", False)
    store.upsert_trades(conn, sim + live)
    sim_k = [t for t in store.get_trades(conn, "sim")]
    live_k = [t for t in store.get_trades(conn, "live")]
    assert len(sim_k) == 20 and len(live_k) == 20, (len(sim_k), len(live_k))
    ms = P.metrics(sim_k, "sim")
    ml = P.metrics(live_k, "live")
    assert ms["win_rate"] == 1.0 and ml["win_rate"] == 0.0, (ms["win_rate"], ml["win_rate"])
    assert ms["total_pnl"] > 0 > ml["total_pnl"], (ms["total_pnl"], ml["total_pnl"])
    assert ms["equity_end"] > CFG.INIT_CAPITAL > ml["equity_end"], \
        (ms["equity_end"], ml["equity_end"])
    assert ms["closed_trades"] == 10 == ml["closed_trades"]
    # 净值曲线不得互相出现
    sim_dates = [c["date"] for c in ms["equity_curve"]]
    live_dates = [c["date"] for c in ml["equity_curve"]]
    assert sim_dates == live_dates
    assert all(c["equity"] > CFG.INIT_CAPITAL for c in ms["equity_curve"][1:])
    assert all(c["equity"] < CFG.INIT_CAPITAL for c in ml["equity_curve"][1:])
    # 混算守卫：把两账户混进去必须报错
    try:
        P.metrics(sim + live, "sim")
    except PermissionError as e:
        mix_guard = f"混算守卫 {str(e)[:26]}…"
    else:
        raise AssertionError("混账户输入未被拦截")
    # SQL 守卫：不带 account 的聚合必须被拒
    try:
        store._query(conn, "SELECT COUNT(*) FROM trades", "sim")
    except PermissionError:
        sql_guard = "SQL 守卫生效"
    else:
        raise AssertionError("无 account 条件的 SQL 未被拒绝")
    return (f"sim 10 胜(胜率100%,权益{ms['equity_end']:,.0f}) / "
            f"live 10 负(胜率0%,权益{ml['equity_end']:,.0f})；{mix_guard}；{sql_guard}")


# ---------------------------------------------------------------- §九-4 四档 verdict
def check_verdicts() -> str:
    cases = {
        "healthy": dict(rolling_ir_20d=1.20, rolling_ir_60d=1.00, mdd_60d=-0.02,
                        consecutive_losses=0, ir_slope=0.1),
        "watch": dict(rolling_ir_20d=0.55, rolling_ir_60d=0.40, mdd_60d=-0.025,
                      consecutive_losses=2, ir_slope=-0.05),
        "degraded": dict(rolling_ir_20d=-0.62, rolling_ir_60d=0.30, mdd_60d=-0.05,
                         consecutive_losses=4, ir_slope=-0.5),
        "broken": dict(rolling_ir_20d=-1.30, rolling_ir_60d=-0.80, mdd_60d=-0.235,
                       consecutive_losses=7, ir_slope=-1.0),
    }
    entries, seen = [], {}
    for sid, m in cases.items():
        info = H.classify(m, 40)
        assert info["verdict"] == sid, f"{sid} 判成了 {info['verdict']}"
        assert info["weight_coeff"] == CFG.WEIGHT_COEFF[sid]
        if sid != "healthy":
            assert info["reasons"], f"{sid} 没有 reasons（降权必须有原因）"
        seen[sid] = info["weight_coeff"]
        entries.append(H.entry(f"STG-{sid}", info, m, DATE))
    # 冷启动优先级：样本不足时即便指标全崩也必须 warmup
    cold = H.classify(cases["broken"], 5)
    assert cold["verdict"] == "warmup" and cold["weight_coeff"] == 1.0, cold
    assert "样本不足 N=5" in cold["reasons"][0], cold["reasons"]
    # broken 锁：人工未恢复前不许自升
    locked = H.classify(cases["healthy"], 40, broken_locked=True, since_broken="2026-11-01")
    assert locked["verdict"] == "broken" and locked["weight_coeff"] == 0.0, locked
    # 降权无原因 → 必须抛
    try:
        H.entry("STG-bad", {"verdict": "degraded", "weight_coeff": 0.4, "reasons": []},
                cases["healthy"], DATE)
    except H.HealthError:
        pass
    else:
        raise AssertionError("降权无 reasons 未被拦截")
    # 写报告并回读校验
    rep = H.build_report(DATE, "sim", entries, {"mdd": -0.05, "exposure": 0.6})
    out = TMP / "out4"
    out.mkdir(parents=True, exist_ok=True)
    (out / "health_report.json").write_text(
        json.dumps(rep, ensure_ascii=False, indent=2), encoding="utf-8")
    back = json.loads((out / "health_report.json").read_text(encoding="utf-8"))
    H.validate_report(back)
    got = sorted({s["verdict"] for s in back["strategies"]})
    assert got == sorted(cases), f"报告内 verdict 不全：{got}"
    assert list(back.keys()) == ["date", "account", "strategies", "account_level"]
    return (f"4 档各 1 例（权重 {seen}）+ 冷启动 N=5 强制 warmup + broken 锁 + "
            f"无原因降权被拒；health_report.json 字段严格 §3.1")


# ---------------------------------------------------------------- §九-5 队列全流程
def check_queue_flow() -> str:
    conn = store.connect(TMP / "t5.db")
    store.ensure_strategy(conn, "sim", "STG-Q")
    r = Q.enqueue(conn, account="sim", strategy_id="STG-Q", action="adjust_weight",
                  params={"weight_coeff": 0.7}, source_channel="paper",
                  reason="20日IR转负(-0.62)", trigger="R2/degraded", now=T0)
    assert r["status"] == "queued", r
    iid = r["id"]
    # 冷却期未过不许批准
    Q.tick(conn, "sim", now=T0)                       # pending → cooling
    assert Q.get(conn, "sim", iid)["state"] == "cooling"
    try:
        Q.approve(conn, "sim", iid, "用户A", now=T0 + timedelta(hours=1))
    except Q.QueueError:
        pass
    else:
        raise AssertionError("冷却期未过竟然能批准")
    Q.tick(conn, "sim", now=T0 + timedelta(hours=4, minutes=1))   # cooling → verifying
    assert Q.get(conn, "sim", iid)["state"] == "verifying"
    Q.approve(conn, "sim", iid, "用户A", note="同意降权",
              now=T0 + timedelta(hours=4, minutes=1))
    w0 = store.get_strategy(conn, "sim", "STG-Q")["weight_coeff"]
    res = A.apply(conn, "sim", iid, now=T0 + timedelta(hours=4, minutes=2))
    assert res["state"] == "verified", res["state"]
    assert store.get_strategy(conn, "sim", "STG-Q")["weight_coeff"] == 0.7
    snap = Path(res["snapshot"])
    assert snap.exists() and snap.parent == CFG.SNAPSHOT_DIR, snap
    # 回滚：快照覆盖回去
    rb = A.rollback(conn, "sim", iid, "用户A", "降错了，恢复")
    assert rb["state"] == "rolled_back"
    assert store.get_strategy(conn, "sim", "STG-Q")["weight_coeff"] == w0 == 1.0
    # 非法跃迁 / 无 operator / 重复回滚
    try:
        Q.transition(conn, "sim", iid, "pending")
    except Q.QueueError:
        pass
    else:
        raise AssertionError("rolled_back → pending 竟然允许")
    r2 = Q.enqueue(conn, account="sim", strategy_id="STG-Q", action="adjust_weight",
                   params={"weight_coeff": 0.4}, source_channel="paper",
                   reason="连亏4笔", trigger="R2/degraded", now=T0 + timedelta(hours=9))
    Q.tick(conn, "sim", now=T0 + timedelta(hours=13, minutes=5))
    try:
        Q.transition(conn, "sim", r2["id"], "approved")
    except PermissionError:
        pass
    else:
        raise AssertionError("无 operator 竟然批准成功")
    states = [h["state"] for h in Q.get(conn, "sim", iid)["state_hist"]]
    assert states == ["pending", "cooling", "verifying", "approved", "applying",
                      "applied", "verified", "rolled_back"], states
    return ("→".join(states) + f"；快照 {snap.name}；回滚后权重 {w0}")


# ---------------------------------------------------------------- §九-6 全局锁
def check_global_lock() -> str:
    db_off, out_off = TMP / "t6a.db", TMP / "out6a"
    db_on, out_on = TMP / "t6b.db", TMP / "out6b"
    # 用能真的产生干预建议的数据（4 档构造策略），否则「调参是否停止」无从观察
    d1 = RD.run(DATE, "sim", source="fixtures", db=str(db_off), out=str(out_off), demo=True)
    h_off = json.loads((out_off / "health_report.json").read_text(encoding="utf-8"))
    pub_off = json.loads((out_off / "interventions.json").read_text(encoding="utf-8"))
    assert pub_off["counts"]["pending"] >= 1, f"锁 off 时应产生待审批指令：{pub_off['counts']}"

    conn_on = store.connect(db_on)
    Q.lock_set(conn_on, True, "人工冻结全部自动调参", "用户")
    d2 = RD.run(DATE, "sim", source="fixtures", db=str(db_on), out=str(out_on), demo=True)
    h_on = json.loads((out_on / "health_report.json").read_text(encoding="utf-8"))
    pub_on = json.loads((out_on / "interventions.json").read_text(encoding="utf-8"))

    # ① 信号照常：健康度报告逐字节一致（除生成时间不在报告内）
    assert h_off == h_on, "全局锁改变了 health_report 的内容（信号必须照常）"
    assert d1["verdicts"] == d2["verdicts"], (d1["verdicts"], d2["verdicts"])
    assert d2["lock"]["global"] is True
    # ② 自动调参停止：无新指令，且每条建议都被记成「锁生效」
    assert pub_on["counts"]["pending"] == 0, pub_on["counts"]
    sup = " ".join(x["reason"] for x in pub_on["suppressed"])
    assert "全局人工锁" in sup, sup
    assert d2["suppressed"] >= 1

    # ③ 锁下 apply 被拒（已批准的指令也不能自动下发）
    conn = store.connect(TMP / "t6c.db")
    store.ensure_strategy(conn, "sim", "STG-L")
    r = Q.enqueue(conn, account="sim", strategy_id="STG-L", action="adjust_weight",
                  params={"weight_coeff": 0.7}, source_channel="paper",
                  reason="连亏2笔", trigger="R2/watch", now=T0)
    Q.tick(conn, "sim", now=T0)
    Q.tick(conn, "sim", now=T0 + timedelta(hours=4, minutes=1))
    Q.approve(conn, "sim", r["id"], "用户B", now=T0 + timedelta(hours=4, minutes=1))
    Q.lock_set(conn, True, "冻结", "用户")
    try:
        A.apply(conn, "sim", r["id"])
    except Q.LockActiveError:
        pass
    else:
        raise AssertionError("锁生效时 apply 竟然成功")
    Q.lock_set(conn, False, "解锁", "用户")
    res = A.apply(conn, "sim", r["id"], now=T0 + timedelta(hours=5))
    assert res["state"] == "verified", "解锁后应能继续下发"
    return (f"锁 on/off 两次 run 的 health_report 完全一致（{len(h_on['strategies'])} 策略）；"
            f"锁下新增指令 0 条、建议全部记 suppressed；apply 抛 LockActiveError，解锁后可继续")


# ---------------------------------------------------------------- §九-7 复盘五节
def check_review() -> str:
    path = TMP / "out1" / "daily_review.md"
    text = path.read_text(encoding="utf-8")
    for i, name in enumerate(CFG.REVIEW_SECTIONS, 1):
        assert f"## {i} {name}" in text, f"缺第 {i} 节：{name}"
    s2 = text.split("## 2 ")[1].split("## 3 ")[0]
    for must in ("S₀", "S_final", "主导层", "F 因子", "D 给的原因",
                 "不买", "明确不买/不动"):
        assert must in s2, f"第 2 节缺要素：{must}"
    assert "sh512880" in s2 and "未过线" in s2, "第 2 节没有解释「为什么不买」的具体案例"
    s1 = text.split("## 1 ")[1].split("## 2 ")[0]
    assert "各策略贡献" in s1 and "基准" in s1
    s4 = text.split("## 4 ")[1].split("## 5 ")[0]
    assert "冷启动说明" in s4 and "样本不足" in s4, "第 4 节没有冷启动说明"
    s5 = text.split("## 5 ")[1]
    assert "待审批干预" in s5 and "RAISE" in s5 and "全局锁" in s5
    return f"五节齐全（{len(text)} 字符），第 2 节含 S₀→S_final 推导 + 不买原因"


# ---------------------------------------------------------------- 真实输入（P0 §4.3-22）
def check_real_input() -> str:
    """用真实行情（TDX 盘后包 + etf_daily.parquet）验证 paper 成交口径。"""
    book = paper.PriceBook()
    sym = "sh510300"
    tdx, src_tdx = book.tdx.series(sym), "tdx_lday"
    pq, src_pq = book.pq.series(sym), "etf_daily_parquet"
    assert tdx and pq, "真实行情源不可用"
    # 取两边都有的最后一天，做双源对拍
    common = sorted(set(tdx) & set(pq))
    day = common[-1]
    d_tdx, d_pq = tdx[day]["open"], pq[day]["open"]
    rel = abs(d_tdx - d_pq) / d_pq
    assert rel < 0.005, f"TDX 与 parquet 开盘价差 {rel:.2%}（{d_tdx} vs {d_pq}）"
    # 用真实前一交易日发单，断言成交价 = 次日开盘 + 1 tick
    prev = common[-2]
    orders = [{
        "account": "sim", "source_channel": "paper", "trade_date": prev,
        "strategy_id": "REAL-1", "symbol": sym, "symbol_name": "沪深300ETF",
        "side": "buy", "qty": 200.0, "amount": 0.0, "decision": "place",
        "reason": "真实输入回归", "next_open": None, "price_hint": None,
        "s0": 0.3, "s_final": 0.7, "top_layer": "L0", "events": "", "f_factors": "",
        "limit_state": "",
    }]
    # 本用例只验「次日开盘 + 1 tick」与佣金口径，账户状态无关；
    # 风控（现金/持仓/组合限额）由 scripts/probe_sim_risk.py 覆盖，
    # 生产调用点（e/run_daily.py → paper.simulate）保持强制，见该脚本的 grep 守卫。
    fills, skips, traces = paper.simulate(orders, "sim", book, enforce_risk=False)
    assert len(fills) == 1, (fills, skips)
    f = fills[0]
    assert f["trade_date"] == day, (f["trade_date"], day)
    assert abs(f["price"] - (d_tdx + CFG.TICK)) < 1e-9, \
        f"成交价 {f['price']} ≠ 次日开盘 {d_tdx} + 1 tick"
    assert f["fee"] == max(round(200 * f["price"] * CFG.COMMISSION_RATE, 2), CFG.MIN_COMMISSION)
    # 真实 D 产物：F 层与宽度必须被复盘引用（语义级）
    f_d = R.d_factors("2026-11-16")
    b_d = R.d_breadth("2026-11-16")
    assert f_d and not f_d.get("_error"), f"D 的 f_daily 读不出来：{f_d}"
    assert b_d and b_d["up_cnt"] > 0, "D 的 breadth 读不出来"
    s3 = (TMP / "out1" / "daily_review.md").read_text(encoding="utf-8").split("## 3 ")[1]
    assert f"`f_total={f_d['f_total']}`" in s3, "第 3 节没有引用真实 f_total"
    assert f"涨 {b_d['up_cnt']}" in s3, "第 3 节没有引用真实宽度数值"
    return (f"真实行情 {sym} {prev} 发单 → {day} 成交 {f['price']:.3f}"
            f"（TDX 开盘 {d_tdx:.3f}+1tick，与 parquet 差 {rel:.4%}）；"
            f"第 3 节引用真实 f_total={f_d['f_total']}/涨{b_d['up_cnt']}")


# ---------------------------------------------------------------- P-E §五 T-17 每周对账
def _flow(account: str, sym: str, qty: float, date: str, channel: str) -> dict:
    return {"account": account, "source_channel": channel, "trade_date": date,
            "symbol": sym, "symbol_name": "测试ETF", "side": "buy", "qty": qty,
            "price": 1.0, "amount": qty, "fee": 5.0, "strategy_id": "STG-R",
            "factor_ids": "", "deal_no": f"R-{channel}"}


def check_reconcile() -> str:
    same = P.reconcile_rate([_flow("sim", "sh510300", 1000, "2026-11-13", "paper")],
                            [_flow("sim", "sh510300", 1000, "2026-11-13", "csv_export")])
    assert same["ok"] and same["rate"] == 0.0, same
    bad = P.reconcile_rate([_flow("sim", "sh510300", 1000, "2026-11-13", "paper")],
                           [_flow("sim", "sh510300", 900, "2026-11-13", "csv_export")])
    assert not bad["ok"] and bad["rate"] > CFG.RECONCILE_TOL, bad

    # 端到端：对账不通过 → 写 reconcile_lock → 自动干预被暂停
    db, out = TMP / "t10.db", TMP / "out10"
    d = RD.run(DATE, "sim", source="fixtures", db=str(db), out=str(out),
               demo=True, reconcile=True)
    assert d["reconcile"] and not d["reconcile"]["ok"], d["reconcile"]
    assert d["lock"]["reconcile"] is True, d["lock"]
    pub = json.loads((out / "interventions.json").read_text(encoding="utf-8"))
    assert pub["counts"]["pending"] == 0, pub["counts"]
    assert "对账未通过" in " ".join(x["reason"] for x in pub["suppressed"])
    # 人工确认后解锁 → 干预恢复
    conn = store.connect(db)
    store.state_set(conn, "reconcile_lock", False)
    d2 = RD.run(DATE, "sim", source="fixtures", db=str(db), out=str(out),
                demo=True, reconcile=False)
    assert d2["pending_interventions"] >= 1, d2["pending_interventions"]
    return (f"一致时 rate={same['rate']:.0%} 通过；900/1000 时 rate={bad['rate']:.2%} 超阈 → "
            f"reconcile_lock 生效、pending=0 且被拦；人工解除后 pending={d2['pending_interventions']}")


# ---------------------------------------------------------------- D 真实 orders 列名映射
def check_real_orders_mapping() -> str:
    """把 D 屏 gate 的真实产物拷进来，验证列名映射（不写死路径、不依赖它当时是否存在）。

    内部编号 08：D 的清算表 `orders_*_liquidate.csv` 没有 trade_date 列，日期只能取自文件名。
    这里两件事分开验：常规指令表日期必须来自列（date_source='column'）；清算表必须
    来自文件名（date_source='filename'）且该来源随 trace 带走；既无列又无文件名日期 → 抛。
    """
    real = sorted(p for p in CFG.D_OUT.glob("orders_*.csv") if "liquidate" not in p.stem)
    if not real:
        raise AssertionError("d/out 没有（非清算）orders_*.csv，无法做真实 orders 映射自证")
    src = real[-1]
    dst = TMP / "orders_real.csv"
    shutil.copyfile(src, dst)
    orders = paper.load_orders(dst, "sim")
    assert len(orders) > 100, f"真实 orders 只解析出 {len(orders)} 行"
    assert all(o["date_source"] == "column" for o in orders), \
        "常规指令表有 trade_date 列，date_source 必须是 column"
    placed = [o for o in orders if o["decision"] == "place"]
    skipped = [o for o in orders if o["decision"] != "place"]
    assert placed, "没有一笔 place（emitted 映射失败）"
    assert all(o["symbol"].startswith(("sh", "sz", "bj")) for o in orders), "代码未补交易所前缀"
    assert all(o["side_inferred"] for o in orders), "D 无 side 列，应标记 side_inferred"
    assert all(o["strategy_id"] for o in orders), "strategy_id 不能为空（D 无该列须回落 D-GATE）"
    assert all(o["reason"] for o in skipped), "skip 行必须带原因（emitted=false → suppressed_reason）"
    # 本用例只验列名映射（fills 与 place 一一对应），风控由
    # scripts/probe_sim_risk.py 覆盖；生产调用点保持强制。
    fills, skips, traces = paper.simulate(orders, "sim", enforce_risk=False)
    book = paper.PriceBook()
    used_note = f"{src.name} T+1 成交 1:1"
    if len(fills) != len(placed):
        # 最新一日还没有次一交易日行情时（今天的 orders 要等明天才能撮合），
        # 0 成交不是列名映射错。先证明每笔 place 都被显式记成 skip_no_next_day、
        # 没有被静默丢弃；再换最近一个有 T+1 行情的真实 orders 做严格 1:1 对账。
        place_traces = [t for t in traces if t.get("decision") == "place"]
        stalled = [t for t in place_traces if t.get("fill_status") == "skip_no_next_day"]
        assert len(stalled) == len(placed), (
            f"成交 {len(fills)} ≠ place {len(placed)}，且不是统一的『无次一交易日』跳过："
            f"{[t.get('fill_status') for t in place_traces][:5]}")
        alt = None
        for cand in reversed(real[:-1]):
            o2 = paper.load_orders(cand, "sim")
            p2 = [o for o in o2 if o["decision"] == "place"]
            f2, _, _ = paper.simulate(o2, "sim", book=book, enforce_risk=False)
            if p2 and len(f2) == len(p2):
                orders, placed, fills, alt = o2, p2, f2, cand
                break
        assert alt is not None, "所有真实 orders 都无可用 T+1 行情，无法做成交 1:1 对账"
        used_note = f"最新 {src.name} 无 T+1 行情（{len(placed)} 笔均显式 skip_no_next_day），改用 {alt.name} 做 1:1 对账"
    assert len(fills) == len(placed), f"成交 {len(fills)} ≠ place {len(placed)}"
    # 真实成交价必须落在开/收盘之间（口径自证，不是字符串包含）
    for f in fills:
        s, _ = book.book_for(f["symbol"])
        bar = s.get(f["trade_date"])
        if bar is None:
            continue
        assert bar["low"] - CFG.TICK * 2 <= f["price"] <= bar["high"] + CFG.TICK * 2, \
            f"{f['symbol']} 成交价 {f['price']} 不在 {bar['low']}~{bar['high']} 区间内"
    return (f"{used_note} → {len(orders)} 行 / place {len(placed)} / skip {len(skipped)}；"
            f"成交 {len(fills)} 笔（价落在当日高低区间内），side/strategy 缺失均显式标记；"
            f"清算表：{check_liquidate_orders()}")


def check_liquidate_orders() -> str:
    """内部编号 08 专项：D 清算表无 trade_date 列 → 日期取自文件名，且不许静默猜。"""
    liqs = sorted(CFG.D_OUT.glob("orders_*_liquidate.csv"))
    if not liqs:
        raise AssertionError("d/out 没有 orders_*_liquidate.csv，无法验证清算表日期来源")
    lp = liqs[-1]
    fdate = paper._date_from_filename(lp)
    assert fdate, f"{lp.name} 文件名里取不到 YYYYMMDD"
    lorders = paper.load_orders(lp, "sim")
    assert lorders, f"{lp.name} 解析出 0 行"
    assert all(o["trade_date"] == fdate for o in lorders), \
        f"清算表日期未取自文件名（应为 {fdate}）：{ {o['trade_date'] for o in lorders} }"
    assert all(o["date_source"] == "filename" for o in lorders), "清算表 date_source 必须是 filename"
    # 来源必须一路带到 trace（不是只在 load_orders 里存在）
    _, _, traces = paper.simulate(lorders, "sim", enforce_risk=False)
    assert traces and all(t.get("date_source") == "filename" for t in traces), \
        "trace 里没有 date_source=filename，日期来源不可复核"
    # 负向：既无 trade_date 列、文件名也无日期 → 必须抛，不许猜
    bad = TMP / "orders_nodate.csv"
    bad.write_text("symbol,side,qty,emitted\nsh510300,buy,100,true\n", encoding="utf-8")
    try:
        paper.load_orders(bad, "sim")
    except ValueError as e:
        neg = str(e)[:40]
    else:
        raise AssertionError("无日期列且文件名无日期，load_orders 竟然没抛错（静默猜日期）")
    return (f"{lp.name} → {len(lorders)} 行，trade_date={fdate}，"
            f"date_source=filename 已进 trace；无列无文件名日期 → ValueError({neg}…)")
# ---------------------------------------------------------------- 护栏与规则
def check_guards() -> str:
    """冷却 / 重复 / 额度 / 快照必存 / 未生效不许 verified。"""
    conn = store.connect(TMP / "t9.db")
    store.ensure_strategy(conn, "sim", "STG-G")
    a = Q.enqueue(conn, account="sim", strategy_id="STG-G", action="adjust_weight",
                  params={"weight_coeff": 0.7}, source_channel="paper",
                  reason="x1", now=T0)
    b = Q.enqueue(conn, account="sim", strategy_id="STG-G", action="adjust_weight",
                  params={"weight_coeff": 0.6}, source_channel="paper",
                  reason="x2", now=T0 + timedelta(minutes=10))
    assert b["status"] == "suppressed" and "冷却" in b["reason"], b
    # 额度：不同策略刷满 MAX_AUTO_PER_DAY
    n = 0
    for i in range(6):
        store.ensure_strategy(conn, "sim", f"STG-Q{i}")
        res = Q.enqueue(conn, account="sim", strategy_id=f"STG-Q{i}",
                        action="adjust_weight", params={"weight_coeff": 0.7},
                        source_channel="csv_export", reason="额度测试",
                        now=T0 + timedelta(minutes=20 + i))
        n += 1 if res["status"] == "queued" else 0
        last = res
    assert n < 6 and "额度" in last["reason"], (n, last)
    # 快照必存：apply 后必须留下快照文件
    iid = a["id"]
    Q.tick(conn, "sim", now=T0)
    Q.tick(conn, "sim", now=T0 + timedelta(hours=4, minutes=1))
    Q.approve(conn, "sim", iid, "用户C", now=T0 + timedelta(hours=4, minutes=1))
    res = A.apply(conn, "sim", iid, now=T0 + timedelta(hours=4, minutes=2))
    iv = Q.get(conn, "sim", iid)
    assert iv["snapshot_path"] and Path(iv["snapshot_path"]).exists(), iv["snapshot_path"]
    assert iv["effect"]["verified"] is True, iv["effect"]
    # 未验证生效不许 verified：手工清空 effect 后尝试跃迁
    conn.execute("UPDATE interventions SET effect_json=NULL WHERE id=?", (iid,))
    conn.commit()
    try:
        Q.transition(conn, "sim", iid, "verified")
    except Q.QueueError as e:
        msg = str(e)
    else:
        raise AssertionError("effect 为空竟然能标 verified")
    return (f"冷却拦下 2 条同类；额度 {n}/{CFG.MAX_AUTO_PER_DAY} 后拦下；"
            f"apply 留快照 {Path(iv['snapshot_path']).name}；空 effect 不许 verified（{msg[:20]}…）")


# ---------------------------------------------------------------- main
def main() -> int:
    global TMP
    base = os.environ.get("TEMP") or os.environ.get("TMP") or tempfile.gettempdir()
    TMP = Path(tempfile.mkdtemp(prefix="najia_e_selftest_", dir=base))
    # 自检产生的快照/临时库全部隔离在 TMP，不污染交付目录 e/snapshots 与 e/e.db
    import e.config as _cfg

    _cfg.SNAPSHOT_DIR = TMP / "snapshots"
    print(f"E 自检 · TMP={TMP}\n" + "-" * 78)
    try:
        record("P-E §九-1 三通道入账 + 去重笔数", check_three_channels)
        record("P-E §九-2 OCR 来源 enqueue 抛 PermissionError", check_ocr_blocked)
        record("P-E §九-3 sim/live 各 10 笔，指标隔离", check_account_isolation)
        record("P-E §九-4 health_report 四档 verdict 各 1 例", check_verdicts)
        record("P-E §九-5 队列 pending→applied→verified + 回滚", check_queue_flow)
        record("P-E §九-6 全局锁：信号照常 / 调参停止", check_global_lock)
        record("P-E §九-7 daily_review 五节齐全", check_review)
        record("P-E §五 T-17 每周对账 → 差异超阈暂停干预", check_reconcile)
        record("D 真实 orders 列名映射（不写死路径）", check_real_orders_mapping)
        record("护栏：冷却/额度/快照/未验证不许 verified", check_guards)
        record("P0 §4.3-22 真实输入语义级自证", check_real_input)
    finally:
        shutil.rmtree(TMP, ignore_errors=True)      # 00 §七：临时产物不留在仓库/磁盘
    print("-" * 78)
    bad = [r for r in RESULTS if r[1] != "PASS"]
    print(f"{len(RESULTS) - len(bad)}/{len(RESULTS)} PASS"
          + ("" if not bad else f"，FAIL: {[b[0] for b in bad]}"))
    print(f"临时目录已清理：{TMP}")
    return 0 if not bad else 1


if __name__ == "__main__":
    raise SystemExit(main())
