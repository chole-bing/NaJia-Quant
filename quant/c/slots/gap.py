# coding: utf-8
"""P-C 缺口识别与提问规划：**"该问什么"由代码算，不由模型即兴决定**。

为什么这块必须落代码
--------------------------------------------------------------------------
W4 最贵的失败不是渲染错，是**问错问题**：一次抛 8 个问题（用户不答）、
重复问已答过的（显得没听懂）、或无限追问"帮我做个稳赚的策略"（永远收不了尾）。
这三件事都有明确的机械判据，完全可以算出来：

    已明确 / 需确认（有默认值但没经用户确认）/ 未知 / 阻塞

模型只在两处出场（且都在这模块之外）：
  ① 把用户原话**抽成**槽位值（`c/slots/extract.py`，属判断类）
  ② 把"条件"翻成表达式（同上）

本模块只做确定性部分，因此可以离线自检、结果可复现。

终止条件（P-C §3.2 明文要求，这里落成常量 + 判定函数）
--------------------------------------------------------------------------
- 最多 7 轮（`MAX_ROUNDS`）
- 8 个槽位里 ≥3 个映射不到 **且** 连答 3 轮仍无法量化 → 停止追问，
  输出"无法转成策略" + 三条出路（改因子 / 改监控指标 / 想清楚再来）
"""
from __future__ import annotations

from dataclasses import dataclass, field

from c.param_ref import COMMISSION_RATE
from c.slots.schema import (MAX_ROUNDS, P_C_MUST_ASK, SLOTS, SLOT_BY_KEY,
                            SlotDef, SlotValue, validate_value)

# 三个槽位状态
S_FILLED = "明确"        # 用户原话里有，且能通过校验
S_CONFIRM = "待确认"     # 有默认值或系统推断，用户还没点头
S_UNKNOWN = "未知"       # 没有值，也没有可用默认值
S_BLOCKED = "阻塞"       # 有值但不合法（如把"长期看涨"填进 entry）

MAX_UNMAPPABLE = 3       # P-C §3.2：≥3 个映射不到就要准备停
MAX_ASKS_PER_SLOT = 2    # P-C §九 规则 5：同一槽位连问两轮拿不到 → 降级用默认值

#: 必须最先问的一项（D57）。理由不是审美：不知道买什么，"看到什么会买"这句话
#: 根本没法落到表达式上——同一句话对 ETF 和对个股意味着不同的周期与过滤。
#: 原来它排在 entry/exit 之后（P_C_MUST_ASK 优先），结果第一问是"你看到什么会买"。
UNIVERSE_FIRST: tuple[str, ...] = ("universe",)


@dataclass
class SlotStatus:
    key: str
    state: str
    value: object = None
    reason: str = ""
    quote: str = ""

    @property
    def blocked(self) -> bool:
        return self.state in (S_UNKNOWN, S_BLOCKED)


@dataclass
class GapReport:
    statuses: dict[str, SlotStatus] = field(default_factory=dict)
    round_no: int = 1
    rounds_unquantifiable: int = 0   # 连续"答了但量化不了"的轮数

    def of(self, state: str) -> list[SlotStatus]:
        return [s for s in self.statuses.values() if s.state == state]

    @property
    def blocked_count(self) -> int:
        return len([s for s in self.statuses.values() if s.blocked])

    @property
    def can_render(self) -> bool:
        """能不能直接渲染：所有槽位要么明确、要么待确认（有默认值兜底）。"""
        return self.blocked_count == 0

    @property
    def must_stop(self) -> bool:
        """P-C §3.2 的终止判定。"""
        if self.round_no > MAX_ROUNDS:
            return True
        return (self.blocked_count >= MAX_UNMAPPABLE
                and self.rounds_unquantifiable >= 3)

    def summary(self) -> str:
        parts = []
        for st in (S_FILLED, S_CONFIRM, S_UNKNOWN, S_BLOCKED):
            items = self.of(st)
            if items:
                parts.append(f"{st} {len(items)}（{', '.join(i.key for i in items)}）")
        return "；".join(parts) or "全部空"

    def as_dict(self) -> dict:
        return {
            "round_no": self.round_no,
            "can_render": self.can_render,
            "must_stop": self.must_stop,
            "blocked_count": self.blocked_count,
            "slots": {k: {"state": v.state, "value": v.value,
                          "reason": v.reason, "quote": v.quote}
                      for k, v in self.statuses.items()},
        }


