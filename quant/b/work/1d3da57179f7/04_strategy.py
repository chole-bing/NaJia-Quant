# coding: utf-8
# =============================================================================
# 本文件由 quant/b/translate/emit_kh.py 自动生成 —— 不要手改。
# 手改会在下一次出包时被覆盖；若生成结果有错，改生成器，不要改产物。
#
#   item_id       : 1d3da57179f7
#   src_name      : KDJ-KDT15V5.txt
#   formula_hash  : 1d3da57179f72017bc591f6bf8283a004dd3136daf8d48b55a207c3f953b00b4
#   generated_at  : 2026-11-30T22:30:55.504255
#   generator     : emit_kh.py v1
#   buy_vars      : ['B1']
#   sell_vars     : ['S1']
#   combine       : and
# =============================================================================
from khQuantImport import *      # kh 必须
import logging

ITEM_ID = '1d3da57179f7'
BUY_VARS = ['B1']
SELL_VARS = ['S1']
COMBINE = 'and'
FIELDS = ['open', 'high', 'low', 'close', 'volume', 'amount', 'preClose']
# 原变量名 → 生成代码里的标识符。`_eval_all` 返回的 locals 用的是标识符
# （v_B1 这类），信号名却是用户公式里的原名（B1）——没有这张表，取信号时
# 永远 get 不到，结果是"每根都判 False"、零成交，而对拍会把这件事记成
# "策略漏信号"（实测：1225 根 0 笔，日志只留一句"回测期间没有产生交易记录"）。
VAR_MAP = {'NN': 'v_NN', 'M1': 'v_M1', 'M2': 'v_M2', 'TT': 'v_TT', 'ZN': 'v_ZN', 'CD': 'v_CD', 'BN': 'v_BN', 'EPS': 'v_EPS', 'GN': 'v_GN', 'GK': 'v_GK', 'RNG': 'v_RNG', 'RVALID': 'v_RVALID', 'RSVRAW': 'v_RSVRAW', 'RSV': 'v_RSV', 'PACT': 'v_PACT', 'VOK': 'v_VOK', 'KV': 'v_KV', 'DV': 'v_DV', 'JV': 'v_JV', 'GAP': 'v_GAP', 'RDY': 'v_RDY', 'MID': 'v_MID', 'SDV': 'v_SDV', 'BW': 'v_BW', 'EXPAND': 'v_EXPAND', 'UPENV': 'v_UPENV', 'DNENV': 'v_DNENV', 'HZ': 'v_HZ', 'LZ': 'v_LZ', 'NH': 'v_NH', 'NL': 'v_NL', 'HENT': 'v_HENT', 'LENT': 'v_LENT', 'HRESET': 'v_HRESET', 'LRESET': 'v_LRESET', 'TRV': 'v_TRV', 'ATR0': 'v_ATR0', 'NEWDT': 'v_NEWDT', 'DB': 'v_DB', 'OP0': 'v_OP0', 'PC0': 'v_PC0', 'AR0': 'v_AR0', 'GRDY': 'v_GRDY', 'GPDAY': 'v_GPDAY', 'GSAFE': 'v_GSAFE', 'LAREA': 'v_LAREA', 'HAREA': 'v_HAREA', 'UPM': 'v_UPM', 'DNM': 'v_DNM', 'UPP': 'v_UPP', 'DNP': 'v_DNP', 'B0': 'v_B0', 'S0': 'v_S0', 'B1': 'v_B1', 'S1': 'v_S1', 'SDAY': 'v_SDAY', 'BC': 'v_BC', 'SC': 'v_SC', 'TUP': 'v_TUP', 'TDN': 'v_TDN', 'RUP': 'v_RUP', 'RDN': 'v_RDN', 'REG0': 'v_REG0', 'AGE0': 'v_AGE0', 'SHOWOK': 'v_SHOWOK', 'PREG': 'v_PREG', 'PUP': 'v_PUP', 'PDN': 'v_PDN', 'PMIX': 'v_PMIX', 'TURN': 'v_TURN', 'K': 'v_K', 'D': 'v_D', 'J': 'v_J', '_ANON_74': 'v__ANON_74', '_ANON_75': 'v__ANON_75', '_ANON_76': 'v__ANON_76'}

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


