# coding: utf-8
"""P-B.3 翻译器：通达信 AST → 可被 kh.exe 直接跑的策略源码。

设计要点（三条，缺一不可）
--------------------------------------------------------------------------
1. **零 LLM**。整个过程是 AST → Python 源码的确定性映射，同样的输入永远是
   同样的输出（sha256 可复现）。凡是需要"理解语义"的判断（勾 BUY/SELL、
   判断这段公式是什么意思）**不在本模块里做**，那是人的事。

2. **语义自包含**。生成的 `strategy.py` 里**内联**了用到的函数运行时，不从
   `b.parser` 导入任何东西。理由：kh 在它自己的进程里 exec 这份源码，
   `quant/b/` 未必在 sys.path 上。更要紧的是——运行时语义必须**逐行等于**
   `quant/b/parser/funcs.py`，否则「本地算的通达信信号」与「kh 里算的策略
   信号」会不同源，一致率就成了两个 bug 互相抵消的产物。

3. **不用 MyTT 的语义敏感函数**。实测 `E:\\量化\\khQuant\\_internal\\MyTT.py`：
   - `STD(S,N)` = `rolling(N).std(ddof=0)` —— 而 `funcs.py` 的 `STD` 是 ddof=1
     （`STDP` 才是 ddof=0）。用 MyTT 的 STD 会让所有含 STD 的公式静默偏移
     √(N/(N−1))。
   - `HHV`/`LLV` 在该文件里**定义了两次**（第 71/75 行与第 426/443 行），
     后者覆盖前者。整数窗口下两者等价，所以不算 bug，但说明它未经清理。
   结论：`khQuantImport` 仍照常 `import *`（kh 需要它），但本模块生成的代码
   **只用内联运行时**，同名函数在模块命名空间里覆盖 MyTT 的版本。

4. **因果重放**。公式被 Q7 约束为不含未来函数（`REF` 负参 / `REFX`/`BACKSET`
   一票否决），因此"逐根追加历史再整段重算、取最后一个值"与"一次性全序列
   向量计算"结果**必然相同**。本模块用前者（kh 的回调模型只能这样），
   并把这个等价性写进 `_selftest`。

不使用本模块做的事
--------------------------------------------------------------------------
- 不判断"这个变量该不该当买入条件"（P-B §六 第 3 步，人勾）
- 不生成 `signal_map.json`
- 不调 kh（`b/verify/run_kh.py` 的职责）
"""
from __future__ import annotations

import json
import re
from dataclasses import dataclass, field

from b.parser import tokenize as T
from b.parser import funcs as F

# ---------------------------------------------------------------------------
# 一、代码生成
# ---------------------------------------------------------------------------

# 通达信变量名 → Python 标识符（保留原名做注释，禁止静默丢弃）
_ID_SAFE = re.compile(r"[^0-9A-Za-z_]")


def py_ident(name: str, used: set[str]) -> str:
    """把通达信变量名转成合法且不冲突的 Python 标识符。

    中文变量名在 Python 3 里合法，但 kh 的日志/异常里会乱码，且 `V`/`C`/`O`
    这类单字母会与基础列冲突，所以一律加前缀 `v_`；冲突再追加序号。
    """
    base = "v_" + _ID_SAFE.sub("_", name)
    if base not in used:
        used.add(base)
        return base
    i = 2
    while f"{base}_{i}" in used:
        i += 1
    used.add(f"{base}_{i}")
    return f"{base}_{i}"


# 基础列别名 → 运行时变量名
_COL = {
    "CLOSE": "CLOSE", "C": "CLOSE",
    "OPEN": "OPEN", "O": "OPEN",
    "HIGH": "HIGH", "H": "HIGH",
    "LOW": "LOW", "L": "LOW",
    "VOL": "VOL", "VOLUME": "VOL", "V": "VOL",
    "AMOUNT": "AMOUNT", "AMO": "AMOUNT",
    "PRECLOSE": "PRECLOSE", "PRECL": "PRECLOSE",
    # 日历列：整数 YYYYMMDD（kh 侧来自 khGet(data,'date_num')）
    "DATE": "DATE",
}


def _num_lit(v: float) -> str:
    """常量字面量。整数写成 9 而不是 9.0，避免生成代码里全是 .0 影响可读性。"""
    if float(v).is_integer():
        return repr(int(v))
    return repr(float(v))


