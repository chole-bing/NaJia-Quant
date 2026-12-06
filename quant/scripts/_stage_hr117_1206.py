# -*- coding: utf-8 -*-
"""_stage_hr117_1206.py · HR-117 落地补丁（2026-12-06 会话执行）。

老板 2026-12-04 两点口径：
  ① 单票占比不能超过总仓位（所有资金）的 40%；
  ② 全局累计口径限制。

改动四处，逐锚点替换 + 计数校验；任何锚点失配 = 中止不落盘（金融纪律）。
备份：quant/_bak/config_20261206_before_hr117.yaml / exposure_20261206_before_hr117.py
plan_snapshot.py / p17_trade_channel.py 备份在本脚本运行时自动生成。
"""
from __future__ import annotations

import re
import shutil
import sys
from pathlib import Path

QUANT = Path(__file__).resolve().parents[1]
TS = "2026-12-06"


def patch(path: Path, pairs: list[tuple[str, str]], regex_pairs: list[tuple[str, str]] = [],
          label: str = "") -> None:
    src = path.read_text(encoding="utf-8-sig")
    orig = src
    for old, new in pairs:
        n = src.count(old)
        if n != 1:
            sys.exit(f"[ABORT] {label}: 锚点失配 count={n}（应为 1）: {old[:80]!r}")
        src = src.replace(old, new)
    for pat, new in regex_pairs:
        ms = re.findall(pat, src, flags=re.S)
        if len(ms) != 1:
            sys.exit(f"[ABORT] {label}: 正则锚点失配 count={len(ms)}（应为 1）: {pat[:80]!r}")
        src = re.sub(pat, lambda m: new, src, count=1, flags=re.S)
    # 备份
    bak = QUANT / "_bak" / f"{path.stem}_{TS}_before_hr117{path.suffix}"
    if not bak.exists() and src != orig:
        shutil.copyfile(path, bak)
        print(f"  备份 -> {bak.name}")
    path.write_text(src, encoding="utf-8")
    print(f"[OK] {label}: {path.name}")


# ============ 1. d/config.yaml ============
cfg = QUANT / "d" / "config.yaml"
patch(cfg, [
    ("  max_symbol_pos:\n    default: 0.50\n",
     "  max_symbol_pos:\n    default: 0.40\n"),
    ("  max_industry_pos:\n    default: 0.40\n",
     "  max_industry_pos:\n    default: 1.0\n"),
], regex_pairs=[
    (r'desc: "单标的权重上限.*?"\n',
     'desc: "单标的权重上限【v2.8.29 / HR-110 派生值】。运行时由 exposure.effective_limits 按 '
     'min(本值, base×λ÷N) 覆盖；此处 default 是未开启档位时的兜底上限，也是单票硬顶。'
     '老板授权 改宪法：原 locked=0.20 / range[0.15,0.25] 已废。'
     '【v2.8.31 / HR-117 老板 2026-12-04 两点口径】① 单票占比不能超过总仓位（所有资金）的 40% '
     '→ default 0.50→0.40，档位派生值同样被本值截顶（N=2 满仓 0.50→0.40）；'
     '② 全局累计口径由 full_exposure_base×λ 与 max_total_pos(1.0 禁杠杆) 双门接管。"\n'),
    (r'desc: "单行业仓位上限.*?"\n',
     'desc: "单行业仓位上限（M2 / R18-01，06-契约-D网关-v3 §9.4）。同一行业持仓权重之和超过该值'
     '即拒单；行业口径见 d/gate/limits.py。【v2.8.31 / HR-117 老板 2026-12-04 口径】'
     'default 0.40→1.0=不启用：原 0.40 的「总敞口门」角色移交 full_exposure_base×λ '
     '（全局累计口径，四档 100%/85%/65%/50% 真正生效）与 max_total_pos 双门接管；'
     '一期 ETF 无权威行业分类字段，行业分散不启用，将来启用必须先补权威行业分类源并另立裁定。"\n'),
], label="config.yaml")

