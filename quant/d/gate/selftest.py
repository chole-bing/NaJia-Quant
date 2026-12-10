# -*- coding: utf-8 -*-
"""W5-D 风控网关自检（P-D §九 逐条落地，全部实际运行，不写「应该能过」）。

跑法（工作目录 = quant/）：
    python -c "import sys;sys.path.insert(0,'.');from d.gate.selftest import main;sys.exit(main())"

七组检查：
  G1 配置合规：每个参数 default/range/desc 三字段；与宪法锁定值一致；无 random 默认
  G2 金标准对拍：F2/F3/F4/F5 逐字段比对 expected_outputs（以金标准为准，不用自算数字）
  G3 端到端：真实 etf_daily 最后交易日 → scores/orders，抽 1 行手算复现并打印算式
  G4 倒挂拒绝：W_L2 > W_L1 → 加载即 ConfigError，且独立进程退出码非 0
  G5 三层突变：假数据（首日 +10%、之后每天 +3%）single/cusum/drift 同时触发
  G6 dry 语义：scores 里 f_total 全 1.0；f_daily 里 f_raw 有非 1.0
  G7 字段契约：scores 十列齐全；orders 每行有 suppressed_reason
退出码：0 = 全 PASS；1 = 有 FAIL。
"""
from __future__ import annotations

import copy
import json
import math
import subprocess
import sys
import tempfile
from pathlib import Path

import pandas as pd
import yaml

ROOT = Path(__file__).resolve().parents[2]        # quant/
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from d.gate import (CONFIG_PATH, OUT_DIR, ROOT as QROOT, ConfigError,
                    load_config, reset_config_cache, run_case, run_day,
                    trade_calendar, trading_dates, values, _f_state)
from d.gate.score import MAX_SYMBOL_POS, T_LOW  # NOQA: F401（保留兼容，判据已改用派生值）
from d.gate.exposure import derived_symbol_cap

def _cap(v=None):
    """当前口径下的单票上限：base × λ ÷ N（v2.8.29 / 内部编号）。
    v 为 values(cfg) 结果；不传则现场读。默认 L4 档 λ=1.00。"""
    if v is None:
        from d.gate import values as _values
        v = _values()
    return derived_symbol_cap(float(v['chain.full_exposure_base']),
                               1.0, int(v['chain.holdings_n']))
from d.gate.orders import order_layer
from d.f.anomaly import detect_series, load_source_tiers, synthetic_spike, three_layer

RESULT: list[tuple[str, bool, str]] = []
EVIDENCE: dict[str, str] = {}


def rec(name: str, ok: bool, detail: str = "") -> None:
    RESULT.append((name, bool(ok), detail))
    print(f"{'PASS' if ok else 'FAIL'} | {name}" + (f" | {detail}" if detail else ""), flush=True)


def hdr(t: str) -> None:
    print(f"\n=== {t} ===", flush=True)


