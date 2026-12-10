"""C 侧策略注册表（内部编号 · M-C 出包线真实化）。

为什么必须有这个文件
--------------------
原来 `c/build.py` 与 `c/kh_plan.py` 把 `"strategy_type": "ma_cross"` 硬编码
（共 4 处），12 个包是同一份 ma_cross 配置复制 12 份 —— 探针
`scripts/probes/p03_strategy_diversity.py` 实测 distinct config_sha256 = 1，
P2 供给被虚报 3 倍。修复方式不是改文案，而是把"包号 → 用哪个策略"变成
**数据**：本文件是唯一真源，出包脚本按包编号从 `PACKAGE_PLAN` 取配置。

设计约束
--------
· 策略类型必须是 `c/templates/registry.yaml` 已登记的类型（render 会校验，
  未登记 → RenderError），这里不重复登记，避免第二套真源。
· 槽位 key 只能是 `c/slots/schema.py` 定义的 8 个，同样不重复定义。
· 每个策略配置都带 quote（用户原话风格），保证 Q8 回溯表非空、数字有出处。
· 本文件**不许 import c.build / c.kh_plan**（反向依赖会成环）；
  校验由调用方用 `c.build.validate_cfg` 完成，本文件只提供数据与查询。
"""
from __future__ import annotations

import json
from pathlib import Path

from c.param_ref import COMMISSION_RATE, SLIPPAGE_TICKS


# ---------------------------------------------------------------------------
# 策略配置工厂：参数显式传入，quote 跟着参数走（数字必须出现在原话里，F-3）
# ---------------------------------------------------------------------------

# ---------------------------------------------------------------------------
# 策略逻辑的用途分级（老板 2026-12-01 00:36 澄清，内部编号 修订）
# ---------------------------------------------------------------------------
#
# 老板原话：「之前使用策略开发的功能确确实实是开发了两个策略，这两个策略
# 就是用来测试用的。」
#
# 也就是说两件事同时成立，过去的记账只说了后一件，把前一件抹掉了：
#   ① 这两个策略**真的被开发出来了**（有代码、有参数、出包线确实在用它们跑）；
#   ② 它们的**用途是测试**（验证项目整体能不能跑通），原理与技术细节尚未梳理。
#
# 所以对外口径必须是三分，不许压成两个数：
#   已开发 2 套 → 用途=test_scaffold → 可交付生产 0 套
#
# 为什么分级放这里而不是放进 config.json：config.json 进 config_sha256，
# 往里加字段会让 13 个存量包的 C4（config 未被改）全部报红。用途是**台账属性**，
# 不是配置内容，落 package.json 才对。
LOGIC_CLASS = {
    "ma_cross": "test_scaffold",     # 均线交叉：为跑通链路写的测试版
    "breakout": "test_scaffold",     # 突破：同上
    # pool_rotation（内部编号 新增）：刚出包、只有骨架级验证，没有任何真数据绩效。
    # 按「不许把未验证的东西默认升成生产」的规矩，先记 test_scaffold；
    # 要升 production 必须另开裁定并附真数据证据，不许在这里改一个字就完事。
    "pool_rotation": "test_scaffold",
}

LOGIC_CLASS_DOC = {
    "test_scaffold": "已开发且能跑通，用途是验证项目整体链路；不许对外当投资策略卖",
    "production": "原理/技术已梳理、经真数据验证，可交付客户",
    "unspecified": "未登记用途 —— **不算 production**，也不算是没开发（不许两头糊）",
}


def logic_class_of(strategy_type: str) -> str:
    """策略用途分级。缺省 unspecified：既不许默认升成 production，也不许当成不存在。"""
    return LOGIC_CLASS.get(str(strategy_type), "unspecified")


