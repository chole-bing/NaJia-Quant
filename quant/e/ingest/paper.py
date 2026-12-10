# -*- coding: utf-8 -*-
"""纸面记账（驱动层）：把 D 的 `orders_*.csv` 模拟成交成 paper 记录。

P-E §五 的口径：
  读 D 的 orders_YYYYMMDD.csv
    → 按「次日开盘价 + 滑点 1 tick」模拟成交
    → 涨跌停 / 停牌按 D 的判定（涨停买不进、跌停卖不出）
    → 写入 paper_trades（含 source_channel='paper'）

价格来源（按优先级，全部**只读**）：
  1. orders CSV 自带 `next_open` 列（D 直接给，最准）
  2. 通达信本地盘后包 `E:\\tongdaxinglianghuaban\\vipdoc\\{sh,sz}\\lday\\*.day`（有 2026 真实行情）
  3. `quant/data/etf_daily.parquet`（2012-01 ~ 2023-12，训练段）
  4. 都没有 → **不成交**，写 skip 原因（宁可空一笔，也不编一个价格）

为什么必须有 paper：券商 CSV 不一定每天能拿到，而 health_report 每天都要出。
paper 与 csv 不一致时以 csv 为准修正（真实数据优先），但保留 paper 原值并记录差异（dedup.py 负责）。
"""
from __future__ import annotations

import re
import struct
import sys
from pathlib import Path

from d.gate.limits import check_intent, load_limits
from e.config import CFG
from e.ingest.account_state import load_state
from e.ingest.dedup import normalize_symbol

CHANNEL = "paper"

ORDERS_ALIASES = {
    "trade_date": ("date", "trade_date", "信号日期", "日期"),
    "strategy_id": ("strategy_id", "strategy", "策略", "策略编号"),
    "symbol": ("symbol", "code", "证券代码", "代码"),
    "symbol_name": ("name", "symbol_name", "证券名称", "名称"),
    "side": ("side", "direction", "方向", "买卖方向"),
    "qty": ("qty", "quantity", "shares", "数量"),
    "amount": ("amount", "金额"),
    "decision": ("decision", "action", "决策", "动作"),
    "reason": ("reason", "决策原因", "原因"),
    "next_open": ("next_open", "次日开盘", "次日开盘价", "open_next"),
    "price_hint": ("price_hint", "参考价", "price"),
    "s0": ("s0", "S0", "得分_s0", "初始分"),
    "s_final": ("s_final", "S_final", "最终分", "final_score"),
    "top_layer": ("top_layer", "主导层", "layer"),
    "events": ("events", "事件", "event_themes"),
    "f_factors": ("f_factors", "因子", "factors"),
    "limit_state": ("limit_state", "涨跌停", "tradeability"),
    # D 屏 gate 的真实列（2023-12-29 实测表头，见 d/gate/orders.py）
    "emitted": ("emitted", "已发单"),
    "suppressed_reason": ("suppressed_reason", "被抑制原因", "抑制原因"),
    "force_liquidate": ("force_liquidate", "强制清仓"),
    "note": ("note", "备注"),
}

SKIP_DECISIONS = ("skip", "hold", "no_order", "reject", "watch")
PLACE_DECISIONS = ("place", "buy", "sell", "order")
TRUE_WORDS = ("true", "1", "yes", "y", "是", "t")


def _pick(header: list[str], field: str) -> str | None:
    low = {h.lower(): h for h in header}
    for a in ORDERS_ALIASES[field]:
        if a.lower() in low:
            return low[a.lower()]
    return None


def discover_orders(d_out: Path | str | None = None) -> list[Path]:
    """扫 D 的 orders_*.csv（不写死路径；不存在就返回空）。"""
    d = Path(d_out or CFG.D_OUT)
    if not d.exists():
        return []
    return sorted(d.glob("orders_*.csv"))


def _norm_side(s: str) -> str | None:
    t = (s or "").strip().lower()
    if t in ("buy", "b", "买入", "买", "+"):
        return "buy"
    if t in ("sell", "s", "卖出", "卖", "-"):
        return "sell"
    return None