def codegen_expr(n: T.Node, vars_map: dict[str, str]) -> str:
    """AST 节点 → Python 表达式源码。"""
    if isinstance(n, T.Num):
        return _num_lit(n.value)

    if isinstance(n, T.Var):
        if n.name in _COL:
            return _COL[n.name]
        if n.name in vars_map:
            return vars_map[n.name]
        raise CodegenError(f"未定义变量 {n.name!r}（引用顺序错或未赋值）")

    if isinstance(n, T.Call):
        name = n.name
        if name not in F.WHITELIST:
            raise CodegenError(f"白名单外函数 {name}（P-B §十 第 4 条：必须 RAISE 报备，不许猜）")
        args = [codegen_expr(a, vars_map) for a in n.args]
        if name == "IF":
            return f"_IF({args[0]}, {args[1]}, {args[2]})"
        return f"_{name}({', '.join(args)})"

    if isinstance(n, T.Un):
        if n.op == "NOT":
            return f"(~_B({codegen_expr(n.operand, vars_map)}))"
        return f"(-({codegen_expr(n.operand, vars_map)}))"

    if isinstance(n, T.Bin):
        a = codegen_expr(n.left, vars_map)
        b = codegen_expr(n.right, vars_map)
        if n.op == "/":
            # 除零必须出 NaN 而不是 inf（inf 会让后续比较恒真，产生假信号）
            return f"_DIV({a}, {b})"
        if n.op == "<>":
            return f"({a} != {b})"
        if n.op == "=":
            return f"({a} == {b})"
        return f"({a} {n.op} {b})"

    if isinstance(n, T.Bool):
        # 布尔合取必须走 _AND/_OR，不能直接拼 `&`：REF(布尔量,1) 得到的是
        # 带 NaN 的 object 列，`object & bool` 会当场 TypeError（实测 kh 里
        # 每根都抛、被 except 吞掉 → 0 笔成交 → 对拍把 0 成交记成"策略漏信号"）。
        fn = "_AND" if n.op == "AND" else "_OR"
        return f"{fn}({', '.join(codegen_expr(x, vars_map) for x in n.items)})"

    raise CodegenError(f"无法生成代码的节点类型：{type(n).__name__}")


class CodegenError(Exception):
    pass


def codegen_program(prog: T.Program) -> tuple[list[tuple[str, str, str]], dict[str, str]]:
    """整段程序 → [(原变量名, py 变量名, 源码行)] + 变量映射表。"""
    used: set[str] = set()
    vars_map: dict[str, str] = {}
    lines: list[tuple[str, str, str]] = []
    for stmt in prog.stmts:
        src = codegen_expr(stmt.expr, vars_map)
        ident = py_ident(stmt.name, used)
        vars_map[stmt.name] = ident
        lines.append((stmt.name, ident, src))
    return lines, vars_map


# ---------------------------------------------------------------------------
# 二、内联运行时（必须逐行等价于 b/parser/funcs.py）
# ---------------------------------------------------------------------------

RUNTIME = r'''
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
'''


# ---------------------------------------------------------------------------
# 三、策略模板
# ---------------------------------------------------------------------------

_HEADER = '''# coding: utf-8
# =============================================================================
# 本文件由 quant/b/translate/emit_kh.py 自动生成 —— 不要手改。
# 手改会在下一次出包时被覆盖；若生成结果有错，改生成器，不要改产物。
#
#   item_id       : {item_id}
#   src_name      : {src_name}
#   formula_hash  : {formula_hash}
#   generated_at  : {generated_at}
#   generator     : emit_kh.py v1
#   buy_vars      : {buy_vars}
#   sell_vars     : {sell_vars}
#   combine       : {combine}
# =============================================================================
from khQuantImport import *      # kh 必须
import logging

ITEM_ID = {item_id!r}
BUY_VARS = {buy_vars!r}
SELL_VARS = {sell_vars!r}
COMBINE = {combine!r}
FIELDS = {fields!r}
# 原变量名 → 生成代码里的标识符。`_eval_all` 返回的 locals 用的是标识符
# （v_B1 这类），信号名却是用户公式里的原名（B1）——没有这张表，取信号时
# 永远 get 不到，结果是"每根都判 False"、零成交，而对拍会把这件事记成
# "策略漏信号"（实测：1225 根 0 笔，日志只留一句"回测期间没有产生交易记录"）。
VAR_MAP = {var_map!r}
'''

