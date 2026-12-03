# coding: utf-8
"""P-C 8 槽位的**唯一定义处**（代码级真源，模板 yaml 只能引用不能另立一套）。

为什么要有这个文件
--------------------------------------------------------------------------
W4 的失败模式不是"渲染出错"，是**同一句话被两个 agent 抽出两套槽位**，然后
config.json 互不兼容，回测结果没法比。所以槽位的 key / 类型 / 是否必填 / 默认值
只允许在这里写一次；`c/templates/*.yaml` 里的 slots 段只是**引用 + 文案**，
加载时会被本模块校验，写错直接抛。

三条与外部契约对齐的规则
--------------------------------------------------------------------------
1. **只有 3 个槽位没有默认值**（universe / entry / exit）。`timeframe` 有默认值
   1d，但 P-C 点名它必须问 —— "有默认值"和"必须问"是两个独立维度。
   （D48 原文误写"4 个"，D54 按代码与自检 V3 更正为 3：默认值集合见 SLOTS。）

2. **参数必须落档位**（P-C §3.35）。用户给 20.5 日线 → 归一成 20 并明说。
   ⚠ 档位集合**不由本模块发明**：`normalize_to_bucket()` 必须由调用方传入
   `buckets`（真源在 A 侧 `accept/params.yaml`，与本仓库不同目录）。传 None
   又确实遇到非档位值 → 抛 `ContractGap`，**不许静默放行**。理由：C 若允许
   20.5，等于给 A 的 ±1 微调禁令开后门。

3. **每个槽位值都要能追回原话**（P-C Q8）。`SlotValue` 带 `quote` 字段，
   为空即视为"系统编的" → 必须标 `assumed=True` 并在最终核对表里列出。
"""
from __future__ import annotations

import re
from dataclasses import dataclass

from c.param_ref import COMMISSION_RATE

# ---------------------------------------------------------------------------
# 槽位定义（8 个，顺序即提问顺序）
# ---------------------------------------------------------------------------

#: 参数档位缺失时的报错类型（避免本模块 import batch 造成循环依赖）
class ContractGap(Exception):
    """撞到契约没定义的情况。调用方应停下 RAISE，不许自己解释。"""


#: 槽位值的"承载者"—— 决定它到底由哪一层真正执行（D55，配合 C12 槽位覆盖）
#:
#:   code : 渲染进 strategy.py，且运行时**读取**它（可机械验证）
#:   kh   : 不进行情代码，由 .kh 配置承载（stock_list / kline_period / trade_cost）
#:
#: 这个字段存在的唯一理由：Q8 只验"代码行→槽位"（正向），不验"槽位→代码行"。
#: 8 个槽位里曾经有 4 个是"收下了但没人用"，而 Q8/--check 全 PASS。
#: 有了 carrier，C12 才能对 code 槽位查"读取次数"，对 kh 槽位查"kh_plan 有没有这一项"。
CARRIER_CODE = "code"
CARRIER_KH = "kh"


@dataclass(frozen=True)
class SlotDef:
    key: str
    label: str
    typ: str                       # symbol | enum | condition | number | list | dict
    ask: str                       # 问句（人话，不问"用什么指标"）
    must_ask: bool                 # 无默认值 ⇒ 必须问
    default: object = None
    values: tuple = ()             # typ == enum 时的允许值
    options_hint: tuple = ()       # 给人看的示例，不是枚举
    note: str = ""
    carrier: str = CARRIER_CODE    # 由哪一层真正执行
    offered: tuple = ()            # 提问时真正列出的选项（空 = 同 values）
    # 为什么需要 offered：direction 的枚举里有 long_short，但骨架没有开空分支
    # （D56）。能校验 ≠ 该让人选。把它列进选项等于诱导用户选一个必然被拒的值。

    @property
    def has_default(self) -> bool:
        return self.default is not None

    @property
    def choice_values(self) -> tuple:
        return self.offered or self.values


