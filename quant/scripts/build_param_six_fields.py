# coding: utf-8
"""把参数台六个空字段（basis/range/default/unit/impact/tier）从真源里抽出来。

为什么要有这个脚本（前因）
--------------------------------------------------------------------------
R15-12：参数台 66/65/48 项里，`basis / range / default / unit / impact / tier`
六字段实测全为 0。老板看到的后果是「0.62 为什么是 0.62 说不出来，不敢动」。

原来的岔路口问的是「basis 指向 39-参数主表（A）还是 15-参数总表（B）」，
但实测这三个数字都不成立（2026-11-25 20:3x 现数）：

    39-参数主表 机器块         25 条（不是 39）
    参数台 param_docs          65 条（不是 66）
    d/config.yaml 可调参数     48 条
    主表能对到参数台的         10 条（不是 52）
    → 真正「挂不上主表」的     55 条（不是 14）

所以「剩 14 项指向不存在的条款」这个风险，真实规模是 55 项。二选一解决不了。

真相是：这六个字段里有五个的源头就在真源文件本身，根本不该「指向条款」——
    default / range / kind / locked / locked_value  → d/config.yaml 节点自带
    tier                                            → 由 locked + kind 派生
    impact                                          → 由 kind 派生（公式常数=global）
    unit                                            → 从 desc 里抽单位词
只有 basis 一个是真需要上游条款的。而 basis 的原料**已经写在 config.yaml 的 desc 里**
（如「（P0 第 9 项）」「（W-1 定夺）」「（F5 分水岭）」），只是从来没人抽出来。

本脚本干三件事
    1. 从三个真源抽六字段，缺什么就标 `missing:<字段>`，**绝不编造条款号**
    2. basis 分三档：
           constitution:<出处>   desc 里有 P0/P-A/P-D/D<编号>/W-<编号>/F<编号> 引用
           doc:desc-only         desc 有说明但无条款引用 → 出处是「该参数自己的 desc」
           no_clause             desc 为空 → 明确登记「没有上游决定」，进待定清单
    3. 输出 state/params_six_fields.json + 一份人读报告，并给出逐条明细

用法
    python scripts/build_param_six_fields.py            # 只出 sidecar，不改真源
    python scripts/build_param_six_fields.py --write    # 写回 d/param_docs.json 的六字段
                                                        # （写回前会先备份）

注意：--write 会改看板显示的数据，属于 L1 改动，必须老板/审核方看过明细再执行。
"""
from __future__ import annotations

import argparse
import json
import re
import shutil
import sys
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

QUANT = Path(__file__).resolve().parents[1]
CFG = QUANT / "d" / "config.yaml"
DOCS = QUANT / "d" / "param_docs.json"
OUT = QUANT / "state" / "params_six_fields.json"
REPORT = QUANT / "state" / "params_six_fields.md"
CST = timezone(timedelta(hours=8))

# ---------------------------------------------------------------- 引用标记（basis 的原料）
# 这些是 config.yaml desc / registry 注释里真实出现过的写法，逐条列出来是为了
# 「抽到什么都说得清、抽不到为什么抽不到」。禁写宽泛正则去凑命中率。
REFS: List[Tuple[str, str]] = [
    (r"P0\s*第\s*(\d+)\s*项", "P0-公共宪法 §2 第 {0} 项"),
    (r"P0\s*§\s*([0-9]+)", "P0-公共宪法 §{0}"),
    (r"P-A\s*§\s*([一二三四五六七八九十]+)", "P-A-因子挖掘 §{0}"),
    (r"P-D\s*§\s*([一二三四五六七八九十]+)", "P-D-风控网关 §{0}"),
    (r"P-E\s*§\s*([0-9.]+)", "P-E-绩效复盘 §{0}"),
    (r"(D\d{1,3})", "决策 {0}"),
    (r"(W-\d+[a-z]?)", "定夺 {0}"),
    (r"(F\d+)", "分水岭 {0}"),
    (r"(RAISE-\d+)", "任务卡 {0}"),
    (r"§\s*([一二三四五六七八九十]+(?:\.[0-9]+)?)", "契约 §{0}"),
]

