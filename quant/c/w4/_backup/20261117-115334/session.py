# coding: utf-8
"""W4 会话编排：缺口计算 → 分轮提问 → 抽取值校验 → 交给 c.build 落盘。

为什么需要这一层（而不是直接调 gap.py）
--------------------------------------------------------------------------
`gap.py` 已经能算缺口、能给出**下一个**问题（一次一个，自检 G5/G6/G7 锁住口径）；
`build.py` 是唯一落盘口。中间缺的是两件事：

1. **一轮问几个**。P-C §九 允许一次最多问 3–4 个，但"哪些能并列、哪些有依赖"
   没有任何代码在管，于是上一版完全靠 agent 临场感觉 —— 这就是"第一轮抛 8 个问题"
   的机械成因。本文件把它变成规则：无默认值/阻塞项单独问，有默认值的并列批量问。
2. **模型抽取结果必须先过 `validate_value`**（P-C §四）。模型给的 JSON 不是真相，
   只有能通过 `c/slots/schema.validate_value` 的才算数；不合格就退回重抽，
   **不许手改结果**。

不改 `gap.py` 的优先级顺序
--------------------------------------------------------------------------
它的 priority（阻塞 > P-C 必问 > 其它未知 > 待确认）被 G6/G7 锁着，是共同口径。
本文件复制了一份 `_ordered()`，并用自检 P0 断言"两处对同一输入给出同一个首问"：
将来谁改了 `gap.py` 的顺序，P0 立刻变红，不会悄悄分叉。

用法
--------------------------------------------------------------------------
    python -m c.w4.session --case c/w4/cases/caseB.json --plan
    python -m c.w4.session --case c/w4/cases/caseB.json --build --package
    python -m c.w4.session --selftest
"""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

from c.slots import gap as G
from c.slots import schema as SCHEMA

C_ROOT = Path(__file__).resolve().parents[1]

#: 必须独占一轮的状态：没有值可兜底，且它的答案会改写后面所有问题的说法
#: （不知道标的/周期，"看到什么买"这句话就没法落到表达式上）
ALONE_STATES = (G.S_BLOCKED, G.S_UNKNOWN)


# ---------------------------------------------------------------------------
# 优先级顺序（与 gap.next_question 同口径，P0 断言锁死）
# ---------------------------------------------------------------------------

def _ordered(rep: G.GapReport) -> list[G.SlotStatus]:
    """按 gap.next_question 的优先级把槽位排成一条线。

    顺序：阻塞 → P-C 必问(entry/exit/timeframe)中的未知 → 其它未知 → 待确认。
    同一优先级内按 schema.SLOTS 顺序，保证"同一份输入永远同一串问题"。
    """
    def pick(state: str, keys: tuple | None = None) -> list[G.SlotStatus]:
        out = []
        for d in SCHEMA.SLOTS:
            s = rep.statuses[d.key]
            if s.state != state:
                continue
            if keys is not None and d.key not in keys:
                continue
            out.append(s)
        return out

    # 第三段必须排除 P-C 三项，否则 entry/exit 会被列两次
    # （gap.next_question 每次只取"第一个"，天然不会重复；本文件要排整条线，必须显式去重）
    rest_unknown = [s for s in pick(G.S_UNKNOWN) if s.key not in SCHEMA.P_C_MUST_ASK]
    return (pick(G.S_BLOCKED)
            + pick(G.S_UNKNOWN, SCHEMA.P_C_MUST_ASK)
            + rest_unknown
            + pick(G.S_CONFIRM))


def _units(rep: G.GapReport, merges: tuple[tuple[str, ...], ...] = ()) -> list[list[G.SlotStatus]]:
    """把槽位按"同源合并"打包成提问单元。

    为什么需要合并：`entry` 和 `exit` 在"双均线金叉买死叉卖"里指向**同一组参数**
    （快线 N 日、慢线 M 日）。拆成两轮问，用户会在第一轮答"5 和 20"，第二轮又被
    问一遍"死叉是哪两条" —— 这正是 P-C §九 禁止的"重复问已答过的"。
    合并后一轮只问一句"两条均线各多少日"，两个槽位同时落定。

    `merges` 必须由 case 文件显式声明（不许代码自己猜哪些槽位同源）：
    猜错了就是把两个不同参数硬绑在一起，属于替用户做决定。
    """
    order = _ordered(rep)
    gid = {k: i for i, g in enumerate(merges) for k in g}
    units: list[list[G.SlotStatus]] = []
    done: set[int] = set()
    for s in order:
        if s.key in gid:
            i = gid[s.key]
            if i in done:
                continue
            done.add(i)
            units.append([st for st in order if st.key in merges[i]])
        else:
            units.append([s])
    return units


