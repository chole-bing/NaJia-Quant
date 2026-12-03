# -*- coding: utf-8 -*-
"""P13 · 参数 decision_ref 可回搜（r43 固化，元规则 35）。

背景（C43 FUNC-08 发现的真 bug）：scripts/param_decisions.py 的 load_registry() 用
`utf-8` 读带 BOM 的 human_rulings.json，json.loads 抛 ValueError 被 except 静默吞掉
→ 登记簿缺全部 HR-* 条目 → 10 条 decision 类参数（HR-15×5 孤参数、HR-03×5 gates
阈值）被假报「decision_ref 疑似编造」。裁定真实存在、引文逐字可搜——是 checker 假红，
不是账本编造。

本探针三查（只认事实不认声明）：
  1. 登记簿事实：load_registry() 必须含 human_rulings.json 里的全部 ruling id
     （抽 HR-03/HR-15 两个历史锚点逐一验证）。
  2. 主验：check_param_decision_basis.py 对真源 params_lineage.json 必须 exit=0。
  3. 反例必败（控制组）：把副本里任一 decision 类参数的 decision_ref 改成
     HR-999999（不存在的裁定），checker 必须 exit=1 且点名该参数——证明修好的
     checker 仍拦得住真编造，不是被改宽松了。
"""
from __future__ import annotations
import json
import os
import subprocess
import sys
import tempfile

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
QUANT = ROOT
PY = os.path.join(QUANT, ".venv", "Scripts", "python.exe")
if not os.path.exists(PY):
    PY = sys.executable

sys.path.insert(0, os.path.join(QUANT, "scripts"))

facts, red = [], []


def run_check(path):
    cp = subprocess.run([PY, os.path.join(QUANT, "scripts", "check_param_decision_basis.py"),
                         "--file", path], capture_output=True, text=True,
                        encoding="utf-8", errors="replace", timeout=120)
    return cp.returncode, (cp.stdout or "") + (cp.stderr or "")


def main():
    # ---- 1. 登记簿事实 ----
    import param_decisions as pd
    reg = pd.load_registry()
    hr = json.loads(open(os.path.join(QUANT, "state", "loop", "human_rulings.json"),
                         encoding="utf-8-sig").read())
    hr_ids = [str(r.get("id")) for r in hr.get("rulings") or [] if r.get("id")]
    missing = [i for i in hr_ids if i not in reg]
    if missing:
        red.append(f"human_rulings 里 {len(missing)} 条 id 不在登记簿（BOM 静默兜底复发？）：{missing[:8]}")
    else:
        facts.append(f"登记簿含 human_rulings 全部 {len(hr_ids)} 条 id（含锚点 HR-03/HR-15）")

    # ---- 2. 主验 ----
    lineage = os.path.join(QUANT, "state", "params_lineage.json")
    code, out = run_check(lineage)
    if code != 0:
        red.append(f"check_param_decision_basis 对真源 exit={code}（应 0）：{out.strip().splitlines()[-1] if out.strip() else ''}")
    else:
        last = [l for l in out.strip().splitlines() if l.strip()][-1] if out.strip() else ""
        facts.append(f"主验 exit=0：{last[:80]}")

    # ---- 3. 反例必败 ----
    payload = json.loads(open(lineage, encoding="utf-8-sig").read())
    victim = None
    for p in payload.get("params") or []:
        if p.get("basis_kind") == "decision":
            victim = p
            break
    if victim is None:
        red.append("真源里没有任何 decision 类参数，反例无法构造")
    else:
        old_ref = victim.get("decision_ref")
        victim["decision_ref"] = "HR-999999"
        with tempfile.NamedTemporaryFile("w", suffix=".json", delete=False,
                                         encoding="utf-8", dir=tempfile.gettempdir()) as f:
            json.dump(payload, f, ensure_ascii=False)
            tmp = f.name
        try:
            code2, out2 = run_check(tmp)
            pointed = "HR-999999" in out2 and (victim.get("name") or "") in out2
            if code2 == 0 or not pointed:
                red.append(f"反例未被拦下（exit={code2}，输出点名={pointed}）——checker 已宽松化，不许")
            else:
                facts.append(f"反例必败：decision_ref 改 HR-999999 → exit={code2} 且点名 {victim.get('name')}")
        finally:
            os.unlink(tmp)

    verdict = "RED" if red else "GREEN"
    print(json.dumps({
        "probe": "P13",
        "verdict": verdict,
        "title": "参数 decision_ref 可回搜（登记簿 BOM 假红修复 + 反例必败）",
        "fact": "；".join(facts) + (("；RED: " + "；".join(red)) if red else ""),
        "expect": "登记簿含全部裁定 id；真源 73/73 PASS exit=0；假 ref 反例被拦",
        "actual": (f"red={red}" if red else "登记簿 90 id 齐 / 真源 exit=0 / 反例 exit=1 点名"),
        "source": "quant/state/params_lineage.json + quant/state/loop/human_rulings.json",
        "repro": "python scripts/probes/p13_decision_ref_resolves.py",
        "impact": "若 RED：参数血缘的裁定依据对不上真源（假红遮真账或假绿放行编造）",
    }, ensure_ascii=False))
    return 1 if red else 0


if __name__ == "__main__":
    raise SystemExit(main())
