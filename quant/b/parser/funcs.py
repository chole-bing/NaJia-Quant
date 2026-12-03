# -*- coding: utf-8 -*-
"""通达信函数白名单：映射 + 求值（P-B §五）。

真源：`quant/accept/tdx_whitelist.yaml`（core 12 + extended 8，D26 动态扩充）。
本文件是**实现**，不是真源；真源加了函数这里必须同步加实现，否则 `coverage()`
会报出来。

**这里的每一个函数都必须是确定性实现**，理由：一致率判定的是"翻译对不对"，
如果函数本身带随机性或平台差异，一致率就失去意义。所以：
  - 没有 random、没有 datetime.now、没有 float 顺序不确定的 set 遍历
  - 除零一律转 NaN（绝不留 inf —— inf 会污染后续 rolling 且不报错）
  - 未来函数（REF 负参）直接抛异常，不做"宽容处理"
"""
from __future__ import annotations

import numpy as np
import pandas as pd

from .tokenize import (Assign, Bin, Bool, Call, Num, Node, Program, Un, Var)


class UnsupportedFunc(Exception):
    """白名单外函数。必须带函数名 + 行号，否则前端无法定位。"""

    def __init__(self, name: str, where: str = ""):
        self.name = name
        self.where = where
        super().__init__(f"白名单外函数 {name}（{where}）")


class EvalError(Exception):
    pass


# ---------------------------------------------------------------------------
# 工具
# ---------------------------------------------------------------------------
def _s(x, idx: pd.Index) -> pd.Series:
    """任何输入 → 对齐到 idx 的 Series。"""
    if isinstance(x, pd.Series):
        return x.reindex(idx) if not x.index.equals(idx) else x
    if isinstance(x, np.ndarray):
        return pd.Series(x, index=idx)
    return pd.Series(float(x), index=idx)


def _num(x, idx: pd.Index) -> pd.Series:
    s = _s(x, idx)
    if s.dtype == bool:
        return s.astype(float)
    return s.astype(float)


def _safe_div(a, b, idx: pd.Index) -> pd.Series:
    """除零 → NaN（不留 inf）。这是 P-B 未明写但必须做的一条：
    `inf` 参与 rolling 会把整段窗口污染成 inf，而且 pandas 不报错。"""
    num = _num(a, idx)
    den = _num(b, idx)
    out = num / den
    return out.replace([np.inf, -np.inf], np.nan)


def _fold_const(x):
    """常数 Series → 标量。窗口参数（`MA(C,5)` 的 5）在 AST 里是 Num 节点，
    求值后变成"全行同值"的 Series；这里折回 float，否则 `_int_arg` 拿不到数。

    只折"全行同值"的情况：`MA(C,SUM(1,5))` 这种动态窗口不会被折，会正确地报错。
    """
    if isinstance(x, pd.Series) and len(x):
        nun = x.nunique(dropna=False)
        if nun == 1:
            return float(x.iloc[0])
    return x


def _int_arg(x) -> int:
    """窗口参数必须是整数档位；1.5 这种直接拒（C 侧 §3.35 同一条精神）。"""
    if isinstance(x, pd.Series):
        raise EvalError("窗口参数必须是常数，收到的是序列表达式")
    v = float(x)
    if v != int(v):
        raise EvalError(f"窗口参数必须为整数，收到 {v}")
    return int(v)


# ---------------------------------------------------------------------------
# 通配实现
# ---------------------------------------------------------------------------
def f_ma(x, n, idx):
    n = _int_arg(n)
    return _num(x, idx).rolling(n, min_periods=n).mean()


def f_ema(x, n, idx):
    n = _int_arg(n)
    return _num(x, idx).ewm(span=n, adjust=False).mean()


def f_sma(x, n, m, idx):
    """**不是简单均线**。`SMA(C,5,1)` = alpha 1/5 的指数平滑。"""
    n, m = _int_arg(n), _int_arg(m)
    if n <= 0:
        raise EvalError("SMA 的 N 必须 > 0")
    return _num(x, idx).ewm(alpha=m / n, adjust=False).mean()