def plan_rounds(rep: G.GapReport, *, cap: int = 3,
                merges: tuple[tuple[str, ...], ...] = ()) -> list[list[G.SlotStatus]]:
    """把要问的槽位切成轮次。每轮 ≤ cap 项（P-C §九：不许一次抛 4 个以上）。

    规则只有一条，但它解释了两种 case 的差别：
      · 阻塞 / 无默认值 → **一轮一项**（有依赖：标的和周期不定，"看到什么买"说不清）
      · 有默认值待确认 → **并列批量**（彼此独立，并列问不损失信息，省轮次）
      · case 声明的同源槽位 → 合并成一个提问单元，只占一次提问
    """
    if cap < 1:
        raise ValueError("cap 至少为 1")
    rounds: list[list[G.SlotStatus]] = []
    batch: list[G.SlotStatus] = []
    for u in _units(rep, merges):
        if any(s.state in ALONE_STATES for s in u):
            if batch:
                rounds.append(batch)
                batch = []
            rounds.append(u)
        else:
            batch.extend(u)
            if len(batch) >= cap:
                rounds.append(batch)
                batch = []
    if batch:
        rounds.append(batch)
    return rounds


def round_script(rep: G.GapReport, *, cap: int = 3,
                 merges: tuple[tuple[str, ...], ...] = ()) -> list[dict]:
    """给人看的提问脚本：每轮的问题、选项、为什么问。

    `n_questions` 数的是"要用户开口几次"，不是槽位个数：同源合并的两个槽位
    只算一次提问（否则会虚报轮次，把"2 轮"报成"3 轮"）。
    """
    out = []
    for i, batch in enumerate(plan_rounds(rep, cap=cap, merges=merges), 1):
        keys = [s.key for s in batch]
        merged = any(len([k for k in keys if k in g]) > 1 for g in merges)
        if merged:
            g = next(g for g in merges if len([k for k in keys if k in g]) > 1)
            items = [{
                "slot": "/".join(g),
                "state": batch[0].state,
                "merged": list(g),
                "question": "（同源合并）" + " 与 ".join(SCHEMA.SLOT_BY_KEY[k].label for k in g)
                            + "用的是同一组参数，一次问清",
                "why": "两者同源；拆开问等于把同一个参数问两遍",
                "options": [],
            }]
            for s in batch:
                if s.key not in g:
                    q = G.build_question(s)
                    items.append({"slot": q["slot"], "state": q["state"],
                                  "question": q["question"], "why": q["why"],
                                  "options": [o["label"] for o in q["options"]]})
        else:
            items = []
            for s in batch:
                q = G.build_question(s)
                items.append({"slot": q["slot"], "state": q["state"],
                              "question": q["question"], "why": q["why"],
                              "options": [o["label"] for o in q["options"]]})
        out.append({"round": i, "n_questions": len(items), "questions": items})
    return out


# ---------------------------------------------------------------------------
# 抽取结果的校验（P-C §四：模型输出必须过 schema，不许手改）
# ---------------------------------------------------------------------------

def load_case(path: Path) -> dict:
    """case 文件 = 模型对原始大白话的抽取结果 + 原始原话 + 同源声明。"""
    d = json.loads(path.read_text(encoding="utf-8"))
    if "raw" not in d or "slots" not in d:
        raise SystemExit(f"{path.name}: 缺 raw 或 slots")
    for g in d.get("merges") or []:
        for k in g:
            if k not in SCHEMA.SLOT_BY_KEY:
                raise SystemExit(f"{path.name}: merges 里出现未定义槽位 {k!r}")
    return d


def merges_of(case: dict) -> tuple[tuple[str, ...], ...]:
    return tuple(tuple(g) for g in (case.get("merges") or ()))


def to_slotvalues(case: dict) -> dict[str, SCHEMA.SlotValue]:
    """JSON → SlotValue。**不做任何修补**：值原样进 validate_value。"""
    out: dict[str, SCHEMA.SlotValue] = {}
    for k, v in (case.get("slots") or {}).items():
        if k not in SCHEMA.SLOT_BY_KEY:
            raise SystemExit(f"未定义槽位 {k!r}（8 个合法 key 见 c/slots/schema.py）")
        if isinstance(v, dict):
            out[k] = SCHEMA.SlotValue(k, v.get("value"), quote=v.get("quote", ""),
                                      assumed=bool(v.get("assumed")))
        else:
            out[k] = SCHEMA.SlotValue(k, v)
    return out