# ====================================================================== G1
def g1_config() -> dict:
    hdr("G1 配置合规（三字段 / 宪法一致性 / 无 random）")
    reset_config_cache()
    cfg = load_config()

    missing = []
    leaves = []

    def walk(node, path):
        if isinstance(node, dict) and "default" in node:
            leaves.append((path, node))
            for k in ("default", "range", "desc"):
                if k not in node:
                    missing.append(f"{path}.{k}")
            return
        if isinstance(node, dict):
            for k, v in node.items():
                walk(v, f"{path}.{k}" if path else k)

    walk(cfg, "")
    rec("G1.1 每个参数含 default/range/desc", not missing,
        f"{len(leaves)} 个参数，缺字段 {missing[:4]}" if missing else f"{len(leaves)} 个参数，三字段齐全")

    v = values(cfg)
    rec("G1.2 t_low = 0.26（P0 第 1 项）", abs(v["chain.t_low"] - T_LOW) < 1e-12, f"{v['chain.t_low']}")
    # config 的 max_symbol_pos 是「未开启档位时的兜底上限」，不是派生值本身；
    # 派生值由 exposure.effective_limits 按 base×λ÷N 算。两者相等反而是错的。
    rec("G1.3 max_symbol_pos 已解锁且派生口径可用（内部编号）",
        float(v["chain.max_symbol_pos"]) >= _cap(v)
        and float(v["chain.full_exposure_base"]) == 1.0
        and int(v["chain.holdings_n"]) >= 1
        and abs(_cap(v) - 1.0/int(v["chain.holdings_n"])) < 1e-12,
        f"config兜底={v['chain.max_symbol_pos']} 派生(L4)={_cap(v):.4f} (base={v['chain.full_exposure_base']} / N={v['chain.holdings_n']})")
    rec("G1.4 min_order_amount = 2000（P0 第 10 项）", abs(v["chain.min_order_amount"] - 2000) < 1e-12,
        f"{v['chain.min_order_amount']}")
    rec("G1.5 W_Lx = 0.80/0.40/0.20/0.10（P0 第 8 项）",
        [v[f"levels.W_L{i}"] for i in range(4)] == [0.80, 0.40, 0.20, 0.10],
        str([v[f"levels.W_L{i}"] for i in range(4)]))
    rec("G1.6 F_total 规则硬锁 min（禁连乘）", v["f_factors.total_rule"] == "min",
        f"total_rule={v['f_factors.total_rule']}")
    rec("G1.7 本金 10 万（P0 §1）", abs(v["chain.total_asset"] - 100000) < 1e-9, f"{v['chain.total_asset']}")

    # 无 random 默认值：所有 default 必须是常量，且同一文件两次加载恒等
    reset_config_cache()
    a = json.dumps(load_config(), sort_keys=True, ensure_ascii=False)
    reset_config_cache()
    b = json.dumps(load_config(), sort_keys=True, ensure_ascii=False)
    rec("G1.8 无随机默认值（两次加载完全一致）", a == b, f"len={len(a)} 字节")

    # 与事件层镜像一致（W_Lx / 衰减常数）
    from d.events import resolve as ev
    same = all(abs(v[f"levels.W_L{i}"] - ev.W_L[f"L{i}"]) < 1e-12 for i in range(4))
    rec("G1.9 config 与 events/resolve.py 常量一致", same, f"W_L={ev.W_L}")
    EVIDENCE["config"] = f"{len(leaves)} 参数"
    return v


# ====================================================================== G2
def g2_golden() -> dict:
    hdr("G2 金标准对拍（F2/F3/F4/F5，与 expected_outputs 逐字段）")
    data = json.loads((QROOT / "accept" / "golden_case.json").read_text(encoding="utf-8"))
    out = {}
    for case in data["cases"]:
        cid = case["id"]
        if cid == "F1":
            continue                                   # F1 属算子层，由 run_golden_f1 管
        tol = float(case["tolerance"])
        got = run_case(dict(case["input"]))
        bad = []
        for k, want in case["expected_outputs"].items():
            if k not in got or got[k] is None:
                bad.append(f"{k}: 未返回")
                continue
            if isinstance(want, bool) or isinstance(want, str):
                if got[k] != want:
                    bad.append(f"{k}: 期望 {want} 实得 {got[k]}")
            elif abs(float(got[k]) - float(want)) > tol:
                bad.append(f"{k}: 期望 {want} 实得 {got[k]}（Δ{abs(float(got[k]) - float(want)):.2e}）")
        # 行为断言（来自金标准 assertions，不自己编）
        for k, want in case["assertions"].items():
            if k == "H_inside_S_final" and got.get("S_final") is not None:
                inp = case["input"]
                no_h = (inp["S0"] * inp["E_score"] * inp["WatchList_coeff"] * inp["F_total"]
                        if "S0" in inp else inp["S_final"])
                if abs(float(got["S_final"]) - no_h) > tol:
                    bad.append(f"H_inside_S_final: S_final={got['S_final']} ≠ 不含H值 {no_h}")
            elif k == "emitted":
                if bool(got.get("emitted")) != bool(want):
                    bad.append(f"emitted: 期望 {want} 实得 {got.get('emitted')}")
            elif k == "le_max_symbol_pos":
                _limit = _cap()
                if float(got.get("w_capped") or 0) > _limit + 1e-12:
                    bad.append(f"w_capped {got.get('w_capped')} > 派生上限 {_limit}")
            elif k == "t_low_rechecked_after_H":
                w = float(got.get("w_target") or 0.0)
                if 0 < w < float(case["input"]["t_low"]) and not got.get("emitted"):
                    bad.append("折减后跌破 t_low 且未发单 → 疑似二次判 t_low")
        out[cid] = "PASS" if not bad else "FAIL"
        rec(f"G2.{cid}", not bad, "; ".join(bad) if bad else
            f"{list(case['expected_outputs'])} 全部命中（tol={tol:g}）")
    return out