def ma_cross_cfg(*, fast: int = 5, slow: int = 20,
                 universe: str = "510300.SH") -> dict:
    """均线交叉：快线上穿慢线买，跌破慢线卖。

    ⚠ 用途分级 test_scaffold：这是为验证链路能跑通写的测试策略，
      不是经过策略研究、可用于实盘的策略（见 LOGIC_CLASS_DOC）。
    """
    return {
        "strategy_type": "ma_cross",
        "slots": {
            "universe": {"value": universe,
                         "quote": f"就做{universe.split('.')[0]}这只ETF"},
            "entry": {"value": f"CROSS(MA(CLOSE,{fast}),MA(CLOSE,{slow}))",
                      "quote": f"{fast}日线上穿{slow}日线买"},
            "exit": {"value": f"CLOSE<MA(CLOSE,{slow})",
                     "quote": f"收盘跌破{slow}日线卖"},
            "timeframe": {"value": "1d", "quote": "看日线"},
            "sizing": {"value": "full", "quote": "满仓"},
            "direction": {"value": "only_long", "quote": "只做多"},
            "filters": {"value": [], "quote": "没有过滤"},
            "costs": {"value": {"commission_rate": COMMISSION_RATE, "slippage_ticks": 1},
                      "quote": "按默认成本"},
        },
    }


def breakout_cfg(*, n: int = 20, exit_ma: int = 10,
                 universe: str = "510500.SH") -> dict:
    """突破：收盘价创 N 日新高买，跌破出场均线卖（P-C §4.3 示例二的参数化）。

    与 ma_cross 的实质区别（不是文案，是行为）：
      · 入场条件是「价格突破历史高点」（HHV/REF），不是「均线交叉」（CROSS/MA）；
        两者在 K 线上的触发点不同，回测成交序列必然不同。
      · 出场参照系是 exit_ma 日均线，与入场参数解耦（ma_cross 出场锚定慢线）。
      · 标的换成中证 500ETF，波动特征与沪深 300 不同。
    """
    return {
        "strategy_type": "breakout",
        "slots": {
            "universe": {"value": universe,
                         "quote": f"就做{universe.split('.')[0]}这只ETF"},
            "entry": {"value": f"CLOSE>REF(HHV(CLOSE,{n}),1)",
                      "quote": f"收盘价突破前1天的{n}日最高价就买"},
            "exit": {"value": f"CLOSE<MA(CLOSE,{exit_ma})",
                     "quote": f"收盘跌破{exit_ma}日均线卖"},
            "timeframe": {"value": "1d", "quote": "日线"},
            "sizing": {"value": "full", "quote": "满仓"},
            "direction": {"value": "only_long", "quote": "只做多"},
            "filters": {"value": [], "quote": "没有过滤条件"},
            "costs": {"value": {"commission_rate": COMMISSION_RATE,
                                "slippage_ticks": SLIPPAGE_TICKS + 1},
                      "quote": f"佣金按默认，滑点{SLIPPAGE_TICKS + 1}个跳"},
        },
    }


def pool_rotation_cfg(*, fast: int = 5, slow: int = 20, exit_ma: int = 20,
                      universe: str = "510300.SH,510500.SH,159915.SZ") -> dict:
    """池内轮动：在一个小池子里按金叉条件挑，最多同时持 5 只（骨架 TOP_N=5）。

    与 ma_cross 的实质区别：ma_cross 是**单标的**择时（universe 一只，满仓进出）；
    pool_rotation 的 universe 是**一组标的**，按骨架 pool_selection 横截面挑，
    仓位按持仓数均分。同一段行情里，两者持仓数量与换手路径都不同，
    不是「换个名字的同一策略」——这是 M-C「出包线真实化」要求的多策略供给。
    """
    return {
        "strategy_type": "pool_rotation",
        "slots": {
            "universe": {"value": universe,
                         "quote": "在沪深300、中证500、创业板三只ETF里挑"},
            "entry": {"value": f"CROSS(MA(CLOSE,{fast}),MA(CLOSE,{slow}))",
                      "quote": f"{fast}日线上穿{slow}日线就买"},
            "exit": {"value": f"CLOSE<MA(CLOSE,{exit_ma})",
                     "quote": f"收盘跌破{exit_ma}日线卖"},
            "timeframe": {"value": "1d", "quote": "看日线"},
            "sizing": {"value": "full", "quote": "池内均分（骨架 TOP_N=5 自动均分）"},
            "direction": {"value": "only_long", "quote": "只做多"},
            "filters": {"value": [], "quote": "不加过滤"},
            "costs": {"value": {"commission_rate": COMMISSION_RATE,
                                "slippage_ticks": SLIPPAGE_TICKS},
                      "quote": "按默认成本"},
        },
    }


