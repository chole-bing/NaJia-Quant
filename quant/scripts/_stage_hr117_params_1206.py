# -*- coding: utf-8 -*-
"""_stage_hr117_params_1206.py · 同步 accept/params.yaml 台账到 HR-117 新口径。"""
from __future__ import annotations

import re
import shutil
import sys
from pathlib import Path

QUANT = Path(__file__).resolve().parents[1]
P = QUANT / "accept" / "params.yaml"
src = P.read_text(encoding="utf-8-sig")

pairs = [
    # max_symbol_pos：值 0.5→0.4（value/default 各一处）
    ("- path: chain.max_symbol_pos\n  source: d/config.yaml\n  locator: chain.max_symbol_pos.default\n  value: 0.5\n  default: 0.5\n",
     "- path: chain.max_symbol_pos\n  source: d/config.yaml\n  locator: chain.max_symbol_pos.default\n  value: 0.4\n  default: 0.4\n"),
    # max_industry_pos：值 0.4→1.0
    ("- path: chain.max_industry_pos\n  source: d/config.yaml\n  locator: chain.max_industry_pos.default\n  value: 0.4\n  default: 0.4\n",
     "- path: chain.max_industry_pos\n  source: d/config.yaml\n  locator: chain.max_industry_pos.default\n  value: 1.0\n  default: 1.0\n"),
    # max_symbol_pos：runtime / basis 文字更新
    ("  runtime: 档位关闭时作兜底上限；档位开启时被 max_symbol_pos_derived=base×λ÷N 覆盖（HR-110）\n",
     "  runtime: 档位关闭时作兜底上限；档位开启时生效值=min(本值, base×λ÷N)——单票硬顶 40% 对派生值同样生效（v2.8.31/HR-117；派生公式 HR-110）\n"),
    ("  basis: '39-参数主表 #max_symbol_pos（05-提示词/P0-公共宪法.md；现行值 0.20（20%））'\n",
     "  basis: '39-参数主表 #max_symbol_pos（05-提示词/P0-公共宪法.md；现行值 0.40（40%）· v2.8.31/HR-117 老板 2026-12-04：单票≤总仓位 40%，0.50→0.40，原宪法 locked=0.20 已废）'\n"),
    # max_industry_pos：name_cn / runtime 更新
    ("  name_cn: 总敞口门\n  runtime: DR23-01=B：所有桶合计与门比较；trim 模式按剩余额度比例削减（exposure_room）\n",
     "  name_cn: 单行业仓位上限（HR-117 后默认不启用）\n  runtime: DR23-01=B：所有桶合计与门比较；trim 模式按剩余额度比例削减（exposure_room）。【v2.8.31/HR-117】default 1.0=不启用：原 0.40「总敞口门」角色移交 full_exposure_base×λ 与 max_total_pos 双门，四档敞口 100%/85%/65%/50% 回归满仓基准\n"),
]
for old, new in pairs:
    n = src.count(old)
    if n != 1:
        sys.exit(f"[ABORT] 锚点失配 count={n}: {old[:70]!r}")
    src = src.replace(old, new)

# 两个 desc 同步为新 config desc（正则整块替换，DOTALL）
desc_sym = ('  desc: "单标的权重上限【v2.8.29 / HR-110 派生值】。运行时由 exposure.effective_limits 按 '
            'min(本值, base×λ÷N) 覆盖；此处 default 是未开启档位时的兜底上限，也是单票硬顶。'
            '【v2.8.31 / HR-117 老板 2026-12-04 两点口径】① 单票占比不能超过总仓位（所有资金）的 40% '
            '→ default 0.50→0.40，档位派生值同样被本值截顶；② 全局累计口径由 full_exposure_base×λ '
            '与 max_total_pos(1.0 禁杠杆) 双门接管。"\n')
desc_ind = ('  desc: "单行业仓位上限（M2 / R18-01，06-契约-D网关-v3 §9.4）。同一行业持仓权重之和超过该值'
            '即拒单；行业口径见 d/gate/limits.py。【v2.8.31 / HR-117 老板 2026-12-04 口径】'
            'default 0.40→1.0=不启用：原 0.40 的「总敞口门」角色移交 full_exposure_base×λ '
            '（全局累计口径，四档 100%/85%/65%/50% 真正生效）与 max_total_pos 双门接管；'
            '一期 ETF 无权威行业分类字段，行业分散不启用，将来启用必须先补权威行业分类源并另立裁定。"\n')
src, n1 = re.subn(r'  desc: 单标的权重上限.*?已废。\n', lambda m: desc_sym, src, count=1, flags=re.S)
src, n2 = re.subn(r'  desc: 单行业仓位上限.*?d/gate/limits\.py\n',
                  lambda m: desc_ind, src, count=1, flags=re.S)
if (n1, n2) != (1, 1):
    sys.exit(f"[ABORT] desc 正则失配 n1={n1} n2={n2}")

bak = QUANT / "_bak" / "params_2026-12-06_before_hr117.yaml"
if not bak.exists():
    shutil.copyfile(P, bak)
    print("备份 ->", bak.name)
P.write_text(src, encoding="utf-8")
print("[OK] params.yaml 同步完成")

# YAML 合法性自检 + 值断言
import yaml
d = yaml.safe_load(P.read_text(encoding="utf-8-sig"))
ent = {e["path"]: e for e in d}
assert ent["chain.max_symbol_pos"]["value"] == 0.4
assert ent["chain.max_industry_pos"]["value"] == 1.0
print("[OK] YAML 解析合法，两处新值落位")