SLOTS: tuple[SlotDef, ...] = (
    SlotDef("universe", "标的", "symbol",
            "你要做哪个标的？给代码，例如 510300.SH",
            must_ask=True, carrier=CARRIER_KH,
            note="没有默认值：不知道买什么，后面全都白做。"
                 "**只收代码**——'沪深300ETF' 这种名字进不了 kh 的 stock_list，"
                 "结果会是 0 笔交易且不报错（D55）"),
    SlotDef("direction", "方向", "enum",
            "你打算只做多，还是也会做空？",
            must_ask=False, default="only_long",
            values=("only_long", "long_short"),
            offered=("only_long",),
            note="P-C §二：'长期看涨'这种话不算，必须落到枚举。"
                 "**long_short 目前不可选**：single_timing 骨架没有开空分支，"
                 "选它等于拿一个只做多的策略（D56）"),
    SlotDef("entry", "入场", "condition",
            "你看到什么情况会买？",
            must_ask=True,
            options_hint=("均线金叉", "突破前高", "指标超卖回升", "回踩均线不破"),
            note="必须落到可计算表达式；'我觉得要涨'不算"),
    SlotDef("exit", "出场", "condition",
            "你什么情况下会卖？",
            must_ask=True,
            options_hint=("跌破均线", "固定止盈", "亏损止损", "持有 N 日"),
            note="缺这一项会退化成次日平仓，换手爆炸"),
    SlotDef("sizing", "仓位", "enum",
            "每笔用多少仓位？",
            must_ask=False, default="full",
            values=("full", "half", "fixed_ratio"),
            note="P-C：默认满仓，但必须确认"),
    SlotDef("timeframe", "周期", "enum",
            "看日线还是分钟线？",
            must_ask=True, default="1d", carrier=CARRIER_KH,
            values=("1d", "15m", "30m", "60m"),
            note="错了结果全废。**有默认值但 P-C 点名必须问**——这正是"
                 "『有默认值』与『必须问』是两个维度的活证。"
                 "实际生效靠 .kh 的 kline_period（D55 起写进 kh_plan.json）"),
    SlotDef("filters", "过滤", "list",
            "有没有'大盘不好就不做'这类过滤条件？没有就跳过。",
            must_ask=False, default=(),
            note="可空。D55 起真的会被执行：运行时把每条过滤 AND 到买入条件上"),
    SlotDef("costs", "成本", "dict",
            "成本按默认（佣金万 2.5 + 滑点 1 tick）可以吗？",
            must_ask=False, carrier=CARRIER_KH,
            default={"commission_rate": COMMISSION_RATE, "slippage_ticks": 1},
            note="可改。实际生效靠 .kh 的 trade_cost（D55 起写进 kh_plan.json），"
                 "**不进 strategy.py**"),
)

SLOT_BY_KEY: dict[str, SlotDef] = {s.key: s for s in SLOTS}

#: P-C 点名的"必须问"三项 —— 与 must_ask 不是同一概念，两者都要体现在提问里
P_C_MUST_ASK: tuple[str, ...] = ("entry", "exit", "timeframe")

#: A 股标的代码：六位数字 + 交易所后缀。**只认这个**，不认中文名。
SYMBOL_RE = re.compile(r"^\d{6}\.(SH|SZ|BJ)$")

#: costs 允许的键与区间（D55：dict 槽位曾经"塞什么过什么"，包括 -99 的滑点）
COSTS_KEYS: dict[str, tuple[float, float]] = {
    "commission_rate": (0.0, 0.01),      # 0 ~ 1%，超出必是笔误
    "slippage_ticks": (0, 10),           # 0 ~ 10 跳
}

#: 最多问几轮（P-C §3.2 终止条件）
MAX_ROUNDS = 7


# ---------------------------------------------------------------------------
# 槽位值
# ---------------------------------------------------------------------------

@dataclass
class SlotValue:
    key: str
    value: object
    quote: str = ""            # 用户原话片段；空 = 系统推断的
    assumed: bool = False
    normalized_from: object = None   # 归一前的原值（如 20.5 → 20 记 20.5）

    def as_dict(self) -> dict:
        d = {"value": self.value, "assumed": self.assumed}
        if self.quote:
            d["quote"] = self.quote
        if self.normalized_from is not None:
            d["normalized_from"] = self.normalized_from
        return d