def _date_from_filename(p: Path) -> str | None:
    """从 `orders_YYYYMMDD*.csv` 里取信号日（内部编号 08：清算表没有 trade_date 列）。

    只认文件名里**第一个 8 位日期**，取不到返回 None 由调用方抛错——
    「猜一个日期」比「拒绝整份文件」更危险，因为它不会被发现。
    """
    m = re.search(r"(20\d{2})(\d{2})(\d{2})", p.stem)
    if not m:
        return None
    return f"{m.group(1)}-{m.group(2)}-{m.group(3)}"


def load_orders(path: str | Path, account: str,
                default_strategy: str = "D-GATE") -> list[dict]:
    """读一份 orders CSV，保留全部决策字段（含 s0→s_final 推导链）。

    兼容两类表头：
      * 契约表（本仓库 `_fixtures/`）：date,strategy_id,symbol,side,qty,decision,reason,s0,s_final,…
      * D 屏 gate 的真实产物：date,code,name,price,w_target,qty,amount,emitted,
        suppressed_reason,block_buy,force_liquidate,cap_reason,note（无 side / strategy_id）
      * D 的清算表 `orders_<日期>_liquidate.csv`：symbol,name,side,price,qty,amount,
        emitted,reason,source —— **没有 trade_date 列**（内部编号 08），日期只能取自文件名；
        每行记 `date_source`（`column` / `filename`），一路带进 trace，事后可查。
    """
    import csv as _csv

    p = Path(path)
    if not p.exists():
        raise FileNotFoundError(f"orders 文件不存在：{p}")
    text = p.read_bytes().decode("utf-8-sig", errors="replace")
    rows = list(_csv.reader(text.splitlines()))
    if not rows:
        return []
    header = [h.strip().lstrip("\ufeff") for h in rows[0]]
    cols = {f: _pick(header, f) for f in ORDERS_ALIASES}
    if not cols["symbol"]:
        raise ValueError(f"orders CSV 缺必要列 symbol；表头={header}")
    fname_date = _date_from_filename(p)
    if not cols["trade_date"] and not fname_date:
        raise ValueError(
            f"orders CSV 既没有 trade_date 列，文件名里也取不到 YYYYMMDD：{p.name}；"
            f"表头={header}（拒绝猜日期）")
    idx = {f: header.index(c) for f, c in cols.items() if c}
    if not cols["trade_date"] and fname_date:
        # 内部编号 05（2026-11-29）：清算表没有 trade_date 列，日期只能取自文件名。
        # 不许静默 —— 必须把「这份单用了哪一天」打出来，否则事后无法判断
        # 是不是把清仓单记到了错的日子（记错一天 = 持仓与现金对不上账）。
        print(f"⚠ load_orders: {p.name} 无 trade_date 列，"
              f"依据文件名取交易日 = {fname_date}（date_source=filename）", file=sys.stderr)
    out = []
    for line in rows[1:]:
        if not line or all(not c.strip() for c in line):
            continue
        g = {f: (line[j].strip() if j < len(line) else "") for f, j in idx.items()}
        raw_date = g.get("trade_date", "")
        d = raw_date.replace("/", "-").replace(".", "-")
        if re.fullmatch(r"\d{8}", d):
            d = f"{d[:4]}-{d[4:6]}-{d[6:]}"
        date_source = "column"
        if not d and fname_date:
            d, date_source = fname_date, "filename"
        side = _norm_side(g.get("side"))
        side_inferred = False
        if side is None:            # D 的 orders 是一期「只出买入指令」清单
            side, side_inferred = "buy", True

        # 决策：显式 decision 列优先；否则看 emitted（D 真实列）
        decision, reason = (g.get("decision") or "").strip().lower(), g.get("reason", "")
        if not decision and "emitted" in idx:
            ok = g["emitted"].strip().lower() in TRUE_WORDS
            decision = "place" if ok else "skip"
            reason = reason or g.get("suppressed_reason", "") or g.get("note", "")
        decision = decision or "place"
        if decision in PLACE_DECISIONS:
            decision = "place"
        # 强制清仓是「只能人工勾」的动作（P-E §6.1），E 不把它当普通成交
        if g.get("force_liquidate", "").strip().lower() in TRUE_WORDS:
            decision = "skip"
            reason = "force_liquidate 只能人工勾选（P-E §6.1），E 不自动记成交"

        rec = {
            "account": account,
            "source_channel": CHANNEL,
            "trade_date": d,
            "date_source": date_source,
            "strategy_id": g.get("strategy_id") or default_strategy,
            "symbol": normalize_symbol(g.get("symbol") or ""),
            "symbol_name": g.get("symbol_name", ""),
            "side": side,
            "side_inferred": side_inferred,
            "qty": _f(g.get("qty")),
            "amount": _f(g.get("amount")),
            "decision": decision,
            "reason": reason,
            "next_open": _f(g.get("next_open")) or None,
            "price_hint": _f(g.get("price_hint")) or None,
            "s0": _f(g.get("s0")) if g.get("s0") else None,
            "s_final": _f(g.get("s_final")) if g.get("s_final") else None,
            "top_layer": g.get("top_layer", ""),
            "events": g.get("events", ""),
            "f_factors": g.get("f_factors", ""),
            "limit_state": g.get("limit_state", ""),
        }
        out.append(rec)
    return out


