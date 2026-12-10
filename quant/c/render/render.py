# coding: utf-8
"""P-C 渲染器：`config.json` → 可直接跑的 kh 策略 + 追溯表。

四条硬约束（每条都对应 P-C 的一个闸门）
--------------------------------------------------------------------------
1. **主干禁止 if-else 按策略类型分支**（P-C 禁止清单第 1 条）。
   新增策略类型 = 新增 `c/templates/*.yaml`，不改本文件一行。
   实现上：`render()` 里没有任何 `if strategy_type == ...`。

2. **渲染确定性**（P-C Q11）。同一份 config 渲染两次，字节级相同。
   实现上：模板里禁用时间戳/随机数/UUID；本文件里不出现 `datetime.now()`、
   `random`、`uuid`；对 dict 一律按 key 排序后再序列化。

3. **Q8 可解释**：每行生成的代码都要能追到一个 config 键，且该键能追回用户原话。
   `render()` 返回 `trace`，`q8_report()` 把"填不出原话"的字段列出来。

4. **Q12 买卖互斥**：同一天不许同时买和卖。这条不能靠"应该不会发生"，
   必须在生成的策略代码里显式判掉并记日志。

与 W3 的关系
--------------------------------------------------------------------------
不重复实现求值语义：直接复用 `b.translate.emit_kh.RUNTIME`（内联运行时，
语义 == `b/parser/funcs.py`）。C 的条件表达式若要能被求值，就必须用同一套
函数语义，否则同一个指标在 A/B/C 三条路上会算出三个不同的数。
"""
from __future__ import annotations

import hashlib
import json
import re
from dataclasses import dataclass, field
from pathlib import Path

import yaml

from b.translate.emit_kh import RUNTIME
from c.slots.schema import SLOT_BY_KEY, SLOTS
from c.param_ref import COMMISSION_RATE

TEMPLATES_DIR = Path(__file__).resolve().parents[1] / "templates"


class RenderError(Exception):
    """渲染失败：占位符缺失、模板不合法、槽位值未确认等。"""


# ---------------------------------------------------------------------------
# 模板加载与校验
# ---------------------------------------------------------------------------

REGISTRY = TEMPLATES_DIR / "registry.yaml"


def list_templates() -> list[str]:
    """列**骨架**模板。registry.yaml 是登记表不是骨架，必须排除。"""
    return sorted(p.stem for p in TEMPLATES_DIR.glob("*.yaml")
                  if p.name != "registry.yaml")


def load_registry() -> dict:
    """策略类型 → 骨架模板。缺文件直接抛：猜骨架等于让两个 agent 各渲一套。

    注意：路径在这里现算，不用模块级常量 —— 否则测试替换 `TEMPLATES_DIR`
    时 registry 仍指向旧目录，掩盖真实行为。
    """
    reg_path = TEMPLATES_DIR / "registry.yaml"
    if not reg_path.exists():
        raise RenderError(f"缺模板注册表：{reg_path}")
    reg = yaml.safe_load(reg_path.read_text(encoding="utf-8")) or {}
    st = reg.get("strategies")
    if not isinstance(st, dict) or not st:
        raise RenderError(f"{reg_path.name}: strategies 为空或不是字典")
    for name, ent in st.items():
        if not isinstance(ent, dict) or not ent.get("skeleton"):
            raise RenderError(f"{reg_path.name}: {name} 缺 skeleton")
        if ent["skeleton"] not in list_templates():
            raise RenderError(
                f"{reg_path.name}: {name} 指向不存在的骨架 {ent['skeleton']!r}"
                f"（现有骨架：{list_templates()}）")
    return st


def list_strategy_types() -> list[str]:
    return sorted(load_registry())


def load_template(strategy_type: str) -> dict:
    """strategy_type 先经 registry 解析成骨架，再加载骨架。

    **未注册不许退化到"最像的那个骨架"**：那会让不同 agent 对同一句话渲出不同代码，
    而两边都自称合规（P-C §零 规则 2 的唯一真源精神）。
    """
    reg = load_registry()
    ent = reg.get(strategy_type)
    if ent is None:
        raise RenderError(
            f"策略类型 {strategy_type!r} 未在 templates/registry.yaml 注册"
            f"（已注册：{sorted(reg)}）。新增类型请在 registry 加一行，不许复制骨架文件。")
    p = TEMPLATES_DIR / f"{ent['skeleton']}.yaml"
    if not p.exists():
        raise RenderError(f"骨架不存在：{p}（现有：{list_templates()}）")
    tpl = yaml.safe_load(p.read_text(encoding="utf-8"))
    _validate_template(tpl, p.name)
    tpl = dict(tpl)
    tpl["strategy_type"] = strategy_type
    tpl["display_name"] = ent.get("name") or strategy_type
    return tpl