def validate_value(key: str, value: object, allow_multi: bool = False) -> list[str]:
    """类型/枚举校验。返回错误清单（空 = 通过）。

    allow_multi 只对 universe 生效，且只由 pool_selection 骨架传 True：
    单标的择时的 universe 就是一只票，收下逗号列表会让 kh 只跑第一只，
    回测结果看着正常但少了一半标的——这种「静默截断」比报错难查得多。
    """
    d = SLOT_BY_KEY.get(key)
    if d is None:
        return [f"未知槽位 {key!r}（8 个合法 key 见 SLOTS）"]
    errs: list[str] = []

    if d.typ == "enum":
        if not isinstance(value, str):
            errs.append(f"{key} 应为字符串枚举，收到 {type(value).__name__}")
        elif key == "direction" and value == "long_short":
            # D56：枚举里有，骨架没有。不许"收下然后静默降级成只做多"——
            # 那会让用户以为在做空，实际拿到的是一份只做多的策略，而 Q8/C 全 PASS。
            errs.append("direction=long_short 不被支持：single_timing 骨架只产生买入信号，"
                        "没有开空分支。要么只做多，要么先给骨架加开空逻辑")
        elif value not in d.values:
            errs.append(f"{key}={value!r} 不在允许值 {list(d.values)} 内")

    elif d.typ == "symbol":
        if not isinstance(value, str) or not value.strip():
            errs.append(f"{key} 应为非空标的代码")
        elif allow_multi and "," in value:
            parts = [x.strip() for x in value.split(",") if x.strip()]
            if len(parts) < 2:
                errs.append(f"{key} 标了池但解析后不足 2 个标的：{value!r}")
            if len(set(parts)) != len(parts):
                errs.append(f"{key} 池里有重复标的：{parts}")
            for one in parts:
                if _looks_like_prose(one) or not SYMBOL_RE.match(one):
                    errs.append(f"{key} 池内元素 {one!r} 不是标的代码（要 6 位数字+后缀）")
        elif _looks_like_prose(value):
            # "长期看涨的票" 这类不是标的，必须拦下来
            errs.append(f"{key}={value!r} 看起来是一句话而不是标的代码")
        elif not SYMBOL_RE.match(value.strip()):
            # D55：名称曾经能通过校验，然后进 .kh 的 stock_list → kh 找不到 →
            # 0 笔交易、退出码 0、不报错。"没信号"和"名字写错"在结果上无法区分。
            errs.append(f"{key}={value!r} 不是标的代码（要 6 位数字+交易所后缀，"
                        f"如 510300.SH）。中文名请自己换成代码——名字进不了 kh")

    elif d.typ == "condition":
        if isinstance(value, str):
            if not value.strip():
                errs.append(f"{key} 为空")
            elif _looks_like_prose(value):
                errs.append(f"{key}={value!r} 是描述性语言，不能直接计算；"
                            f"必须落到表达式（如 CROSS(MA5,MA20)）")
            else:
                bad = _not_computable(value)
                if bad:
                    errs.append(f"{key}={value!r} 不是可计算的表达式：{bad}")
        elif isinstance(value, dict):
            if not value.get("expr"):
                errs.append(f"{key} 是 dict 但缺 expr")
            else:
                bad = _not_computable(str(value["expr"]))
                if bad:
                    errs.append(f"{key}.expr 不可计算：{bad}")
        else:
            errs.append(f"{key} 应为字符串或含 expr 的 dict")

    elif d.typ == "list":
        if not isinstance(value, (list, tuple)):
            errs.append(f"{key} 应为列表")

    elif d.typ == "dict":
        if not isinstance(value, dict):
            errs.append(f"{key} 应为字典")
        elif key == "costs":
            errs.extend(_check_costs(value))

    return errs


def _check_costs(v: dict) -> list[str]:
    """costs 的键白名单 + 类型 + 区间。

    D55 之前这里只判 `isinstance(dict)`，于是
    `{"commission_rate": "白嫖", "slippage_ticks": -99}` 一路通过校验，
    直到有人把它塞进 .kh 才发现滑点是负数。dict 槽位必须有形状。
    """
    errs: list[str] = []
    extra = [k for k in v if k not in COSTS_KEYS]
    if extra:
        errs.append(f"costs 里有未定义的键 {extra}（只认 {list(COSTS_KEYS)}）")
    for k, (lo, hi) in COSTS_KEYS.items():
        if k not in v:
            errs.append(f"costs 缺 {k}")
            continue
        x = v[k]
        if isinstance(x, bool) or not isinstance(x, (int, float)):
            errs.append(f"costs.{k} 应为数字，收到 {type(x).__name__}")
            continue
        if not (lo <= float(x) <= hi):
            errs.append(f"costs.{k}={x} 超出合理区间 [{lo}, {hi}]")
    if "slippage_ticks" in v and isinstance(v["slippage_ticks"], float) \
            and not float(v["slippage_ticks"]).is_integer():
        errs.append(f"costs.slippage_ticks={v['slippage_ticks']} 应为整数跳数")
    return errs


