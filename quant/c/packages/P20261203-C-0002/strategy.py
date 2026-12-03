# coding: utf-8
# =============================================================================
# 本文件由 quant/c/render/render.py 渲染生成 —— 不要手改。
# 改需求请回去改 config.json 再渲染；手改会在下一次渲染时被覆盖，
# 而且会破坏「同一份 config 渲染两次字节级一致」（P-C Q11）。
#
#   strategy_type : pool_rotation
#   template      : pool_selection
#   cfg_id        : b65101a5214e
# =============================================================================
from khQuantImport import *
import logging

# ================= 内联运行时（语义 == quant/b/parser/funcs.py） =================
# 不要改这里的语义。改 funcs.py 时必须同步这里，否则一致率失去意义。
import math
import numpy as np
import pandas as pd


def _s(x):
    if isinstance(x, pd.Series):
        return x.reset_index(drop=True)
    if isinstance(x, np.ndarray):
        return pd.Series(x)
    if isinstance(x, (list, tuple)):
        return pd.Series(list(x))
    return pd.Series([x] * _N_TOTAL, dtype=float)


def _num(x):
    return pd.to_numeric(_s(x), errors="coerce").astype(float)


def _DIV(a, b):
    """除零 → NaN。inf 会让后续 >=/< 比较恒真，静默产出假信号。"""
    A, B = _num(a), _num(b)
    return A / B.replace(0.0, np.nan)


def _int_arg(x):
    v = float(np.asarray(x).ravel()[0])
    if v != int(v):
        raise ValueError("窗口参数必须为整数，收到 %r" % (v,))
    return int(v)


def _B(x):
    """布尔归一：NaN/缺失一律 False。必须与 b/parser/funcs.bool_series 逐字同口径。"""
    s = _s(x)
    if s.dtype == bool:
        return s.fillna(False).astype(bool)
    return pd.to_numeric(s, errors="coerce").fillna(0) != 0


def _AND(*xs):
    out = _B(xs[0])
    for x in xs[1:]:
        out = out & _B(x)
    return out


def _OR(*xs):
    out = _B(xs[0])
    for x in xs[1:]:
        out = out | _B(x)
    return out


def _MA(x, n):
    n = _int_arg(n)
    return _num(x).rolling(n, min_periods=n).mean()


def _EMA(x, n):
    n = _int_arg(n)
    return _num(x).ewm(span=n, adjust=False).mean()


def _SMA(x, n, m):
    n, m = _int_arg(n), _int_arg(m)
    if n <= 0:
        raise ValueError("SMA 的 N 必须 > 0")
    return _num(x).ewm(alpha=m / n, adjust=False).mean()


def _REF(x, n):
    n = _int_arg(n)
    if n < 0:
        raise ValueError("REF 负参 %d = 引用未来数据（Q7 一票否决）" % n)
    return _num(x).shift(n)


def _CROSS(a, b):
    A, B = _num(a), _num(b)
    return (A > B) & (A.shift(1) <= B.shift(1))


def _HHV(x, n):
    n = _int_arg(n)
    return _num(x).rolling(n, min_periods=1).max()


def _LLV(x, n):
    n = _int_arg(n)
    return _num(x).rolling(n, min_periods=1).min()


def _STD(x, n):
    n = _int_arg(n)
    return _num(x).rolling(n, min_periods=n).std(ddof=1)


def _STDP(x, n):
    n = _int_arg(n)
    return _num(x).rolling(n, min_periods=n).std(ddof=0)


def _SUM(x, n):
    n = _int_arg(n)
    s = _num(x)
    return s.cumsum() if n == 0 else s.rolling(n, min_periods=n).sum()


def _COUNT(x, n):
    n = _int_arg(n)
    s = _num(_s(x) != 0)
    return s.cumsum() if n == 0 else s.rolling(n, min_periods=n).sum()


def _BARSLAST(x):
    cond = (_s(x) != 0).to_numpy()
    out = np.full(len(cond), np.nan)
    last = -1
    for i, v in enumerate(cond):
        if v:
            last = i
        out[i] = (i - last) if last >= 0 else np.nan
    return pd.Series(out)


def _IF(cond, a, b):
    c = (_s(cond) != 0).to_numpy()
    av, bv = _s(a), _s(b)
    if av.dtype == bool or bv.dtype == bool:
        return pd.Series(np.where(c, av.fillna(False).astype(bool),
                                  bv.fillna(False).astype(bool)))
    return pd.Series(np.where(c, _num(av), _num(bv)))


def _MAX(a, b):
    return pd.Series(np.maximum(_num(a), _num(b)))


def _MIN(a, b):
    return pd.Series(np.minimum(_num(a), _num(b)))


def _ABS(x):
    return _num(x).abs()


def _BARSCOUNT(x):
    return _num(x).notna().cumsum().astype(float)


def _VALUEWHEN(c, x):
    cond = _s(c) != 0
    return _num(x).where(cond).ffill()


def _FILTER(x, n):
    n = _int_arg(n)
    cond = (_s(x) != 0).to_numpy()
    out = np.zeros(len(cond), dtype=bool)
    block = 0
    for i, v in enumerate(cond):
        if block > 0:
            block -= 1
            continue
        if v:
            out[i] = True
            block = n
    return pd.Series(out)


def _BARSLASTCOUNT(x):
    cond = (_s(x) != 0).to_numpy()
    out = np.zeros(len(cond), dtype=float)
    run = 0
    for i, v in enumerate(cond):
        run = run + 1 if v else 0
        out[i] = run
    return pd.Series(out)