_LOOP = '''

# ---------------- 历史缓冲：因果重放（Q7 已禁未来函数，故等价于全序列） --------
_N_TOTAL = 0
_BUF = {{}}          # {{code: {{field: [float, ...]}}}}
_LAST = {{}}         # {{code: 上一根算出来的 {{'buy': bool, 'sell': bool}}}}


def _push(data, sc):
    """把当前这根 K 追加进缓冲，返回该标的字段字典（numpy 数组）。

    DATE 不是行情字段，是日历：kh 侧的 khGet(data,'date_num') 给 "YYYYMMDD"，
    与 b.batch._load_bars 从 bars.csv 算出的整数日期同格式（P-B 只用
    DATE<>REF(DATE,1) / DATE=REF(DATE,1) 这类相等/不等比较，两种来源等价）。
    """
    global _N_TOTAL
    b = _BUF.setdefault(sc, {{**{{f: [] for f in FIELDS}}, "DATE": []}})
    for f in FIELDS:
        b[f].append(float(khPrice(data, sc, f)))
    b["DATE"].append(float(khGet(data, "date_num") or 0))
    _N_TOTAL = len(b[FIELDS[0]])
    out = {{f.upper(): np.asarray(b[f], dtype=float) for f in FIELDS}}
    out["DATE"] = np.asarray(b["DATE"], dtype=float)
    return out


def _eval_all(cols):
    """按语句顺序求值，返回 {{原变量名: Series}}。纯代码，无模型。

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
{body}
    return locals()


def init(stocks=None, data=None):
    logging.info("[{item_id}] {src_name} 启动；BUY={buy_vars} SELL={sell_vars} combine={combine}")


def khHandlebar(data):
    signals = []
    for sc in khGet(data, "stocks"):
        cols = _push(data, sc)
        try:
            env = _eval_all(cols)
        except Exception as e:
            logging.error("[{{}}] 公式求值失败：{{}}".format(sc, e))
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
        prev = _LAST.get(sc, {{"buy": False, "sell": False}})
        _LAST[sc] = {{"buy": buy, "sell": sell}}

        # 只在"信号由假变真"时下单：否则连续为真的日子会每天加仓/卖出
        if buy and not prev["buy"] and not has:
            signals.extend(generate_signal(data, sc, price, 1.0, "buy", "P-B3 buy:{buy_vars}"))
        elif sell and not prev["sell"] and has:
            signals.extend(generate_signal(data, sc, price, 1.0, "sell", "P-B3 sell:{sell_vars}"))
    return signals
'''


@dataclass
class EmitResult:
    strategy_py: str
    used_funcs: list[str] = field(default_factory=list)
    var_map: dict[str, str] = field(default_factory=dict)
    warnings: list[str] = field(default_factory=list)

    def as_dict(self) -> dict:
        return {"used_funcs": self.used_funcs, "var_map": self.var_map,
                "warnings": self.warnings,
                "strategy_len": len(self.strategy_py)}


def _scan_funcs(prog: T.Program) -> list[str]:
    seen: set[str] = set()

    def walk(n: T.Node) -> None:
        if isinstance(n, T.Call):
            seen.add(n.name)
            for a in n.args:
                walk(a)
        elif isinstance(n, T.Un):
            walk(n.operand)
        elif isinstance(n, T.Bin):
            walk(n.left)
            walk(n.right)
        elif isinstance(n, T.Bool):
            for x in n.items:
                walk(x)

    for s in prog.stmts:
        walk(s.expr)
    return sorted(seen)


def emit_strategy(prog: T.Program, *, buy_vars: list[str], sell_vars: list[str],
                  combine: str = "and", item_id: str = "unknown",
                  src_name: str = "", formula_hash: str = "",
                  generated_at: str = "", fields: list[str] | None = None
                  ) -> EmitResult:
    """AST → kh 策略源码。确定性：同输入同输出。"""
    if combine not in ("and", "or"):
        raise CodegenError(f"combine 只能是 'and' 或 'or'，收到 {combine!r}")
    for v in list(buy_vars) + list(sell_vars):
        if v not in {s.name for s in prog.stmts}:
            raise CodegenError(f"signal_map 里的变量 {v!r} 不在这段公式里")

    lines, var_map = codegen_program(prog)
    used = _scan_funcs(prog)

    warns: list[str] = []
    if not buy_vars:
        warns.append("没有 BUY 变量：策略永远不会买入（P-B §六 要求至少一买一卖）")
    if not sell_vars:
        warns.append("没有 SELL 变量：策略只进不出")
    if "STD" in used:
        warns.append("用到 STD：本运行时取 ddof=1（估算标准差）。"
                     "MyTT 的 STD 是 ddof=0，两者差 √(N/(N−1))，不要混用")

    body_lines = []
    for orig, ident, src in lines:
        # 行尾注释保留原变量名，便于人工核对（中文名不会出现在标识符里）
        body_lines.append(f"    {ident} = {src}    # {orig}")
    body = "\n".join(body_lines)

    head = _HEADER.format(
        item_id=item_id, src_name=src_name, formula_hash=formula_hash,
        generated_at=generated_at, buy_vars=list(buy_vars), sell_vars=list(sell_vars),
        combine=combine, fields=list(fields or ["open", "high", "low", "close", "volume",
                                                "amount", "preClose"]),
        var_map=dict(var_map),
    )
    loop = _LOOP.format(
        body=body, item_id=item_id, src_name=src_name,
        buy_vars=list(buy_vars), sell_vars=list(sell_vars), combine=combine,
    )
    return EmitResult(strategy_py=head + RUNTIME + loop, used_funcs=used,
                      var_map=var_map, warnings=warns)