def check_universe_available(value: str, data_root=None, allow_multi: bool = False) -> list[str]:
    """标的在 kh 行情库里到底有没有那只票。

    `validate_value` 只能校验**形状**（6 位数字 + 后缀），校不了"这只票有没有数据"。
    没有这层，`000001.SH`（上证指数在 kh 里叫 sh.000001）也能过，然后 0 笔交易。
    找不到数据根目录时**宁可不放行**也要说清楚：fail-closed，不 fail-silent。
    """
    from pathlib import Path
    parts = ([x.strip() for x in str(value).split(",") if x.strip()]
             if allow_multi else [str(value).strip()])
    if allow_multi and len(parts) > 1:
        out: list[str] = []
        for one in parts:
            out.extend(check_universe_available(one, data_root=data_root))
        return out
    value = parts[0]
    if not SYMBOL_RE.match(str(value).strip()):
        return [f"universe={value!r} 不是标的代码"]
    code, ex = str(value).strip().split(".")
    if data_root:
        root = Path(data_root)
    else:
        # 默认根推迟到调用时解析：路径唯一来源是 d/kh_paths.py，
        # 这里再写字面量等于给自己留一条能悄悄指向旧库的旁路（R1-01）。
        from d.kh_paths import KH_DATA_ROOT
        root = KH_DATA_ROOT
    if not root.exists():
        return [f"无法确认标的可用性：行情根目录不存在（{root}）"]
    hit = root / ex / f"{code}.db"
    if not hit.exists():
        return [f"universe={value} 在行情库里没有数据（找不到 {hit}），"
                f"回测会是 0 笔交易且不报错"]
    return []


def _not_computable(expr: str) -> str:
    """用 TDX 解析器**真跑一遍**，判断这句到底能不能算。

    为什么不是再堆几个关键词：`"跌了就卖"` 里没有任何"我觉得/可能"这类标记词，
    却是典型的不可计算描述。关键词法必然漏，而"能不能被解析成表达式"是可判定的。

    顺带一个好处：能被 `b.parser` 解析的表达式，也一定能被 `b.parser.funcs`
    求值 —— 这正好是渲染 `c/render/render.py` 所需要的前提。
    """
    try:
        from b.parser import funcs as F
        from b.parser import tokenize as T
    except Exception as e:  # noqa: BLE001
        return f"无法加载表达式解析器（{e}）；不能确认可计算，拒绝放行"

    try:
        prog = T.parse(expr if expr.strip().endswith(";") else expr + ";")
    except Exception as e:  # noqa: BLE001
        return f"无法解析（{type(e).__name__}: {e}）"

    if not prog.stmts:
        return "解析结果为空"
    bad = T.check_future(prog)
    if bad:
        return f"含未来函数 {[b.get('func') for b in bad]}（Q7 一票否决）"
    uns = F.unsupported(prog)
    if uns:
        return f"含白名单外函数 {[u.get('func') for u in uns]}"
    undef = T.undefined_refs(prog, allow=set(F.BASE_COLUMNS))
    if undef:
        return f"含未定义标识符 {undef}"
    return ""


_PROSE_MARKERS = ("我觉得", "可能", "大概", "应该会", "看好", "感觉", "估计",
                  "涨得多", "稳赚", "长期看", "合适的时候", "有机会", "感觉会")


def _looks_like_prose(s: str) -> bool:
    """判断是不是"人话而不是可计算的东西"。

    这条拦截是 P-C §三 第 4 条禁止项的实现：不许把"我觉得/长期看涨"塞进 config。
    """
    return any(m in s for m in _PROSE_MARKERS)