def validate_case(case: dict) -> list[str]:
    """逐槽位跑 validate_value。返回错误清单（空 = 全部可渲染）。"""
    errs: list[str] = []
    for k, v in (case.get("slots") or {}).items():
        if k not in SCHEMA.SLOT_BY_KEY:
            errs.append(f"未定义槽位 {k!r}")
            continue
        val = v.get("value") if isinstance(v, dict) else v
        if val is None:
            continue                      # 空值不是"错误"，是"缺口"，由 gap 报
        errs.extend(f"{k}: {e}" for e in SCHEMA.validate_value(k, val))
    return errs


def analyse(case: dict, *, round_no: int = 1, rounds_unquantifiable: int = 0) -> G.GapReport:
    return G.analyze(to_slotvalues(case), round_no=round_no,
                     rounds_unquantifiable=rounds_unquantifiable)


def to_config(case: dict, strategy_type: str) -> dict:
    """case → config.json。**只搬值**：缺的槽位不补，让 render 自己抛。"""
    slots = {}
    for k, v in (case.get("slots") or {}).items():
        if v is None:
            continue
        if isinstance(v, dict):
            val = v.get("value")
            if val is None:
                continue
            sv = {"value": val}
            if v.get("quote"):
                sv["quote"] = v["quote"]
            if v.get("assumed"):
                sv["assumed"] = True
            if v.get("why_default"):
                # 只有"值是我补的"才需要理由；写了就原样透传给 assumed.json
                sv["why_default"] = v["why_default"]
            slots[k] = sv
        else:
            slots[k] = {"value": v}
    return {"strategy_type": strategy_type, "slots": slots}


# ---------------------------------------------------------------------------
# 自检
# ---------------------------------------------------------------------------

def _selftest() -> list[tuple[str, bool, str]]:
    res: list[tuple[str, bool, str]] = []

    def check(name: str, cond: bool, detail: str = "") -> None:
        res.append((name, bool(cond), str(detail)))

    # P0 与 gap.py 同口径：同一输入，本文件的首问 == gap.next_question 的首问
    samples = [G.SAMPLE_PROSE, {}, {
        "universe": SCHEMA.SlotValue("universe", "510300.SH", quote="沪深300")},
        {"universe": SCHEMA.SlotValue("universe", "510300.SH", quote="沪深300"),
         "entry": SCHEMA.SlotValue("entry", "CROSS(MA(CLOSE,5),MA(CLOSE,20))", quote="金叉买"),
         "exit": SCHEMA.SlotValue("exit", "CLOSE<MA(CLOSE,20)", quote="跌破20日线卖"),
         "timeframe": SCHEMA.SlotValue("timeframe", "1d", quote="日线")}]
    same = []
    for smp in samples:
        rep = G.analyze(smp)
        mine = _ordered(rep)[0].key if _ordered(rep) else None
        theirs = (G.next_question(rep) or {}).get("slot")
        same.append(mine == theirs)
    check("P0 本模块的首问与 gap.next_question 完全一致（口径不分叉）",
          all(same), str(same))

    # P1 每轮不超过 cap（P-C §九：不许一次抛 4 个以上）
    rep = G.analyze(G.SAMPLE_PROSE)
    rounds = plan_rounds(rep, cap=3)
    check("P1 每轮 ≤3 问", all(len(r) <= 3 for r in rounds),
          str([len(r) for r in rounds]))

    # P2 无默认值/阻塞项必须独占一轮（有依赖，不能并列）
    check("P2 阻塞项独占一轮",
          any(len(r) == 1 and r[0].state == G.S_BLOCKED for r in rounds),
          str([[s.key for s in r] for r in rounds]))

    # P3 有默认值的待确认项可以并列（省轮次）
    rep3 = G.analyze({})          # 全空：3 未知 + 5 待确认
    r3 = plan_rounds(rep3, cap=3)
    check("P3 待确认项并列（全空 = 3 个单问轮 + 1 个三连问 + 1 个两连问）",
          [len(r) for r in r3] == [1, 1, 1, 3, 2], str([len(r) for r in r3]))
    check("P3b 8 个槽位一个不漏、一个不重",
          sorted(s.key for r in r3 for s in r) == sorted(SCHEMA.SLOT_BY_KEY),
          str(sorted(s.key for r in r3 for s in r)))

    # P4 总轮次不超过 MAX_ROUNDS 的上限才可能收敛
    check("P4 全空场景轮次 ≤ MAX_ROUNDS（能收尾）",
          len(r3) <= SCHEMA.MAX_ROUNDS, f"{len(r3)} vs {SCHEMA.MAX_ROUNDS}")

    # P5 抽取结果校验：不可计算的表达式必须被拒（不许手改通过）
    bad = {"raw": "跌了就卖", "slots": {
        "universe": {"value": "510300.SH", "quote": "沪深300"},
        "entry": {"value": "跌了就卖", "quote": "跌了就卖"}}}
    check("P5 描述性语言在抽取关卡就被拒",
          any("entry" in e for e in validate_case(bad)), str(validate_case(bad)))

    # P6 to_config 不补空缺（补了就等于替用户决定）
    cfg = to_config({"raw": "", "slots": {
        "universe": {"value": "510300.SH", "quote": "沪深300"},
        "timeframe": {"value": None, "quote": "日线"}}}, "ma_cross")
    check("P6 to_config 不补默认值（timeframe 空则不写进 config）",
          "timeframe" not in cfg["slots"] and "universe" in cfg["slots"],
          str(sorted(cfg["slots"])))

    # P7 quote 逐字保留（Q8 的唯一证据，不许改写）
    cfg2 = to_config({"raw": "", "slots": {
        "entry": {"value": "CROSS(MA(CLOSE,5),MA(CLOSE,20))", "quote": "5日线上穿20日线"}}},
        "ma_cross")
    check("P7 quote 原样进 config",
          cfg2["slots"]["entry"]["quote"] == "5日线上穿20日线")

    # P8 同源合并：entry/exit 共用一组均线参数时只占一次提问（禁止重复问已答过的）
    case_b = {"raw": "双均线金叉买死叉卖", "merges": [["entry", "exit"]], "slots": {
        "universe": {"value": "510300.SH", "quote": "沪深300ETF"},
        "timeframe": {"value": "1d", "quote": "日线"},
        "sizing": {"value": "full", "quote": "满仓"}}}
    repb = analyse(case_b)
    sc = round_script(repb, merges=merges_of(case_b))
    first = sc[0]["questions"][0]
    check("P8 同源槽位合并成一问（entry+exit 不拆两轮）",
          first.get("merged") == ["entry", "exit"] and first["slot"] == "entry/exit",
          str(first.get("merged")))
    check("P8b 合并后总轮次 ≤2（对应『只问 1–2 轮』）", len(sc) <= 2,
          str([rd["n_questions"] for rd in sc]))

    # P9 不许代码自己猜哪些槽位同源：case 不声明 merges 就按一项一轮走
    rep_no = analyse({k: v for k, v in case_b.items() if k != "merges"})
    check("P9 未声明 merges 时不合并（同源关系不许代码猜）",
          all("merged" not in q for rd in round_script(rep_no)
              for q in rd["questions"]))
    return res