# ============ 2. d/gate/exposure.py ============
exp = QUANT / "d" / "gate" / "exposure.py"
patch(exp, [
    # 2a. derived_symbol_cap docstring
    ('    """单票上限 = 满仓基准 × 档位系数 ÷ 持仓只数（HR-106/107/110）。\n'
     '\n'
     '    老板四个举例必须精确命中：\n'
     '      base=1.0, λ=1.00, N=2 → 0.50； λ=1.00, N=4 → 0.25\n'
     '      base=1.0, λ=0.80, N=2 → 0.40； λ=0.80, N=4 → 0.20\n'
     '    N 缺失或非正 → 抛错，不静默兜底成旧的 0.20。\n'
     '    """\n',
     '    """单票**派生值** = 满仓基准 × 档位系数 ÷ 持仓只数（HR-106/107/110）。\n'
     '\n'
     '    本函数只算纯派生值，不含硬顶；**生效值必须再对 chain.max_symbol_pos\n'
     '    兜底硬顶取 min（v2.8.31 / HR-117，老板 2026-12-04：单票占比不能超过\n'
     '    总仓位/所有资金的 40%）**。硬顶 0.40 时最终生效值：\n'
     '      base=1.0, λ=1.00, N=2 → 派生 0.50，被硬顶截住 → 生效 0.40\n'
     '      base=1.0, λ=1.00, N=4 → 派生 0.25 → 生效 0.25\n'
     '      base=1.0, λ=0.80, N=2 → 派生 0.40 → 生效 0.40\n'
     '      base=1.0, λ=0.80, N=4 → 派生 0.20 → 生效 0.20\n'
     '    生效值统一走 effective_symbol_cap()（唯一逻辑源），不许各处内联 min。\n'
     '    N 缺失或非正 → 抛错，不静默兜底成旧的 0.20。\n'
     '    """\n'),
    # 2b. sym_cap 计算（effective_limits 内）
    ('    sym_cap = derived_symbol_cap(_base, float(lv.get("lambda", 0.0)), int(holdings_n))\n',
     '    # v2.8.31 / HR-117（老板 2026-12-04）：派生值之上还有单票硬顶这道门——\n'
     '    # 占总仓位（所有资金）的比例不得超过 max_symbol_pos（default 0.40）。\n'
     '    # N=2 满仓派生 0.50 → 截到 0.40；N≥3 时派生值自然低于硬顶，min 不变。\n'
     '    sym_cap, sym_raw, sym_capped = effective_symbol_cap(\n'
     '        limits, _base, float(lv.get("lambda", 0.0)), int(holdings_n))\n'),
    # 2c. decision 落盘多两个诚实字段
    ('                "derived_symbol_cap": sym_cap,\n'
     '                "derived_formula":',
     '                "derived_symbol_cap": sym_cap,\n'
     '                "derived_symbol_cap_raw": sym_raw,\n'
     '                "derived_capped_by_floor": sym_capped,\n'
     '                "derived_formula":'),
    # 2d. 唯一逻辑源函数（插在 derived_symbol_cap 返回之后、ThrottleConfigError 之前）
    ('    return round(float(base) * float(lambda_coef) / n, 10)\n',
     '    return round(float(base) * float(lambda_coef) / n, 10)\n'
     '\n'
     '\n'
     'def effective_symbol_cap(limits: dict, base: float, lambda_coef: float,\n'
     '                         n: int) -> tuple[float, float, bool]:\n'
     '    """单票**生效**上限 = min(兜底硬顶, base×λ÷N)（v2.8.31 / HR-117 · 唯一逻辑源）。\n'
     '\n'
     '    返回 (生效值, 纯派生值, 是否被硬顶截断)。effective_limits / 快照 / 探针复算\n'
     '    一律走本函数，不许各自内联 min——口径分叉就是假账的开始。\n'
     '    """\n'
     '    raw = derived_symbol_cap(base, lambda_coef, n)\n'
     '    floor = float(limits["max_symbol_pos"])\n'
     '    return min(floor, raw), raw, raw > floor + 1e-12\n'),
], label="exposure.py")