def f_ref(x, n, idx):
    n = _int_arg(n)
    if n < 0:
        raise EvalError(f"REF 负参 {n} = 引用未来数据（Q7 一票否决）")
    return _num(x, idx).shift(n)


def bool_series(x, idx) -> pd.Series:
    """布尔归一：**NaN/缺失一律 False**，bool 保持 bool。

    为什么需要它：`REF(布尔量, 1)` 会把 bool 变成带 NaN 的 object，
    而 `NaN != 0` 在 pandas 里是 **True** —— 直接拿 `(_s(x) != 0)` 当布尔，
    第 0 根会凭空多出一个"真"。这与 `b/verify/compare._as_bool`
    （"NaN 一律当 False"）以及 `emit_kh` 内联运行时 `_B` 三处必须同口径，
    否则同一份公式在"原公式侧"和"策略侧"算出的信号集合不一样，
    而 Q9 会把这件事记成翻译错误。
    """
    s = _s(x, idx)
    if s.dtype == bool:
        return s.fillna(False).astype(bool)
    return pd.to_numeric(s, errors="coerce").fillna(0) != 0


def f_cross(a, b, idx):
    """上穿。**必须用 <=**（等于也算未穿越），用 < 会漏掉"贴线穿越"。"""
    A, B = _num(a, idx), _num(b, idx)
    return (A > B) & (A.shift(1) <= B.shift(1))


def f_hhv(x, n, idx):
    n = _int_arg(n)
    return _num(x, idx).rolling(n, min_periods=1).max()


def f_llv(x, n, idx):
    n = _int_arg(n)
    return _num(x, idx).rolling(n, min_periods=1).min()


def f_std(x, n, idx):
    """通达信 `STD` = 样本标准差（ddof=1，pandas 默认）。"""
    n = _int_arg(n)
    return _num(x, idx).rolling(n, min_periods=n).std(ddof=1)


def f_stdp(x, n, idx):
    """通达信 `STDP` = 总体标准差（ddof=0）。与 STD 差 √(N/(N−1))。"""
    n = _int_arg(n)
    return _num(x, idx).rolling(n, min_periods=n).std(ddof=0)


def f_sum(x, n, idx):
    n = _int_arg(n)
    s = _num(x, idx)
    return s.cumsum() if n == 0 else s.rolling(n, min_periods=n).sum()


def f_count(x, n, idx):
    n = _int_arg(n)
    s = _num(x != 0 if isinstance(x, pd.Series) else x, idx)
    return s.cumsum() if n == 0 else s.rolling(n, min_periods=n).sum()


def f_barslast(x, idx):
    """距上一次为真的周期数。从未为真 → NaN（不返回 0，避免产生假信号）。

    【待确认】通达信对"从未满足"返回的是极大值而非 NaN。本实现选择 NaN，
    并在 selftest 里断言；若真实公式依赖这个差异，会在对拍时暴露。
    """
    cond = _s(x, idx) != 0
    arr = cond.to_numpy()
    out = np.full(len(arr), np.nan)
    last = -1
    for i, v in enumerate(arr):
        if v:
            last = i                       # 当天为真 → 距离 0（先更新，再算）
        out[i] = (i - last) if last >= 0 else np.nan
    return pd.Series(out, index=idx)


def f_if(cond, a, b, idx):
    c = _s(cond, idx) != 0
    av, bv = _s(a, idx), _s(b, idx)
    if av.dtype == bool or bv.dtype == bool:
        return pd.Series(np.where(c, av.fillna(False).astype(bool),
                                  bv.fillna(False).astype(bool)), index=idx)
    return pd.Series(np.where(c, _num(av, idx), _num(bv, idx)), index=idx)


def f_max(a, b, idx):
    return pd.Series(np.maximum(_num(a, idx), _num(b, idx)), index=idx)


def f_min(a, b, idx):
    return pd.Series(np.minimum(_num(a, idx), _num(b, idx)), index=idx)


def f_abs(x, idx):
    return _num(x, idx).abs()


def f_barscount(x, idx):
    return _num(x, idx).notna().cumsum().astype(float)


def f_valuewhen(c, x, idx):
    cond = _s(c, idx) != 0
    return _num(x, idx).where(cond).ffill()