# ---------------- 历史缓冲：因果重放（Q7 已禁未来函数，故等价于全序列） --------
_N_TOTAL = 0
_BUF = {}          # {code: {field: [float, ...]}}
_LAST = {}         # {code: 上一根算出来的 {'buy': bool, 'sell': bool}}


def _push(data, sc):
    """把当前这根 K 追加进缓冲，返回该标的字段字典（numpy 数组）。

    DATE 不是行情字段，是日历：kh 侧的 khGet(data,'date_num') 给 "YYYYMMDD"，
    与 b.batch._load_bars 从 bars.csv 算出的整数日期同格式（P-B 只用
    DATE<>REF(DATE,1) / DATE=REF(DATE,1) 这类相等/不等比较，两种来源等价）。
    """
    global _N_TOTAL
    b = _BUF.setdefault(sc, {**{f: [] for f in FIELDS}, "DATE": []})
    for f in FIELDS:
        b[f].append(float(khPrice(data, sc, f)))
    b["DATE"].append(float(khGet(data, "date_num") or 0))
    _N_TOTAL = len(b[FIELDS[0]])
    out = {f.upper(): np.asarray(b[f], dtype=float) for f in FIELDS}
    out["DATE"] = np.asarray(b["DATE"], dtype=float)
    return out


def _eval_all(cols):
    """按语句顺序求值，返回 {原变量名: Series}。纯代码，无模型。

    ⚠ 第一段列绑定不是样板：生成出来的算式直接写 `CLOSE` / `HIGH` 这些名字，
    没有这一段，策略在 kh 里每根都会 NameError → 被 khHandlebar 的 except 吞掉
    → 0 笔成交，而对拍会把 0 成交解释成"策略漏信号"。绑不上就让它抛，
    不许用 0 或 NaN 兜底（那会静默产出全 False 的信号）。
    """
    CLOSE = cols["CLOSE"]
    OPEN = cols["OPEN"]
    HIGH = cols["HIGH"]
    LOW = cols["LOW"]
    VOL = cols["VOL"] if "VOL" in cols else cols["VOLUME"]
    AMOUNT = cols["AMOUNT"]
    PRECLOSE = cols["PRECLOSE"]
    DATE = cols["DATE"]
    v_NN = 9    # NN
    v_M1 = 3    # M1
    v_M2 = 3    # M2
    v_TT = 3    # TT
    v_ZN = 6    # ZN
    v_CD = 4    # CD
    v_BN = 29    # BN
    v_EPS = 1e-06    # EPS
    v_GN = 14    # GN
    v_GK = 1.5    # GK
    v_RNG = (_HHV(HIGH, v_NN) - _LLV(LOW, v_NN))    # RNG
    v_RVALID = (v_RNG > v_EPS)    # RVALID
    v_RSVRAW = _IF(v_RVALID, (_DIV((CLOSE - _LLV(LOW, v_NN)), _MAX(v_RNG, v_EPS)) * 100), 50)    # RSVRAW
    v_RSV = _IF((_COUNT(v_RVALID, 0) > 0), _VALUEWHEN(v_RVALID, v_RSVRAW), 50)    # RSV
    v_PACT = _AND(((HIGH - LOW) > v_EPS), (VOL > 0))    # PACT
    v_VOK = (_COUNT(_AND(v_RVALID, v_PACT), 2) == 2)    # VOK
    v_KV = _SMA(v_RSV, v_M1, 1)    # KV
    v_DV = _SMA(v_KV, v_M2, 1)    # DV
    v_JV = ((3 * v_DV) - (2 * v_KV))    # JV
    v_GAP = (v_KV - v_DV)    # GAP
    v_RDY = (_BARSCOUNT(CLOSE) > (2 * v_BN))    # RDY
    v_MID = _MA(CLOSE, v_BN)    # MID
    v_SDV = _STD(CLOSE, v_BN)    # SDV
    v_BW = (_DIV((4 * v_SDV), _MAX(v_MID, v_EPS)) * 100)    # BW
    v_EXPAND = (_COUNT(((v_BW - _REF(v_BW, 1)) > v_EPS), 2) == 2)    # EXPAND
    v_UPENV = _AND((v_MID > _REF(v_MID, 3)), (CLOSE > (v_MID + v_SDV)), v_EXPAND)    # UPENV
    v_DNENV = _AND((v_MID < _REF(v_MID, 3)), (CLOSE < (v_MID - v_SDV)), v_EXPAND)    # DNENV
    v_HZ = (_MIN(v_KV, v_DV) > 80)    # HZ
    v_LZ = (_MAX(v_KV, v_DV) < 20)    # LZ
    v_NH = _AND((_BARSCOUNT(CLOSE) > 5), (HIGH > _REF(_HHV(HIGH, 5), 1)))    # NH
    v_NL = _AND((_BARSCOUNT(CLOSE) > 5), (LOW < _REF(_LLV(LOW, 5), 1)))    # NL
    v_HENT = _AND(v_HZ, (_COUNT(v_HZ, 3) >= 2), (_COUNT(v_NH, 3) > 0))    # HENT
    v_LENT = _AND(v_LZ, (_COUNT(v_LZ, 3) >= 2), (_COUNT(v_NL, 3) > 0))    # LENT
    v_HRESET = _OR((v_DV < 70), (_BARSCOUNT(CLOSE) == 1))    # HRESET
    v_LRESET = _OR((v_DV > 30), (_BARSCOUNT(CLOSE) == 1))    # LRESET
    v_TRV = _MAX((HIGH - LOW), _MAX(_ABS((HIGH - _REF(CLOSE, 1))), _ABS((LOW - _REF(CLOSE, 1)))))    # TRV
    v_ATR0 = _MA(v_TRV, v_GN)    # ATR0
    v_NEWDT = _OR((_BARSCOUNT(CLOSE) == 1), (DATE != _REF(DATE, 1)))    # NEWDT
    v_DB = _BARSLAST(v_NEWDT)    # DB
    v_OP0 = _REF(OPEN, v_DB)    # OP0
    v_PC0 = _REF(CLOSE, (v_DB + 1))    # PC0
    v_AR0 = _REF(v_ATR0, (v_DB + 1))    # AR0
    v_GRDY = _AND((_BARSCOUNT(CLOSE) > (v_DB + v_GN)), (v_PC0 > 0))    # GRDY
    v_GPDAY = _AND(v_GRDY, (_ABS((v_OP0 - v_PC0)) > (v_GK * _MAX(v_AR0, v_EPS))))    # GPDAY
    v_GSAFE = _OR((v_GPDAY == 0), (v_DB >= 1))    # GSAFE
    v_LAREA = _AND((_LLV(v_DV, v_ZN) < 30), (v_DV < 50))    # LAREA
    v_HAREA = _AND((_HHV(v_DV, v_ZN) > 70), (v_DV > 50))    # HAREA
    v_UPM = (_COUNT((v_GAP > v_TT), 2) == 2)    # UPM
    v_DNM = (_COUNT((v_GAP < (0 - v_TT)), 2) == 2)    # DNM
    v_UPP = _AND((CLOSE > _MA(CLOSE, 5)), (CLOSE > _REF(CLOSE, 1)))    # UPP
    v_DNP = _AND((CLOSE < _MA(CLOSE, 5)), (CLOSE < _REF(CLOSE, 1)))    # DNP
    v_B0 = _AND(v_RDY, v_VOK, v_GSAFE, v_LAREA, v_UPM, v_UPP, (v_DNENV == 0))    # B0
    v_S0 = _AND(v_RDY, v_VOK, v_GSAFE, v_HAREA, v_DNM, v_DNP, (v_UPENV == 0))    # S0
    v_B1 = _AND(v_B0, (_REF(v_B0, 1) == 0))    # B1
    v_S1 = _AND(v_S0, (_REF(v_S0, 1) == 0))    # S1
    v_SDAY = (DATE == _REF(DATE, 1))    # SDAY
    v_BC = _AND(_REF(v_B1, 1), v_SDAY)    # BC
    v_SC = _AND(_REF(v_S1, 1), v_SDAY)    # SC
    v_TUP = _AND((v_MID > _REF(v_MID, 3)), (CLOSE > v_MID))    # TUP
    v_TDN = _AND((v_MID < _REF(v_MID, 3)), (CLOSE < v_MID))    # TDN
    v_RUP = _AND(v_RDY, (_COUNT(v_TUP, 2) == 2))    # RUP
    v_RDN = _AND(v_RDY, (_COUNT(v_TDN, 2) == 2))    # RDN
    v_REG0 = _IF(v_RUP, 1, _IF(v_RDN, -1, 0))    # REG0
    v_AGE0 = _IF(v_RUP, _BARSLASTCOUNT(v_RUP), _IF(v_RDN, _BARSLASTCOUNT(v_RDN), _BARSLASTCOUNT(_AND(v_RDY, (v_REG0 == 0)))))    # AGE0
    v_SHOWOK = _REF(v_RDY, 1)    # SHOWOK
    v_PREG = _REF(v_REG0, 1)    # PREG
    v_PUP = _AND(v_SHOWOK, (v_PREG == 1))    # PUP
    v_PDN = _AND(v_SHOWOK, (v_PREG == -1))    # PDN
    v_PMIX = _AND(v_SHOWOK, (v_PREG == 0))    # PMIX
    v_TURN = _AND(v_SHOWOK, _OR((_REF(v_SHOWOK, 1) == 0), (v_PREG != _REF(v_PREG, 1))))    # TURN
    v_K = v_KV    # K
    v_D = v_DV    # D
    v_J = v_JV    # J
    v__ANON_74 = 20    # _ANON_74
    v__ANON_75 = 50    # _ANON_75
    v__ANON_76 = 80    # _ANON_76
    return locals()