# ---------------------------------------------------------------------------
# 档位归一（P-C §3.35）
# ---------------------------------------------------------------------------

def normalize_to_bucket(value: float, buckets, *, key: str = "") -> tuple[int, float | None]:
    """把非档位值归到最近档位。返回 `(档位值, 归一前的原值或 None)`。

    `buckets` 必须显式传入（真源在 A 侧 `accept/params.yaml`）。
    **传 None 且确实需要归一时抛 ContractGap** —— 不许自己发明一套档位，
    否则 A 侧的 ±1 微调禁令就被 C 侧绕开了（P-C §3.35 的理由）。
    """
    if buckets is None:
        raise ContractGap(
            f"槽位 {key} 收到非档位值 {value}，但调用方没提供档位集合。"
            f"不许由本模块发明档位：请从 A 侧 accept/params.yaml 读取后传入 buckets")
    if not buckets:
        raise ContractGap(f"槽位 {key} 的档位集合为空")
    v = float(value)
    if v in {float(b) for b in buckets}:
        return int(v), None
    nearest = min(buckets, key=lambda b: (abs(float(b) - v), float(b)))
    return int(nearest), v


# ---------------------------------------------------------------------------
# 自检
# ---------------------------------------------------------------------------

def _selftest() -> list[tuple[str, bool, str]]:
    res: list[tuple[str, bool, str]] = []

    def check(name: str, cond: bool, detail: str = "") -> None:
        res.append((name, bool(cond), str(detail)))

    check("V1 槽位恰好 8 个", len(SLOTS) == 8, str(len(SLOTS)))
    check("V2 key 不重复", len(SLOT_BY_KEY) == 8)
    check("V3 无默认值的槽位 = 3（universe/entry/exit）",
          [s.key for s in SLOTS if not s.has_default]
          == ["universe", "entry", "exit"],
          str([s.key for s in SLOTS if not s.has_default]))
    check("V4 必须问的槽位 = 4（P-C 三项 + universe）",
          [s.key for s in SLOTS if s.must_ask]
          == ["universe", "entry", "exit", "timeframe"],
          str([s.key for s in SLOTS if s.must_ask]))
    check("V4b 每个无默认值的槽位都必须被问（不留死槽位）",
          all(s.must_ask for s in SLOTS if not s.has_default),
          str([s.key for s in SLOTS if not s.has_default and not s.must_ask]))
    check("V4c timeframe 同时是「有默认值」和「必须问」（两维度不互补）",
          SLOT_BY_KEY["timeframe"].has_default and SLOT_BY_KEY["timeframe"].must_ask)
    check("V5 P-C 点名的三项都在 SLOTS 里",
          all(k in SLOT_BY_KEY for k in P_C_MUST_ASK))

    # 枚举校验
    check("V6 direction 非法值被拒",
          bool(validate_value("direction", "看涨")))
    check("V6b direction 合法值通过",
          validate_value("direction", "only_long") == [])
    check("V7 timeframe 非法值被拒", bool(validate_value("timeframe", "1h")))
    check("V7b timeframe 合法值通过", validate_value("timeframe", "15m") == [])

    # 描述性语言拦截（P-C 禁止清单第 5 条）
    check("V8 '长期看涨就买' 被拦下", bool(validate_value("entry", "长期看涨就买")))
    check("V8b '我觉得要涨' 被拦下", bool(validate_value("entry", "我觉得要涨")))
    check("V8c 自包含表达式通过",
          validate_value("entry", "CROSS(MA(CLOSE,5),MA(CLOSE,20))") == [])
    check("V8d 引用了未定义变量 MA5 → 拒绝（不是可计算）",
          bool(validate_value("entry", "CROSS(MA5,MA20)")))
    check("V8e 多语句带定义 → 通过",
          validate_value("entry", "MA5:=MA(CLOSE,5);MA20:=MA(CLOSE,20);CROSS(MA5,MA20)") == [])
    check("V8f '跌了就卖' 这种无标记词的描述也被拒（关键词法抓不到，靠解析器抓）",
          bool(validate_value("exit", "跌了就卖")))
    check("V9 dict 形式缺 expr 被拒", bool(validate_value("entry", {"x": 1})))
    check("V9b dict 形式带 expr 通过",
          validate_value("entry", {"expr": "CROSS(MA(CLOSE,5),MA(CLOSE,20))"}) == [])
    check("V10 标的填成一句话被拒", bool(validate_value("universe", "那个我看好的票")))
    check("V10b 六位代码通过", validate_value("universe", "510300.SH") == [])
    check("V11 未知槽位被拒", bool(validate_value("leverage", 2)))

    # 档位归一
    b = (5, 10, 20, 30, 60)
    got, orig = normalize_to_bucket(20.5, b, key="ma")
    check("V12 20.5 → 20 且记下原值", got == 20 and orig == 20.5, f"{got},{orig}")
    got2, orig2 = normalize_to_bucket(20, b, key="ma")
    check("V13 已在档位上则不记原值", got2 == 20 and orig2 is None)
    try:
        normalize_to_bucket(20.5, None, key="ma")
        check("V14 无档位集合必须抛（不许发明档位）", False)
    except ContractGap:
        check("V14 无档位集合必须抛（不许发明档位）", True)

    # assumed 标记
    sv = SlotValue("entry", {"expr": "CROSS(MA(CLOSE,5),MA(CLOSE,20))"}, quote="5日线上穿20日线就买")
    check("V15 有原话 → assumed=False", sv.as_dict()["assumed"] is False)
    sv2 = SlotValue("filters", [])
    check("V16 无原话 → assumed=True（必须让用户确认）",
          SlotValue("filters", [], assumed=True).as_dict()["assumed"] is True)

    # ---- D55/D56 新增：槽位必须有"真实承载者"，不能收下不用 ----
    check("V17 每个槽位都声明了 carrier",
          all(s.carrier in (CARRIER_CODE, CARRIER_KH) for s in SLOTS),
          str([(s.key, s.carrier) for s in SLOTS if s.carrier not in (CARRIER_CODE, CARRIER_KH)]))
    check("V17b 由 .kh 承载的槽位恰好 3 个（universe/timeframe/costs）",
          [s.key for s in SLOTS if s.carrier == CARRIER_KH]
          == ["universe", "timeframe", "costs"],
          str([s.key for s in SLOTS if s.carrier == CARRIER_KH]))

    # ---- D56 做空：枚举里有，骨架没有 → 一律拒 ----
    check("V18 direction=long_short 被拒（骨架无开空分支）",
          bool(validate_value("direction", "long_short")))
    check("V18b long_short 不进提问选项（不诱导用户选一个必然被拒的值）",
          "long_short" not in SLOT_BY_KEY["direction"].choice_values,
          str(SLOT_BY_KEY["direction"].choice_values))
    check("V18c only_long 仍可选", "only_long" in SLOT_BY_KEY["direction"].choice_values)

    # ---- D55 标的：只认代码，中文名必须被拒 ----
    for name in ("沪深300", "沪深300ETF", "那个我看好的票"):
        check(f"V19 标的={name!r} 被拒（名字进不了 kh 的 stock_list）",
              bool(validate_value("universe", name)))
    check("V19b 合法代码通过", validate_value("universe", "510300.SH") == [])
    check("V19c 后缀不在 SH/SZ/BJ 的被拒", bool(validate_value("universe", "510300.XX")))
    check("V19d 行情库里没有的代码被点名",
          bool(check_universe_available("999999.SH")),
          str(check_universe_available("999999.SH")))
    check("V19e 行情库里有的代码放行",
          check_universe_available("510300.SH") == [],
          str(check_universe_available("510300.SH")))

    # ---- D55 costs：dict 槽位必须有形状 ----
    check("V20 costs 塞字符串被拒",
          bool(validate_value("costs", {"commission_rate": "白嫖", "slippage_ticks": 1})))
    check("V20b 负滑点被拒",
          bool(validate_value("costs", {"commission_rate": COMMISSION_RATE, "slippage_ticks": -99})))
    check("V20c 多塞未定义键被拒",
          bool(validate_value("costs", {"commission_rate": COMMISSION_RATE, "slippage_ticks": 1,
                                        "印花税": 0.001})))
    check("V20d 默认成本通过",
          validate_value("costs", {"commission_rate": COMMISSION_RATE, "slippage_ticks": 1}) == [])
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