def _f(s: str | None) -> float:
    if s is None:
        return 0.0
    t = re.sub(r"[,\s，¥￥元%]", "", str(s))
    if t in ("", "-", "--", "nan", "None"):
        return 0.0
    try:
        return float(t)
    except ValueError:
        return 0.0


# ---------------------------------------------------------------- 价格源
class TdxBook:
    """通达信本地盘后包（.day 32 字节定长记录，只读）。

    ⚠ 价格单位**不是**统一的（2026-11-17 实测对拍 etf_daily.parquet 得出）：
      * ETF / LOF（sh51/sh52/sh56/sh58/sh50、sz15x/sz16x）→ 0.001 元（raw/1000）
        实测 sh510300 2023-12-29 raw=3488 → 3.488 元，与 parquet 完全一致；
        若按 /100 解析会放大 10 倍，成交额/盈亏/MDD 全错 10 倍。
      * 指数（sh000xxx / sz399xxx / sh999xxx）→ 0.01 元（raw/100），如 sh000300 raw=341111 → 3411.11。
      * 个股（sh60x / sz00x / sz30x / bj）→ 0.01 元（raw/100）。
    """

    STRUCT = struct.Struct("<IIIIIfII")
    ETF_PREFIX = ("sh50", "sh51", "sh52", "sh56", "sh58", "sz15", "sz16")

    def __init__(self, vipdoc: Path | str | None = None):
        self.root = Path(vipdoc or CFG.TDX_VIPDOC)
        self._cache: dict[str, dict[str, dict]] = {}

    @classmethod
    def price_divisor(cls, symbol: str) -> float:
        s = symbol.lower()
        if s.startswith(cls.ETF_PREFIX):
            return 1000.0
        return 100.0

    def _file(self, symbol: str) -> Path | None:
        s = symbol.lower()
        m = re.match(r"^(sh|sz|bj)(\d{6})$", s)
        if not m:
            return None
        mk, code = m.group(1), m.group(2)
        for sub in ("lday",):
            p = self.root / mk / sub / f"{s}.day"
            if p.exists():
                return p
        return None

    def series(self, symbol: str) -> dict[str, dict]:
        s = symbol.lower()
        if s in self._cache:
            return self._cache[s]
        p = self._file(s)
        out: dict[str, dict] = {}
        if p:
            div = self.price_divisor(s)
            raw = p.read_bytes()
            n = len(raw) // self.STRUCT.size
            prev_close = None
            for i in range(n):
                dt_i, o, h, l, c, amount, vol, _ = self.STRUCT.unpack(
                    raw[i * 32:(i + 1) * 32])
                ds = f"{dt_i // 10000:04d}-{dt_i // 100 % 100:02d}-{dt_i % 100:02d}"
                out[ds] = {
                    "open": o / div, "high": h / div, "low": l / div,
                    "close": c / div, "amount": amount, "volume": vol,
                    "preclose": prev_close,
                }
                prev_close = c / div
        self._cache[s] = out
        return out