def _validate_template(tpl: dict, name: str) -> None:
    """模板只能**引用** schema 里的槽位，不许自己发明 key。"""
    if not isinstance(tpl, dict) or "id" not in tpl:
        raise RenderError(f"{name}: 缺 id")
    lines = (tpl.get("render") or {}).get("lines")
    if not lines:
        raise RenderError(f"{name}: render.lines 为空")
    for i, row in enumerate(lines, 1):
        if not isinstance(row, dict) or "line" not in row:
            raise RenderError(f"{name}: render.lines 第 {i} 项缺 line")
        slot = row.get("slot")
        if not slot:
            # Q8：没有来源的代码行等于系统自己加的，必须显式声明，不许留空
            raise RenderError(f"{name}: render.lines 第 {i} 行缺 slot（Q8 追溯不许留空）")
        if slot not in SLOT_BY_KEY:
            raise RenderError(f"{name}: 第 {i} 行引用了未定义槽位 {slot!r}")
    known = {s.key for s in SLOTS}
    for s in tpl.get("extra_slots") or []:
        if s.get("key") not in known:
            raise RenderError(f"{name}: extra_slots 里的 {s.get('key')!r} 不在 schema 中")


# ---------------------------------------------------------------------------
# 占位符替换
# ---------------------------------------------------------------------------

def _fmt(value) -> str:
    """槽位值 → 源码字面量。**只允许确定性写法**（无 id()/无时间）。"""
    if isinstance(value, str):
        return json.dumps(value, ensure_ascii=False)
    if isinstance(value, bool):
        return "True" if value else "False"
    if isinstance(value, (int, float)):
        return repr(value)
    if isinstance(value, (list, tuple)):
        return "[" + ", ".join(_fmt(v) for v in value) + "]"
    if isinstance(value, dict):
        items = ", ".join(f"{json.dumps(k, ensure_ascii=False)}: {_fmt(v)}"
                          for k, v in sorted(value.items()))
        return "{" + items + "}"
    if value is None:
        return "None"
    raise RenderError(f"无法把 {type(value).__name__} 写成源码字面量")


def _fill(line: str, values: dict[str, object], where: str) -> str:
    """替换 `{key}`。缺一个就抛——**不许留占位符进产物**。"""
    out = line
    for key in _placeholders(line):
        if key not in values:
            raise RenderError(f"{where}: 占位符 {{{key}}} 没有对应槽位值")
        out = out.replace("{" + key + "}", _fmt(values[key]))
    if _placeholders(out):
        raise RenderError(f"{where}: 替换后仍有占位符 {_placeholders(out)}")
    return out


_PH_RE = re.compile(r"\{([A-Za-z_][A-Za-z0-9_.]*)\}")


def _placeholders(s: str) -> list[str]:
    """只认 `{identifier}` 形式的占位符。

    **不能只看大括号**：生成的 Python 代码里到处是 dict 字面量
    （`{"MA": "_MA"}`、`{"open": []}`），按括号配对去抓会把它们当成
    未替换的占位符，误报成失败。
    """
    return _PH_RE.findall(s)


# ---------------------------------------------------------------------------
# 渲染
# ---------------------------------------------------------------------------

_STRATEGY_HEAD = '''# coding: utf-8
# =============================================================================
# 本文件由 quant/c/render/render.py 渲染生成 —— 不要手改。
# 改需求请回去改 config.json 再渲染；手改会在下一次渲染时被覆盖，
# 而且会破坏「同一份 config 渲染两次字节级一致」（P-C Q11）。
#
#   strategy_type : {strategy_type}
#   template      : {template_id}
#   cfg_id        : {cfg_id}
# =============================================================================
from khQuantImport import *
import logging
'''