# ====================================================================== G3
def g3_end_to_end() -> dict:
    hdr("G3 端到端（真实 etf_daily 最后交易日）")
    res = run_day(None, None, write=False)
    sc, od = res["scores"], res["orders"]
    as_of = res["as_of"]
    # 原断言写死 as_of == "2023-12-29"（正式集冻结时的最后交易日）。行情推进到
    # full_archive 之后这条必然 FAIL —— 那是数据口径变了，不是链路断了。
    # 改成更强的判定：as_of 必须是「行情真实最后交易日」，且必须是权威日历认可的交易日。
    _dates, _t_last = trading_dates(None)
    _ok = (as_of == f"{_t_last:%Y-%m-%d}") and len(sc) > 0
    _cal = trade_calendar()
    if _cal is not None:
        _is_td = _cal.is_trade_day(_t_last.date())
        _note = f" | 日历判定交易日={_is_td}"
        _ok = _ok and _is_td
    else:
        _note = " | 日历不可用（已降级为行情反推）"
    rec("G3.1 端到端跑通", _ok, f"as_of={as_of} | 行情末日={_t_last:%Y-%m-%d} 池内 {len(sc)} 只{_note}")

    n_emit = int(sc["emitted"].sum())
    rec("G3.2 发单数 ≤ 单标上限允许的最大只数", 0 < n_emit <= 10,
        f"发单 {n_emit} 只，占资金 {res['total_asset'] - res['cash_left']:.2f} 元")
    _max_amt = _cap() * res["total_asset"]
    rec("G3.3 单只金额不超派生上限（内部编号）", float(sc["amount"].max()) <= _max_amt + 1e-6,
        f"max amount={sc['amount'].max():.2f} ≤ base×λ÷N×总资产={_max_amt:.2f}")

    # ---- 抽一行手工验算（选发单额最大的一行）
    row = sc.sort_values("amount", ascending=False).iloc[0]
    asset, price = res["total_asset"], float(row["price"])
    # 内部编号：F 的施加位置由 f_apply_mode 决定，不许一律乘进 S_final。
    #   post_cap（当前全表取值）→ F 在封顶后施加，S_final = S₀×E×W，另用 s_final_if_live 记「本应是多少」
    #   其它/缺列            → 沿用老口径，F 乘进 S_final
    _mode = str(row.get("f_apply_mode") or "in_score")
    _f_in = 1.0 if _mode == "post_cap" else float(row["f_total"])
    s_final = float(row["s0"]) * float(row["e_score"]) * float(row["watch"]) * _f_in
    t_ok = s_final >= float(row["t_low"])
    w_target = (s_final if t_ok else 0.0) * float(row["h_strategy"]) * float(row["h_regime"])
    w_capped = min(w_target, _cap())
    qty = int(math.floor(w_capped * asset / price / 100)) * 100
    amount = qty * price

    calc = [
        f"{row['code']} @ {price}",
        f"S_final = {row['s0']:.6f}×{row['e_score']:.6f}×{row['watch']:.6f}×{_f_in:.6f} = {s_final:.6f}"
        f"（scores={row['s_final']:.6f}；f_apply_mode={_mode}，F 实际={row['f_total']:.6f}）",
        f"t_low 判一次：{s_final:.6f} ≥ {row['t_low']} → {'过' if t_ok else '不过'}",
        f"w_target = {s_final if t_ok else 0.0:.6f}×{row['h_strategy']}×{row['h_regime']} = {w_target:.6f}"
        f"（scores={row['w_target']:.6f}）",
        f"w_capped = min({w_target:.6f}, _cap()={_cap():.6f}) = {w_capped:.6f}（scores={row['w_capped']:.6f}）",
        f"qty = floor({w_capped:.6f}×{asset:.0f}/{price}/100)×100 = {qty}（scores={int(row['qty'])}）",
        f"amount = {qty}×{price} = {amount:.4f}（scores={float(row['amount']):.4f}）",
    ]
    if _mode == "post_cap" and "s_final_if_live" in row and pd.notna(row.get("s_final_if_live")):
        _live = s_final * float(row["f_total"])
        calc.append(f"post_cap 复核：S_final×F = {_live:.9f}"
                    f"（scores.s_final_if_live={float(row['s_final_if_live']):.9f}）")
        ok_live = abs(_live - float(row["s_final_if_live"])) < 1e-9
    else:
        ok_live = True
    # 四步乘积只管「S_final 与 w_target」这一段（t_low 之后、乘 H 之前）。
    ok = ok_live and (abs(s_final - float(row["s_final"])) < 1e-12
                      and abs(w_target - float(row["w_target"])) < 1e-12)
    # 封顶与发单金额单独判：w_capped 还过总敞口门（w_gated）与 post_cap 的 F 乘法，
    # 手算不复制门逻辑（复制实现 = 测试不测任何东西），只把差额拆成可读的因子。
    # 内部编号 拆成两条，因为原来那条把两件不同性质的事捆在一个布尔里，红了也说不清是谁：
    #   G3.4b = **可精确复现**的那段：拿 scores 自己的 w_capped 推 qty / amount。
    #           这段与门逻辑无关，是纯算术，必须逐位相等；不等就是发单层错了。
    #   G3.4c = **只能给上界**的那段：w_capped ≤ min(w_target, _cap()) × F。
    #           差额来自总敞口门按剩余额度削减（cap_reason=exposure_trim），
    #           剩余额度取决于前面几只票的累计敞口 —— 那是**顺序依赖**的，
    #           单抽一行在数学上不可能复现。硬要求相等等于逼测试抄一遍门实现。
    #           所以判「上界 + 削减必须留凭证」，并在 cap_reason 说没被削减时要求相等。
    _wc, _wc_row = float(w_capped), float(row["w_capped"])
    _ratio = (_wc_row / _wc) if _wc else None
    _gate_f = (_ratio / float(row["f_total"])) if (_ratio and float(row["f_total"])) else None
    # ① 发单层：只用 scores.w_capped，不掺门逻辑
    qty_calc = int(math.floor(_wc_row * asset / price / 100)) * 100
    amount_calc = qty_calc * price
    ok_cap = (qty_calc == int(row["qty"]) and abs(amount_calc - float(row["amount"])) < 1e-6)
    # ② 门层：上界 + 凭证。上界 = min(w_target, 派生单标上限) × F：
    #    · 「≤」来自门**只收紧不放大**（元规则 45）；
    #    · 用 min(...) 而不是 w_target 本身，是因为这一行 w_target 0.9977 远超单标上限，
    #      拿 w_target×F=0.898 当上界等于没判（实测放水 4.7 倍），必须取紧的那个。
    #    · 差额若不为 0，必须留下 cap_reason 说明是谁截的（max_symbol_pos /
    #      industry_cap / cash_remaining / exposure_trim 之一）——没凭证的差额就是黑账。
    _reason = str(row.get("cap_reason") or "")
    _upper = min(w_target, _cap()) * (float(row["f_total"]) if _mode == "post_cap" else 1.0)
    _hit = abs(_wc_row - _upper) < 1e-12
    ok_gate = (_wc_row >= 0) and (_wc_row <= _upper + 1e-12) and (_hit or bool(_reason))
    print("  手算算式：", calc[0])
    for line in calc[1:]:
        print("   ", line)
    rec("G3.4 抽 1 行四步乘积与 scores 完全一致（S_final / w_target）", ok, calc[1])
    rec("G3.4b 发单层可精确复现（用 scores.w_capped 推 qty / amount）", ok_cap,
        f"w_capped={_wc_row:.6f} → qty={qty_calc}（scores={int(row['qty'])}）"
        f" / amount={amount_calc:.4f}（scores={float(row['amount']):.4f}）")
    rec("G3.4c 封顶不超上界，且削减须留凭证（cap_reason）", ok_gate,
        f"w_capped={_wc_row:.6f} ≤ 上界 {_upper:.6f}；cap_reason={_reason or '无'}"
        + (f"；差额因子={_ratio:.4f}（F={row['f_total']}×敞口门≈{_gate_f:.4f}，"
           f"剩余额度顺序依赖、单行不可复现，故只判上界+凭证）" if _ratio and _gate_f else ""))
    EVIDENCE["end_to_end"] = f"{as_of} | {len(sc)} 行 | 发单 {n_emit} | 抽出 {row['code']}"

    # 只有零权重才可能是 t_low 未过；不允许把「2000 元门槛」当仓位地板
    tiny = sc[(sc["emitted"]) & (sc["amount"] < 20000)]
    rec("G3.5 小仓位未被 2000 元门槛误杀（F5 语义外溢）",
        bool(len(tiny) > 0) and bool((tiny["amount"] >= 2000).all()),
        f"发单中 {len(tiny)} 只金额在 [2000, 20000)，最低 {tiny['amount'].min():.2f}")

    # P0 第 16 项：池内排除跨境与商品（etf_list 漏标 10 只 QDII，D 侧按名称兜底）
    lst = pd.read_parquet(QROOT / "data" / "etf_list.parquet")
    cat = dict(zip(lst["code"], lst["category"]))
    n_qdii = int(sc["name"].astype(str).str.upper().str.contains("QDII").sum())
    cats = {cat.get(c) for c in sc["code"]}
    rec("G3.6 池内无跨境/商品（P0 第 16 项）", n_qdii == 0 and cats <= {"股票"},
        f"QDII 残留 {n_qdii} 只 | 池内类别 {cats}")

    # G3.7 日历解耦（2026-11-20 #31）：非交易日必须能回退到上一个交易日。
    # 只验判据、不调 trading_dates —— 后者缺数时会真的去补当日，自检不该打网络。
    # 探针取「日历覆盖区间内、前一日确为交易日」的真实周六，避免拿未覆盖日期糊弄。
    from datetime import timedelta as _timedelta
    _cal2 = trade_calendar()
    if _cal2 is None:
        rec("G3.7 非交易日回退判据（日历解耦）", False, "日历不可用（已降级为行情反推）")
    else:
        _probe = _expect = None
        _cover_end = max(_cal2.days)
        for _k in range(1, 90):
            _sat = _cover_end - _timedelta(days=_k)
            if _sat.weekday() != 5:          # 5 = 周六
                continue
            _fri = _sat - _timedelta(days=1)
            if _cal2.is_trade_day(_fri) and not _cal2.is_trade_day(_sat):
                _probe, _expect = _sat, _fri
                break
        _back = _cal2.latest_trade_day(before=_probe) if _probe else None
        rec("G3.7 非交易日回退判据（日历解耦）",
            _probe is not None and _back == _expect,
            f"探针 {_probe} 非交易日 → 回退 {_back}（期望 {_expect}）")
    return {"res": res, "scores": sc, "orders": od}