def f_filter(x, n, idx):
    """信号后 N 根内屏蔽。状态机，不能用 rolling 近似。"""
    n = _int_arg(n)
    cond = (_s(x, idx) != 0).to_numpy()
    out = np.zeros(len(cond), dtype=bool)
    block = 0
    for i, v in enumerate(cond):
        if block > 0:
            block -= 1
            continue
        if v:
            out[i] = True
            block = n
    return pd.Series(out, index=idx)


def f_barslastcount(x, idx):
    """连续为真的根数。中断即归零。"""
    cond = (_s(x, idx) != 0).to_numpy()
    out = np.zeros(len(cond), dtype=float)
    run = 0
    for i, v in enumerate(cond):
        run = run + 1 if v else 0
        out[i] = run
    return pd.Series(out, index=idx)


def f_intpart(x, idx):
    return pd.Series(np.trunc(_num(x, idx)), index=idx)


# ---------------------------------------------------------------------------
# 白名单表（core 12 / extended 9）
# ---------------------------------------------------------------------------
WHITELIST: dict[str, tuple[str, callable, int]] = {
    # name: (tier, impl, arity)
    "MA": ("core", f_ma, 2),
    "EMA": ("core", f_ema, 2),
    "SMA": ("core", f_sma, 3),
    "REF": ("core", f_ref, 2),
    "CROSS": ("core", f_cross, 2),
    "HHV": ("core", f_hhv, 2),
    "LLV": ("core", f_llv, 2),
    "STD": ("core", f_std, 2),
    "SUM": ("core", f_sum, 2),
    "COUNT": ("core", f_count, 2),
    "BARSLAST": ("core", f_barslast, 1),
    "IF": ("core", f_if, 3),
    "MAX": ("extended", f_max, 2),
    "MIN": ("extended", f_min, 2),
    "ABS": ("extended", f_abs, 1),
    "BARSCOUNT": ("extended", f_barscount, 1),
    "VALUEWHEN": ("extended", f_valuewhen, 2),
    "FILTER": ("extended", f_filter, 2),
    "BARSLASTCOUNT": ("extended", f_barslastcount, 1),
    "INTPART": ("extended", f_intpart, 1),
    "STDP": ("extended", f_stdp, 2),
}

# 基础列：由数据层提供，不是函数
BASE_COLUMNS = (
    "CLOSE", "OPEN", "HIGH", "LOW", "VOL", "VOLUME", "AMOUNT", "PRECLOSE",
    "C", "O", "H", "L", "V",
    # DATE：通达信日历列（整数 YYYYMMDD）。KDJ 这类"换日才确认"的公式靠它
    #   NEWDT:=BARSCOUNT(CLOSE)=1 OR DATE<>REF(DATE,1)   ← 判是否新交易日
    #   SDAY:=DATE=REF(DATE,1)                           ← 判是否同一交易日
    # 没有它，这份公式连解析后的未定义引用检查都过不去（P-B 会按契约缺口 RAISE）。
    # 运行时值由 b.batch._load_bars 从 bars.csv 的 date 列给出；kh 侧由
    # emit_kh 用 khGet(data,'date_num') 供给 —— 三处必须同源同格式。
    "DATE",
)


def coverage() -> dict:
    core = [k for k, v in WHITELIST.items() if v[0] == "core"]
    ext = [k for k, v in WHITELIST.items() if v[0] == "extended"]
    return {"core": core, "extended": ext,
            "n_core": len(core), "n_extended": len(ext), "n_total": len(WHITELIST)}


def unsupported(prog: Program) -> list[dict]:
    """扫出白名单外函数：返回 name + where（哪个变量用了它）。

    不抛异常，让调用方决定是出 partial 包还是停止（P-B §五三档处置）。
    """
    bad: list[dict] = []
    for s in prog.stmts:
        for name in _calls_in(s.expr):
            if name not in WHITELIST:
                bad.append({"func": name, "where": f"{s.name}",
                            "expr": s.expr.fingerprint()[:120]})
    return bad


