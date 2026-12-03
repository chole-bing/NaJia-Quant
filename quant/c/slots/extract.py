# coding: utf-8
"""槽位抽取：模型输出 → 校验 → 不合格重抽。**模型是插件，不是权威。**

P-C §四 说这是"唯一没做的代码"，理由是"把'跌了就卖'翻译成 `CLOSE<MA(CLOSE,20)`
是语言理解，不是规则匹配"。这句话对了一半：**翻译**是模型的事，
但"翻出来的东西合不合格"必须由代码判。所以本模块做三件事：

1. **接口**：`provider(raw, feedback) -> dict`。模型怎么调进来由调用方决定
   （CLI、HTTP、本地模型都行），本模块不绑任何一家。
2. **校验**：每个槽位过 `schema.validate_value`；不合格就把错误清单当
   `feedback` 回给模型重抽，**最多 2 次**（P-C 的重试上限）。
3. **反伪造**：`quote` 必须逐字出现在 `evidence`（原话 + 用户历轮回答）里。
   这一条是 D55 新增的：模型最容易犯的错不是翻错，而是**编一句听起来像用户说的话**，
   而 Q8 只问"有没有 quote"，编的也能过。

不许手改抽取结果
--------------------------------------------------------------------------
`extract()` 返回的就是 provider 给的原始结构，本模块只做**判**，不做**补**。
想让它通过而放宽校验，等于把 P-C §四 拦的东西放回来。
"""
from __future__ import annotations

import json
from dataclasses import dataclass, field
from pathlib import Path

from c.slots import schema as SCHEMA
from c.param_ref import COMMISSION_RATE

MAX_ATTEMPTS = 2


class ExtractionError(RuntimeError):
    """连续 MAX_ATTEMPTS 次仍抽不出可用的槽位。调用方应停下 RAISE。"""


@dataclass
class Attempt:
    n: int
    slots: dict
    errors: list[str] = field(default_factory=list)

    @property
    def ok(self) -> bool:
        return not self.errors


# ---------------------------------------------------------------------------
# 归一化与校验
# ---------------------------------------------------------------------------

def normalise(out) -> dict:
    """把 provider 的返回值归一成 `{slot: {value, quote?, assumed?, why_default?}}`。

    接受三种形态：dict / JSON 字符串 / `{"slots": {...}}` 包一层。
    **不做语义修补**：未知槽位、缺 value 都原样留下，交给校验去报。
    """
    if isinstance(out, str):
        out = json.loads(out)
    if not isinstance(out, dict):
        raise ExtractionError(f"provider 应返回 dict，收到 {type(out).__name__}")
    if "slots" in out:
        out = out["slots"]
    if not isinstance(out, dict):
        raise ExtractionError("provider 返回的 slots 不是 dict")

    norm: dict[str, dict] = {}
    for k, v in out.items():
        if isinstance(v, dict):
            norm[k] = dict(v)
        else:
            norm[k] = {"value": v}
    return norm


def validate_slots(slots: dict) -> list[str]:
    """逐槽位过 schema。返回错误清单（空 = 可渲染）。"""
    errs: list[str] = []
    for k, v in slots.items():
        d = SCHEMA.SLOT_BY_KEY.get(k)
        if d is None:
            errs.append(f"未定义槽位 {k!r}（8 个合法 key 见 schema）—— 不许为塞想法新增槽位")
            continue
        if "value" not in v:
            errs.append(f"{k} 缺 value")
            continue
        errs.extend(f"{k}: {e}" for e in SCHEMA.validate_value(k, v["value"]))
    return errs


def evidence_of(case: dict) -> str:
    """证据文本 = 原始原话 + 用户历轮回答（都是逐字的）。

    为什么要拼回答：第 2 轮才问出来的"只做多""加趋势过滤"不在第一句原话里，
    但它们确实是用户说的。只拿 raw 当证据会把真话判成伪造。
    """
    parts = [str(case.get("raw", ""))]
    for a in case.get("answers") or []:
        parts.append(str(a.get("answer", "")))
    return "\n".join(p for p in parts if p)


def _squash(s: str) -> str:
    """去掉所有空白再比：用户说"跌破 20 日线"，模型记成"跌破20日线"不算编造。"""
    return "".join(str(s).split())