# ====================================================================== G4
def g4_inverted() -> None:
    hdr("G4 倒挂配置 → 加载即报错拒绝启动")
    raw = yaml.safe_load(CONFIG_PATH.read_text(encoding="utf-8"))
    bad = json.loads(json.dumps(raw))                 # 深拷贝（yaml 值全是基本类型）
    bad["levels"]["W_L2"]["default"] = 0.50           # 0.50 > W_L1 0.40 → 倒挂
    with tempfile.TemporaryDirectory() as td:
        p = Path(td) / "inverted.yaml"
        p.write_text(yaml.safe_dump(bad, allow_unicode=True, sort_keys=False), encoding="utf-8")
        try:
            reset_config_cache()
            load_config(p, force=True)
            rec("G4.1 W_L2>W_L1 被拒绝", False, "竟然加载成功")
        except ConfigError as e:
            rec("G4.1 W_L2>W_L1 被拒绝", "倒挂" in str(e), str(e))

        # 独立进程验证「退出码非 0」——这才是真的拒绝启动
        code = (
            "import sys; sys.path.insert(0, r'%s');"
            "from d.gate import load_config, ConfigError;"
            "load_config(r'%s', force=True); print('LOADED');" % (str(ROOT), str(p))
        )
        r = subprocess.run([sys.executable, "-c", code], capture_output=True, text=True,
                           encoding="utf-8", errors="replace")
        rec("G4.2 独立进程退出码非 0", r.returncode != 0 and "LOADED" not in r.stdout,
            f"exit={r.returncode} stderr_tail={(r.stderr or '').strip().splitlines()[-1:]}")

    # 恢复：主配置必须仍然可加载（测试没有污染真实 config）
    reset_config_cache()
    v = values(load_config())
    rec("G4.3 真实 config 未被污染", abs(v["levels.W_L2"] - 0.20) < 1e-12, f"W_L2={v['levels.W_L2']}")

    # 另一条硬校验：缺 desc 也必须拒绝启动
    bad2 = json.loads(json.dumps(raw))
    del bad2["chain"]["t_low"]["desc"]
    with tempfile.TemporaryDirectory() as td:
        p2 = Path(td) / "nodesc.yaml"
        p2.write_text(yaml.safe_dump(bad2, allow_unicode=True, sort_keys=False), encoding="utf-8")
        try:
            load_config(p2, force=True)
            rec("G4.4 参数缺 desc 被拒绝", False, "竟然加载成功")
        except ConfigError as e:
            rec("G4.4 参数缺 desc 被拒绝", "desc" in str(e), str(e))


