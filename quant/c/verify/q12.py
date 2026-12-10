# coding: utf-8
"""行为级校验：不读代码文本，**把渲染产物跑起来**看它做没做那件事。

为什么不能用 `"Q12" in code and "同时触发" in code`
--------------------------------------------------------------------------
那是一个**存在性**判定。任何人往产物里加一行注释
`# Q12 同时触发，本日跳过` 就能让它通过 —— 而真正的互斥逻辑可能根本没写。
D55 探针实测：`_q12_present("# Q12 同时触发，本日跳过")` 返回 `True`。

本模块换成**行为断言**：造一份"同一根 bar 上买卖都为真"的数据，喂给产物，
数它到底发了几个信号。要 0 个。再补一个"只有买为真"的对照，要 1 个 ——
否则"恒不交易"也能骗过第一问。

两条对应关系
--------------------------------------------------------------------------
- `q12_check`    → P-C Q12：同日买卖双触发必须**两边都不做**并记日志
- `filters_check` → filters 槽位必须**真的拦买入**（D55 前它是死变量）

为什么要覆盖 `_eval`
--------------------------------------------------------------------------
真实条件下 `CROSS(MA5,MA20)` 和 `CROSS(MA20,MA5)` 天然互斥，双触发很难构造；
但 Q12 防的不是"这两个表达式恰好不会同时为真"，而是**判据结构**（万一将来换了
条件表达式、或数据有缺口）。所以这里直接替换 `_eval`，把"两边都真"这个局面
强行造出来 —— 测的是那段守卫，不是这两个表达式。
"""
from __future__ import annotations

import sys
import types

#: 假 khQuantImport 里必须提供的名字（与 b/translate/emit_kh 的用法一致）
_FAKE_NAMES = ("khPrice", "khHas", "khGet", "khIndex", "khAddExtraFields",
               "generate_signal", "khGetPendingOrders")

PRICE = 4.0


class HarnessError(RuntimeError):
    pass


def load(code: str) -> dict:
    """exec 产物到一个干净命名空间，并把 kh 侧依赖换成可观测的假实现。"""
    fake = types.ModuleType("khQuantImport")
    for n in _FAKE_NAMES:
        setattr(fake, n, lambda *a, **k: None)
    old = sys.modules.get("khQuantImport")
    sys.modules["khQuantImport"] = fake
    ns: dict = {}
    try:
        exec(compile(code, "<rendered>", "exec"), ns)   # noqa: S102  产物是本仓生成的
    finally:
        if old is None:
            sys.modules.pop("khQuantImport", None)
        else:
            sys.modules["khQuantImport"] = old
    if "khHandlebar" not in ns:
        raise HarnessError("产物里没有 khHandlebar，不是可运行的 kh 策略")
    return ns


def _wire(ns: dict, eval_fn) -> list[dict]:
    """接上假的行情与下单函数，返回收集信号的列表。"""
    sig: list[dict] = []

    ns["_eval"] = eval_fn
    ns["khGet"] = lambda data, key: ["510300.SH"] if key == "stocks" else None
    ns["khPrice"] = lambda data, sc, f=None: PRICE
    ns["khHas"] = lambda data, sc: bool(getattr(_wire, "_has", False))

    def _gen(data, sc, price, ratio, side, tag):
        sig.append({"sc": sc, "side": side, "ratio": ratio, "price": price})
        return []
    ns["generate_signal"] = _gen
    return sig


def run_bar(ns: dict, eval_fn, *, has_position: bool = False) -> list[dict]:
    """跑一根 bar，返回这一根上产生的信号。"""
    _wire._has = has_position          # type: ignore[attr-defined]
    sig = _wire(ns, eval_fn)
    ns["khHandlebar"]({})
    return sig


