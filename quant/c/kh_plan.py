# coding: utf-8
"""用槽位值算出「这份策略该怎么跑」—— 三个槽位唯一能被验证的落地口。

问题背景（D55）
--------------------------------------------------------------------------
8 个槽位里，`universe` / `timeframe` / `costs` 三个**不进 strategy.py**：
标的与周期由 `.kh` 的 `stock_list` / `kline_period` 决定，成本由 `.kh` 的
`trade_cost` 决定。而 C 侧 `--package` 只 copy 五个文件，**不产 `.kh`**，
于是这三个槽位在包里没有任何落点：

  · 谁也不知道包里的 `costs` 有没有被用上（实测用 kh 样例成本跑，差 12.7 个点）
  · 谁也不知道包里的 `universe` 是不是真标的（填中文名也全绿）
  · `timeframe` 只在一行日志里出现过

`kh_plan.json` 就是补这个口子：把这三个槽位**翻译成可执行的回测参数**并随包落盘。
C12 据此断言"每个 .kh 槽位都在 kh_plan 里有对应键"，`run_kh_c --pkg` 据此
直接生成 `.kh` 复跑 —— 包从"看起来完整"变成"能自己跑起来"。

为什么不直接由 C 出完整 `.kh`
--------------------------------------------------------------------------
`.kh` 的字段形状归 B/D 侧（`b/translate/emit_kh.emit_config`）。C 侧再写一份
就等于第二套真源。所以这里只产出**参数**，不产出 `.kh` 文件本身；
生成 `.kh` 仍复用 B 侧函数（见 `c/w4/run_kh_c.make_kh_cfg`）。
"""
from __future__ import annotations

import hashlib
from pathlib import Path

from c.slots import schema as SCHEMA
from c.render import render as R
from c import strategy_registry as SR
from c.param_ref import COMMISSION_RATE, INIT_CAPITAL

#: 本文件所在包的根（quant/）。指纹按相对路径登记，换机器/换盘符仍可复算。
_QUANT = Path(__file__).resolve().parents[1]


class SourceDriftError(RuntimeError):
    """kh_plan 登记的真源指纹与现状不符 —— 读包方必须拒绝出包，不许降级放行。"""


def _sha256_file(p: Path) -> str:
    return hashlib.sha256(p.read_bytes()).hexdigest()


def source_digests(strategy_type: str | None = None) -> dict[str, str]:
    """kh_plan 里那些「手抄值」的真源指纹（内部编号）。

    为什么只登记这几个：`kh_plan.json` 把 config 的槽位、模板的 backtest 窗口、
    `param_ref` 的默认佣金/初始资金抄成了一份可执行参数。抄写本身不可避免
    （`.kh` 要的是这个形状），但抄完必须留下「抄自哪一版」，否则真源一改，
    包里那份就变成没人能发现的历史快照。

    登记口径：
      · `c/templates/registry.yaml` —— 决定 strategy_type → 骨架文件名
      · `c/templates/<骨架>.yaml`  —— `backtest` 段的真源
      · `c/param_ref.py`           —— `COMMISSION_RATE` / `INIT_CAPITAL` 的真源
    """
    srcs: dict[str, str] = {}
    tpl_dir = Path(R.TEMPLATES_DIR)
    reg = tpl_dir / "registry.yaml"
    if reg.exists():
        srcs["c/templates/registry.yaml"] = _sha256_file(reg)
    pr = _QUANT / "c" / "param_ref.py"
    if pr.exists():
        srcs["c/param_ref.py"] = _sha256_file(pr)
    if strategy_type:
        try:
            ent = R.load_registry().get(strategy_type) or {}
        except Exception:  # noqa: BLE001 —— 登记指纹不该因为 registry 坏了而抛，交给 from_slots 抛
            ent = {}
        sk = ent.get("skeleton")
        if sk:
            p = tpl_dir / f"{sk}.yaml"
            if p.exists():
                srcs[f"c/templates/{sk}.yaml"] = _sha256_file(p)
    return srcs


def verify_sources(plan: dict, *, strict: bool = True) -> dict[str, str]:
    """复算 kh_plan 登记的真源指纹，不一致即抛 SourceDriftError。

    `strict=True` 时「登记了但真源已不存在」也算漂移 —— 真源被删/改名同样让
    手抄副本失去出处，不能当作「文件还在就没事」。
    """
    got = plan.get("source_sha256")
    if not isinstance(got, dict) or not got:
        raise SourceDriftError(
            "kh_plan 缺 source_sha256 → 这份手抄副本没有出处，拒绝采信"
            "（重建：python scripts/backfill_kh_plan_sha.py --write）")
    drift: list[str] = []
    # 按登记的相对路径逐个复算。不要在这里重新调 source_digests()：那是「按当前
    # strategy_type 能找哪些源」，而登记里可能含骨架文件——用不带类型的调用去比，
    # 骨架就会被误判成「真源不存在」（第一版正是这么错的，B7 当场抓到）。
    for rel, old in sorted(got.items()):
        p = _QUANT / rel
        if not p.exists():
            drift.append(f"{rel} 真源不存在（登记 {str(old)[:12]}）" if strict
                         else f"{rel} 真源暂不可达（跳过）")
            continue
        cur = _sha256_file(p)
        if cur != old:
            drift.append(f"{rel} sha 变了：登记 {str(old)[:12]} ≠ 现在 {cur[:12]}")
    if drift:
        raise SourceDriftError("kh_plan 真源漂移：" + "；".join(drift))
    return {rel: _sha256_file(_QUANT / rel) for rel in got if (_QUANT / rel).exists()}