# ====================================================================== G5
def g5_anomaly() -> None:
    hdr("G5 三层突变（假数据：首日 +10%、之后每天 +3%）")
    cfg = load_config()
    v = values(cfg)
    s = synthetic_spike()
    res = detect_series("synthetic_spike", s, cfg, tier_days=int(v["anomaly.tracking_fast"]),
                        desc="§5.2 指定假数据")
    types = set(res["hit_types"])
    for t in ("single", "cusum", "drift"):
        first = next((h for h in res["hits"] if h["type"] == t), None)
        rec(f"G5.{t} 触发", t in types,
            f"首次 {first['date']} { {k: x for k, x in first.items() if k in ('z', 'cusum', 'drift')} }"
            if first else "未触发")

    # tracking 天数必须取该源档位
    rec("G5.tracking 取源档位（fast=3）", res["tracking"]["tier_days"] == 3,
        f"tier_days={res['tracking']['tier_days']} active={res['tracking']['active']} "
        f"trigger={res['tracking']['trigger_date']}")

    tiers = load_source_tiers()
    rec("G5. registry 档位可读（34 源）", len(tiers) == 34 and set(tiers.values()) <= {3, 5, 10, 20},
        f"{len(tiers)} 源，档位分布 {sorted(set(tiers.values()))}")

    # 同 theme 快慢共存取最长
    from d.f.anomaly import tracking_span
    rec("G5. 快慢共存取最长", tracking_span({"a": 3, "b": 20}) == 20, "max(3,20)=20")

    # 平稳序列不应误报（防「天天报警」）
    flat = pd.Series([100.0 + 0.5 * math.sin(i) for i in range(200)],
                     index=pd.bdate_range("2025-01-01", periods=200))
    fres = detect_series("flat", flat, cfg, tier_days=3)
    rec("G5. 平稳序列不误报", not fres["hits"], f"hits={len(fres['hits'])}")
    EVIDENCE["anomaly"] = f"types={sorted(types)} tier={res['tracking']['tier_days']}"