def q12_check(code: str) -> dict:
    """Q12：同日买卖双触发 → 必须 0 信号；只有买 → 必须 1 个买信号。

    两组都**先把 FILTERS 清空**：这里测的是买卖互斥，不是过滤。
    不清空的话，真实包（带趋势过滤）会因为"过滤为假"而少掉对照组那一笔，
    把 Q12 的失败误判成过滤的失败。
    """
    # ① 双触发：entry 与 exit 同时为真，且已持仓（卖出条件成立的前提）
    ns = load(code)
    ns["FILTERS"] = []
    both = run_bar(ns, lambda expr, cols: True, has_position=True)
    # ② 对照：只有 entry 为真、空仓 → 必须有 1 个买入信号
    ns2 = load(code)
    ns2["FILTERS"] = []
    only_buy = run_bar(ns2, lambda expr, cols: expr == ns2["ENTRY_EXPR"],
                       has_position=False)
    ok = (len(both) == 0 and len(only_buy) == 1
          and only_buy[0]["side"] == "buy")
    return {"ok": ok, "n_when_both": len(both), "n_when_buy_only": len(only_buy),
            "detail": (f"双触发 {len(both)} 个信号（要 0）；"
                       f"只有买 {len(only_buy)} 个（要 1）")}


def filters_check(code: str) -> dict:
    """filters：过滤不满足时必须拦住买入，但**不许拦卖出**（否则平不掉仓）。

    三条断言：
      ① FILTERS 为空 → 该买就买
      ② FILTERS 有一条为假 → 不买
      ③ FILTERS 有一条为假、但卖出条件成立且持仓 → 照卖
    """
    ns = load(code)
    if ns.get("FILTERS") == []:
        base = run_bar(load(code), lambda expr, cols: expr == ns["ENTRY_EXPR"])
        base_ok = len(base) == 1
    else:
        ns["FILTERS"] = []
        base = run_bar(ns, lambda expr, cols: expr == ns["ENTRY_EXPR"])
        base_ok = len(base) == 1

    ns2 = load(code)
    ns2["FILTERS"] = ["CLOSE>MA(CLOSE,60)"]
    blocked = run_bar(ns2, lambda expr, cols: (True if expr == ns2["ENTRY_EXPR"]
                                              else False))
    # 过滤为假 → buy 被压成 False → 0 个信号
    blocked_ok = len(blocked) == 0

    ns3 = load(code)
    ns3["FILTERS"] = ["CLOSE>MA(CLOSE,60)"]
    # 注意：这里**只能让买入侧全真、卖出侧为假**。如果连 exit 也为真，
    # Q12 的互斥守卫会先把它拦掉，测到的就不是过滤了（本函数第一版踩过这个坑）。
    allow = run_bar(ns3, lambda expr, cols: expr != ns3["EXIT_EXPR"], has_position=False)
    # 过滤为真 → 放行 → 1 个买入
    allow_ok = len(allow) == 1

    ns4 = load(code)
    ns4["FILTERS"] = ["CLOSE>MA(CLOSE,60)"]
    sell = run_bar(ns4, lambda expr, cols: expr == ns4["EXIT_EXPR"], has_position=True)
    sell_ok = len(sell) == 1 and sell[0]["side"] == "sell"

    return {"ok": base_ok and blocked_ok and allow_ok and sell_ok,
            "detail": (f"空过滤买入 {len(base)}（要 1）/ 过滤为假买入 {len(blocked)}（要 0）"
                       f"/ 过滤为真买入 {len(allow)}（要 1）/ 过滤为假卖出 {len(sell)}（要 1）"),
            "parts": {"empty": base_ok, "blocked": blocked_ok,
                      "allowed": allow_ok, "sell_not_blocked": sell_ok}}


# ---------------------------------------------------------------------------
# 自检
# ---------------------------------------------------------------------------

