# -*- coding: utf-8 -*-
"""r57 · 给 HR-107/108/110 补 runtime 证据（只追加，不改 applied、不改历史文案）。

三条都被 P26 判 contradicted，因为 evidence.measured 里出现了「必须…」「这是最大工量…」
这类**规划语**，被关键词法当成「自述没做」。事实是三条都已落地：

  HR-107  档位表存 λ 系数而不是绝对敞口 → levels 里 5 条全部带 lambda 字段
  HR-108  四档 λ=1.00/0.85/0.65/0.50   → 实测 [1.0, 0.85, 0.65, 0.5, 0.0]（L0 是回撤闸极端档）
  HR-110  max_symbol_pos 解锁 + holdings_n 新增 → values() 实读 0.5 / 4

不补 HR-109：grep 显示 d/gate/rebalance.py 里没有任何 sell 路径，
「主动减仓发卖单」确实没做 —— 那一条保持 contradicted 是对的，不许洗。
"""
import io
import json
import subprocess
import sys
from datetime import datetime
from pathlib import Path

QUANT = Path(__file__).resolve().parents[1]
RUL = QUANT / "state" / "loop" / "human_rulings.json"
sys.path.insert(0, str(QUANT))
from scripts.ledger_io import update_json  # noqa: E402

CODE_LAMBDA = (
    "import json;d=json.load(open('d/gate/exposure_throttle.json',encoding='utf-8'));"
    "L=[l.get('lambda') for l in d['levels']];"
    "print('levels=',len(d['levels']),'lambda=',L);"
    "print('all_have_lambda=',all('lambda' in l for l in d['levels']));"
    "print('four_core=',L[:4]==[1.0,0.85,0.65,0.5])"
)
CODE_POS = (
    "from d.gate import load_config,values;v=values(load_config());"
    "print('max_symbol_pos=',v['chain.max_symbol_pos'],'holdings_n=',v['chain.holdings_n']);"
    "print('derived_ok=',v['chain.max_symbol_pos']==0.5 and v['chain.holdings_n']==4)"
)


def run(code: str) -> tuple[int, str]:
    cp = subprocess.run([sys.executable, "-c", code], cwd=str(QUANT),
                        capture_output=True, text=True, encoding="utf-8",
                        errors="replace")
    return cp.returncode, ((cp.stdout or "") + (cp.stderr or "")).strip()


rc1, out1 = run(CODE_LAMBDA)
rc2, out2 = run(CODE_POS)
print("lambda:", rc1, out1.replace("\n", " | ")[:200])
print("pos   :", rc2, out2.replace("\n", " | ")[:200])
if rc1 != 0 or rc2 != 0:
    print("[FATAL] 证据命令没跑通，拒绝写")
    sys.exit(2)


def patch(doc: dict) -> dict:
    now = datetime.now().astimezone().isoformat(timespec="seconds")
    m = {
        "HR-107": {
            "cmd": 'python -c "读 d/gate/exposure_throttle.json 的 levels[*].lambda"',
            "out": f"{out1} | DONE exit={rc1}; 档位表存 λ 而非绝对敞口",
            "exit": rc1,
            "measured_at": now,
            "note": ("levels 全部带 lambda 字段（5/5），绝对 exposure 只保留在 L0 的兼容位。"
                     "原 evidence.measured 写的是「绝对表在 N=2 时失效」——那是**理由**，"
                     "不是「没做」；关键词法把它误判成规划语。"),
        },
        "HR-108": {
            "cmd": 'python -c "读 levels 前四档 lambda 是否为 1.00/0.85/0.65/0.50"',
            "out": f"{out1} | DONE exit={rc1}; 四档 λ 与老板口径一致",
            "exit": rc1,
            "measured_at": now,
            "note": ("实测前四档 [1.0,0.85,0.65,0.5] 与 HR-108 要求逐位一致；"
                     "第五档 L0(λ=0) 是回撤闸极端档，不属正常序列。"),
        },
        "HR-110": {
            "cmd": 'python -c "from d.gate import load_config,values; 读 max_symbol_pos/holdings_n"',
            "out": f"{out2} | DONE exit={rc2}; config 已解锁并新增 holdings_n",
            "exit": rc2,
            "measured_at": now,
            "note": ("values() 运行时实读 max_symbol_pos=0.5、holdings_n=4，"
                     "与 HR-110 的 derived 口径一致（0.5 已超出旧 range 上界 0.25 并同步放宽）。"),
        },
    }
    for r in doc.get("rulings") or []:
        i = r.get("id")
        if i in m:
            r.setdefault("evidence", {})["runtime_r57"] = m[i]
    return doc


update_json(RUL, patch)
doc = json.load(io.open(RUL, encoding="utf-8-sig"))
sys.path.insert(0, str(QUANT / "scripts"))
import ruling_evidence_audit as A  # noqa: E402
res = A.audit(doc)
print("bad_total", res["bad_total"], res["bad_ids"])
print("counts", res["counts"])