def quote_errors(slots: dict, evidence: str) -> list[str]:
    """quote 必须是证据里逐字出现过的片段。

    这是"编一句像用户说的话"的机械判据：编的话不可能恰好是原话的子串。
    容忍空白差异（`_squash`），不容忍改字、换词、加语气。
    """
    ev = _squash(evidence)
    errs: list[str] = []
    for k, v in slots.items():
        q = (v.get("quote") or "").strip() if isinstance(v, dict) else ""
        if not q:
            continue
        if _squash(q) not in ev:
            errs.append(f"{k}.quote={q!r} 在用户原话/回答里找不到 —— "
                        f"这不像用户说的，不许编")
    return errs


# ---------------------------------------------------------------------------
# 抽取主循环
# ---------------------------------------------------------------------------

class StaticProvider:
    """从 JSON 文件读答案的 provider。**给测试与离线跑用，不代表"抽取"**。

    它的存在让整条链在没有模型时也能跑通并复算 ——
    换执行方时，至少"校验这一层"是可验证的。
    """

    def __init__(self, path: Path | str):
        self.path = Path(path)
        self.calls: list[str] = []

    def __call__(self, raw: str, feedback: list[str]) -> dict:
        self.calls.append(" | ".join(feedback))
        return json.loads(self.path.read_text(encoding="utf-8"))


def extract(raw: str, provider, *, evidence: str | None = None,
            max_attempts: int = MAX_ATTEMPTS,
            strict: bool = True) -> tuple[dict, list[Attempt]]:
    """抽 → 校验 → （不合格）带着错误清单重抽。最多 `max_attempts` 次。

    `feedback` 会原样传给 provider：让它知道上一版**具体错在哪**，
    而不是简单重来一遍（盲目重试只会得到另一个错法）。

    `strict` 的两档不是偷懒，是两种失败性质不同：
      · **编造 quote** —— 伪造证据。无论 strict 与否都抛。这类错不能"退回重问"，
        因为它意味着模型在替用户说话，问也问不回来。
      · **值不可计算**（"跌了就卖"）—— 用户确实说了这句，只是说不到可执行。
        这时该做的是**把它报成阻塞、去问用户**，而不是让整条链崩掉。
        所以 strict=False 时把它交回编排层（`GapReport` 会判成"阻塞"）。
    """
    ev = evidence if evidence is not None else raw
    attempts: list[Attempt] = []
    feedback: list[str] = []

    for i in range(1, max_attempts + 1):
        out = provider(raw, feedback)
        slots = normalise(out)
        q_errs = quote_errors(slots, ev)
        if q_errs:
            # 伪造证据：一次都不重试，直接抛（重试只会让它换个说法编）
            raise ExtractionError(
                f"抽取结果被判定为伪造原话：{q_errs}。按 P-C §四 停下 RAISE，"
                f"不许重抽、不许手改——这类错说明模型在替用户说话")
        v_errs = validate_slots(slots)
        errs = v_errs
        attempts.append(Attempt(i, slots, errs))
        if not errs:
            return slots, attempts
        if not strict:
            return slots, attempts          # 交回编排层，由 gap 判阻塞并提问
        feedback = errs

    last = attempts[-1]
    raise ExtractionError(
        f"连续 {max_attempts} 次都没抽出可用槽位，最后一次的错误：{last.errors}。"
        f"按 P-C §四 停下 RAISE，不许为了让校验通过而放宽它")


# ---------------------------------------------------------------------------
# 自检
# ---------------------------------------------------------------------------

_GOOD = {
    "universe": {"value": "510300.SH", "quote": "沪深300ETF"},
    "entry": {"value": "CROSS(MA(CLOSE,5),MA(CLOSE,20))", "quote": "双均线金叉买死叉卖",
              "assumed": True, "why_default": "天数未指定"},
    "exit": {"value": "CROSS(MA(CLOSE,20),MA(CLOSE,5))", "quote": "双均线金叉买死叉卖",
             "assumed": True, "why_default": "天数未指定"},
    "timeframe": {"value": "1d", "quote": "日线"},
    "sizing": {"value": "full", "quote": "满仓"},
    "direction": {"value": "only_long", "quote": "只做多"},
    "filters": {"value": [], "quote": ""},
    "costs": {"value": {"commission_rate": COMMISSION_RATE, "slippage_ticks": 1},
              "quote": "按默认成本"},
}
_RAW = "双均线金叉买死叉卖，沪深300ETF，满仓，日线"