class ParquetBook:
    """quant/data/etf_daily.parquet（只读，训练段 2012–2023）。"""

    def __init__(self, path: Path | str | None = None):
        self.path = Path(path or CFG.ETF_DAILY)
        self._df = None

    def series(self, symbol: str) -> dict[str, dict]:
        s = symbol.lower()
        if self._df is None:
            if not self.path.exists():
                self._df = "missing"
            else:
                import pandas as pd

                df = pd.read_parquet(self.path)
                df["date"] = pd.to_datetime(df["date"]).dt.strftime("%Y-%m-%d")
                self._df = df.set_index(["code", "date"]).sort_index()
        if isinstance(self._df, str):
            return {}
        key = s
        try:
            sub = self._df.xs(key, level="code")
        except KeyError:
            return {}
        out = {}
        for ds, row in sub.iterrows():
            out[ds] = {"open": float(row["open"]), "high": float(row["high"]),
                       "low": float(row["low"]), "close": float(row["close"]),
                       "amount": float(row["amount"]), "volume": float(row["volume"]),
                       "preclose": float(row["preclose"])}
        return out


class DailyExtBook:
    """2023-12-30 之后的行情（内部编号）：full_archive + daily_ext + daily_ext_open 侧车。

    为什么必须有这个源：`ParquetBook` 读的是 `data/etf_daily.parquet`，实测只到
    **2023-12-29**（训练段，712,503 行）；TDX 本地 lday 到 12-04 就停。于是 11-14 起
    每笔订单都「无次日行情」→ 账本永远不结算。真源其实一直在 `d/data/daily_ext/`
    （逐日 close，到 12-07），只是它没 open 字段，故另配 `daily_ext_open/<date>.parquet`
    侧车提供次一交易日开盘价。三者都没有的日期**不编价**。
    """

    def __init__(self, ext_dir: Path | str | None = None,
                 open_dir: Path | str | None = None,
                 archive: Path | str | None = None):
        self.ext_dir = Path(ext_dir or (CFG.DATA_DIR / ".." / "d" / "data" / "daily_ext"))
        self.open_dir = Path(open_dir or (CFG.DATA_DIR / ".." / "d" / "data"
                                         / "daily_ext_open"))
        self.archive = Path(archive or (CFG.DATA_DIR / "etf_daily_full_archive.parquet"))
        self._df = None

    def _load(self):
        import pandas as pd
        frames = []
        if self.archive.is_file():
            try:
                a = pd.read_parquet(self.archive)
                a["date"] = pd.to_datetime(a["date"]).dt.strftime("%Y-%m-%d")
                frames.append(a[[c for c in ("date", "code", "open", "close", "preclose")
                                 if c in a.columns]])
            except Exception:  # noqa: BLE001
                pass
        if self.ext_dir.is_dir():
            for f in sorted(self.ext_dir.glob("*.parquet")):
                try:
                    d = pd.read_parquet(f)
                    d["date"] = pd.to_datetime(d["date"]).dt.strftime("%Y-%m-%d")
                    if "open" not in d.columns:
                        d["open"] = None
                    frames.append(d[[c for c in ("date", "code", "open", "close", "preclose")
                                     if c in d.columns]])
                except Exception:  # noqa: BLE001
                    continue
        if self.open_dir.is_dir():
            for f in sorted(self.open_dir.glob("*.parquet")):
                try:
                    o = pd.read_parquet(f)
                    o["date"] = o["date"].astype(str).str[:10]
                    frames.append(o[["date", "code", "open"]])
                except Exception:  # noqa: BLE001
                    continue
        if not frames:
            return None
        df = pd.concat(frames, ignore_index=True)
        df["code"] = df["code"].astype(str).str.lower()
        # 侧车（后出现）覆盖原表缺失的 open；同 (code,date) 只留一条
        df = df.drop_duplicates(subset=["code", "date"], keep="last")
        return df.set_index(["code", "date"]).sort_index()

    def series(self, symbol: str) -> dict[str, dict]:
        if self._df is None:
            loaded = self._load()
            self._df = "missing" if loaded is None or len(loaded) == 0 else loaded
        if isinstance(self._df, str):
            return {}
        try:
            sub = self._df.xs(symbol.lower(), level="code")
        except KeyError:
            return {}
        out = {}
        for ds, row in sub.iterrows():
            op = row.get("open")
            out[ds] = {
                "open": None if op is None or (isinstance(op, float) and op != op) else float(op),
                "close": None if row.get("close") is None else float(row["close"]),
                "preclose": None if row.get("preclose") is None else float(row["preclose"]),
                "amount": None, "volume": None,
            }
        return out