# ---------------------------------------------------------------------------
# 四、config.kh（JSON 配置，与样例逐字段对齐）
# ---------------------------------------------------------------------------

def emit_config(*, strategy_path: str, data_root: str, stock_list: list[str],
                start: str, end: str, kline_period: str = "1d",
                init_capital: float = 1_000_000.0,
                benchmark: str = "sh.000300") -> str:
    """生成 `.kh` 配置。字段名与 `E:\\量化\\khQuant\\_internal\\strategies\\*.kh` 一致。

    `data_mode` 固定 `custom`、`dividend_type` 固定 `front`（P-B §七 明文）。
    路径必须绝对——kh 的 cwd 不是配置所在目录。
    """
    cfg = {
        "system": {"userdata_path": data_root},
        "run_mode": "backtest",
        "account": {"account_id": "", "account_type": "STOCK"},
        "strategy_file": strategy_path,
        "data_mode": "custom",
        "backtest": {
            "start_time": start, "end_time": end,
            "init_capital": float(init_capital), "min_volume": 100,
            "benchmark": benchmark,
            "trade_cost": {
                "min_commission": 5.0, "commission_rate": 0.0001,
                "stamp_tax_rate": 0.0005, "flow_fee": 0.0,
                "slippage": {"type": "ratio", "tick_size": 0.01,
                             "tick_count": 2, "ratio": 0.01},
            },
            "trigger": {"type": kline_period, "custom_times": ["09:30:00"],
                        "start_time": "09:30:00", "end_time": "15:00:00",
                        "interval": 300},
        },
        "data": {
            "kline_period": kline_period,
            "dividend_type": "front",
            "fields": ["open", "high", "low", "close", "volume", "amount",
                       "settelementPrice", "openInterest", "preClose", "suspendFlag"],
            "stock_list": list(stock_list),
        },
        "market_callback": {"pre_market_enabled": False, "pre_market_time": "08:30:00",
                            "post_market_enabled": False, "post_market_time": "15:30:00"},
        "risk": {"position_limit": 0.95, "order_limit": 100, "loss_limit": 0.1},
    }
    return json.dumps(cfg, ensure_ascii=False, indent=4)


# ---------------------------------------------------------------------------
# 五、自检
# ---------------------------------------------------------------------------