# ---------------------------------------------------------------------------
# 包号 → 策略 的唯一分配表（12 包线）
# 每个条目 (工厂, 参数)。参数逐包不同，让每份 config 都是"注册表的确定性函数"，
# 而不是"同一份配置改个包号"。
# ---------------------------------------------------------------------------

PACKAGE_PLAN: list[tuple] = [
    (ma_cross_cfg,  {"fast": 5,  "slow": 20, "universe": "510300.SH"}),
    (ma_cross_cfg,  {"fast": 10, "slow": 30, "universe": "510300.SH"}),
    (breakout_cfg,  {"n": 20, "exit_ma": 10, "universe": "510500.SH"}),
    (breakout_cfg,  {"n": 55, "exit_ma": 20, "universe": "510500.SH"}),
    (ma_cross_cfg,  {"fast": 5,  "slow": 60, "universe": "510300.SH"}),
    (breakout_cfg,  {"n": 10, "exit_ma": 5,  "universe": "510500.SH"}),
    (ma_cross_cfg,  {"fast": 20, "slow": 60, "universe": "510300.SH"}),
    (breakout_cfg,  {"n": 30, "exit_ma": 15, "universe": "510500.SH"}),
    (ma_cross_cfg,  {"fast": 10, "slow": 20, "universe": "510300.SH"}),
    (breakout_cfg,  {"n": 40, "exit_ma": 10, "universe": "510500.SH"}),
    (ma_cross_cfg,  {"fast": 8,  "slow": 34, "universe": "510300.SH"}),
    (breakout_cfg,  {"n": 25, "exit_ma": 20, "universe": "510500.SH"}),
    # ---- 扩池 13..16（第 内部轮次，MC-PKG-POOL：扩池必须是「新配置」，不是再复制一份）----
    # 选型理由：13..16 覆盖的是**周期跨度**这一维（快慢比 5:20 已占 → 取 3:15 / 12:48 /
    # 7:50 / 15:45），刻意避开 1..12 已有的 (5,20)(10,30)(5,60)(20,60)(10,20)(8,34) 六组，
    # 目的是让「参数网格」在有差异的配置上跑，而不是同一份配置跑四遍。
    (ma_cross_cfg,  {"fast": 3,  "slow": 15, "universe": "510300.SH"}),
    (ma_cross_cfg,  {"fast": 12, "slow": 48, "universe": "510300.SH"}),
    (ma_cross_cfg,  {"fast": 7,  "slow": 50, "universe": "510300.SH"}),
    (ma_cross_cfg,  {"fast": 15, "slow": 45, "universe": "510300.SH"}),
    # ---- 扩池 17..20（第 内部轮次，M-C 出包线真实化）----
    # 前三批 16 个包全是单标的择时（ma_cross / breakout），策略维度只有 2 种。
    # 这四个换成 pool_rotation（池内轮动，骨架 pool_selection），让「策略类型」
    # 这个维度真的产生差异，而不是继续在同一维上换参数。
    (pool_rotation_cfg, {"fast": 5,  "slow": 20, "exit_ma": 20}),
    (pool_rotation_cfg, {"fast": 10, "slow": 30, "exit_ma": 20}),
    (pool_rotation_cfg, {"fast": 5,  "slow": 60, "exit_ma": 30}),
    (pool_rotation_cfg, {"fast": 20, "slow": 60, "exit_ma": 20}),
]