# ---------------------------------------------------------------------------
# 逐槽位判定
# ---------------------------------------------------------------------------

def _status_of(d: SlotDef, sv: SlotValue | None) -> SlotStatus:
    if sv is None or sv.value is None or sv.value == "" or sv.value == ():
        if d.has_default:
            return SlotStatus(d.key, S_CONFIRM, d.default,
                              f"用默认值 {d.default!r}，需用户确认")
        return SlotStatus(d.key, S_UNKNOWN, None, "没有值，也没有默认值")

    errs = validate_value(d.key, sv.value)
    if errs:
        return SlotStatus(d.key, S_BLOCKED, sv.value, "；".join(errs), sv.quote)
    if sv.assumed or not sv.quote:
        # 有值但追不回原话 = 系统编的（P-C Q8）：必须让用户确认，不许当"明确"
        return SlotStatus(d.key, S_CONFIRM, sv.value,
                          "值存在但追不回用户原话（Q8），需确认", sv.quote)
    return SlotStatus(d.key, S_FILLED, sv.value, "", sv.quote)


def analyze(filled: dict[str, SlotValue], *, round_no: int = 1,
            rounds_unquantifiable: int = 0) -> GapReport:
    """先算，再问（P-C §3.2）。`filled` 是模型抽取的结果，本函数只判定不改写。"""
    st: dict[str, SlotStatus] = {}
    for d in SLOTS:
        st[d.key] = _status_of(d, filled.get(d.key))
    rep = GapReport(statuses=st, round_no=round_no,
                    rounds_unquantifiable=rounds_unquantifiable)

    # 关键组合检查：有买没卖（P-C 反推表里"换手爆炸"的根因）
    e, x = st["entry"], st["exit"]
    if e.state == S_FILLED and x.blocked:
        st["exit"] = SlotStatus("exit", S_BLOCKED, x.value,
                                "只说了什么时候买，没说什么时候卖（会退化成次日平仓）")
    return rep


# ---------------------------------------------------------------------------
# 提问规划：一次只问一个（P-C §3.1）
# ---------------------------------------------------------------------------

def next_question(rep: GapReport) -> dict | None:
    """返回下一个要问的问题；不该再问时返回 None。

    优先级（顺序固定，理由写在每一条后面）：
      1. 阻塞项 —— 有值但不合法，不修就渲染不出来
      2. P-C 点名的必须问三项中的未知项 —— 缺一项结果就是错的
      3. 其它未知项
      4. 待确认项（有默认值） —— 最后统一确认，不打断用户描述

    同一优先级内按 SLOTS 顺序走，保证"同一份输入永远问同一个问题"。
    """
    if rep.can_render and not rep.of(S_CONFIRM):
        return None
    if rep.must_stop:
        return None

    def _first(state: str, keys: tuple | None = None) -> SlotStatus | None:
        for d in SLOTS:
            s = rep.statuses[d.key]
            if s.state != state:
                continue
            if keys is not None and d.key not in keys:
                continue
            return s
        return None

    target = (_first(S_BLOCKED)
              or _first(S_UNKNOWN, UNIVERSE_FIRST)
              or _first(S_UNKNOWN, P_C_MUST_ASK)
              or _first(S_UNKNOWN)
              or _first(S_CONFIRM))
    if target is None:
        return None
    return build_question(target)


def build_question(s: SlotStatus) -> dict:
    """把槽位状态转成"一问 + 2–4 个选项 + 一句人话解释"。"""
    d = SLOT_BY_KEY[s.key]
    opts: list[dict] = []

    if s.state == S_BLOCKED:
        head = f"{d.ask}（刚才那句我没法直接用：{s.reason}）"
        opts = [
            {"label": "我换成具体说法", "desc": f"例如：{'、'.join(d.options_hint) or '给一个可计算的表达'}"},
            {"label": "就按默认来", "desc": f"用 {d.default!r}，我会标成 assumed 让你最后核对"}
            if d.has_default else
            {"label": "这条我先跳过", "desc": "跳过会让这个槽位保持空缺，最终无法渲染"},
        ]
    elif s.state == S_CONFIRM:
        head = (f"{d.label}我先按默认值 {s.value!r} 处理，对吗？"
                if s.value is not None else d.ask)
        opts = [
            {"label": "对，就这个", "desc": f"确认使用 {s.value!r}"},
            {"label": "我要改", "desc": "你说新的值，我改完再确认"},
        ]
    else:
        head = d.ask
        if d.values:
            opts = [{"label": v, "desc": _enum_desc(d.key, v)} for v in d.values]
        else:
            opts = [{"label": h, "desc": "（示例，也可以自己描述）"} for h in d.options_hint]
            opts.append({"label": "我自己说", "desc": "用你自己的话描述，我再转成可计算的表达"})

    return {
        "slot": s.key,
        "state": s.state,
        "question": head,
        "options": opts[:4],          # P-C 禁止清单第 2 条：不得一次抛 4 个以上
        "why": _why(s.key),
        "note": d.note,
    }