def _main() -> int:
    ap = argparse.ArgumentParser(prog="python -m c.w4.session", description="W4 会话编排")
    ap.add_argument("--case", help="抽取结果 json")
    ap.add_argument("--strategy-type", default="ma_cross")
    ap.add_argument("--plan", action="store_true", help="只算缺口与提问脚本")
    ap.add_argument("--build", action="store_true", help="落盘（转交 c.build）")
    ap.add_argument("--package", action="store_true")
    ap.add_argument("--rank", default="draft", choices=["draft", "official"])
    ap.add_argument("--cap", type=int, default=3)
    ap.add_argument("--selftest", action="store_true")
    a = ap.parse_args()

    if a.selftest:
        rows = _selftest()
        for name, ok, det in rows:
            print(f"{'PASS' if ok else 'FAIL'} {name}" + (f"  | {det}" if not ok else ""))
        n = sum(1 for _, ok, _ in rows if ok)
        print(f"\n{n}/{len(rows)} PASS")
        return 0 if n == len(rows) else 1

    if not a.case:
        ap.print_help()
        return 2
    case = load_case(Path(a.case))
    print(f"用户原话：{case['raw']}")
    print(f"抽取校验：{'通过' if not validate_case(case) else validate_case(case)}")

    rep = analyse(case)
    print(f"缺口：{rep.summary()}")
    print(f"can_render={rep.can_render}  must_stop={rep.must_stop}")
    for rd in round_script(rep, cap=a.cap, merges=merges_of(case)):
        print(f"\n第 {rd['round']} 轮（{rd['n_questions']} 问）")
        for q in rd["questions"]:
            print(f"  · [{q['slot']}/{q['state']}] {q['question']}")
            print(f"    为什么问：{q['why']}")

    if a.build:
        from c.build import build as do_build
        cfg = to_config(case, a.strategy_type)
        rc, s = do_build(cfg, package=a.package, rank=a.rank)
        print(json.dumps(s, ensure_ascii=False, indent=2))
        return rc
    return 0


if __name__ == "__main__":
    sys.exit(_main())
