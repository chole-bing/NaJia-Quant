# -*- coding: utf-8 -*-
"""参数台覆盖率体检：真源有 67 项，页面只上台面 27 项 —— 这个差额必须被看见。

r48 实测（2026-12-02）：`adapt_d_config()` 返回 drift{mismatch 0, ui_only 1, src_only 40}。
意思是**取值没错**（mismatch=0，页面显示的数与真源一致），但有 40 项参数在页面上根本没有入口。
这跟 R15-12「同一批参数三个分母并存」是同一类病：没人知道分母到底是多少，
所以「67 项参数全部可调」这种话可以一直说下去。

本脚本做两件事：
  1. 打印三个分母：params.yaml 条数 / 页面已上台面 / 未上台面（各自点名前若干条）
  2. `--strict` 模式下，未上台面 > 0 即 exit=1（用于将来「参数台 100% 覆盖」的验收；
     现在不挂进 check.py，是为了不制造一条永远红的检查——先让数可见，再决定要不要拦）

用法：
    python scripts/check_param_ui_coverage.py
    python scripts/check_param_ui_coverage.py --strict
"""
from __future__ import annotations

import argparse
import sys
from pathlib import Path

QUANT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(QUANT / "ui"))
sys.path.insert(0, str(QUANT))

import yaml  # noqa: E402
from api import config_bridge as cb  # noqa: E402

PARAMS = QUANT / "accept" / "params.yaml"


def _classify(rec: dict) -> tuple[str, str]:
    """按 params.yaml 里的元数据**机械分类**，不许凭印象给理由。

    分类只回答一件事：这 40 项为什么没上台面，以及有没有必要补。
      locked=true          → 只读：改它要重走流程/找老板，补了入口也不该能保存
      kind=structural      → 结构性：改它等于改策略结构，不是「调参」
      tier=hard            → 硬约束：红线值，开放编辑等于让人自拆护栏
      以上都不是           → 建议补入口：普通的可调参数，页面缺它没有道理
    返回 (类别, 理由)。
    """
    if rec.get("locked"):
        return "只读（locked）", "locked=true，改值需重走 P0 / 老板裁，页面即便展示也不该可保存"
    # 大小写不敏感：T6 实测过，写 "HARD" 若只按 "hard" 比会落进「建议补入口」——
    # 那等于建议把红线值开放编辑，是这类脚本最危险的错法（错得很安静）。
    if str(rec.get("kind") or "").strip().lower() == "structural":
        return "结构性", "kind=structural，改它等于改策略结构（不是调参）"
    if str(rec.get("tier") or "").strip().lower() == "hard":
        return "硬约束", "tier=hard，属红线值，开放编辑等于让人自己拆护栏"
    return "建议补入口", "普通可调参数，页面上确实该有入口"


def write_gap_doc(doc: dict, src_only: list, out: Path, on_page: int | None = None) -> dict:
    """把 40 项缺口逐条落成一张表，让老板能逐条勾「补 / 不补」。"""
    recs = {str(r.get("path")): r for r in (doc.get("params") or []) if isinstance(r, dict)}
    rows = []
    for p in src_only:
        # src_only 的形态是厂商漂移报告给的对象（{'src':..,'value':..,'desc':..}），不是纯字符串；
        # 早期版本按字符串处理，实测 TypeError: unhashable type: 'dict'。
        path = str(p.get("src")) if isinstance(p, dict) else str(p)
        r = dict(recs.get(path) or {})
        if isinstance(p, dict):
            for k in ("value", "desc"):
                r.setdefault(k, p.get(k))
        cat, why = _classify(r)
        rows.append({"path": path, "cat": cat, "why": why,
                     "value": r.get("value"), "default": r.get("default"),
                     "range": r.get("range"), "unit": r.get("unit"),
                     "source": r.get("source"), "desc": (r.get("desc") or "")[:60]})
    order = {"建议补入口": 0, "结构性": 1, "硬约束": 2, "只读（locked）": 3}
    rows.sort(key=lambda x: (order.get(x["cat"], 9), x["path"]))
    from collections import Counter
    cnt = Counter(x["cat"] for x in rows)

    lines = ["# 参数台覆盖缺口清册（40 项为什么不在页面上）", "",
             f"> 生成：`scripts/check_param_ui_coverage.py --gap-doc` ｜ 真源 `accept/params.yaml` "
             f"{len(recs)} 项 ｜ 页面已上台面 {on_page if on_page is not None else len(recs) - len(rows)} 项 "
             f"｜ 真缺口 {len(rows)} 项（已扣已被取代的镜像）", "",
             "分类**全部由 params.yaml 元数据机械推出**（locked / kind / tier），不是人凭印象写的理由。",
             "每一行都标了「要不要补」的机械依据；要改哪条，把路径抄给我即可。", "",
             "| 类别 | 条数 | 含义 |", "|---|---|---|"]
    for cat in ("建议补入口", "结构性", "硬约束", "只读（locked）"):
        if cnt.get(cat):
            lines.append(f"| {cat} | {cnt[cat]} | {[x['why'] for x in rows if x['cat'] == cat][0][:44]} |")
    lines += ["", "## 逐条明细", "",
              "| # | 参数路径 | 类别 | 现值 | 默认 | 区间 | 单位 | 来源 |",
              "|---|---|---|---|---|---|---|---|"]
    for i, x in enumerate(rows, 1):
        rng = x["range"] if isinstance(x["range"], str) else (
            f"{x['range'][0]}–{x['range'][1]}" if isinstance(x["range"], list) and len(x["range"]) == 2 else "")
        lines.append(f"| {i} | `{x['path']}` | {x['cat']} | {x['value']} | {x['default']} | "
                     f"{rng} | {x['unit'] or ''} | {x['source'] or ''} |")
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text("\n".join(lines) + "\n", encoding="utf-8")
    return {"counts": dict(cnt), "written": str(out)}