class PriceBook:
    """价格源编排：TDX → 训练段 parquet → daily_ext 侧车（orders 自带 next_open 优先）。"""

    def __init__(self, use_tdx: bool = True, use_parquet: bool = True,
                 use_daily_ext: bool = True):
        self.tdx = TdxBook() if use_tdx else None
        self.pq = ParquetBook() if use_parquet else None
        self.ext = DailyExtBook() if use_daily_ext else None

    def book_for(self, symbol: str) -> tuple[dict, str]:
        """多源**按日期并集**合并，而不是「第一个非空源就赢」。

        实测教训（内部编号）：TDX 本地 lday 只到 12-04，但它非空 → 老写法直接返回，
        于是 12-07 的次日行情永远「不存在」，账本永不停结算。行情源是会各自落后的，
        取并集才看得见最新的那一段；同日优先取更靠前的源（TDX 有真实 OHLC）。
        """
        merged: dict[str, dict] = {}
        best_src, best_max = "none", ""
        for src, book in (("tdx_lday", self.tdx), ("etf_daily_parquet", self.pq),
                          ("daily_ext_open", self.ext)):
            if not book:
                continue
            s = book.series(symbol)
            if not s:
                continue
            top = max(s)
            if top > best_max:
                best_src, best_max = src, top
            for d, row in s.items():
                if d not in merged:            # 先到先得：tdx > parquet > ext
                    merged[d] = row
                elif merged[d].get("open") is None and row.get("open") is not None:
                    merged[d] = row            # 同日缺 open 的，用后面的源补上
        return merged, best_src