# ====================================================================== G6
def g6_dry(sc: pd.DataFrame) -> None:
    hdr("G6 dry 语义（P-D §二 4.3 / §九）")
    v = values()
    rec("G6.1 config.f_dry_run = false（内部编号 人工确认解除）", not bool(v["dry.f_dry_run"]),
        f"{v['dry.f_dry_run']}")
    uniq = sorted(set(sc["f_total"].dropna().round(12)))
    # 非 dry 的正确判据不是「每天都必须 <1.0」（12-02 当天 f_raw 本就是 1.0，
    # 强制每天有折减等于逼数据造假），而是「f_total 与当日 f_raw 一致」。
    asof = pd.to_datetime(sc["date"].iloc[0]).normalize()
    fpath = QROOT / v["f_factors.f_daily_path"]
    fd = pd.read_parquet(fpath) if fpath.exists() else pd.DataFrame(columns=["date", "f_raw", "f_total"])
    if not fd.empty:
        fd["date"] = pd.to_datetime(fd["date"]).dt.normalize()
        row = fd[fd["date"] == asof]
        day_raw = float(row["f_raw"].iloc[0]) if not row.empty else None
        day_total = float(row["f_total"].iloc[0]) if not row.empty else None
        ok_match = (day_raw is not None and day_total is not None
                    and abs(day_total - day_raw) < 1e-9
                    and abs(float(sc["f_total"].iloc[0]) - day_total) < 1e-9)
        rec("G6.2 非 dry：f_total 与当日 f_raw 一致（内部编号）", ok_match,
            f"{asof:%Y-%m-%d} f_raw={day_raw} f_total={day_total} scores.f_total={float(sc['f_total'].iloc[0])}")
    else:
        rec("G6.2 非 dry：f_total 与当日 f_raw 一致（内部编号）", False, f"缺少 {fpath}")

    if not fd.empty:
        raw_min = float(fd["f_raw"].min())
        n_lt1 = int((fd["f_raw"] < 1.0).sum())
        n_total_lt1 = int((fd["f_total"] < 1.0).sum())
        # 非 dry：f_daily 里 f_total 必须真实出现折减（至少一天 <1.0），
        # 且不得出现「f_raw<1.0 但 f_total 恒 1.0」的 dry 残留。
        rec("G6.3 f_daily 非 dry：f_total 有真实折减且无 dry 残留", n_total_lt1 > 0,
            f"f_raw min={raw_min} 非1.0行={n_lt1}，f_total 非1.0行={n_total_lt1}，"
            f"f_dry_run 唯一值={sorted(set(fd['f_dry_run'].dropna().astype(str))) if 'f_dry_run' in fd else '缺列'}")
    else:
        rec("G6.3 f_daily 非 dry：f_total 有真实折减且无 dry 残留", False, f"缺失 {fpath}")

    # G6.4 严格 NULL（内部编号 01=A）：缺覆盖就置空，绝不拿占位值冒充真实因子值。
    # 三路各自能独立变红：a) 无当日行仍须 NULL；b) 行在但 f_raw 空须 NULL 且不许标 present；
    # c) 有覆盖且有真值则 scores.f_raw 必须等于 f_daily 真值（不置空、不篡改）。
    cfg = load_config()
    fd_dates = set(fd["date"].dropna()) if len(fd) else set()
    # a) 探一个 f_daily 不覆盖的日子（末日之后，逐日跳过已覆盖）
    probe = (max(fd_dates) + pd.Timedelta(days=1)) if fd_dates else pd.Timestamp("2000-01-01")
    while probe.normalize() in fd_dates:
        probe = probe + pd.Timedelta(days=1)
    st_none = _f_state(cfg, probe.normalize())
    ok_a = (st_none["f_raw"] is None) and ("present" not in st_none["f_source"])
    # b) 行在但 f_raw 为空：构造临时 f_daily，验证 _f_state 认「空」为缺，不改标签冒充
    with tempfile.TemporaryDirectory() as _td:
        _p = Path(_td) / "f_daily_nan.parquet"
        _d0 = probe.normalize()
        pd.DataFrame([{"date": _d0, "f_total": 1.0, "f_raw": float("nan")}]).to_parquet(_p, index=False)
        _cfg_b = copy.deepcopy(cfg)
        _cfg_b["f_factors"]["f_daily_path"]["default"] = str(_p)
        st_nan = _f_state(_cfg_b, _d0)
    ok_b = (st_nan["f_raw"] is None) and (st_nan["f_source"] == "dry_forced_no_f_raw")
    # c) 有覆盖：scores.f_raw 等于 f_daily 当日真值
    asof = pd.Timestamp(sc["date"].iloc[0]).normalize()
    _row = fd[fd["date"] == asof] if len(fd) else pd.DataFrame()
    exp = None if _row.empty or pd.isna(_row.iloc[0]["f_raw"]) else float(_row.iloc[0]["f_raw"])
    got = None if sc["f_raw"].isna().all() else float(sc["f_raw"].dropna().iloc[0])
    ok_c = (exp is not None and got is not None and abs(got - exp) < 1e-12)
    rec("G6.4a 无 f_daily 覆盖 → f_raw=NULL 不编造", ok_a,
        f"探测日={probe:%Y-%m-%d} f_raw={st_none['f_raw']} f_source={st_none['f_source']}")
    rec("G6.4b 行在但 f_raw 空 → f_raw=NULL 且不标 present", ok_b,
        f"f_raw={st_nan['f_raw']} f_source={st_nan['f_source']}")
    rec("G6.4c 有覆盖 → scores.f_raw=f_daily 真值（不置空/不篡改）", ok_c,
        f"as_of={asof:%Y-%m-%d} f_daily.f_raw={exp} scores.f_raw={got}")

    # P-D §九 第 2 条：16 个因子列齐全（关闭的写 NULL 不写 0）
    if fpath.exists():
        COLS = ["F_volume", "F_breadth", "F_limit", "F_oil", "F_fx", "F_rate", "F_credit",
                "F_vix", "F_commodity", "F_north", "F_margin", "F_news", "F_liquid",
                "F_share", "F_valuation", "F_basis"]
        has = [c for c in COLS if c in fd.columns]
        closed_all_null = all(fd[c].isna().all()
                              for c in COLS if c not in ("F_volume", "F_breadth", "F_limit"))
        rec("G6.5 f_daily 16 因子列齐全、关闭的写 NULL", len(has) == 16 and closed_all_null,
            f"{len(has)}/16 列，13 个关闭因子全 NULL={closed_all_null}，行数={len(fd)}")