def _selftest() -> int:
    """分类器控制组。

    为什么必须有：22 / 5 / 13 这组数会被老板直接用来决定「开不开放」，
    如果分类器把 locked 当普通参数、或把 structural 当可调，那么结论整个是错的，
    而它看上去只是一个整齐的表格——错得很体面。所以优先级必须钉死。
    """
    import json as _json
    ok = fail = 0

    def chk(name, got, want):
        nonlocal ok, fail
        if got == want:
            ok += 1
            print(f"[OK ] {name} = {got!r}")
        else:
            fail += 1
            print(f"[FAIL] {name} 期望 {want!r} 实际 {got!r}")

    # T1 locked 优先于一切：既是 locked 又是 structural，也只能判只读
    chk("T1 locked+structural → 只读", _classify({"locked": True, "kind": "structural"})[0], "只读（locked）")
    # T2 structural 优先于 hard
    chk("T2 structural+hard → 结构性", _classify({"kind": "structural", "tier": "hard"})[0], "结构性")
    # T3 只有 hard → 硬约束（不许落进「建议补入口」）
    chk("T3 hard → 硬约束", _classify({"tier": "hard"})[0], "硬约束")
    # T4 三个标记都没有 → 才是「建议补入口」
    chk("T4 无标记 → 建议补入口", _classify({"path": "x.y", "value": 1})[0], "建议补入口")
    # T5 locked=false 不等于 locked（False 是假值，不许误判成只读）
    chk("T5 locked=False → 不是只读", _classify({"locked": False})[0], "建议补入口")
    # T6 hard 的大写变体不许漏（元数据里若写 "HARD" 仍是硬约束）
    chk("T6 tier=HARD 也认", _classify({"tier": "HARD"})[0], "硬约束")

    # T7 端到端：清册的类别计数之和必须等于缺口条数（不许有行掉出三类之外）
    # T8 镜像路径必须被扣掉：e.config.* 四项已被 cost.* 取代（HR-17），
    #    留着它们会把「不该开的成本项」算成「该补的入口」——分母脏了，结论就反了。
    doc = yaml.safe_load(PARAMS.read_text(encoding="utf-8")) or {}
    d = cb.adapt_d_config()
    raw = list((d.get("drift") or {}).get("src_only") or [])
    tmp = QUANT / "docs" / "_param_ui_gap_selftest.md"
    info = write_gap_doc(doc, raw, tmp)
    total = sum(info["counts"].values())
    chk("T7 分类条数之和 == 传入条数", total, len(raw))
    chk("T7 无未分类行", all(k in ("只读（locked）", "结构性", "硬约束", "建议补入口")
                              for k in info["counts"]), True)
    tmp.unlink(missing_ok=True)
    kept, dropped = strip_superseded(raw)
    stale = [str(x.get("src")) for x in kept if str(x.get("src")).startswith("e.config.")]
    chk("T8 扣镜像后不许残留 e.config.*", stale, [])
    chk("T8 镜像确实被扣掉（>0）", len(dropped) > 0, True)
    chk("T8 保留+扣除 == 原始", len(kept) + len(dropped), len(raw))

    print(f"\n控制组 {ok}/{ok + fail}")
    print(_json.dumps(info["counts"], ensure_ascii=False))
    return 0 if fail == 0 else 1