_ENUM_DESC = {
    ("direction", "only_long"): "只在看涨时买入，不做空（大多数人的实际做法）",
    ("direction", "long_short"): "涨了做多、跌了做空（需要券源，成本更高）",
    ("sizing", "full"): "每次全仓（回撤最大，最简单）",
    ("sizing", "half"): "每次半仓（回撤减半，收益也减半）",
    ("sizing", "fixed_ratio"): "固定比例，你给个数（如 30%）",
    ("timeframe", "1d"): "日线，一天一个决策（最常用）",
    ("timeframe", "15m"): "15 分钟线，日内多次决策",
    ("timeframe", "30m"): "30 分钟线",
    ("timeframe", "60m"): "60 分钟线",
}


def _enum_desc(key: str, v: str) -> str:
    return _ENUM_DESC.get((key, v), v)


_WHY = {
    "universe": "不知道买什么，后面所有设定都没法回测",
    "direction": "只能做多还是也能做空，直接决定信号怎么解释",
    "entry": "这是策略的核心；说不清就等于没有策略",
    "exit": "没有卖出的策略会一直持仓，回测数字好看但实盘不敢用",
    "sizing": "仓位决定回撤，默认满仓但必须你点头",
    "timeframe": "日线和分钟线的结论完全不同，选错全废",
    "filters": "过滤条件能挡掉大部分烂行情，但会减少交易次数",
    "costs": "成本决定这个策略到底是真赚还是假赚",
}


def _why(key: str) -> str:
    return _WHY.get(key, "")


# ---------------------------------------------------------------------------
# 规则 5：同一槽位连问两轮拿不到可执行答案 → 改用默认值并标 assumed
# ---------------------------------------------------------------------------
#
# 这条规则 P-C §九 写得很明确，但 D54 之前代码里**只有两条出路**：
# 继续问、或者 stop_payload 终止。中间那条"降级"没有实现，
# 于是"不许无限追问"只实现了一半——要么磨到第 7 轮，要么整个放弃。
#
# 降级不等于放弃：有默认值的槽位按默认值填 + 标明是系统填的；
# 没有默认值的（universe/entry/exit）降不了，那才是真的只能停。

@dataclass
class Downgrade:
    slot: str
    value: object = None
    why_default: str = ""
    ok: bool = True          # False = 连默认值都没有，只能走 stop_payload


def apply_downgrade(filled: dict[str, SlotValue], asks: dict[str, int], *,
                    round_no: int = 1) -> tuple[dict[str, SlotValue], list[Downgrade]]:
    """把"问了两轮还说不清"的槽位改成默认值。

    `asks` 是**每个槽位已经被问过几次**（由编排层记，不是本函数猜）。
    只降级仍然阻塞/未知的槽位；已经填好的一律不动。
    """
    rep = analyze(filled, round_no=round_no)
    out = dict(filled)
    rows: list[Downgrade] = []
    for d in SLOTS:
        st = rep.statuses[d.key]
        if not st.blocked:
            continue
        if asks.get(d.key, 0) < MAX_ASKS_PER_SLOT:
            continue
        if not d.has_default:
            rows.append(Downgrade(d.key, None,
                                  f"{d.label}问了 {asks[d.key]} 轮仍无法量化，"
                                  f"且该槽位没有默认值 —— 只能停下让用户换说法",
                                  ok=False))
            continue
        out[d.key] = SlotValue(d.key, d.default, quote="", assumed=True)
        rows.append(Downgrade(d.key, d.default,
                              f"{d.label}问了 {asks[d.key]} 轮仍无法量化，"
                              f"按默认值 {d.default!r} 填入，需用户核对"))
    return out, rows


# ---------------------------------------------------------------------------
# 停止追问的出路（P-C §3.2）
# ---------------------------------------------------------------------------