#: 槽位 → kh_plan 里的键。这张表是 C12 的判据，改它等于改契约。
SLOT_TO_PLAN = {
    "universe": "stock_list",
    "timeframe": "kline_period",
    "costs": "trade_cost",
}


def cost_from_slot(costs: dict, *, is_etf: bool = True) -> dict:
    """config 的 `costs` 槽位 → kh 的 `trade_cost` 段。

    三个映射都不是一个数量级的差别，逐个写清依据：
    - `commission_rate` 直传；`min_commission` 5 元（券商常见单笔下限，槽位里没有）
    - **ETF 免印花税**：A 股 ETF 不缴印花税，所以 0；沿用 kh 样例的 0.0005
      等于每笔多收 0.05%，来回 0.1%
    - `slippage_ticks` → kh 的 `type:"tick"` + `tick_count`（按最小变动价跳数）。
      **不要换算成比例**：比例法会随价格漂移，同一策略在不同价位算出不同成本
    """
    return {
        "min_commission": 5.0,
        "commission_rate": float(costs.get("commission_rate", COMMISSION_RATE)),
        "stamp_tax_rate": 0.0 if is_etf else 0.0005,
        "flow_fee": 0.0,
        "slippage": {"type": "tick", "tick_size": 0.01,
                     "tick_count": int(costs.get("slippage_ticks", 1)),
                     "ratio": 0.0},
    }


def is_etf_symbol(symbol: str) -> bool:
    """是不是场内 ETF/LOF（决定要不要收印花税）。按代码前缀判断，不看名字。"""
    code = str(symbol).split(".")[0]
    return any(code.startswith(p) for p in _ETF_PREFIX)


class KhWindowError(ValueError):
    """回测窗口越过训练/测试切分点（B-4：kh 默认窗口吃测试段）。"""


def cutover() -> tuple[str, str]:
    """切分点（YYYYMMDD）+ 出处说明。**唯一真源**：`data/_split.yaml`（经 d.data_root）。

    不许在这里写死日期：切分点一挪，写死的上限会静默放过越界窗口——
    这正是 内部编号 10 复发九次的原因（模板里的 20241231 从来没人对着切分点校过）。
    """
    from d import data_root as _dr
    src = _dr.cutover_source()
    return _dr.cutover_date().replace("-", ""), f"来源 {src.get('source')}"


def clamp_window(bt: dict) -> dict:
    """把 `backtest.end_time` 夹到切分点以内，并留下「被夹过」的痕迹。

    只截断、不改 start_time，也不改别的回测参数（截断窗口会改成绩，
    所以必须让 `window_clamped` 落盘，谁看成绩都能看到窗口被动过）。
    """
    cut, src = cutover()
    raw = str(bt.get("end_time") or cut).replace("-", "")
    if len(raw) != 8 or not raw.isdigit():
        raise KhWindowError(f"kh_plan.backtest.end_time 不是 YYYYMMDD：{bt.get('end_time')!r}")
    if raw > cut:
        return {"end_time": cut,
                "window_clamped": {"requested": raw, "applied": cut, "cutover_source": src}}
    return {"end_time": raw}


def validate_window(plan: dict) -> None:
    """出包/起跑前硬校验：end_time 越过切分点即抛（不是事后检查里报一句）。"""
    cut, src = cutover()
    end = str(((plan.get("backtest") or {}).get("end_time")) or "").replace("-", "")
    if not end:
        raise KhWindowError("kh_plan 缺 backtest.end_time，无法证明窗口在训练段内")
    if len(end) != 8 or not end.isdigit():
        raise KhWindowError(f"kh_plan.backtest.end_time 不是 YYYYMMDD：{end!r}")
    if end > cut:
        raise KhWindowError(
            f"B-4 窗口越界：kh_plan.end_time={end} > 切分点 {cut}（{src}）；"
            f"越界窗口会吃到测试段，拒绝出包/起跑")