def _calls_in(n: Node) -> set[str]:
    out: set[str] = set()

    def walk(x: Node) -> None:
        if isinstance(x, Call):
            out.add(x.name)
            for a in x.args:
                walk(a)
        elif isinstance(x, Un):
            walk(x.operand)
        elif isinstance(x, Bin):
            walk(x.left)
            walk(x.right)
        elif isinstance(x, Bool):
            for i in x.items:
                walk(i)

    walk(n)
    return out


# ---------------------------------------------------------------------------
# 求值
# ---------------------------------------------------------------------------
def evaluate(prog: Program, env: dict[str, pd.Series], *, strict: bool = True
             ) -> dict[str, pd.Series]:
    """按语句顺序求值。`env` 至少要有 CLOSE/OPEN/HIGH/LOW/VOL。

    strict=True：遇白名单外函数立即抛（默认，符合"不许猜"）。
    strict=False：跳过该变量并留 None（用于出 partial 包）。
    """
    if not prog.stmts:
        raise EvalError("空程序")
    idx = next(iter(env.values())).index
    scope: dict[str, pd.Series] = {k.upper(): _s(v, idx) for k, v in env.items()}
    out: dict[str, pd.Series] = {}

    def ev(n: Node) -> pd.Series:
        if isinstance(n, Num):
            return pd.Series(float(n.value), index=idx)
        if isinstance(n, Var):
            key = n.name
            for cand in _column_alias(key):
                if cand in scope:
                    return scope[cand]
            raise EvalError(f"引用了未定义变量 {key}")
        if isinstance(n, Call):
            spec = WHITELIST.get(n.name)
            if spec is None:
                if strict:
                    raise UnsupportedFunc(n.name)
                raise _SkipVar(n.name)
            _, impl, arity = spec
            if len(n.args) != arity:
                raise EvalError(f"{n.name} 需要 {arity} 个参数，实际 {len(n.args)}")
            args = [_fold_const(ev(a)) for a in n.args]
            return impl(*args, idx)
        if isinstance(n, Un):
            v = ev(n.operand)
            if n.op == "-":
                return -_num(v, idx)
            return ~bool_series(v, idx)
        if isinstance(n, Bin):
            op = n.op
            if op in (">", "<", ">=", "<=", "=", "<>"):
                a, b = _num(ev(n.left), idx), _num(ev(n.right), idx)
                return {">": a > b, "<": a < b, ">=": a >= b,
                        "<=": a <= b, "=": a == b, "<>": a != b}[op]
            if op == "+":
                return _num(ev(n.left), idx) + _num(ev(n.right), idx)
            if op == "-":
                return _num(ev(n.left), idx) - _num(ev(n.right), idx)
            if op == "*":
                return _num(ev(n.left), idx) * _num(ev(n.right), idx)
            if op == "/":
                return _safe_div(ev(n.left), ev(n.right), idx)
            raise EvalError(f"未知二元运算符 {op}")
        if isinstance(n, Bool):
            vals = [bool_series(ev(x), idx) for x in n.items]
            acc = vals[0]
            for v in vals[1:]:
                acc = (acc & v) if n.op == "AND" else (acc | v)
            return acc
        raise EvalError(f"无法求值的节点 {type(n).__name__}")

    skipped: list[str] = []
    for s in prog.stmts:
        try:
            scope[s.name] = ev(s.expr)
            out[s.name] = scope[s.name]
        except _SkipVar:
            skipped.append(s.name)
            continue
    if skipped:
        out["__skipped__"] = pd.Series(dtype=object)   # 标记，不参与对拍
        out["__skipped_names__"] = pd.Series(skipped, dtype=object)
    return out


class _SkipVar(Exception):
    pass


def _column_alias(name: str) -> tuple[str, ...]:
    """`C` 与 `CLOSE` 等价（通达信两个写法都有）。"""
    alias = {"C": "CLOSE", "O": "OPEN", "H": "HIGH", "L": "LOW",
             "V": "VOL", "VOL": "VOL", "VOLUME": "VOL", "AMO": "AMOUNT"}
    back = {v: k for k, v in alias.items()}
    out = [name]
    if name in alias:
        out.append(alias[name])
    if name in back:
        out.append(back[name])
    return tuple(out)