_GOOD = '''
import logging

FILTERS = []
ENTRY_EXPR = "CLOSE>0"
EXIT_EXPR = "CLOSE<0"
TIMEFRAME = "1d"
SIZING = "full"
DIRECTION = "only_long"
UNIVERSE = "510300.SH"
_LAST = {}
_BUF = {}


def _push(data, sc):
    b = _BUF.setdefault(sc, {"close": []})
    b["close"].append(4.0)
    return {"CLOSE": b["close"]}


def khHandlebar(data):
    signals = []
    for sc in khGet(data, "stocks"):
        cols = _push(data, sc)
        prev = _LAST.get(sc, {"buy": False, "sell": False})
        buy = _eval(ENTRY_EXPR, cols)
        sell = _eval(EXIT_EXPR, cols)
        if buy and sell:
            logging.warning("Q12 同一天同时触发买与卖，本日跳过")
            _LAST[sc] = {"buy": buy, "sell": sell}
            continue
        price = khPrice(data, sc, "close")
        has = khHas(data, sc)
        ratio = 1.0 if SIZING == "full" else 0.5
        if buy and not prev["buy"] and not has:
            signals.extend(generate_signal(data, sc, price, ratio, "buy", "C buy"))
        elif sell and not prev["sell"] and has:
            signals.extend(generate_signal(data, sc, price, 1.0, "sell", "C sell"))
        _LAST[sc] = {"buy": buy, "sell": sell}
    return signals
'''

_BAD_Q12 = _GOOD.replace('''        if buy and sell:
            logging.warning("Q12 同一天同时触发买与卖，本日跳过")
            _LAST[sc] = {"buy": buy, "sell": sell}
            continue
''', "")

_BAD_FILTERS = _GOOD.replace('        buy = _eval(ENTRY_EXPR, cols)',
                             '        buy = _eval(ENTRY_EXPR, cols)  # FILTERS 从不读取')


def _selftest() -> list[tuple[str, bool, str]]:
    import logging
    logging.disable(logging.CRITICAL)
    res: list[tuple[str, bool, str]] = []

    def check(name: str, cond: bool, detail: str = "") -> None:
        res.append((name, bool(cond), str(detail)))

    r = q12_check(_GOOD)
    check("X1 有互斥守卫时双触发 → 0 信号、只有买 → 1 信号", r["ok"], r["detail"])

    r2 = q12_check(_BAD_Q12)
    check("X2 去掉互斥守卫 → 双触发真的会下单（行为能区分）",
          not r2["ok"] and r2["n_when_both"] > 0, r2["detail"])

    # 恒不交易的实现：第一条断言（双触发要 0）会过，但对照组（只有买要 1）会挂。
    # 没有对照组，这个"什么都不做"的实现能把 Q12 骗过去。
    _never = _GOOD.replace(
        '            signals.extend(generate_signal(data, sc, price, ratio, "buy", "C buy"))',
        '            pass')
    r3 = q12_check(_never)
    check("X3 恒不交易的假实现骗不过对照组（所以必须有第二条断言）",
          not r3["ok"] and r3["n_when_both"] == 0 and r3["n_when_buy_only"] == 0,
          r3["detail"])

    # 过滤：_GOOD 里没有 FILTERS 逻辑，filters_check 应当报失败
    check("X4 不读 FILTERS 的实现被判失败", not filters_check(_GOOD)["ok"],
          filters_check(_GOOD)["detail"])

    # X5 带过滤的产物：Q12 必须照常判过（别把过滤的账算到互斥头上）
    with_filter = _GOOD.replace("FILTERS = []", 'FILTERS = ["CLOSE>MA(CLOSE,60)"]')
    check("X5 带非空 FILTERS 的产物 Q12 仍判过（不被过滤干扰）",
          q12_check(with_filter)["ok"], q12_check(with_filter)["detail"])
    return res


def _main() -> int:
    rows = _selftest()
    for name, ok, det in rows:
        print(f"{'PASS' if ok else 'FAIL'} {name}" + (f"  | {det}" if det and not ok else ""))
    n = sum(1 for _, ok, _ in rows if ok)
    print(f"\n{n}/{len(rows)} PASS")
    return 0 if n == len(rows) else 1


if __name__ == "__main__":
    raise SystemExit(_main())