# ============ 3. d/gate/plan_snapshot.py ============
ps = QUANT / "d" / "gate" / "plan_snapshot.py"
patch(ps, [
    # 3a. level_effect 签名加 sym_floor
    ('def level_effect(throttle: dict | None, base: float, hard_cap: float,\n'
     '                 holdings_n: int) -> dict:',
     'def level_effect(throttle: dict | None, base: float, hard_cap: float,\n'
     '                 holdings_n: int, sym_floor: float | None = None) -> dict:'),
    # 3b. rows 的 symbol_cap 也吃硬顶（显示口径与下单口径一致）
    ('            "symbol_cap": derived_symbol_cap(base, lam, holdings_n),\n',
     '            "symbol_cap": (min(sym_floor, derived_symbol_cap(base, lam, holdings_n))\n'
     '                           if sym_floor is not None\n'
     '                           else derived_symbol_cap(base, lam, holdings_n)),\n'),
    # 3c. build_snapshot 调用带上硬顶
    ('    ladder = level_effect(throttle, base, hard_cap, holdings_n)\n',
     '    ladder = level_effect(throttle, base, hard_cap, holdings_n,\n'
     '                          sym_floor=float(limits["max_symbol_pos"]))\n'),
    # 3d. 快照 hard 段带上单票硬顶（p17 复算要读它）
    ('            "hard": {"max_total_pos": limits["max_total_pos"],\n'
     '                     "max_industry_pos": hard_cap},',
     '            "hard": {"max_total_pos": limits["max_total_pos"],\n'
     '                     "max_industry_pos": hard_cap,\n'
     '                     "max_symbol_pos": float(limits["max_symbol_pos"])},'),
], regex_pairs=[
    # 3e. 模块 docstring 的「硬顶截断」章节改写为 HR-117 后口径
    (r'## 一个必须被看见的计算：硬顶截断.*?算出来。\n',
     '## 一个必须被看见的计算：硬顶截断\n'
     '\n'
     'v2.8.31 / HR-117（老板 2026-12-04 两点口径）落地后：\n'
     '  · 单票门：chain.max_symbol_pos default 0.40——单票占比不得超过总仓位（所有资金）\n'
     '    的 40%；档位派生值 base×λ÷N 同样被它截顶（N=2 满仓 0.50 → 0.40）。\n'
     '  · 全局累计门：chain.max_industry_pos default 1.0——不再承担「总敞口门」角色，\n'
     '    四档目标总敞口回归 full_exposure_base×λ（100%/85%/65%/50% 真正生效）；\n'
     '    禁杠杆由 max_total_pos=1.0 把守。\n'
     '\n'
     '`level_effect()` 仍逐档算 `min(硬顶, base×λ)`：四档结果相同就置\n'
     '`ladder_effective=false` 并写明原因，看板据此显示黄条——这条自证逻辑保留，\n'
     '防止将来有人把全局门改回去时悄悄复发。\n'),
], label="plan_snapshot.py")

# ============ 4. scripts/probes/p17_trade_channel.py ============
p17 = QUANT / "scripts" / "probes" / "p17_trade_channel.py"
patch(p17, [
    ('            want = derived_symbol_cap(base, lam, n)\n',
     '            # HR-117：单票生效上限 = min(兜底硬顶, base×λ÷N)，与 effective_limits 同口径\n'
     '            _sym_floor = float(snap["limits"]["hard"].get("max_symbol_pos", 1.0))\n'
     '            want = min(_sym_floor, derived_symbol_cap(base, lam, n))\n'),
    ('                return _fail("单票上限与 base×λ÷N 不符",\n'
     '                             expect=f"{want:.6f}（base {base} × λ {lam} ÷ N {n}）",',
     '                return _fail("单票上限与 min(硬顶, base×λ÷N) 不符",\n'
     '                             expect=f"{want:.6f}（min(硬顶 {_sym_floor:.2f}, base {base} × λ {lam} ÷ N {n}）",'),
], label="p17_trade_channel.py")

# ============ 全部编译自检 ============
import py_compile
for f in (cfg, exp, ps, p17):
    py_compile.compile(str(f), doraise=True)
    print(f"[COMPILE OK] {f.name}")
print("[DONE] 四处补丁全部落盘并通过语法编译")
