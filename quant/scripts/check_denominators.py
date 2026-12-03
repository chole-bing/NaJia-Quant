# -*- coding: utf-8 -*-
"""R15-12@backlog：分母单一真源巡检（多来源不一致 = 0 才算过）。

单一真源（只有这两处，其余一切分母必须从它们派生或直接引用）：
    C1  state/loop/baseline.json :: selftest.total   —— 自检项分母
    C2  d/config.yaml            :: 参数节点（含 default 的节点）—— 参数分母
        · C2_count   = 参数节点数
        · C2_locked  = 其中 locked=true 的条数
        · C2_kind    = 按 kind 分组计数

被检查的展示层（每一层都必须与 C1 / C2 对得上）：
    L1 accept/params.yaml       counts.resolved / counts.expected / counts.by_source 之和 / why 里的分源条数
    L2 state/params_six_fields.json  total / len(rows) / stat 的分母
    L3 d/param_docs.json       _meta.count / coverage.*
    L4 state/gate_report.json  covered / resolved
    L5 accept/params.yaml      每行 default/range 与 d/config.yaml 逐值一致（值口径，不是条数）

退出码：0 = 0 处不一致 / 1 = 有 / 2 = 前置缺失
跑法：.venv\\Scripts\\python.exe scripts/check_denominators.py
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

import yaml

QUANT = Path(__file__).resolve().parents[1]
BASELINE = QUANT / "state" / "loop" / "baseline.json"
CFG = QUANT / "d" / "config.yaml"
PARAMS = QUANT / "accept" / "params.yaml"
SIX = QUANT / "state" / "params_six_fields.json"
DOCS = QUANT / "d" / "param_docs.json"
GATE = QUANT / "state" / "gate_report.json"
# e/config.py 直接暴露的常量只有这三个；INIT_CAPITAL 由 d/config.yaml::cost 承载（见 R16-03）
E_CONST_KEYS = ("COMMISSION_RATE", "SLIPPAGE_TICKS", "MIN_COMMISSION")


def _walk(node, prefix=""):
    out = []
    if not isinstance(node, dict):
        return out
    if "default" in node:
        return [(prefix, node)]
    for k, v in node.items():
        if isinstance(v, dict):
            out += _walk(v, f"{prefix}.{k}" if prefix else str(k))
    return out


def main() -> int:
    for p in (BASELINE, CFG, PARAMS, SIX, DOCS):
        if not p.is_file():
            print(f"[FAIL] 缺前置文件 {p}")
            return 2

    bad, blocked, ok = [], [], []

    base = json.loads(BASELINE.read_text(encoding="utf-8-sig"))
    st = base.get("selftest") or {}
    c1 = st.get("total")
    ok.append(f"C1 baseline.selftest.total = {c1}")
    if c1 is None:
        bad.append("baseline.json 没有 selftest.total（自检分母无真源）")
    else:
        s = (st.get("pass") or 0) + len(st.get("failed") or [])
        if s != c1:
            bad.append(f"baseline 内部不一致：pass+failed={s} != total={c1}")
        # C1b（r50 新增）：分母不仅要「只有一个出处」，还要「跑得出来」。
        # 实测 baseline.selftest.total=399，而它声称的产出脚本 `_selftest_all.py`
        # 在整仓**根本不存在**（find 全仓 0 命中）。也就是说 399/399 这个数
        # 现在无法被任何命令复现——和「销账写了命令但没跑过」是同一类病：
        # 数字有出处 ≠ 数字可复算。只在 JSON 内部自洽（pass+failed==total）不算。
        _producer = QUANT / "_selftest_all.py"
        if not _producer.is_file():
            # 备份目录里的同名副本不算产出脚本——它只是历史存档，不是「现在能跑出这个数」。
            # 实测：全仓唯一一份在 c/w4/_backup/20261117-115334/_selftest_all.py。
            alt = [p for p in QUANT.glob("**/_selftest_all.py")
                   if not any(seg in {"_backup", "_bak", ".venv", "node_modules"}
                              for seg in p.parts)]
            if not alt:
                bad.append(
                    "C1b baseline.selftest.total 没有可运行的产出脚本："
                    f"{_producer.name} 在整个工作区都不存在（find 0 命中）→ "
                    f"{c1}/{c1} 无法复现，只能当历史存档数，不许当本轮验收数")
            else:
                ok.append(f"C1b 自检产出脚本 = {alt[0].relative_to(QUANT)}")
        else:
            ok.append("C1b 自检产出脚本 = _selftest_all.py（存在）")

    cfg = yaml.safe_load(CFG.read_text(encoding="utf-8"))
    nodes = _walk(cfg)
    # 参数分母 = d/config.yaml 节点 + d/f/registry.yaml 的 factors[].params + 聚合项 f.__enabled__
    #
    # r50 修（R49-08 根因）：原式还 `+ len(E_CONST_KEYS)`，把 e/config.py 的
    # COMMISSION_RATE / SLIPPAGE_TICKS / MIN_COMMISSION 当成**3 个独立参数**计入分母，
    # 于是分母恒为 72，而台账恒为 69 —— 12 处「展示层不一致」全部由这一个错式子派生。
    # 实测：这三项在台账里已以 cost.* 的身份存在（source=d/config.yaml），
    # e/config.py 里只是**启动期镜像**（其 43 行 COST_KEYS 与 64–66 行运行期覆盖可证：
    # 真源是 d/config.yaml::cost，镜像值必须与之一致，不一致加载即 ValueError）。
    # 所以正确做法不是把它们加进分母，而是**校验镜像与真源同值**（见 C3）。
    reg = yaml.safe_load((QUANT / "d" / "f" / "registry.yaml").read_text(encoding="utf-8"))
    reg_n = sum(len(f.get("params") or {}) for f in (reg.get("factors") or [])) + 1
    c2 = len(nodes) + reg_n
    c2_locked = sum(1 for _, n in nodes if n.get("locked"))
    kinds = {}
    for _, n in nodes:
        kinds[n.get("kind") or "(空)"] = kinds.get(n.get("kind") or "(空)", 0) + 1
    ok.append(f"C2 参数分母 = d/config.yaml {len(nodes)} + registry {reg_n} = {c2}"
              f"（d 侧 locked {c2_locked}）；e/config.py 的 {len(E_CONST_KEYS)} 个成本常量是镜像，不计入分母")

    # C3（新增）：镜像必须与真源同值。镜像漂了就是「页面显示 0.0003、实际按 0.0005 收佣」。
    import re as _re
    _py_src = (QUANT / "e" / "config.py").read_text(encoding="utf-8")
    _mirror_bad = []
    _pmap = {r.get("path"): r.get("value")
             for r in (yaml.safe_load(PARAMS.read_text(encoding="utf-8")).get("params") or [])}
    for _k in E_CONST_KEYS:
        _m = _re.search(rf"^{_k}\s*=\s*([^#\r\n]+)", _py_src, _re.M)
        if not _m:
            _mirror_bad.append(f"{_k}: e/config.py 里找不到模块级赋值")
            continue
        try:
            _pv = yaml.safe_load(_m.group(1).strip())
        except Exception:                       # noqa: BLE001
            _mirror_bad.append(f"{_k}: 字面量无法解析（{_m.group(1).strip()[:30]}）")
            continue
        _tv = _pmap.get(f"cost.{_k}")
        if _tv is None:
            _mirror_bad.append(f"{_k}: 台账里没有 cost.{_k}（镜像没有真源落点）")
        elif float(_pv) != float(_tv):
            _mirror_bad.append(f"{_k}: 镜像 {_pv} != 真源 cost.{_k} {_tv}")
    if _mirror_bad:
        bad.append("C3 e/config.py 成本常量镜像与真源不一致：" + "；".join(_mirror_bad))
    else:
        ok.append(f"C3 e/config.py {len(E_CONST_KEYS)} 个成本常量镜像与 cost.* 同值（校验通过）")
    ok.append(f"C2 kind 分布 = {kinds}")

    pdoc = yaml.safe_load(PARAMS.read_text(encoding="utf-8"))
    cnt = pdoc.get("counts") or {}
    rows = pdoc.get("params") or []
    resolved, expected = cnt.get("resolved"), cnt.get("expected")
    by_src = cnt.get("by_source") or {}
    if resolved != len(rows):
        bad.append(f"L1 params.yaml counts.resolved={resolved} != len(params)={len(rows)}")
    if resolved != c2:
        bad.append(f"L1 params.yaml resolved={resolved} != C2 d/config.yaml 节点数={c2}"
                   "（两处都能当分母 → 必须同源）")
    if expected != resolved:
        bad.append(f"L1 params.yaml expected={expected} != resolved={resolved}")
    if by_src and sum(by_src.values()) != resolved:
        bad.append(f"L1 params.yaml by_source 之和={sum(by_src.values())} != resolved={resolved}")
    why = str(pdoc.get("why") or "")
    if by_src:
        for k, v in by_src.items():
            if f"{k} {v}" not in why:
                bad.append(f"L1 params.yaml why 里的分源条数没写 {k} {v}（说明文字与现数不同源）")

    six = json.loads(SIX.read_text(encoding="utf-8-sig"))
    if six.get("total") != len(six.get("rows") or []):
        bad.append(f"L2 six_fields.total={six.get('total')} != len(rows)={len(six.get('rows') or [])}")
    if six.get("total") != c2:
        bad.append(f"L2 six_fields.total={six.get('total')} != C2={c2}")
    for f, s in (six.get("stat") or {}).items():
        if "/" in str(s) and str(s).split("/")[1] != str(six.get("total")):
            bad.append(f"L2 six_fields.stat.{f}={s} 的分母不是 total={six.get('total')}")

    docs = json.loads(DOCS.read_text(encoding="utf-8-sig"))
    meta = docs.get("_meta") or {}
    keys = [k for k in docs if not k.startswith("_")]
    if meta.get("count") != len(keys):
        bad.append(f"L3 param_docs._meta.count={meta.get('count')} != 实际条目={len(keys)}")
    if meta.get("count") != c2:
        bad.append(f"L3 param_docs._meta.count={meta.get('count')} != C2={c2}")
    cov = meta.get("coverage") or {}
    if cov and cov.get("resolved") != meta.get("count"):
        bad.append(f"L3 coverage.resolved={cov.get('resolved')} != count={meta.get('count')}")

    # L4：covered/resolved 嵌套在 param_coverage 下；缺数据必须 BLOCKED（exit=2），
    # 不许静默跳过（R35-02 修复：原先 gate.get("covered") 顶层取到 None 被静默跳过）
    if GATE.is_file():
        gate = json.loads(GATE.read_text(encoding="utf-8-sig"))
        pc = gate.get("param_coverage")
        if not isinstance(pc, dict):
            blocked.append("L4 gate_report 缺 param_coverage 对象（BLOCKED）")
        else:
            for key in ("covered", "resolved"):
                v = pc.get(key)
                if v is None:
                    blocked.append(f"L4 gate_report.param_coverage.{key} 缺失或为 null（BLOCKED）")
                elif v != c2:
                    bad.append(f"L4 gate_report.param_coverage.{key}={v} != C2={c2}")
            ok.append(f"L4 gate_report covered={pc.get('covered')} resolved={pc.get('resolved')}")
    else:
        blocked.append(f"L4 gate_report 文件不存在 {GATE}（BLOCKED）")

    # L5 值口径：params.yaml 每行 default 必须等于 d/config.yaml 同名节点 default
    cfgmap = {p: n.get("default") for p, n in nodes}
    drift = 0
    for row in rows:
        path = row.get("path")
        if path in cfgmap:
            a, b = row.get("default"), cfgmap[path]
            if isinstance(a, (int, float)) and isinstance(b, (int, float)):
                if abs(float(a) - float(b)) > 1e-12:
                    drift += 1
            elif a != b:
                drift += 1
    if drift:
        bad.append(f"L5 params.yaml 有 {drift} 行 default 与 d/config.yaml 不一致")
    ok.append(f"L5 params.yaml ↔ d/config.yaml 值漂移 = {drift} 行")

    print("== 单一真源 ==")
    for x in ok:
        print("  " + x)
    print("== 巡检结果 ==")
    for b in blocked:
        print("   ⛔ " + b)
    print(f"  展示层不一致：{len(bad)} 处")
    for b in bad:
        print("   ✗ " + b)
    if blocked:
        return 2
    if bad:
        return 1
    print("[PASS] 0 处不一致：分母只有 baseline.selftest.total 与 d/config.yaml 两个出处")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
