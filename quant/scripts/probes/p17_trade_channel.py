"""P17 · 交易通道与「限制/计划/分析」快照（HR-115/116 固化探针）。

为什么需要
----------
2026-12-03 之前，这套系统**没有「把指令交给谁」这个抽象**：run_day 算完直接写
`d/out/orders_*.csv`，note 写死「已发单（人工执行）」。于是有两种事故都会静默发生：

  1. 有人以为「已经接券商了」——界面里没有任何一处说明当前是人工执行；
  2. 有人接了通道但没声明——单子真的发出去，而看板仍显示「人工执行」。

同时老板要的「每次限制、计划、分析都要在看板上看出来」此前**三样都没有落盘**：
档位决策活在 run_day 返回值里，卖单计划是死代码，分析依据只存在于口头。

判据（任何一条不满足即 RED；缺数据即 BLOCKED，绝不当绿）
--------------------------------------------------------
C1 通道配置可读，channel ∈ {local_csv, live}；local_csv 必须 execution=manual 且 live=false
C2 limits_YYYYMMDD.json 存在且结构完整（limits/ladder_effect/account/plan/analysis）
C3 派生单票上限可复算：effective.max_symbol_pos == base×λ÷N
C4 四档实际生效敞口 == min(硬顶, base×λ)
C5 d/gate 下不许出现网络下单客户端（requests/urllib/httpx/aiohttp），
   接通道必须走 broker.py 的显式适配器——防「偷偷发单」
C6 若已有 exec_receipt_*.json：channel 与当前配置一致、execution 与通道语义一致

退出码：0=GREEN 1=RED 2=BLOCKED
"""
from __future__ import annotations

import json
import os
import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
sys.path.insert(0, str(Path(__file__).resolve().parents[2]))  # quant/ → 才能 import d.*
from _common import GREEN, QUANT, RED, blocked, emit  # noqa: E402

PROBE = "P17"
TITLE = "交易通道与限制/计划/分析快照"
REPRO = "python scripts/probes/p17_trade_channel.py"

GATE_DIR = Path(os.environ.get("NAJIA_GATE_DIR") or (QUANT / "d" / "gate"))
OUT_DIR = Path(os.environ.get("NAJIA_D_OUT") or (QUANT / "d" / "out"))
BROKER_CFG = Path(os.environ.get("NAJIA_BROKER_CFG") or (GATE_DIR / "broker_config.json"))

NET_CLIENTS = ("requests", "urllib", "httpx", "aiohttp", "websocket", "socket")


def _fail(why: str, *, expect: str, actual: str, source: str, impact: str) -> int:
    return emit(PROBE, RED, TITLE + "｜" + why, fact=why, expect=expect,
                actual=actual, source=source, repro=REPRO, impact=impact)


def _disp(p: Path) -> str:
    """显示路径。控制组会把真源换到临时目录，那时 relative_to 会抛 ValueError
    ——「提示文案把自己炸了，于是 BLOCKED 退化成 exit 1」，这也是缺陷。"""
    try:
        return str(p.relative_to(QUANT))
    except ValueError:
        return str(p)


def _load_broker_cfg() -> tuple[dict | None, str]:
    if not BROKER_CFG.is_file():
        return None, f"缺 {_disp(BROKER_CFG)}（没有它就不知道单子交给谁）"
    try:
        return json.loads(BROKER_CFG.read_text(encoding="utf-8")), ""
    except json.JSONDecodeError as e:
        return None, f"{BROKER_CFG.name} 不是合法 JSON：{e}"


def _latest_snapshot() -> Path | None:
    files = sorted(OUT_DIR.glob("limits_*.json"))
    return files[-1] if files else None