def _selftest() -> list[tuple[str, bool, str]]:
    import numpy as np
    import pandas as pd

    res: list[tuple[str, bool, str]] = []

    def check(name: str, cond: bool, detail: str = "") -> None:
        res.append((name, bool(cond), str(detail)))

    # G1 同输入同输出（确定性）
    src = ("RSV:=(CLOSE-LLV(LOW,9))/(HHV(HIGH,9)-LLV(LOW,9))*100;\n"
           "K:SMA(RSV,3,1);\nD:SMA(K,3,1);\nBC:CROSS(K,D) AND D<20;\n")
    p1 = T.parse(src)
    a = emit_strategy(p1, buy_vars=["BC"], sell_vars=[], item_id="t")
    b = emit_strategy(T.parse(src), buy_vars=["BC"], sell_vars=[], item_id="t")
    check("G1 生成结果确定（两次 sha256 相同）", a.strategy_py == b.strategy_py)

    # G2 除零走 _DIV
    check("G2 除法生成 _DIV（不会出现 inf）", "_DIV(" in a.strategy_py)

    # G3 白名单外函数必须抛
    try:
        emit_strategy(T.parse("X:FOO(C,5);"), buy_vars=["X"], sell_vars=[])
        check("G3 白名单外函数必须抛", False)
    except CodegenError:
        check("G3 白名单外函数必须抛", True)

    # G4 signal_map 里的变量必须在公式里
    try:
        emit_strategy(T.parse("A:C;"), buy_vars=["NOPE"], sell_vars=[])
        check("G4 不存在的 signal 变量必须抛", False)
    except CodegenError:
        check("G4 不存在的 signal 变量必须抛", True)

    # G5 生成源码可编译（语法正确）
    try:
        compile(a.strategy_py, "<emitted>", "exec")
        check("G5 生成的 strategy.py 可编译", True)
    except SyntaxError as e:
        check("G5 生成的 strategy.py 可编译", False, str(e))

    # G6 回放 == 全序列（本模块最关键的断言）
    n = 60
    rng = np.random.default_rng(7)
    close = np.cumsum(rng.normal(0, 0.4, n)) + 30
    high = close + np.abs(rng.normal(0, 0.3, n))
    low = close - np.abs(rng.normal(0, 0.3, n))
    env = {"CLOSE": pd.Series(close), "HIGH": pd.Series(high),
           "LOW": pd.Series(low), "OPEN": pd.Series(close),
           "VOL": pd.Series(np.abs(rng.normal(1000, 100, n)))}
    ref = F.evaluate(T.parse(src), env)
    ref_last = {k: float(v.iloc[-1]) for k, v in ref.items()
                if k in ("K", "D") and not pd.isna(v.iloc[-1])}

    # 把内联运行时 exec 出来，逐根重放
    ns: dict = {"_N_TOTAL": 0}
    exec(RUNTIME, ns)  # noqa: S102
    body_lines, var_map = codegen_program(T.parse(src))
    code = "\n".join(f"    {i} = {s}" for _, i, s in body_lines)
    fn_src = "def _ev(cols):\n" + "\n".join(
        f"    {k} = cols[{k!r}]" for k in ("CLOSE", "HIGH", "LOW", "OPEN", "VOL")) + "\n" + code + "\n    return locals()\n"
    exec(fn_src, ns)  # noqa: S102

    got_last = {}
    for t in range(1, n + 1):
        cols = {k: v.to_numpy()[:t] for k, v in env.items()}
        ns["_N_TOTAL"] = t
        out = ns["_ev"](cols)
        if t == n:
            for k in ("K", "D"):
                v = out[var_map[k]]
                got_last[k] = float(v.iloc[-1])
    ok = all(abs(got_last[k] - ref_last[k]) < 1e-12 for k in ref_last)
    check(f"G6 逐根重放 == 全序列向量算（K/D 末值）", ok,
          f"replay={got_last} ref={ref_last}")

    # G7 内联运行时与 funcs.py 的 STD 口径一致（ddof=1）
    s = pd.Series(np.arange(1, 11, dtype=float))
    ns["_N_TOTAL"] = 10
    mine = float(ns["_STD"](s, 5).iloc[-1])
    refstd = float(F.f_std(s, 5, s.index).iloc[-1])
    check("G7 内联 _STD 与 funcs.f_std 同值（ddof=1）", abs(mine - refstd) < 1e-12,
          f"inline={mine} ref={refstd}")

    # G8 MyTT 的 STD 是 ddof=0，必须与我们的不同（证明不能混用）
    pop = float(s.rolling(5).std(ddof=0).iloc[-1])
    check("G8 MyTT 口径(ddof=0) 与我们不同 → 禁混用",
          abs(pop - refstd) > 1e-6, f"ddof0={pop} ddof1={refstd}")

    # G9 config.kh 是合法 JSON 且关键字段正确
    # R1-06：此处原先写死了一个越过切分点的终点日期，改为从切分配置派生。
    from d import data_root as _dr
    _cap = _dr.cutover_date().replace("-", "")
    cfg_s = emit_config(strategy_path="C:/a/s.py", data_root="C:/d",
                        stock_list=["510300.SH"], start="20200101", end=_cap)
    cfg = json.loads(cfg_s)
    check("G9 config.kh 合法且 data_mode/dividend_type 合规",
          cfg["data_mode"] == "custom" and cfg["data"]["dividend_type"] == "front"
          and cfg["data"]["stock_list"] == ["510300.SH"])

    # G10 缺 SELL 必须给警告（不许静默）
    check("G10 缺 SELL 产生警告", any("SELL" in w for w in a.warnings), str(a.warnings))

    return res


def _main() -> int:
    rows = _selftest()
    bad = [r for r in rows if not r[1]]
    for name, ok, detail in rows:
        print(f"{'PASS' if ok else 'FAIL'} {name}" + (f"  [{detail}]" if detail and not ok else ""))
    print(f"\n{len(rows) - len(bad)}/{len(rows)} PASS")
    return 1 if bad else 0


if __name__ == "__main__":
    raise SystemExit(_main())