STOP_EXITS = (
    {"label": "改成因子", "desc": "把这段想法交给 A 侧做因子挖掘，不要求它能独立交易"},
    {"label": "改成监控指标", "desc": "只在触发时告警，不下单"},
    {"label": "想清楚再来", "desc": "先明确『看到什么买、看到什么卖』，再回来"},
)


def stop_payload(rep: GapReport) -> dict:
    """判定必须停止时的输出。**必须给出路，不许只说"做不了"。**"""
    unmapped = [s.key for s in rep.statuses.values() if s.blocked]
    return {
        "verdict": "无法转成策略",
        "reason": (f"{len(unmapped)} 个槽位无法量化（{', '.join(unmapped)}），"
                   f"已问 {rep.round_no} 轮"),
        "unmapped": unmapped,
        "exits": list(STOP_EXITS),
        "note": "继续追问下去也不会变好：原话里没有可计算的条件。",
    }


# ---------------------------------------------------------------------------
# 自检用样本
# ---------------------------------------------------------------------------

#: 典型的"说不清"样本：三个槽位都是不可计算的说法，且三种不可计算的原因各不相同
SAMPLE_PROSE = {
    "universe": SlotValue("universe", "我看好的那只票", quote="我看好的那只票"),
    "entry": SlotValue("entry", "长期看涨的时候买", quote="长期看涨的时候买"),
    "exit": SlotValue("exit", "跌了就卖", quote="跌了就卖"),
    "timeframe": SlotValue("timeframe", "1d", quote="看日线"),
}