@dataclass
class RenderResult:
    code: str
    cfg_id: str
    trace: list[dict] = field(default_factory=list)     # Q8：每行的来源槽位
    template_id: str = ""
    assumed_fields: list[dict] = field(default_factory=list)
    sha256: str = ""

    def as_dict(self) -> dict:
        return {"cfg_id": self.cfg_id, "template_id": self.template_id,
                "sha256": self.sha256, "n_lines": len(self.code.splitlines()),
                "assumed_fields": self.assumed_fields,
                "trace": self.trace}


def cfg_id_of(cfg: dict) -> str:
    """由 config 内容算 id（P-C §零 D45：保幂等，不由时间算）。"""
    canon = json.dumps(cfg, ensure_ascii=False, sort_keys=True, separators=(",", ":"))
    return hashlib.sha256(canon.encode("utf-8")).hexdigest()[:12]


def render(cfg: dict) -> RenderResult:
    """渲染。**没有任何 `if strategy_type == ...`** —— 一切由模板驱动。"""
    if not isinstance(cfg, dict):
        raise RenderError("config 必须是 dict")
    stype = cfg.get("strategy_type")
    if not stype:
        raise RenderError("config 缺 strategy_type")

    tpl = load_template(stype)
    slots_cfg = cfg.get("slots") or {}

    # 模板声明的槽位必须有值；缺失不许用默认值悄悄补（那会绕过用户的确认）
    values: dict[str, object] = {}
    for row in tpl["render"]["lines"]:
        key = row["slot"]
        if key in values:
            continue
        if key not in slots_cfg:
            d = SLOT_BY_KEY[key]
            if d.has_default:
                raise RenderError(
                    f"槽位 {key} 没写进 config，但模板需要它。"
                    f"默认值 {d.default!r} 必须在提问阶段让用户确认后再写入 config，"
                    f"不许渲染时偷偷补")
            raise RenderError(f"槽位 {key} 没有值（无默认值，必须先问用户）")
        v = slots_cfg[key]
        values[key] = v.get("value") if isinstance(v, dict) and "value" in v else v

    trace: list[dict] = []
    body: list[str] = []
    for i, row in enumerate(tpl["render"]["lines"], 1):
        line = _fill(str(row["line"]), values, f"{tpl['id']}.render.lines[{i}]")
        body.append(line)
        sv = slots_cfg.get(row["slot"])
        trace.append({
            "line_no": i, "code": line, "slot": row["slot"],
            "quote": (sv or {}).get("quote", "") if isinstance(sv, dict) else "",
            "assumed": bool((sv or {}).get("assumed")) if isinstance(sv, dict) else True,
        })

    assumed = [{"slot": t["slot"], "code": t["code"], "reason": "无用户原话（Q8）"}
               for t in trace if t["assumed"] or not t["quote"]]

    cid = cfg_id_of(cfg)
    code = (_STRATEGY_HEAD.format(strategy_type=stype, template_id=tpl["id"], cfg_id=cid)
            + RUNTIME
            + _NS_DECL
            + "\n# ---------------- 槽位（Q8 追溯见 package.json 的 q8_trace） ----------------\n"
            + "\n".join(body) + "\n"
            + _STRATEGY_BODY.replace("__CFG_ID__", repr(cid)))

    return RenderResult(code=code, cfg_id=cid, trace=trace,
                        template_id=tpl["id"], assumed_fields=assumed,
                        sha256=hashlib.sha256(code.encode("utf-8")).hexdigest())


_STRATEGY_BODY = '''
# ---------------- 运行时 ----------------
CFG_ID = __CFG_ID__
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
'''

#: 生成代码里 `_eval` 的受限命名空间：**TDX 名字 → 内联运行时实现** 的显式映射。
#: 只映射白名单里的 21 个函数；多一个都不给（多给就等于开了后门）。
_NS_DECL = '''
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
'''


# ---------------------------------------------------------------------------
# 槽位覆盖：Q8 只查"代码行→槽位"，这里补上反向的"槽位→代码行"
# ---------------------------------------------------------------------------

#: 槽位 → 产物里的标识符。**carrier=code 的槽位都必须在这里出现**，
#: 否则就是"收下了但没有代码用它"——那正是 D55 之前 4/8 槽位空转的成因。
SLOT_IDENT = {
    "entry": "ENTRY_EXPR",
    "exit": "EXIT_EXPR",
    "sizing": "SIZING",
    "direction": "DIRECTION",
    "filters": "FILTERS",
}