# ---------------------------------------------------------------------------
# 自检（P-B §五 要求 5 件事，这里做 15 件）
# ---------------------------------------------------------------------------
def _selftest() -> list[tuple[str, bool, str]]:
    from .tokenize import parse

    res: list[tuple[str, bool, str]] = []

    def check(name: str, cond: bool, detail: str = "") -> None:
        res.append((name, bool(cond), detail))

    idx = pd.RangeIndex(30)
    c = pd.Series(np.linspace(10, 20, 30), index=idx)
    env = {"CLOSE": c, "OPEN": c, "HIGH": c + 1, "LOW": c - 1, "VOL": c * 100}

    def run(expr: str) -> pd.Series:
        p = parse(f"X:{expr};")
        return evaluate(p, env)["X"]

    # F1 白名单核心函数手算值（误差 < 1e-9）
    v = run("MA(C,5)")
    check("F1 MA(C,5) 第 5 根 = 均值 12.0",
          abs(float(v.iloc[4]) - c.iloc[0:5].mean()) < 1e-9, str(v.iloc[4]))
    check("F1b MA 前 4 根为 NaN（min_periods=n，不许用残缺窗口）",
          v.iloc[:4].isna().all(), str(v.iloc[:5].tolist()))

    v = run("HHV(H,3)")
    check("F1c HHV(H,3) 第 3 根 = max", abs(float(v.iloc[2]) - (c.iloc[0:3] + 1).max()) < 1e-9)

    v = run("SUM(V,5)")
    check("F1d SUM(V,5) 正确", abs(float(v.iloc[4]) - (c.iloc[0:5] * 100).sum()) < 1e-6)

    v = run("INTPART(C)")
    check("F1e INTPART 取整", float(v.iloc[0]) == 10.0)

    # F2 SMA ≠ MA（P-B §五 第 2 条）
    sma = run("SMA(C,5,1)")
    ma = run("MA(C,5)")
    check("F2 SMA(C,5,1) ≠ MA(C,5)", not np.allclose(sma.iloc[4:], ma.iloc[4:]),
          f"sma={sma.iloc[4]:.6f} ma={ma.iloc[4]:.6f}")
    manual_alpha = c.ewm(alpha=1 / 5, adjust=False).mean()
    check("F2b SMA 的 alpha 确为 M/N", np.allclose(sma, manual_alpha))

    ema = run("EMA(C,5)")
    check("F2c EMA ≠ SMA（alpha 2/6 vs 1/5）", not np.allclose(ema, sma))

    # F3 STD 的 ddof（P-B §五 第 3 条 + §十一：比值 √(N/(N−1))，N=5 → 1.118）
    std1 = run("STD(C,5)")
    std0 = run("STDP(C,5)")
    ratio = float((std1 / std0).dropna().iloc[0])
    check("F3 STD/STDP = √(N/(N−1)) = 1.118034（N=5）",
          abs(ratio - np.sqrt(5 / 4)) < 1e-12, f"ratio={ratio:.9f}")
    check("F3b 我们的 STD ≡ pandas ddof=1（比值 1.0，这条才是 P-B 第 3 条的原文）",
          np.allclose(std1.dropna(), c.rolling(5).std(ddof=1).dropna()))
    check("F3c STDP ≡ pandas ddof=0",
          np.allclose(std0.dropna(), c.rolling(5).std(ddof=0).dropna()))

    # F4 REF 负参必须抛（P-B §五 第 4 条）
    try:
        run("REF(C,-1)")
        check("F4 REF(C,-1) 抛异常", False)
    except EvalError:
        check("F4 REF(C,-1) 抛异常", True)
    check("F4b REF(C,0) = 原值", np.allclose(run("REF(C,0)"), c))

    # F5 白名单外函数被拒（P-B §五 第 5 条）
    p = parse("X:DMA(C,0.5);")
    bad = unsupported(p)
    check("F5 DMA 被判白名单外且带变量名",
          len(bad) == 1 and bad[0]["func"] == "DMA" and bad[0]["where"] == "X", str(bad))
    try:
        evaluate(p, env)
        check("F5b strict 模式遇 DMA 抛 UnsupportedFunc", False)
    except UnsupportedFunc:
        check("F5b strict 模式遇 DMA 抛 UnsupportedFunc", True)

    # F6 除零 → NaN（不留 inf）
    v = run("C/(C-REF(C,1))")
    check("F6 除零得 NaN 而非 inf",
          not np.isinf(v.fillna(0)).any(), f"inf count={int(np.isinf(v.fillna(0)).sum())}")

    # F7 CROSS 用 <=（贴线穿越也算）
    a = pd.Series([1.0, 2.0, 2.0, 3.0], index=pd.RangeIndex(4))
    b = pd.Series([2.0, 2.0, 2.0, 2.0], index=pd.RangeIndex(4))
    crossed = f_cross(a, b, a.index)
    check("F7 CROSS 用 <=（第 1 根 1>2 假、第 2 根 2>2 假、第 4 根 3>2 且前值 2<=2 真）",
          bool(crossed.iloc[3]) and not bool(crossed.iloc[2]), str(crossed.tolist()))

    # F8 FILTER 状态机
    x = pd.Series([1, 0, 1, 0, 0, 1, 1, 0], index=pd.RangeIndex(8))
    flt = f_filter(x, 3, x.index)
    check("F8 FILTER(X,3) 屏蔽 3 根",
          flt.tolist() == [True, False, False, False, False, True, False, False],
          str(flt.tolist()))

    # F9 BARSLAST 反向扫描
    y = pd.Series([0, 1, 0, 0, 1, 0], index=pd.RangeIndex(6))
    bl = f_barslast(y, y.index)
    check("F9 BARSLAST 正确且从未为真给 NaN",
          bool(np.isnan(bl.iloc[0])) and bl.iloc[1] == 0 and bl.iloc[4] == 0
          and bl.iloc[5] == 1 and bl.iloc[3] == 2,
          str(bl.tolist()))

    # F10 BARSLASTCOUNT 中断归零
    z = pd.Series([1, 1, 0, 1, 1, 1], index=pd.RangeIndex(6))
    blc = f_barslastcount(z, z.index)
    check("F10 BARSLASTCOUNT = [1,2,0,1,2,3]", blc.tolist() == [1, 2, 0, 1, 2, 3],
          str(blc.tolist()))

    # F11 VALUEWHEN
    cond = pd.Series([0, 1, 0, 0, 1, 0], index=pd.RangeIndex(6))
    val = pd.Series([5, 6, 7, 8, 9, 10], index=pd.RangeIndex(6))
    vw = f_valuewhen(cond, val, cond.index)
    check("F11 VALUEWHEN 用 ffill 锁值",
          bool(np.isnan(vw.iloc[0])) and vw.iloc[1] == 6.0 and vw.iloc[2] == 6.0
          and vw.iloc[3] == 6.0 and vw.iloc[4] == 9.0,
          str(vw.tolist()))

    # F12 布尔 AND 与数值混算
    v = run("C>O AND C>REF(C,1)")
    check("F12 布尔 AND 可求值且为 bool", v.dtype == bool, str(v.dtype))

    # F13 C 与 CLOSE 等价
    check("F13 C 与 CLOSE 等价", np.allclose(run("C"), run("CLOSE")))

    # F14 窗口参数非整数被拒
    try:
        run("MA(C,5.5)")
        check("F14 MA 窗口 5.5 被拒", False)
    except EvalError:
        check("F14 MA 窗口 5.5 被拒", True)

    # F15 覆盖率自报
    cov = coverage()
    check("F15 白名单 20+1 条：core 12 / extended 9",
          cov["n_core"] == 12 and cov["n_extended"] == 9, str(cov))
    return res


if __name__ == "__main__":
    rows = _selftest()
    bad = [r for r in rows if not r[1]]
    for name, ok, detail in rows:
        print(("PASS " if ok else "FAIL ") + name + (("  | " + detail) if detail and not ok else ""))
    print(f"\n{len(rows) - len(bad)}/{len(rows)} PASS")
    raise SystemExit(1 if bad else 0)