def _selftest() -> list[tuple[str, bool, str]]:
    res: list[tuple[str, bool, str]] = []

    def check(name: str, cond: bool, detail: str = "") -> None:
        res.append((name, bool(cond), str(detail)))

    # ---- G1 全空：8 个槽位都没给 ----
    r = analyze({})
    check("G1 全空时 can_render=False", not r.can_render)
    check("G1b 有默认值的 5 个进「待确认」", len(r.of(S_CONFIRM)) == 5,
          str([s.key for s in r.of(S_CONFIRM)]))
    check("G1c 无默认值的 3 个进「未知」", len(r.of(S_UNKNOWN)) == 3,
          str([s.key for s in r.of(S_UNKNOWN)]))

    # ---- G2 描述性语言必须进「阻塞」而不是「明确」 ----
    r2 = analyze(SAMPLE_PROSE)
    check("G2 entry='长期看涨的时候买' 被判阻塞",
          r2.statuses["entry"].state == S_BLOCKED, str(r2.statuses["entry"].state))
    check("G2b 阻塞原因说清楚是描述性语言",
          "描述性语言" in r2.statuses["entry"].reason, r2.statuses["entry"].reason)

    # ---- G3 Q8：有值但无原话 → 待确认，不许当明确 ----
    r3 = analyze({"universe": SlotValue("universe", "510300.SH")})
    check("G3 无 quote 的值进「待确认」（Q8 追不回原话）",
          r3.statuses["universe"].state == S_CONFIRM, str(r3.statuses["universe"].state))

    # ---- G4 有买没卖 → exit 阻塞 ----
    r4 = analyze({
        "universe": SlotValue("universe", "510300.SH", quote="沪深300"),
        "entry": SlotValue("entry", "CROSS(MA(CLOSE,5),MA(CLOSE,20))", quote="5日线上穿20日线"),
        "timeframe": SlotValue("timeframe", "1d", quote="日线"),
    })
    check("G4 只说了买没说卖 → exit 阻塞并说明后果",
          r4.statuses["exit"].state == S_BLOCKED
          and "次日平仓" in r4.statuses["exit"].reason,
          r4.statuses["exit"].reason)

    # ---- G5 一个问题只有一个（P-C §3.1） ----
    q = next_question(r4)
    check("G5 next_question 只返回一个问题", isinstance(q, dict) and "question" in q)
    check("G5b 选项 2–4 个（不许一次抛 8 个）", 2 <= len(q["options"]) <= 4,
          str(len(q["options"])))

    # ---- G6 优先级：阻塞 > 必须问 > 其它 > 待确认 ----
    check("G6 先问阻塞项（exit）", q["slot"] == "exit", q["slot"])

    r6 = analyze({"universe": SlotValue("universe", "510300.SH", quote="沪深300")})
    q6 = next_question(r6)
    check("G6b 无阻塞时先问 P-C 必须问项（entry 或 exit）",
          q6["slot"] in P_C_MUST_ASK, q6["slot"])

    # ---- G7 确定性：同输入同问题 ----
    check("G7 同一输入问同一个问题", next_question(r6)["slot"] == q6["slot"])

    # ---- G8 全部填好：不该再问 ----
    full = {
        "universe": SlotValue("universe", "510300.SH", quote="沪深300ETF"),
        "entry": SlotValue("entry", "CROSS(MA(CLOSE,5),MA(CLOSE,20))", quote="5日线上穿20日线买"),
        "exit": SlotValue("exit", "CLOSE<MA(CLOSE,20)", quote="跌破20日线卖"),
        "timeframe": SlotValue("timeframe", "1d", quote="日线"),
        "direction": SlotValue("direction", "only_long", quote="只做多"),
        "sizing": SlotValue("sizing", "full", quote="全仓"),
        "filters": SlotValue("filters", [], quote="没有"),
        "costs": SlotValue("costs", {"commission_rate": COMMISSION_RATE, "slippage_ticks": 1},
                           quote="默认成本就行"),
    }
    r8 = analyze(full)
    check("G8 全填齐 → can_render=True", r8.can_render, r8.summary())
    check("G8b 全填齐 → 不再提问", next_question(r8) is None)
    check("G8c 全填齐 → 8 个都是明确", len(r8.of(S_FILLED)) == 8,
          str([s.key for s in r8.of(S_FILLED)]))

    # ---- G9 终止条件：≥3 阻塞 + 连答 3 轮量化不了 ----
    r9 = analyze(SAMPLE_PROSE, round_no=3, rounds_unquantifiable=3)
    check("G9 ≥3 阻塞且连 3 轮无法量化 → must_stop",
          r9.blocked_count >= MAX_UNMAPPABLE and r9.must_stop,
          f"blocked={r9.blocked_count} must_stop={r9.must_stop}")
    check("G9b must_stop 后不再提问", next_question(r9) is None)
    p = stop_payload(r9)
    check("G9c 停止时给三条出路（不许只说做不了）",
          p["verdict"] == "无法转成策略" and len(p["exits"]) == 3, str(p["verdict"]))

    # ---- G10 只阻塞不满足轮数 → 继续问，不许提前放弃 ----
    r10 = analyze(SAMPLE_PROSE, round_no=1, rounds_unquantifiable=1)
    check("G10 阻塞够但轮数不够 → 继续问（不提前放弃）",
          not r10.must_stop and next_question(r10) is not None)

    # ---- G11 轮数上限 ----
    r11 = analyze({}, round_no=MAX_ROUNDS + 1)
    check(f"G11 超过 {MAX_ROUNDS} 轮 → must_stop", r11.must_stop)

    # ---- G12 规则 5：连问两轮拿不到 → 有默认值的降级，没默认值的停 ----
    stuck = {"universe": SlotValue("universe", "我看好的那只票", quote="我看好的那只票"),
             "entry": SlotValue("entry", "长期看涨的时候买", quote="长期看涨的时候买"),
             "filters": SlotValue("filters", "大盘不好就不做", quote="大盘不好就不做")}
    # filters 是 list 槽位，"大盘不好就不做" 过不了类型校验 → 阻塞
    asks = {"universe": 2, "entry": 2, "filters": 2}
    new_filled, rows = apply_downgrade(stuck, asks, round_no=2)
    by = {r.slot: r for r in rows}
    check("G12 有默认值的槽位被降级并标 assumed",
          by.get("filters") is not None and new_filled["filters"].assumed is True,
          str(by.get("filters")))
    check("G12b 降级后 filters 的值等于 schema 默认值",
          new_filled["filters"].value == SLOT_BY_KEY["filters"].default,
          repr(new_filled["filters"].value))
    check("G12c 无默认值的 entry 不许降级（只能停下）",
          by.get("entry") is not None and by["entry"].ok is False, str(by.get("entry")))
    check("G12d 才问 1 行的槽位不降级（不许提前放弃）",
          apply_downgrade(stuck, {"filters": 1}, round_no=1)[1] == [])

    # ---- G13 D57：universe 必须排在最前 ----
    r13 = analyze({"entry": SlotValue("entry", "CROSS(MA(CLOSE,5),MA(CLOSE,20))",
                                      quote="金叉买"),
                   "exit": SlotValue("exit", "CLOSE<MA(CLOSE,20)", quote="跌破20日线卖")})
    q13 = next_question(r13)
    check("G13 缺 universe 时第一问是标的，不是'看到什么会买'",
          q13["slot"] == "universe", q13["slot"])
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