def slot_coverage(code: str, cfg: dict) -> dict:
    """每个写进 config 的槽位，在产物里被赋值几次、被读取几次。

    `reads = 出现次数 - 1`（减掉赋值那一行）。`reads == 0` 意味着
    这个槽位只是被抄进了文件，运行时从不看它 —— 用户设了等于没设。
    这是 Q8 的反向缺口：Q8 保证"每行代码都能追到槽位"，
    但"每个槽位都能找到用它的一行"没人管。
    """
    slots = cfg.get("slots") or {}
    out: dict[str, dict] = {}
    for d in SLOTS:
        if d.key not in slots:
            continue
        ident = SLOT_IDENT.get(d.key)
        row = {"carrier": d.carrier, "ident": ident, "n": 0, "reads": 0}
        if ident:
            row["n"] = len(re.findall(rf"\b{ident}\b", code))
            row["reads"] = max(row["n"] - 1, 0)
        out[d.key] = row
    return out


# ---------------------------------------------------------------------------
# Q8 追溯报告
# ---------------------------------------------------------------------------

def q8_report(res: RenderResult, cfg: dict) -> dict:
    """把 config 里每个非默认字段列成表，填不出用户原话的必须显式列出。"""
    slots_cfg = cfg.get("slots") or {}
    rows: list[dict] = []
    for key in [s.key for s in SLOTS]:
        if key not in slots_cfg:
            continue
        sv = slots_cfg[key] if isinstance(slots_cfg[key], dict) else {"value": slots_cfg[key]}
        quote = (sv.get("quote") or "").strip()
        rows.append({
            "slot": key,
            "value": sv.get("value"),
            "quote": quote,
            "traceable": bool(quote),
            "assumed": bool(sv.get("assumed")) or not quote,
        })
    untraceable = [r["slot"] for r in rows if not r["traceable"]]
    return {"passed": not untraceable, "untraceable": untraceable, "rows": rows}


# ---------------------------------------------------------------------------
# 自检
# ---------------------------------------------------------------------------

_CFG = {
    "strategy_type": "ma_cross",
    "slots": {
        "universe": {"value": "510300.SH", "quote": "就做沪深300ETF"},
        "entry": {"value": "CROSS(MA(CLOSE,5),MA(CLOSE,20))", "quote": "5日线上穿20日线买"},
        "exit": {"value": "CLOSE<MA(CLOSE,20)", "quote": "收盘跌破20日线卖"},
        "timeframe": {"value": "1d", "quote": "日线"},
        "sizing": {"value": "full", "quote": "全仓"},
        "direction": {"value": "only_long", "quote": "只做多"},
        "filters": {"value": [], "quote": "没有过滤"},
        "costs": {"value": {"commission_rate": COMMISSION_RATE, "slippage_ticks": 1},
                  "quote": "按默认成本"},
    },
}