def _INTPART(x):
    return pd.Series(np.trunc(_num(x)))
# ============================ 内联运行时结束 ============================

# ---------------- 条件求值的受限命名空间 ----------------
import numpy as np
import pandas as pd

_TDX_ALIAS = {
    "MA": "_MA", "EMA": "_EMA", "SMA": "_SMA", "REF": "_REF", "CROSS": "_CROSS",
    "HHV": "_HHV", "LLV": "_LLV", "STD": "_STD", "STDP": "_STDP", "SUM": "_SUM",
    "COUNT": "_COUNT", "BARSLAST": "_BARSLAST", "IF": "_IF", "MAX": "_MAX",
    "MIN": "_MIN", "ABS": "_ABS", "BARSCOUNT": "_BARSCOUNT",
    "VALUEWHEN": "_VALUEWHEN", "FILTER": "_FILTER",
    "BARSLASTCOUNT": "_BARSLASTCOUNT", "INTPART": "_INTPART", "DIV": "_DIV",
}
_NS = {alias: globals()[impl] for alias, impl in _TDX_ALIAS.items() if impl in globals()}

# ---------------- 槽位（Q8 追溯见 package.json 的 q8_trace） ----------------
ENTRY_EXPR = "CROSS(MA(CLOSE,10),MA(CLOSE,30))"
EXIT_EXPR = "CLOSE<MA(CLOSE,20)"
TIMEFRAME = "1d"
SIZING = "full"
DIRECTION = "only_long"
UNIVERSE = "510300.SH,510500.SH,159915.SZ"
FILTERS = []
TOP_N = 5

# ---------------- 运行时 ----------------
CFG_ID = 'b65101a5214e'
_N_TOTAL = 0
_BUF = {}
_LAST = {}


def _push(data, sc):
    """逐根追加历史。条件表达式已被 Q7 约束为无未来函数，故重放等价于全序列计算。"""
    global _N_TOTAL
    b = _BUF.setdefault(sc, {"open": [], "high": [], "low": [],
                             "close": [], "volume": [], "amount": [], "preClose": []})
    for f in b:
        b[f].append(float(khPrice(data, sc, f)))
    _N_TOTAL = len(b["close"])
    return {"OPEN": np.asarray(b["open"], float), "HIGH": np.asarray(b["high"], float),
            "LOW": np.asarray(b["low"], float), "CLOSE": np.asarray(b["close"], float),
            "VOL": np.asarray(b["volume"], float),
            "AMOUNT": np.asarray(b["amount"], float),
            "PRECLOSE": np.asarray(b["preClose"], float)}


def _eval(expr, cols):
    """在受限命名空间里求值一条条件表达式，返回最后一个 bool。

    `_NS` 里只有白名单函数与基础列，**没有 `__builtins__`**，所以这段
    eval 不可能拿到 open/import/os 之类的东西。表达式本身在入库阶段
    已被 `c/slots/schema.py` 用 TDX 解析器校验过（能解析、无未来函数、
    全在白名单内）。
    """
    ns = dict(_NS)
    ns.update(cols)
    v = eval(expr, {"__builtins__": {}}, ns)   # noqa: S307  受限命名空间
    return bool(v.iloc[-1]) if hasattr(v, "iloc") else bool(v)


def init(stocks=None, data=None):
    logging.info("[C:%s] 启动 UNIVERSE=%s TIMEFRAME=%s DIRECTION=%s",
                 CFG_ID, UNIVERSE, TIMEFRAME, DIRECTION)
    if DIRECTION != "only_long":
        logging.warning("[C:%s] 本账户类型不支持做空，空头信号将被忽略", CFG_ID)


def khHandlebar(data):
    signals = []
    for sc in khGet(data, "stocks"):
        cols = _push(data, sc)
        prev = _LAST.get(sc, {"buy": False, "sell": False})
        try:
            buy = _eval(ENTRY_EXPR, cols)
            sell = _eval(EXIT_EXPR, cols)
        except Exception as e:
            logging.error("[%s] 条件求值失败：%s", sc, e)
            continue

        # filters 槽位（D55）：任一条不满足 → 当日不买。
        # **只拦买入，不拦卖出**：过滤条件通常是"标的在长期均线上方才做"，
        # 用它拦卖出会让已开的仓平不掉，回测会变成一直持仓。
        if buy and FILTERS:
            for _f in FILTERS:
                try:
                    if not _eval(_f, cols):
                        logging.info("[%s] 过滤未通过，本日不买：%s", sc, _f)
                        buy = False
                        break
                except Exception as e:
                    logging.error("[%s] 过滤求值失败，按不通过处理：%s %s", sc, _f, e)
                    buy = False
                    break

        # Q12 买卖互斥：同一天同时触发 → 两边都不做并记日志，不许默默选一边
        if buy and sell:
            logging.warning("[%s] Q12 同一天同时触发买与卖，本日跳过", sc)
            _LAST[sc] = {"buy": buy, "sell": sell}
            continue

        price = khPrice(data, sc, "close")
        has = khHas(data, sc)
        ratio = 1.0 if SIZING == "full" else (0.5 if SIZING == "half" else 1.0)
        if buy and not prev["buy"] and not has:
            signals.extend(generate_signal(data, sc, price, ratio, "buy", "C buy"))
        elif sell and not prev["sell"] and has:
            signals.extend(generate_signal(data, sc, price, 1.0, "sell", "C sell"))
        _LAST[sc] = {"buy": buy, "sell": sell}
    return signals