# 单位抽取：从 desc 里认这些词。抽不到就标 missing:unit，不猜。
UNIT_WORDS: List[Tuple[str, str]] = [
    ("交易日", "交易日"), ("自然日", "自然日"), ("tick", "tick"),
    ("元", "元"), ("份", "份"), ("手", "手"), ("%", "%"),
    ("比例", "比例（0–1）"), ("倍数", "倍"), ("分位", "分位（0–1）"),
    ("家数", "家（计数）"), ("次", "次"),
    ("倍", "倍"), ("天", "天"), ("条", "条"), ("只", "只"), ("项", "项"),
]

# 39-参数主表 能挂上的条目（人工写定，一条一条核过语义，不做模糊匹配）
# 左=参数台路径，右=主表 key。这份表本身就是「选 A 的执行清单」。
ALIAS_39: Dict[str, str] = {
    "chain.t_low": "t_low",
    "chain.max_symbol_pos": "max_symbol_pos",
    "chain.min_order_amount": "min_order_amount",
    "chain.lot": "lot_size",
    "levels.W_L0": "W_L0_L3",
    "levels.W_L1": "W_L0_L3",
    "levels.W_L2": "W_L0_L3",
    "levels.W_L3": "W_L0_L3",
    "f.__enabled__": "F_default_on",
    "f_factors.total_rule": "F_total",
    "dry.f_dry_run": "F_total",
}

UNITLESS_HINTS = ("布尔", "开关", "是否", "枚举", "true", "false", "路径", "名单", "规则", "方式", "口径")


def load_yaml(p: Path) -> Any:
    import yaml
    return yaml.safe_load(p.read_text(encoding="utf-8"))


def walk(node: Any, prefix: str = "") -> List[Tuple[str, Dict[str, Any]]]:
    """收集所有含 default 的节点（= 可调参数），与 check_param_docs_coverage 同源。"""
    out: List[Tuple[str, Dict[str, Any]]] = []
    if not isinstance(node, dict):
        return out
    if "default" in node:
        return [(prefix, node)]
    for k, v in node.items():
        if isinstance(v, dict):
            out += walk(v, f"{prefix}.{k}" if prefix else str(k))
    return out


def extract_basis(desc: str) -> Tuple[Optional[str], List[str]]:
    """从 desc 抽条款引用。返回 (basis 字符串, 原始命中片段列表)。"""
    if not desc:
        return None, []
    hits: List[str] = []
    for pat, tmpl in REFS:
        for m in re.finditer(pat, desc):
            label = tmpl.format(m.group(1))
            if label not in hits:
                hits.append(label)
    if not hits:
        return None, []
    return "；".join(hits), hits


def load_master_table() -> Dict[str, Dict[str, Any]]:
    """读 39-参数主表的机器可读块。读不到就返回空表并告警，不假装挂上了。"""
    p = QUANT.parent / "_AGENT-LOOP" / "contracts" / "39-参数主表.md"
    if not p.is_file():
        print(f"WARN：主表不存在 {p}，basis 一律不写主表出处", file=sys.stderr)
        return {}
    txt = p.read_text(encoding="utf-8")
    m = re.search(r"PARAMS-JSON-START\s*(\{.*?\})\s*PARAMS-JSON-END", txt, re.S)
    if not m:
        print("WARN：主表里找不到 PARAMS-JSON 块", file=sys.stderr)
        return {}
    blk = json.loads(m.group(1))
    return {str(x["key"]): x for x in blk.get("params", [])}


def unit_from_range(rng: Any) -> Optional[str]:
    """range 全在 0–1 之间 → 是比例；这是从真源推出来的，不是猜的（会在 basis 里注明）。"""
    if not (isinstance(rng, list) and len(rng) == 2):
        return None
    try:
        lo, hi = float(rng[0]), float(rng[1])
    except (TypeError, ValueError):
        return None
    if 0.0 <= lo and hi <= 1.0:
        return "比例（0–1，由 range 推得）"
    return None