def _selftest() -> list[tuple[str, bool, str]]:
    res: list[tuple[str, bool, str]] = []

    def check(name: str, cond: bool, detail: str = "") -> None:
        res.append((name, bool(cond), str(detail)))

    # E1 一次就好：provider 只该被调一次
    class Once:
        n = 0

        def __call__(self, raw, feedback):
            Once.n += 1
            return _GOOD
    slots, att = extract(_RAW, Once(), evidence=_RAW + "\n只做多\n加趋势过滤\n按默认成本")
    check("E1 一次成功时只调模型一次", Once.n == 1 and len(att) == 1, str(Once.n))

    # E2 编 quote：原话里没有这句 → 必须在抽取阶段就被拒
    invented = json.loads(json.dumps(_GOOD))
    invented["entry"]["quote"] = "用户说双均线金叉就买入"
    errs = quote_errors(invented, _RAW)
    check("E2 编一句'像用户说的话'被拒（quote 必须是原话子串）",
          any("entry.quote" in e for e in errs), str(errs))

    # E3 空白差异不算编造
    check("E3 只差空白不算编造",
          quote_errors({"entry": {"value": "CLOSE>0", "quote": "跌破 20 日线"}},
                       "跌破20日线就卖") == [])

    # E4 描述性语言在抽取关卡就被拒
    bad = json.loads(json.dumps(_GOOD))
    bad["exit"] = {"value": "跌了就卖", "quote": "跌了就卖"}
    check("E4 不可计算的表达式在抽取关卡被拒",
          any("exit" in e for e in validate_slots(bad)))

    # E5 不合格 → 带 feedback 重抽；第二次好就收
    class Retry:
        n = 0
        seen: list[list[str]] = []

        def __call__(self, raw, feedback):
            Retry.n += 1
            Retry.seen.append(list(feedback))
            if Retry.n == 1:
                return bad
            return _GOOD
    # 证据里必须包含"跌了就卖"：否则会被判成伪造原话（那是另一类错）
    _EVID = _RAW + "\n跌了就卖\n只做多\n加趋势过滤\n按默认成本"
    slots2, att2 = extract(_RAW, Retry(), evidence=_EVID)
    check("E5 第一次不合格会带着错误清单重抽", len(att2) == 2 and att2[0].errors)
    check("E5b feedback 里写着具体错在哪（不是空手重来）",
          any("exit" in e for e in Retry.seen[1]), str(Retry.seen[1]))

    # E6 两次都错 → 抛，不许"凑合着过"
    class Always:
        def __call__(self, raw, feedback):
            return bad
    try:
        extract(_RAW, Always(), evidence=_EVID, max_attempts=2)
        check("E6 连续两次不合格必须抛 ExtractionError", False)
    except ExtractionError:
        check("E6 连续两次不合格必须抛 ExtractionError", True)

    # E7 重试上限是 2（P-C），不是无限
    check("E7 重试上限 = 2", MAX_ATTEMPTS == 2)

    # E8 不许新增槽位来"塞进一个想法"
    check("E8 未知槽位被拒",
          any("未定义槽位" in e for e in validate_slots({"leverage": {"value": 2}})))

    # E9 StaticProvider 能跑通（离线复算用）
    import tempfile
    tmp = Path(tempfile.mkdtemp()) / "c.json"
    tmp.write_text(json.dumps(_GOOD, ensure_ascii=False), encoding="utf-8")
    sp = StaticProvider(tmp)
    s3, a3 = extract(_RAW, sp, evidence=_RAW + "\n只做多\n加趋势过滤\n按默认成本")
    check("E9 StaticProvider 离线跑通整条链", len(a3) == 1 and sp.calls == [""],
          str(sp.calls))
    import shutil
    shutil.rmtree(tmp.parent, ignore_errors=True)

    # E10 两档失败性质不同：说不清 → 交回编排层问；伪造原话 → 一律抛
    slots_b, att_b = extract(_RAW, Always(), evidence=_EVID, strict=False)
    check("E10 只是'说不清'时交回编排层（不当场崩）",
          att_b[-1].errors and "跌了就卖" in json.dumps(slots_b, ensure_ascii=False))
    forged = json.loads(json.dumps(_GOOD))
    forged["entry"]["quote"] = "用户说双均线金叉就买入"
    try:
        extract(_RAW, lambda raw, fb: forged, evidence=_RAW, strict=False)
        check("E10b 伪造原话即使 strict=False 也必须抛", False)
    except ExtractionError:
        check("E10b 伪造原话即使 strict=False 也必须抛", True)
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