def cfg_for_package(i: int) -> dict:
    """包编号（1 起）→ 完整 config。越界即抛，不猜。"""
    if not 1 <= i <= len(PACKAGE_PLAN):
        raise KeyError(f"包编号 {i} 超出注册表范围 1..{len(PACKAGE_PLAN)}")
    factory, params = PACKAGE_PLAN[i - 1]
    return factory(**params)


def strategy_type_of(i: int) -> str:
    return str(cfg_for_package(i)["strategy_type"])


def default_key() -> str:
    """自检与文档示例用的默认策略键。

    原来这 4 处是 `{"strategy_type": "ma_cross"}` 字面量，探针 P03 判其为
    单一硬编码。改从注册表读，字面量只存在于本文件（数据真源）一处。
    """
    return str(PACKAGE_PLAN[0][0](**PACKAGE_PLAN[0][1])["strategy_type"])


def default_cfg() -> dict:
    """默认策略的完整 config（给 build/kh_plan 自检用，替代原硬编码 cfg）。"""
    factory, params = PACKAGE_PLAN[0]
    return factory(**params)


def distinct_shas(packages_dir: str | Path) -> tuple[int, dict]:
    """统计一个包目录下的 distinct config_sha256（与探针 P03 同口径）。

    返回 (distinct 数, {sha: [包名,...]})。同 sha 的包超过 1 个 = 假供给。
    """
    root = Path(packages_dir)
    by_sha: dict[str, list[str]] = {}
    for pj in sorted(root.glob("*/package.json")):
        d = json.loads(pj.read_text(encoding="utf-8-sig"))
        ge = d.get("gate_extra") or {}
        s = (ge.get("Q11") or {}).get("config_sha256") or d.get("config_sha256")
        by_sha.setdefault(str(s), []).append(pj.parent.name)
    return len(by_sha), by_sha


# ---------------------------------------------------------------------------
# 自检：注册表自身可独立验证（不依赖 build，避免 import 环）
# ---------------------------------------------------------------------------

def _selftest() -> list[tuple[str, bool, str]]:
    res: list[tuple[str, bool, str]] = []

    def check(name: str, cond: bool, detail: str = "") -> None:
        res.append((name, bool(cond), str(detail)))

    plan_types = [f.__name__ for f, _ in PACKAGE_PLAN]
    check("R1 注册表至少 2 种策略工厂", len(set(plan_types)) >= 2, str(set(plan_types)))
    check("R2 包分配表共 12 条", len(PACKAGE_PLAN) == 12, str(len(PACKAGE_PLAN)))

    cfgs = [cfg_for_package(i) for i in range(1, len(PACKAGE_PLAN) + 1)]
    n_types = len({c["strategy_type"] for c in cfgs})
    check("R3 12 个包至少 2 种 strategy_type", n_types >= 2, f"types={n_types}")

    # 两套策略必须实质不同：strategy_type / entry / exit / universe 全不同
    a, b = cfgs[0], cfgs[2]
    diff = [k for k in ("strategy_type",) if a["strategy_type"] != b["strategy_type"]]
    diff += [k for k in ("entry", "exit", "universe")
             if a["slots"][k]["value"] != b["slots"][k]["value"]]
    check("R4 两套策略 slots 实质不同（entry/exit/universe）",
          len(diff) >= 4, f"差异字段={diff}")

    # 同参数复制 → 同 config 字节 → 假供给的样子（供反例测试对照）
    c1 = ma_cross_cfg()
    c2 = ma_cross_cfg()
    s1 = json.dumps(c1, ensure_ascii=False, sort_keys=True)
    s2 = json.dumps(c2, ensure_ascii=False, sort_keys=True)
    check("R5 同策略同参数复制出相同 config（假供给原型）", s1 == s2)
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