# ---------------------------------------------------------------- 模拟成交
def simulate(orders: list[dict], account: str, book: PriceBook | None = None,
             slippage_ticks: int | None = None, limit_pct: float | None = None,
             state: dict | None = None, enforce_risk: bool = True
             ) -> tuple[list[dict], list[dict], list[dict]]:
    """把订单模拟成成交。

    返回 (fills, skips, traces)：
      fills  —— source_channel='paper' 的成交记录（可直接进 dedup / 入库）
      skips  —— 未成交记录（涨跌停/停牌/无价格/决策为 skip/风控拒单），带 reason
      traces —— 每张订单一行，含 s0 → s_final 推导链（供 daily_review 第 2 节）

    风控（M2 / 内部编号 01，`enforce_risk=True` 为生产默认）：
      撮合前调 `d.gate.limits.check_intent`（本模块直接 import 同一个函数对象）四道检查——总仓 / 单行业 / 现金 / 持仓。
      账户状态 `state={"cash","positions","last_prices"}` 必须**显式注入**；不传则从
      `e/e.db` 只读推导（`e.ingest.account_state.load_state`），账本为空时以
      `accept/params.yaml` 的 `chain.total_asset` 为初始现金。state 会被本函数就地更新
      （每笔成交后扣现金、加/减持仓、刷新最新价），同一批多文件调用要复用同一个 state。
      拒单进 `skips` 并带 `risk_gate` / `risk_expected` / `risk_actual`，不静默丢弃。
      `enforce_risk=False` 只给「只验列名/成交价口径」的测试用例用，生产调用点不得传。
    """
    book = book or PriceBook()
    slip = CFG.SLIPPAGE_TICKS if slippage_ticks is None else slippage_ticks
    limit = CFG.LIMIT_PCT_WIDE if limit_pct is None else limit_pct
    tick = CFG.TICK
    fills, skips, traces = [], [], []
    limits = None
    if enforce_risk:
        if state is None:
            state = load_state(account)
        limits = load_limits()

    # 按交易日升序撮合（同日内 symbol/side 作稳定次序键）：
    # 同批次「先买后卖」必须让卖出看到更早的买入，否则会误杀合法卖单。
    ordered = sorted(orders, key=lambda o: (str(o.get("trade_date") or ""),
                                            str(o.get("symbol") or ""),
                                            str(o.get("side") or "")))
    for o in ordered:
        if o["account"] != account:
            continue
        base = {
            "account": account, "trade_date": o["trade_date"],
            # 内部编号 08：日期来自列还是文件名，必须随 trace 走，事后能查
            "date_source": o.get("date_source", "column"),
            "strategy_id": o["strategy_id"], "symbol": o["symbol"],
            "symbol_name": o.get("symbol_name", ""), "side": o["side"],
            "side_inferred": o.get("side_inferred", False),
            "decision": o.get("decision", "place"),
            # `reason` 永远是 **D 自己写的原因**，成交/未成交的技术说明放 `fill_note`，
            # 两者混在一列会让「D 为什么这么判」被行情噪声盖掉。
            "reason": o.get("reason", ""),
            "fill_note": "",
            "s0": o.get("s0"), "s_final": o.get("s_final"),
            "top_layer": o.get("top_layer", ""), "events": o.get("events", ""),
            "f_factors": o.get("f_factors", ""), "qty": o.get("qty"),
            "fill_date": None, "fill_price": None, "fill_status": None,
        }
        decision = o.get("decision", "place")
        if o["side"] is None:
            skip = {**base, "fill_status": "skip_bad_side", "fill_note": "方向无法识别"}
            skips.append(skip)
            traces.append(skip)
            continue
        if decision in SKIP_DECISIONS:
            skip = {**base, "fill_status": "skip_decision",
                    "fill_note": "D 判定不买/不动（非成交单）"}
            skips.append(skip)
            traces.append(skip)
            continue

        qty = float(o.get("qty") or 0)
        series, src = book.book_for(o["symbol"])
        fill_price = None
        if o.get("next_open"):
            fill_price = float(o["next_open"])
            src = "orders_next_open"
        # 找次一交易日
        nxt = None
        if series:
            later = sorted(d for d in series if d > o["trade_date"])
            if later:
                nxt = later[0]
        if fill_price is None:
            if not series:
                skip = {**base, "fill_status": "skip_no_price",
                        "fill_note": "无次日行情（TDX / parquet 均无该标的），不编价格"}
                skips.append(skip)
                traces.append(skip)
                continue
            if nxt is None:
                skip = {**base, "fill_status": "skip_no_next_day",
                        "fill_note": f"行情止于 {max(series)}，无次一交易日"}
                skips.append(skip)
                traces.append(skip)
                continue
            bar = series[nxt]
            if bar.get("open") is None:
                # 内部编号：daily_ext 只有收盘价，侧车没补到 open 时**不许拿收盘价冒充开盘价**
                skip = {**base, "fill_status": "skip_no_open_price",
                        "fill_note": f"{nxt} 行情缺开盘价（daily_ext 无 open，侧车未补），不编价"}
                skips.append(skip)
                traces.append(skip)
                continue
            fill_price = float(bar["open"])
        else:
            bar = series.get(nxt) if (series and nxt) else None

        # 停牌
        # 内部编号：只有**已知成交量且为 0** 才算停牌。daily_ext 侧车不带 volume（None），
        # 若沿用 `float(None or 0) <= 0` 会把「压根没这一列」误判成停牌（实测 4/4 全被判停牌）。
        _vol = None if bar is None else bar.get("volume")
        if bar is not None and _vol is not None and float(_vol) <= 0:
            skip = {**base, "fill_status": "skip_suspended",
                    "fill_note": f"{nxt} 成交量为 0（停牌），按 D 判定不成交"}
            skips.append(skip)
            traces.append(skip)
            continue
        # 涨跌停（用开盘价对前收）
        if bar is not None and bar.get("preclose"):
            pre = float(bar["preclose"])
            chg = fill_price / pre - 1 if pre else 0.0
            if o["side"] == "buy" and chg >= limit:
                skip = {**base, "fill_status": "skip_limit_up",
                        "fill_note": f"{nxt} 开盘 {chg:+.2%} ≥ 涨停阈 {limit:.1%}，买不进"}
                skips.append(skip)
                traces.append(skip)
                continue
            if o["side"] == "sell" and chg <= -limit:
                skip = {**base, "fill_status": "skip_limit_down",
                        "fill_note": f"{nxt} 开盘 {chg:+.2%} ≤ 跌停阈 {-limit:.1%}，卖不出"}
                skips.append(skip)
                traces.append(skip)
                continue

        # 滑点 1 tick：买入上滑 / 卖出下滑
        px = fill_price + slip * tick if o["side"] == "buy" else fill_price - slip * tick
        px = round(px, 3)
        if qty <= 0 and o.get("amount"):
            qty = float(o["amount"]) / px
        if qty <= 0:
            skip = {**base, "fill_status": "skip_zero_qty", "fill_note": "数量为 0"}
            skips.append(skip)
            traces.append(skip)
            continue
        amount = round(qty * px, 2)
        fee = max(round(amount * CFG.COMMISSION_RATE, 2), CFG.MIN_COMMISSION)
        if enforce_risk:
            sup = check_intent(
                side=o["side"], symbol=o["symbol"], qty=qty, price=px, fee=fee,
                cash=state["cash"], positions=state["positions"],
                last_prices=state["last_prices"], limits=limits)
            if sup is not None:
                skip = {**base, "qty": qty,
                        "fill_status": f"suppressed_{sup['gate']}",
                        "risk_gate": sup["gate"], "risk_expected": sup["expected"],
                        "risk_actual": sup["actual"],
                        "fill_note": (f"风控拒单 {sup['gate']}：期望 {sup['expected']} "
                                      f"实际 {sup['actual']}（未进撮合）")}
                skips.append(skip)
                traces.append(skip)
                continue
        fills.append({
            "account": account,
            "source_channel": CHANNEL,
            "trade_date": nxt or o["trade_date"],
            "symbol": o["symbol"],
            "symbol_name": o.get("symbol_name", ""),
            "side": o["side"],
            "qty": qty,
            "price": px,
            "amount": amount,
            "fee": fee,
            "strategy_id": o["strategy_id"],
            "factor_ids": o.get("f_factors", ""),
            "deal_no": f"P-{o['trade_date']}-{o['symbol']}-{o['side']}",
            "valuation_source": src,
            "signal_date": o["trade_date"],
            # 内部编号 01/B：上游 orders 带 order_id 时透传，否则留空由 run_daily 强制校验拦下
            "order_id": o.get("order_id"),
        })
        if enforce_risk:      # 成交后立刻更新账户状态，后续订单按新状态判
            if o["side"] == "sell":
                state["cash"] += amount - fee
                state["positions"][o["symbol"]] = \
                    state["positions"].get(o["symbol"], 0.0) - qty
            else:
                state["cash"] -= amount + fee
                state["positions"][o["symbol"]] = \
                    state["positions"].get(o["symbol"], 0.0) + qty
            state["last_prices"][o["symbol"]] = px
        traces.append({**base, "fill_date": nxt, "fill_price": px,
                       "fill_status": "filled",
                       "fill_note": f"{src} 开盘 {fill_price:.3f} {slip:+d}tick → {px:.3f}"})
    return fills, skips, traces