def _selftest() -> list[tuple[str, bool, str]]:
    res: list[tuple[str, bool, str]] = []

    def check(name: str, cond: bool, detail: str = "") -> None:
        res.append((name, bool(cond), str(detail)))

    def _raises(fn) -> bool:
        try:
            fn()
            return False
        except Exception:  # noqa: BLE001
            return True

    # ---- R1 确定性：渲染两次字节级一致（Q11） ----
    a = render(_CFG)
    b = render(json.loads(json.dumps(_CFG)))
    check("R1 同一 config 渲染两次字节级一致（Q11）", a.code == b.code and a.sha256 == b.sha256,
          f"{a.sha256[:12]} vs {b.sha256[:12]}")

    # ---- R2 产物里不许有时间和随机 ----
    forbad = ("datetime.now", "random.", "uuid", "time.time")
    hit = [w for w in forbad if w in a.code]
    check("R2 产物不含时间戳/随机/UUID（确定性来源）", not hit, str(hit))

    # ---- R3 可编译 ----
    try:
        compile(a.code, "<render>", "exec")
        check("R3 渲染结果可编译", True)
    except SyntaxError as e:
        check("R3 渲染结果可编译", False, str(e))

    # ---- R4 缺槽位必须抛，不许偷偷用默认值补 ----
    bad = json.loads(json.dumps(_CFG))
    del bad["slots"]["timeframe"]      # timeframe 有默认值 1d
    try:
        render(bad)
        check("R4 有默认值的槽位缺失也必须抛（不许渲染时偷补）", False)
    except RenderError as e:
        check("R4 有默认值的槽位缺失也必须抛（不许渲染时偷补）", "确认" in str(e), str(e))

    # ---- R5 未知模板 ----
    try:
        render({"strategy_type": "no_such", "slots": {}})
        check("R5 未知模板必须抛", False)
    except RenderError:
        check("R5 未知模板必须抛", True)

    # ---- R6 模板驱动：新增策略类型只改 registry，不改代码 ----
    check("R6 两个骨架都在（新增骨架无需改 render.py）",
          {"single_timing", "pool_selection"} <= set(list_templates()),
          str(list_templates()))
    check("R6a registry.yaml 不算骨架（不许被当成模板加载）",
          "registry" not in list_templates(), str(list_templates()))
    cfg2 = json.loads(json.dumps(_CFG))
    cfg2["strategy_type"] = "pool_rotation"
    r2 = render(cfg2)
    check("R6b 换策略类型 → 落到 pool_selection 骨架且 cfg_id 不同",
          r2.template_id == "pool_selection" and r2.cfg_id != a.cfg_id,
          f"{r2.template_id} {r2.cfg_id} vs {a.cfg_id}")
    check("R6c 两个策略类型共用同一骨架（不复制模板文件）",
          load_template("ma_cross")["id"] == load_template("breakout")["id"] == "single_timing")
    check("R6d 未注册的策略类型必须抛（不许猜最像的骨架）",
          _raises(lambda: load_template("kdj_cross")))
    check("R6e 已注册类型全部可加载",
          all(load_template(t)["id"] for t in list_strategy_types()),
          str(list_strategy_types()))

    # ---- R7 cfg_id 由内容算（幂等，不由时间算） ----
    check("R7 同内容 cfg_id 相同", cfg_id_of(_CFG) == cfg_id_of(json.loads(json.dumps(_CFG))))
    c3 = json.loads(json.dumps(_CFG))
    c3["slots"]["sizing"]["value"] = "half"
    check("R7b 内容变则 cfg_id 变", cfg_id_of(c3) != cfg_id_of(_CFG))

    # ---- R8 Q8 追溯 ----
    q = q8_report(a, _CFG)
    check("R8 全有原话 → Q8 通过", q["passed"], str(q["untraceable"]))
    c4 = json.loads(json.dumps(_CFG))
    c4["slots"]["filters"] = {"value": []}          # 没有 quote
    q4 = q8_report(a, c4)
    check("R8b 有字段填不出原话 → Q8 不通过并点名", not q4["passed"] and "filters" in q4["untraceable"],
          str(q4["untraceable"]))
    check("R8c 每行代码都能追到槽位", all(t["slot"] for t in a.trace), str(len(a.trace)))

    # ---- R9 Q12 买卖互斥：不看代码里有没有那两个字，真跑一遍 ----
    from c.verify import q12 as _q12
    q = _q12.q12_check(a.code)
    check("R9 行为级：双触发不下单、只有买时下单（Q12 真生效）", q["ok"], q["detail"])

    # ---- R9b filters 必须真的拦买入（D55：它曾经只是死变量） ----
    cfg_f = json.loads(json.dumps(_CFG))
    cfg_f["slots"]["filters"] = {"value": ["CLOSE>MA(CLOSE,60)"], "quote": "加趋势过滤"}
    rf = _q12.filters_check(render(cfg_f).code)
    check("R9b 行为级：filters 不满足则不买、满足则买、且不拦卖出", rf["ok"], rf["detail"])

    # ---- 内部编号 槽位覆盖：carrier=code 的槽位必须被读取过 ----
    cov = slot_coverage(a.code, _CFG)
    dead = [k for k, v in cov.items() if v["carrier"] == "code" and v["reads"] == 0]
    check("内部编号 carrier=code 的槽位在产物里都被读取（没有死变量）", not dead, str(dead))
    check("R13b SLOT_IDENT 覆盖了所有 carrier=code 的槽位",
          all(s.key in SLOT_IDENT for s in SLOTS if s.carrier == "code"),
          str([s.key for s in SLOTS if s.carrier == "code" and s.key not in SLOT_IDENT]))
    check("R13c 由 .kh 承载的槽位不要求出现在代码里",
          all(cov[k]["reads"] == 0 for k in ("universe", "timeframe") if k in cov),
          str({k: cov[k]["reads"] for k in ("universe", "timeframe") if k in cov}))

    # ---- 内部编号 占位符不许残留 ----
    check("内部编号 产物里没有未替换的占位符", not _placeholders(a.code),
          str(_placeholders(a.code)[:5]))

    # ---- 内部编号 模板缺 slot 来源必须被拒（Q8 不许留空） ----
    import tempfile
    tmp = Path(tempfile.mkdtemp())
    (tmp / "bad.yaml").write_text(
        "id: bad\nrender:\n  lines:\n    - line: 'X = 1'\n      slot: ''\n",
        encoding="utf-8")
    # 临时目录也要有 registry，否则先被"缺注册表"拦下，测不到 Q8 那条
    (tmp / "registry.yaml").write_text(
        "version: 1\nstrategies:\n  bad:\n    skeleton: bad\n", encoding="utf-8")
    old = globals()["TEMPLATES_DIR"]
    globals()["TEMPLATES_DIR"] = tmp
    try:
        load_template("bad")
        check("内部编号 模板行缺 slot 来源必须被拒", False)
    except RenderError as e:
        check("内部编号 模板行缺 slot 来源必须被拒", "Q8" in str(e), str(e))
    finally:
        globals()["TEMPLATES_DIR"] = old
        import shutil
        shutil.rmtree(tmp, ignore_errors=True)

    # ---- 内部编号 端到端语义：把渲染产物真跑起来，与参考实现比数 ----
    # "能编译"不等于"算得对"。这条断言把生成的代码 exec 出来，喂同一份数据，
    # 与 b/parser/funcs.evaluate 的结果逐点比。它对不上，说明 C 侧渲染出的策略
    # 与 A/B 两侧算的不是同一个东西。
    import sys
    import types as _types

    import numpy as _np
    import pandas as _pd

    from b.parser import funcs as _F
    from b.parser import tokenize as _T

    fake = _types.ModuleType("khQuantImport")
    for _n in ("khPrice", "khHas", "khGet", "khIndex", "khAddExtraFields",
               "generate_signal", "khGetPendingOrders"):
        setattr(fake, _n, lambda *a, **k: None)
    old_mod = sys.modules.get("khQuantImport")
    sys.modules["khQuantImport"] = fake
    try:
        ns: dict = {}
        exec(compile(a.code, "<rendered>", "exec"), ns)   # noqa: S102
        n = 80
        rng = _np.random.default_rng(3)
        close = _np.cumsum(rng.normal(0, 0.4, n)) + 40
        cols = {"CLOSE": _pd.Series(close),
                "OPEN": _pd.Series(close), "HIGH": _pd.Series(close + 0.3),
                "LOW": _pd.Series(close - 0.3), "VOL": _pd.Series(_np.full(n, 1e6)),
                "AMOUNT": _pd.Series(_np.full(n, 1e8)),
                "PRECLOSE": _pd.Series(_np.r_[_np.nan, close[:-1]])}
        expr = _CFG["slots"]["entry"]["value"]
        got = ns["_eval"](expr, cols)

        env = {"CLOSE": cols["CLOSE"], "OPEN": cols["OPEN"], "HIGH": cols["HIGH"],
               "LOW": cols["LOW"], "VOL": cols["VOL"]}
        ref_series = _F.evaluate(_T.parse(expr + ";"), env)
        ref_last = list(ref_series.values())[-1]
        want = bool(ref_last.iloc[-1]) if hasattr(ref_last, "iloc") else bool(ref_last)

        check("内部编号 渲染出的 _eval 与参考实现对同一表达式结果一致",
              got == want, f"rendered={got} ref={want}")
        check("R12b 受限命名空间里没有 __builtins__ 后门",
              "open" not in ns["_NS"] and "eval" not in ns["_NS"],
              str(sorted(ns["_NS"])[:6]))
    finally:
        if old_mod is None:
            sys.modules.pop("khQuantImport", None)
        else:
            sys.modules["khQuantImport"] = old_mod

    return res


def _main() -> int:
    rows = _selftest()
    bad = [r for r in rows if not r[1]]
    for name, ok, detail in rows:
        print(("PASS " if ok else "FAIL ") + name + (("  | " + detail) if detail and not ok else ""))
    print(f"\n{len(rows) - len(bad)}/{len(rows)} PASS")
    return 1 if bad else 0


if __name__ == "__main__":
    raise SystemExit(_main())