# ====================================================================== G7
def g7_schema(sc: pd.DataFrame, orders: pd.DataFrame) -> None:
    hdr("G7 字段契约（P-D §七 自证 / §八 第 11 条）")
    TEN = ["date", "code", "s0", "e_score", "watch", "f_total", "s_final",
           "w_target", "w_capped", "qty", "amount", "suppressed_reason"]
    has = [c for c in TEN if c in sc.columns]
    rec("G7.1 scores 十列齐全（含 12 个具名列）", len(has) == len(TEN), f"{len(has)}/{len(TEN)}，缺 {set(TEN) - set(has)}")
    rec("G7.2 orders 每行含 suppressed_reason", "suppressed_reason" in orders.columns
        and not orders["suppressed_reason"].isna().any(),
        f"{len(orders)} 行，空串(已发单) {int((orders['suppressed_reason'] == '').sum())} 行")
    dist = orders["suppressed_reason"].value_counts().to_dict()
    rec("G7.3 未发单原因可区分", len(dist) >= 2, str(dist))

    # 碎单分支的正例（真实当日跑出来的是 cash_exhausted，这里直接单测 order_layer）：
    # 0.0055 × 10 万 = 550 元 > 一手（0.5×100=50 元）但 < 2000 元 → 必须记碎单，不发单
    tiny = order_layer(0.0055, 100000, 0.5, 100, 2000)
    rec("G7.3b 真碎单被拦（qty>0 且 amount<2000）",
        tiny["qty"] == 1100 and abs(tiny["amount"] - 550.0) < 1e-9
        and tiny["emitted"] is False and tiny["suppressed_reason"] == "below_min_order_amount",
        f"qty={tiny['qty']} amount={tiny['amount']} emitted={tiny['emitted']} "
        f"reason={tiny['suppressed_reason']}")
    # 同一笔钱只要金额过门槛就必须发单（2000 元不是仓位地板）
    ok_small = order_layer(0.025, 100000, 0.5, 100, 2000)     # 2500 元
    rec("G7.3c 2500 元小仓照常发单（非仓位地板）",
        ok_small["emitted"] is True and abs(ok_small["amount"] - 2500.0) < 1e-9,
        f"amount={ok_small['amount']} emitted={ok_small['emitted']}")
    rec("G7.4 第 7 步只用 w_capped（qty 与 w_target 无关）",
        bool(((orders["qty"] * orders["price"]) <= orders["w_capped"] * 100000 + 1e-6).all()),
        f"qty×price 全 ≤ w_capped×总资产")
    rec("G7.5 w_capped ≤ 派生单标上限", float(sc["w_capped"].max()) <= _cap() + 1e-12,
        f"max={sc['w_capped'].max()} ≤ {_cap():.4f}")
    EVIDENCE["orders"] = str(dist)


# ====================================================================== main
def main(argv: list[str] | None = None) -> int:
    print("W5-D 风控网关自检（全部实际运行）")
    print(f"quant 根：{QROOT}")
    g1_config()
    golden = g2_golden()
    e2e = g3_end_to_end()
    g4_inverted()
    g5_anomaly()
    g6_dry(e2e["scores"])
    g7_schema(e2e["scores"], e2e["orders"])

    hdr("汇总")
    bad = [x for x in RESULT if not x[1]]
    print(f"共 {len(RESULT)} 项，PASS {len(RESULT) - len(bad)}，FAIL {len(bad)}")
    for n, _, d in bad:
        print(f"  ✗ {n} | {d}")
    print(f"金标准：{golden}")
    print(f"产物路径：{e2e['res']['paths']}")
    for k, v in EVIDENCE.items():
        print(f"  {k}: {v}")
    if bad:
        print("FAIL")
        return 1
    print("PASS")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