def ingest(date: str, account: str, d_out: Path | str | None = None,
           path: Path | str | None = None, book: PriceBook | None = None,
           db: str | Path | None = None) -> dict:
    """一步到位：找 orders → 模拟成交 → 返回三件套。"""
    files = [Path(path)] if path else discover_orders(d_out)
    picked = [f for f in files if date.replace("-", "") in f.name] or (
        files[-1:] if files and not path else [])
    if not picked:
        return {"date": date, "account": account, "orders_files": [],
                "fills": [], "skips": [], "traces": [], "source": "none"}
    fills: list[dict] = []
    skips: list[dict] = []
    traces: list[dict] = []
    n_orders = 0
    # 内部编号 05：同一交易日的多份 orders 文件必须共用**同一份**账户状态。
    # 每份文件各自 load_state 会让第二份文件从账本旧值重新开始，
    # 同一批成交被重复扣现金 / 重复加仓。state 只推导一次，逐文件就地累加。
    state = load_state(account, db)
    for f in picked:
        orders = load_orders(f, account)
        n_orders += len(orders)
        fl, sk, tr = simulate(orders, account, book, state=state)
        for t in tr:
            t["orders_file"] = f.name
        fills.extend(fl)
        skips.extend(sk)
        traces.extend(tr)
    return {"date": date, "account": account,
            "orders_files": [str(f) for f in picked],
            "orders": n_orders, "fills": fills, "skips": skips, "traces": traces,
            "state": {"cash": state["cash"], "positions": dict(state["positions"]),
                      "source": state.get("source"), "n_files": len(picked)},
            "source": "d_out" if not path else "file"}