def from_slots(cfg: dict) -> dict:
    """config → kh_plan。**槽位缺了就抛**，不替它猜默认值。"""
    slots = cfg.get("slots") or {}
    missing = [k for k in SLOT_TO_PLAN if k not in slots]
    if missing:
        raise KeyError(f"kh_plan 需要这些槽位但 config 里没有：{missing}")

    uni = slots["universe"].get("value") if isinstance(slots["universe"], dict) \
        else slots["universe"]
    tf = slots["timeframe"].get("value") if isinstance(slots["timeframe"], dict) \
        else slots["timeframe"]
    costs = slots["costs"].get("value") if isinstance(slots["costs"], dict) \
        else slots["costs"]

    bt = (R.load_template(cfg["strategy_type"]).get("backtest") or {})
    win = clamp_window(bt)
    # 池策略的 universe 是逗号分隔的多个标的；单标的择时就是一个元素。
    # 原来写死 [uni]，池策略会整串塞进 stock_list → kh 找不到 "510300.SH,510500.SH"。
    _uni_list = [x.strip() for x in str(uni).split(",") if x.strip()] or [uni]
    plan = {
        "stock_list": _uni_list,
        "kline_period": tf,
        "trade_cost": cost_from_slot(costs, is_etf=is_etf_symbol(uni)),
        "backtest": {
            "start_time": bt.get("start_time", "20200101"),
            "end_time": win["end_time"],
            "init_capital": float(bt.get("init_capital", INIT_CAPITAL)),
            "min_volume": int(bt.get("min_volume", 100)),
            "benchmark": bt.get("benchmark", "sh.000300"),
        },
        "from_slots": dict(SLOT_TO_PLAN),
    }
    # 内部编号：手抄值必须留出处。这里落证，读包时由 verify_sources() 复算比对。
    st = cfg.get("strategy_type")
    digests = source_digests(st)
    if not digests:
        raise KeyError(
            "kh_plan 无法登记 source_sha256：一个真源文件都没找到"
            f"（registry.yaml / param_ref.py 均缺失于 {_QUANT}）→ 拒绝产出无出处的参数")
    plan["source_sha256"] = digests
    if win.get("window_clamped"):
        plan["window_clamped"] = win["window_clamped"]
    return plan


#: 常见场内 ETF 的代码前缀（51/56/58 沪市，15/16 深市）。
#: 只用来决定"要不要收印花税"，收错方向只是保守（多收），不影响正确性判断。
_ETF_PREFIX = ("51", "56", "58", "15", "16", "159", "511", "512", "513", "515", "518")


# ---------------------------------------------------------------------------
# 自检
# ---------------------------------------------------------------------------

def _selftest() -> list[tuple[str, bool, str]]:
    res: list[tuple[str, bool, str]] = []

    def check(name: str, cond: bool, detail: str = "") -> None:
        res.append((name, bool(cond), str(detail)))

    # 内部编号：strategy_type 不再硬编码字面量（P03 判据 2），从策略注册表取默认策略。
    cfg = SR.default_cfg()
    p = from_slots(cfg)
    check("H1 三个 .kh 槽位都在 plan 里有对应键",
          all(k in p for k in SLOT_TO_PLAN.values()), str(sorted(p)))
    check("H2 stock_list 来自 universe", p["stock_list"] == ["510300.SH"])
    check("H3 kline_period 来自 timeframe", p["kline_period"] == "1d")
    check("H4 成本来自 costs 槽位（佣金万 2.5）",
          abs(p["trade_cost"]["commission_rate"] - COMMISSION_RATE) < 1e-12,
          str(p["trade_cost"]["commission_rate"]))
    check("H5 ETF 不收印花税", p["trade_cost"]["stamp_tax_rate"] == 0.0)
    check("H6 滑点按跳数而不是比例",
          p["trade_cost"]["slippage"]["type"] == "tick"
          and p["trade_cost"]["slippage"]["tick_count"] == 1,
          str(p["trade_cost"]["slippage"]))
    check("H7 回测区间来自模板而不是硬编码",
          p["backtest"]["start_time"] == "20200101", p["backtest"]["start_time"])

    bad = {"strategy_type": SR.default_key(), "slots": {"universe": {"value": "510300.SH"}}}
    try:
        from_slots(bad)
        check("H8 缺槽位必须抛（不许猜默认值）", False)
    except KeyError:
        check("H8 缺槽位必须抛（不许猜默认值）", True)

    # 非 ETF（个股）应带印花税，否则成本被低估
    stk = {"strategy_type": SR.default_key(), "slots": dict(cfg["slots"])}
    stk["slots"]["universe"] = {"value": "600519.SH", "quote": "贵州茅台"}
    check("H9 个股保留印花税（不能被 ETF 的口径套用）",
          from_slots(stk)["trade_cost"]["stamp_tax_rate"] > 0,
          str(from_slots(stk)["trade_cost"]["stamp_tax_rate"]))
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