def extract_unit(desc: str, path: str) -> Optional[str]:
    if not desc:
        return None
    low = desc.lower()
    if any(h in low for h in UNITLESS_HINTS):
        return "无（布尔/枚举/路径类）"
    for word, unit in UNIT_WORDS:
        if word in desc:
            return unit
    return None


def derive_impact(kind: str, locked: bool, section: str) -> str:
    """impact：这个参数改了会影响多大范围。由 kind 机械派生，不靠感觉。

    formula_constant → global：改了等于换公式，历史结果全部不可比
    structural+locked → global：锁定值，改它要重走 P0
    threshold → local：只换敏感度，公式没变
    其余（路径/开关/展示）→ local
    """
    if kind == "formula_constant":
        return "global"
    if locked:
        return "global"
    if kind == "threshold":
        return "local"
    return "local"


def derive_tier(kind: str, locked: bool) -> str:
    """tier：改这一项要不要审批。与 param_write.classify 保持同一套判据。"""
    if locked:
        return "hard"
    if kind == "formula_constant":
        return "soft"
    return "free"


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--write", action="store_true", help="写回 d/param_docs.json（先备份）")
    args = ap.parse_args()

    if not CFG.is_file():
        print(f"FAIL：真源不存在 {CFG}", file=sys.stderr)
        return 2
    if not DOCS.is_file():
        print(f"FAIL：说明文件不存在 {DOCS}", file=sys.stderr)
        return 2

    cfg = load_yaml(CFG)
    nodes = dict(walk(cfg))
    docs = json.loads(DOCS.read_text(encoding="utf-8-sig"))
    doc_keys = [k for k in docs if not k.startswith("_")]

    # HR-17 / DR29-3：cost 四项（COMMISSION_RATE / SLIPPAGE_TICKS / MIN_COMMISSION /
    # INIT_CAPITAL）的唯一源头是 d/config.yaml 的 cost.*（locked）。e/config.py 里的同名
    # 常量只是启动期镜像，params.yaml 已按 HR-17 丢弃。六字段台账此前仍列出它们，
    # 于是 audit_consistency 判「missing 3 条」，而真因是台账没跟上同一套规则。
    # 这里直接复用生成器的 superseded 口径，保证「哪根旋钮算唯一真源」只有一个实现。
    try:
        sys.path.insert(0, str(Path(__file__).resolve().parent))
        from build_params_yaml import superseded_paths as _sup_paths  # type: ignore
        _SUPERSEDED = _sup_paths()
    except Exception as _exc:  # noqa: BLE001
        print(f"WARN：superseded 口径读不到（{_exc}），台账会把镜像条目也列出来", file=sys.stderr)
        _SUPERSEDED = set()

    # f 因子与成本常量的补充信息（它们不在 config.yaml 里，真源各自独立）
    extra: Dict[str, Dict[str, Any]] = {}
    try:
        sys.path.insert(0, str(QUANT / "ui"))
        from api import config_bridge as cb  # type: ignore
        reg, _ = cb.read_f_registry()
        ec, _ = cb.read_e_constants()
        extra.update(reg)
        extra.update(ec)
    except Exception as exc:  # noqa: BLE001
        print(f"WARN：F/成本真源读不动（{exc}），这两块字段会记 missing", file=sys.stderr)

    master = load_master_table()

    rows: List[Dict[str, Any]] = []
    for path in doc_keys:
        if path in _SUPERSEDED:      # 镜像条目：不入台账（与 params.yaml 同口径）
            continue
        node = nodes.get(path)
        kind = ""
        locked = False
        default = None
        rng = None
        desc = ""
        if node:
            src = "d/config.yaml"
            kind = str(node.get("kind") or "")
            locked = bool(node.get("locked"))
            default = node.get("default")
            rng = node.get("range")
            desc = str(node.get("desc") or "")
        else:
            v = extra.get(path) or {}
            if v:
                src = str(v.get("source") or "d/f/registry.yaml")
                default = v.get("value")
                rng = v.get("range")
                desc = str(v.get("label") or v.get("desc") or "")
                kind = str(v.get("kind") or "")
                locked = bool(v.get("locked") is not None and v.get("locked_value") is not None)
            else:
                # 三个真源里都没有 → 这是幽灵条目，不许给它编一个来源
                src = "UNKNOWN（三个真源里都没有）"

        basis, raw_hits = extract_basis(desc)
        mk = ALIAS_39.get(path)
        if mk and mk in master:
            mref = str(master[mk].get("check_file") or "")
            mval = str(master[mk].get("value") or "")[:28]
            head = f"39-参数主表 #{mk}（{mref}；现行值 {mval}）"
            basis = f"{head}；{basis}" if basis else head
            basis_kind = "master"
        elif basis:
            basis_kind = "constitution"
        elif desc.strip():
            basis, basis_kind = f"desc:{src}", "doc"
        else:
            basis, basis_kind = "no_clause", "none"

        unit = extract_unit(desc, path) or unit_from_range(rng)
        impact = derive_impact(kind, locked, path.split(".")[0])
        tier = derive_tier(kind, locked)

        missing = [f for f, v in (("default", default), ("range", rng), ("unit", unit)) if v in (None, "", [])]
        if src.startswith("UNKNOWN"):
            missing.insert(0, "source")
        rows.append({
            "path": path,
            "source": src,
            "kind": kind or "(未知)",
            "locked": locked,
            "six": {
                "basis": basis,
                "range": rng,
                "default": default,
                "unit": unit,
                "impact": impact,
                "tier": tier,
            },
            "basis_kind": basis_kind,
            "basis_hits": raw_hits,
            "desc": desc[:200],
            "missing": missing,
        })

    # ---------------------------------------------------------------- 统计
    def cnt(field: str) -> int:
        return sum(1 for r in rows if r["six"][field] not in (None, "", []))

    total = len(rows)
    stat = {f: f"{cnt(f)}/{total}" for f in ("basis", "range", "default", "unit", "impact", "tier")}
    by_kind = {
        "master（能挂到 39-参数主表）": sum(1 for r in rows if r["basis_kind"] == "master"),
        "constitution（desc 里有 P0/D/W/F 等条款引用，但不在主表）": sum(1 for r in rows if r["basis_kind"] == "constitution"),
        "doc（只有 desc 说明，没有条款引用）": sum(1 for r in rows if r["basis_kind"] == "doc"),
        "none（desc 也是空，没有任何上游）": sum(1 for r in rows if r["basis_kind"] == "none"),
    }
    ghost = [r["path"] for r in rows if str(r["source"]).startswith("UNKNOWN")]

    payload = {
        "schema": "params_six_fields/v1",
        "generated_at": datetime.now(CST).isoformat(timespec="seconds"),
        "generator": "quant/scripts/build_param_six_fields.py",
        "why": "R15-12：六字段全空，参数台答不了『这个值为什么是这个值』。本表从真源机械抽取，抽不到就标 missing，不编造条款号。",
        "sources": ["d/config.yaml", "d/f/registry.yaml", "e/config.py"],
        "total": total,
        "stat": stat,
        "basis_by_kind": by_kind,
        "ghost_entries": ghost,
        "rows": rows,
    }
    OUT.parent.mkdir(parents=True, exist_ok=True)
    OUT.write_text(json.dumps(payload, ensure_ascii=False, indent=2), encoding="utf-8")

    # ---------------------------------------------------------------- 人读报告
    lines = [
        "# 参数六字段抽取报告（脚本生成，勿手改）",
        "",
        f"- 生成时间：{payload['generated_at']}",
        f"- 参数条数：**{total}**（`d/param_docs.json` 的键数，不含 `_meta`）",
        f"- 生成器：`quant/scripts/build_param_six_fields.py`",
        "",
        "## 一、六个字段各抽到多少",
        "",
        "| 字段 | 有值 / 总数 | 来源 |",
        "|---|---|---|",
        f"| basis（依据） | {stat['basis']} | config.yaml 的 desc 里抽条款引用；抽不到就用 desc 本身或标 no_clause |",
        f"| range（范围） | {stat['range']} | 节点自带的 `range` |",
        f"| default（默认值） | {stat['default']} | 节点自带的 `default` |",
        f"| unit（单位） | {stat['unit']} | 从 desc 认单位词 |",
        f"| impact（影响面） | {stat['impact']} | 由 `kind` 派生：formula_constant/锁定 → global |",
        f"| tier（分档） | {stat['tier']} | 由 `locked` + `kind` 派生：锁定 → hard |",
        "",
        "## 二、basis 四档分布（这就是「挂不上主表的项」的真实去向）",
        "",
        "| 档 | 条数 | 含义 | 下一步 |",
        "|---|---|---|---|",
        f"| master | {by_kind['master（能挂到 39-参数主表）']} | 语义能对上 39-参数主表某一条 | 直接写主表条目号 + 出处，可人工抽检 |",
        f"| constitution | {by_kind['constitution（desc 里有 P0/D/W/F 等条款引用，但不在主表）']} | desc 里写了条款，但主表没这一条 | 按 desc 的引用原样写成 basis |",
        f"| doc | {by_kind['doc（只有 desc 说明，没有条款引用）']} | 有说明、没有条款 | basis 就是该参数自己的 desc（真源自带说明），不假装有上游条款 |",
        f"| none | {by_kind['none（desc 也是空，没有任何上游）']} | 连说明都没有 | 进「待定常数清单」，由老板定值或确认「就是随手写的」 |",
        "",
        "## 三、幽灵条目（参数台在展示，但三个真源里都不存在）",
        "",
    ] + ([f"- `{g}`" for g in ghost] if ghost else ["无。"]) + [
        "",
        "## 四、缺字段明细",
        "",
    ]
    for f in ("default", "range", "unit"):
        lack = [r["path"] for r in rows if f in r["missing"]]
        lines.append(f"### 缺 {f}：{len(lack)} 条")
        lines.append("")
        lines.append("、".join(f"`{p}`" for p in lack) if lack else "无")
        lines.append("")
    none_rows = [r for r in rows if r["basis_kind"] == "none"]
    lines.append(f"## 四、没有任何上游出处的参数（{len(none_rows)} 条）")
    lines.append("")
    if none_rows:
        lines.append("| 路径 | 真源 | kind |")
        lines.append("|---|---|---|")
        for r in none_rows:
            lines.append(f"| `{r['path']}` | {r['source']} | {r['kind']} |")
    else:
        lines.append("无——每条参数至少有一句 desc 说明。")
    lines.append("")
    REPORT.write_text("\n".join(lines), encoding="utf-8")

    # ---------------------------------------------------------------- 输出
    print(f"参数条数 {total}")
    for f in ("basis", "range", "default", "unit", "impact", "tier"):
        print(f"  {f:8} {stat[f]}")
    print("basis 三档：")
    for k, v in by_kind.items():
        print(f"  {k}: {v}")
    print(f"sidecar → {OUT}")
    print(f"报告    → {REPORT}")

    if args.write:
        bak = DOCS.with_suffix(f".json.bak_before_sixfields_{datetime.now(CST):%Y%m%d_%H%M%S}")
        shutil.copy2(DOCS, bak)
        for r in rows:
            cur = docs.get(r["path"])
            if not isinstance(cur, dict):
                continue
            for f, v in r["six"].items():
                cur[f] = v
        DOCS.write_text(json.dumps(docs, ensure_ascii=False, indent=2), encoding="utf-8")
        print(f"已写回 {DOCS}（备份 {bak.name}）")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