def init(stocks=None, data=None):
    logging.info("[1d3da57179f7] KDJ-KDT15V5.txt 启动；BUY=['B1'] SELL=['S1'] combine=and")


def khHandlebar(data):
    signals = []
    for sc in khGet(data, "stocks"):
        cols = _push(data, sc)
        try:
            env = _eval_all(cols)
        except Exception as e:
            logging.error("[{}] 公式求值失败：{}".format(sc, e))
            continue

        def _truth(varname):
            v = env.get(VAR_MAP.get(varname, varname))
            if v is None:
                return False
            v = v.iloc[-1] if hasattr(v, "iloc") else v
            try:
                return bool(v) and not (isinstance(v, float) and math.isnan(v))
            except Exception:
                return False

        bs = [_truth(v) for v in BUY_VARS] if BUY_VARS else []
        ss = [_truth(v) for v in SELL_VARS] if SELL_VARS else []
        if COMBINE == "and":
            buy = all(bs) if bs else False
            sell = all(ss) if ss else False
        else:
            buy = any(bs) if bs else False
            sell = any(ss) if ss else False

        price = khPrice(data, sc, "close")
        has = khHas(data, sc)
        prev = _LAST.get(sc, {"buy": False, "sell": False})
        _LAST[sc] = {"buy": buy, "sell": sell}

        # 只在"信号由假变真"时下单：否则连续为真的日子会每天加仓/卖出
        if buy and not prev["buy"] and not has:
            signals.extend(generate_signal(data, sc, price, 1.0, "buy", "P-B3 buy:['B1']"))
        elif sell and not prev["sell"] and has:
            signals.extend(generate_signal(data, sc, price, 1.0, "sell", "P-B3 sell:['S1']"))
    return signals