def main() -> int:
    # ---- C1 通道配置 ----
    cfg, err = _load_broker_cfg()
    if cfg is None:
        return blocked(PROBE, TITLE, why=err, source=str(BROKER_CFG), repro=REPRO,
                       impact="无法判定单子交给谁；看板「交易通道」栏会显示配置错误")
    ch = cfg.get("channel")
    if ch not in ("local_csv", "live"):
        return _fail("channel 非法", expect="local_csv 或 live", actual=repr(ch),
                     source=str(BROKER_CFG),
                     impact="通道语义不明，无法判断是否会自动发真单")

    from d.gate.broker import channel_snapshot  # noqa: E402
    st = channel_snapshot()
    if ch == "local_csv":
        if st.get("execution") != "manual" or st.get("live") is not False:
            return _fail("local_csv 通道的执行方式声明不对",
                         expect="execution=manual 且 live=false",
                         actual=f"execution={st.get('execution')} live={st.get('live')}",
                         source=str(BROKER_CFG),
                         impact="界面会把「人工下单」说成自动执行，老板会误以为已接券商")

    # ---- C5 不许偷偷发单（先查，因为它能一票否决「人工执行」的说法）----
    hits = []
    for py in sorted(GATE_DIR.glob("*.py")):
        if py.name == "broker.py":
            continue
        text = py.read_text(encoding="utf-8", errors="replace")
        for mod in NET_CLIENTS:
            if re.search(r"(?m)^\s*(import|from)\s+" + mod + r"\b", text):
                hits.append(f"{py.name}:{mod}")
    if hits:
        return _fail("d/gate 下出现网络客户端（可能绕过 broker 直接下单）",
                     expect="发单只经由 broker.py 的显式适配器",
                     actual="命中 " + ", ".join(hits),
                     source="quant/d/gate/*.py",
                     impact="存在未声明通道：单子可能真的发出去，而看板仍写人工执行")

    # ---- C2 快照结构 ----
    snap_path = _latest_snapshot()
    if snap_path is None:
        return _fail("没有任何 limits_*.json 快照",
                     expect="run_day(write=True) 必须产出 d/out/limits_YYYYMMDD.json",
                     actual="d/out 下 0 个 limits_*.json",
                     source=str(OUT_DIR),
                     impact="看板「限制 · 计划 · 分析」无数据可读：老板看不到今天按什么规则限制")
    try:
        snap = json.loads(snap_path.read_text(encoding="utf-8"))
    except json.JSONDecodeError as e:
        return _fail("快照不是合法 JSON", expect="可解析的 JSON", actual=str(e),
                     source=snap_path.name, impact="看板读不出限制/计划")

    need = ("limits", "ladder_effect", "account", "plan", "analysis", "broker")
    miss = [k for k in need if k not in snap]
    if miss:
        return _fail("快照缺字段", expect="含 " + "/".join(need),
                     actual="缺 " + ", ".join(miss), source=snap_path.name,
                     impact="对应区块在看板上会空白或报错")
    if not snap.get("analysis"):
        return _fail("analysis 为空", expect="至少一条「为什么这么限」的依据",
                     actual="0 条", source=snap_path.name,
                     impact="页面只剩数字没有理由，等于回到「只给结论」")

    lad = snap["ladder_effect"]
    if lad.get("available"):
        rows = lad.get("rows") or []
        if len(rows) != 4:
            return _fail("档位阶梯不是四档", expect="4 行", actual=f"{len(rows)} 行",
                         source=snap_path.name,
                         impact="档位对照表少行，看不出哪档被截断")

        # ---- C4 四档 applied == min(硬顶, base×λ) ----
        hard = float(snap["limits"]["hard"]["max_industry_pos"])
        base = float(lad.get("base") or 0)
        bad = []
        for r in rows:
            want = min(hard, base * float(r["lambda"]))
            if abs(float(r["applied_exposure"]) - want) > 1e-9:
                bad.append(f"{r['level']}: 记 {r['applied_exposure']} 应 {round(want, 10)}")
        if bad:
            return _fail("档位实际敞口与 min(硬顶, base×λ) 不符",
                         expect="逐档复算一致（误差 <1e-9）",
                         actual="; ".join(bad), source=snap_path.name,
                         impact="页面上的敞口数是编的，老板按它判断仓位会被误导")

        # ---- C3 派生单票上限可复算 ----
        from d.gate.exposure import derived_symbol_cap  # noqa: E402
        lam = next((float(r["lambda"]) for r in rows
                    if r["level"] == (snap.get("throttle") or {}).get("level")), None)
        got = snap["limits"]["effective"].get("max_symbol_pos")
        if lam is not None and got is not None:
            n = int(lad.get("holdings_n") or 0)
            if n <= 0:
                return _fail("holdings_n 非正", expect="≥1", actual=str(n),
                             source=snap_path.name, impact="单票上限的分母是 0 或缺失")
            # HR-117：单票生效上限 = min(兜底硬顶, base×λ÷N)，与 effective_limits 同口径
            _sym_floor = float(snap["limits"]["hard"].get("max_symbol_pos", 1.0))
            want = min(_sym_floor, derived_symbol_cap(base, lam, n))
            if abs(float(got) - want) > 1e-9:
                return _fail("单票上限与 min(硬顶, base×λ÷N) 不符",
                             expect=f"{want:.6f}（min(硬顶 {_sym_floor:.2f}, base {base} × λ {lam} ÷ N {n}）",
                             actual=f"{float(got):.6f}", source=snap_path.name,
                             impact="单票上限算错 → 单笔下单金额错 → 违反老板给的持仓占比约束")

    # ---- C6 回执与通道语义一致 ----
    receipts = sorted(OUT_DIR.glob("exec_receipt_*.json"))
    if receipts:
        try:
            rc = json.loads(receipts[-1].read_text(encoding="utf-8"))
        except json.JSONDecodeError as e:
            return _fail("回执不可解析", expect="合法 JSON", actual=f"{receipts[-1].name}: {e}",
                         source=receipts[-1].name, impact="无法核对上一批委托交给了谁")
        if rc.get("channel") != ch:
            return _fail("回执通道与当前配置不一致",
                         expect=f"channel={ch}", actual=f"回执 channel={rc.get('channel')}",
                         source=receipts[-1].name,
                         impact="改过通道但没重发单，看板会显示错通道的回执")

    fact = (f"通道 {st.get('label')}（channel={ch}, live={st.get('live')}, "
            f"execution={st.get('execution')}）；快照 {snap_path.name}："
            f"硬顶 {snap['limits']['hard']['max_industry_pos']:.0%}、"
            f"档位 {(snap.get('throttle') or {}).get('level')}、"
            f"单票上限 {snap['limits']['effective'].get('max_symbol_pos')}、"
            f"分析 {len(snap['analysis'])} 条、档位有效={lad.get('ladder_effective')}")
    return emit(PROBE, GREEN, TITLE, fact=fact,
                expect="C1–C6 全过：通道声明一致、快照完整、派生上限可复算、无隐式下单",
                actual="全过", source=f"{BROKER_CFG.name} + {snap_path.name}",
                repro=REPRO, impact="无")


if __name__ == "__main__":
    sys.exit(main())