def strip_superseded(src_only: list) -> tuple[list, list]:
    """扣掉已被取代的镜像路径（HR-17：e.config.* 四项改由 cost.* 承载）。

    返回 (保留, 被扣)。为什么必须扣：这些镜像会让缺口虚高，并且把「成本三项」算成
    「建议补入口」——而成本按 R31-02/B 是金额只读，补了入口也不该能改。
    镜像清单取自 scripts/build_params_yaml.superseded_paths()，不在这里另抄一份。
    """
    try:
        sys.path.insert(0, str(QUANT / "scripts"))
        from build_params_yaml import superseded_paths  # noqa: E402
        sup = {str(x) for x in superseded_paths()}
    except Exception as e:                        # 拿不到就明说，不许静默当空集
        print(f"[WARN] 取 superseded_paths 失败（{type(e).__name__}: {e}）→ 未扣镜像，缺口可能虚高")
        sup = set()
    keep, drop = [], []
    for p in src_only:
        path = str(p.get("src") if isinstance(p, dict) else p)
        (drop if path in sup else keep).append(p)
    return keep, drop


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--strict", action="store_true")
    ap.add_argument("--show", type=int, default=8)
    ap.add_argument("--selftest", action="store_true", help="跑分类器控制组")
    ap.add_argument("--gap-doc", default=None,
                    help="把缺口逐条分类落成 md（默认 docs/param_ui_gap.md）")
    a = ap.parse_args()
    if a.selftest:
        return _selftest()

    doc = yaml.safe_load(PARAMS.read_text(encoding="utf-8")) or {}
    total = len(doc.get("params") or [])
    d = cb.adapt_d_config()
    drift = d.get("drift") or {}
    src_only = list(drift.get("src_only") or [])
    ui_only = list(drift.get("ui_only") or [])
    mismatch = list(drift.get("mismatch") or [])

    raw_only = src_only
    src_only, dropped_objs = strip_superseded(raw_only)
    dropped = [str(p.get("src") if isinstance(p, dict) else p) for p in dropped_objs]
    on_page = total - len(src_only) - len(dropped)

    print(f"params.yaml 条数      : {total}")
    print(f"其中已被取代的镜像    : {len(dropped)} {dropped}")
    print(f"页面已上台面          : {on_page}（{on_page / total:.0%}）")
    print(f"未上台面（src_only）  : {len(src_only)}（已扣镜像；原始 {len(raw_only)}）")
    print(f"台面多出（ui_only）   : {len(ui_only)}  {ui_only[:5]}")
    print(f"取值不一致（mismatch）: {len(mismatch)}  ← 这条才是「显示错数」，必须为 0")
    if src_only:
        print("\n未上台面的前几条（说明页面上根本改不了）：")
        for p in src_only[: a.show]:
            print(f"  - {p}")
        if len(src_only) > a.show:
            print(f"  … 共 {len(src_only)} 条")

    if mismatch:
        # r49：原来只说「有 1 条」不说是哪条，等于让人自己去猜 —— 报数不报对象，
        # 读者无法复核，也无法据此修。逐条打出来（真源值 / 页面值 / 差在哪）。
        print("\n取值不一致明细（页面值与真源不一致）：")
        for mm in mismatch:
            print(f"  - {mm}")
        print("\n[FAIL] 页面显示值与真源不一致 —— 这是错数，不是覆盖缺口")
        return 1
    if a.strict and src_only:
        print(f"\n[FAIL] --strict：仍有 {len(src_only)} 项参数没有上台面入口")
        return 1
    if a.gap_doc:
        out = Path(a.gap_doc)
        if not out.is_absolute():
            out = QUANT / out
        info = write_gap_doc(doc, src_only, out, on_page=on_page)
        print(f"\n缺口清册 → {info['written']}")
        for k, v in sorted(info["counts"].items(), key=lambda kv: -kv[1]):
            print(f"  {k}: {v}")
        print("（分类全部由 params.yaml 的 locked/kind/tier 机械推出，理由可逐条复核）")
    print("\n[OK] 取值一致（mismatch=0）；覆盖缺口已如实打印，未掩盖")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
