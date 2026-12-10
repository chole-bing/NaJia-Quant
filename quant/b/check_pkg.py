# -*- coding: utf-8 -*-
"""包校验器 `check_pkg.py` — 换执行方的唯一防线（59 号 §八）。

**为什么这是命门**：执行方会换（WorkBuddy 执行 agent → dsh → 新 agent），每次换
都可能带入口径漂移。唯一能抵消漂移的是"谁跑都一样的校验器"。

**设计上的两条硬规矩**：

1. **结果只有三种，不许有第四种**
   PASS / FAIL / INCOMPLETE。SKIP 一律记 INCOMPLETE，**INCOMPLETE 不许当 PASS**。
   （否则"我这边没数据所以跳过"会变成默认放行通道。）

2. **C5 必须自己复算，不许读执行方报的数**
   这是 D47 要求的：包里必须带 `06_signals.csv`（date, orig_signal, strat_signal），
   校验器重算 consistency/recall/false_pos 再与包内声明比对。差 > 1e-6 判 FAIL。
   否则审查 agent 只能抄执行方的数，"全量审查"就退化成了"读一遍报告"。

用法：
    python -m b.check_pkg --pkg <包目录> [--kh-root <khQuant/backtest_results>]

退出码：0 = PASS，1 = FAIL，2 = INCOMPLETE
"""
from __future__ import annotations

import argparse
import hashlib
import json
import os
import sys
from pathlib import Path

import pandas as pd

from .lib import normalize
from .verify import compare as C

# ---------------------------------------------------------------------------
# P-B §三之二 的 22 个必填字段
# ---------------------------------------------------------------------------
REQUIRED_FIELDS: dict[str, tuple] = {
    "package_id": (str,),
    "rank": (str,),
    "status": (str,),
    "producer": (str,),
    "signal_type": (str,),
    "pool_snapshot_id": (str,),
    "config_json": (dict,),
    "params_locked_at": (str,),
    "trial_ledger_id": (str,),
    "backtest_run_id": (str,),
    "parent_package_id": (str, type(None)),
    "gate_report": (dict,),
    "n_trials": (int,),
    "created_at": (str,),
    "operator": (str,),
    "source_formula": (str,),
    "formula_hash": (str,),
    "func_used": (list,),
    "rejected_funcs": (list,),
    "param_grid": (dict,),
    "diff_report": (str,),
    "kh_run_id": (str,),
}
RANK_VALUES = {"draft", "official"}
STATUS_VALUES = {"created", "parsing", "backtesting", "scored", "graduated",
                 "archived", "rolled_back", "failed", "partial"}
DIFF_ITEMS = ("复权", "停牌", "涨跌停", "序列偏移")

# 63 号（D47）：C5 复算所需的原始信号文件
SIGNALS_CSV = "06_signals.csv"


def _load_json(path: Path) -> tuple[dict | None, str]:
    if not path.exists():
        return None, f"缺少 {path.name}"
    try:
        return json.loads(path.read_text(encoding="utf-8")), ""
    except Exception as exc:                       # noqa: BLE001
        return None, f"{path.name} 解析失败：{exc}"


def _find(pkg: Path, *cands: str) -> Path | None:
    """兼容带编号（59 号）与不带编号（P-B §三）两套命名。"""
    for c in cands:
        p = pkg / c
        if p.exists():
            return p
    return None


def _res(ok: bool | None, detail: str, evidence: dict | None = None) -> dict:
    return {"ok": ok, "detail": detail, "evidence": evidence or {}}


# ---------------------------------------------------------------------------
# 11 项
# ---------------------------------------------------------------------------
def c1_fields(pkg: Path, pj: dict) -> dict:
    missing, wrong = [], []
    for k, types in REQUIRED_FIELDS.items():
        if k not in pj:
            missing.append(k)
            continue
        if not isinstance(pj[k], types):
            wrong.append(f"{k}: 期望 {[t.__name__ for t in types]}，"
                         f"实际 {type(pj[k]).__name__}")
    if missing or wrong:
        return _res(False, "字段不全或类型错", {"missing": missing, "wrong_type": wrong})
    return _res(True, f"{len(REQUIRED_FIELDS)}/22 字段齐全")


def c2_official_fields(pkg: Path, pj: dict) -> dict:
    if pj.get("rank") != "official":
        return _res(True, f"rank={pj.get('rank')}，本项不适用")
    need = {"trial_ledger_id": str, "gate_report": dict, "n_trials": int}
    lack = []
    for k, t in need.items():
        v = pj.get(k)
        if v is None or v == "" or v == {} or (t is int and not v):
            lack.append(k)
    if lack:
        return _res(False, "official 包缺三字段之一，判伪造", {"lack": lack})
    return _res(True, "official 三字段齐")


def c3_rejected(pkg: Path, pj: dict) -> dict:
    rej = pj.get("rejected_funcs") or []
    if rej and pj.get("status") != "failed":
        return _res(False, f"rejected_funcs 非空但 status={pj.get('status')}",
                    {"rejected_funcs": rej})
    if pj.get("status") == "partial" and not pj.get("unsupported_funcs"):
        return _res(False, "status=partial 但缺 unsupported_funcs 字段（视为伪造）")
    return _res(True, f"rejected_funcs={len(rej)}")


def c4_signal_map(pkg: Path, pj: dict) -> dict:
    sm = _find(pkg, "03_signal_map.json", "signal_map.json")
    if sm is None:
        return _res(False, "缺少 signal_map 文件")
    data, err = _load_json(sm)
    if data is None:
        return _res(False, err)
    by, at = data.get("confirmed_by"), data.get("confirmed_at")
    if not by or not at:
        return _res(False, "缺 confirmed_by / confirmed_at（等于没经过人工勾选）",
                    {"confirmed_by": by, "confirmed_at": at})
    cand = _find(pkg, "02_candidates.json", "signal_candidates.json")
    if cand is None:
        return _res(None, "缺 02_candidates.json，无法比对时间先后（记 INCOMPLETE）")
    cdata, err2 = _load_json(cand)
    if cdata is None:
        return _res(None, err2)
    gen = cdata.get("generated_at")
    if not gen:
        return _res(None, "02_candidates.json 缺 generated_at")
    try:
        later = pd.Timestamp(at) > pd.Timestamp(gen)
    except Exception:                              # noqa: BLE001
        return _res(False, f"时间戳无法解析：confirmed_at={at} generated_at={gen}")
    if not later:
        return _res(False, "confirmed_at 早于 candidates 生成时间（勾选发生在生成之前 = 伪造）",
                    {"confirmed_at": at, "generated_at": gen})
    return _res(True, f"confirmed_by={by}，确认晚于候选生成")


def c5_q9(pkg: Path, pj: dict) -> dict:
    """**独立复算**：读 06_signals.csv 重算三项，与包内声明比。"""
    sig = pkg / SIGNALS_CSV
    if not sig.exists():
        return _res(False, f"缺 {SIGNALS_CSV}（无原始信号则无法复算，D47 要求必带）")
    try:
        df = pd.read_csv(sig, encoding="utf-8-sig")
    except Exception as exc:                       # noqa: BLE001
        return _res(False, f"{SIGNALS_CSV} 读取失败：{exc}")
    need_cols = {"date", "orig_signal", "strat_signal"}
    if not need_cols <= set(df.columns):
        return _res(False, f"{SIGNALS_CSV} 缺列，需要 {sorted(need_cols)}",
                    {"actual": list(df.columns)})
    idx = pd.Index(df["date"].astype(str))
    r = C.consistency_one(df["orig_signal"], df["strat_signal"], idx)

    declared = pj.get("gate_report", {}).get("Q9", {}) if isinstance(
        pj.get("gate_report"), dict) else {}
    mism: list[str] = []
    for key, actual in (("consistency", r["consistency"]), ("recall", r["recall"]),
                        ("false_pos", r["false_pos"])):
        if key in declared and declared[key] is not None:
            if abs(float(declared[key]) - float(actual)) > 1e-6:
                mism.append(f"{key}: 声明 {declared[key]} vs 复算 {actual}")
    hard = [k for k, v in r["gates"].items() if not v]
    if mism:
        return _res(False, "包内声明与复算不符", {"mismatch": mism})
    if hard:
        return _res(False, f"Q9 硬约束未过：{hard}",
                    {"consistency": r["consistency"], "recall": r["recall"],
                     "false_pos": r["false_pos"], "orig_days": r["orig_signal_days"]})
    return _res(True, f"复算通过：cons={r['consistency']} recall={r['recall']} "
                      f"fp={r['false_pos']} orig_days={r['orig_signal_days']} "
                      f"union_hit={r['consistency_on_union']}",
                {"warn": r["warn"], "verdict": r["verdict"]})


def c6_diff_report(pkg: Path, pj: dict) -> dict:
    rel = pj.get("diff_report") or ""
    p = pkg / rel if rel and (pkg / rel).exists() else _find(pkg, "06_diff_report.md")
    if p is None:
        return _res(False, "缺少差异报告")
    text = p.read_text(encoding="utf-8", errors="ignore")
    lack = [k for k in DIFF_ITEMS if k not in text]
    if lack:
        return _res(False, f"差异报告缺 {lack}", {"file": p.name})
    return _res(True, "四项齐")


def c7_kh_run(pkg: Path, pj: dict, kh_root: Path) -> dict:
    rid = pj.get("kh_run_id") or ""
    if not rid:
        return _res(False, "kh_run_id 为空")
    target = kh_root / rid
    if not target.exists():
        return _res(False, "kh 结果目录不存在（数据不可追溯 = 包不可信）",
                    {"expect": str(target), "actual": "不存在"})
    return _res(True, f"结果目录在位：{rid}")


def c8_timeframe(pkg: Path, pj: dict) -> dict:
    cfg = pj.get("config_json") or {}
    if not cfg.get("timeframe_assumed"):
        return _res(True, "未标记 assumed，本项不适用")
    q10 = (pj.get("gate_report") or {}).get("Q10")
    if q10 != "assumed":
        return _res(False, f"timeframe_assumed=true 但 Q10={q10}（禁止把 assumed 写成 pass）",
                    {"Q10": q10})
    rep = _find(pkg, "06_diff_report.md", "rehearsal.md")
    head = rep.read_text(encoding="utf-8", errors="ignore").split("\n")[:3] if rep else []
    if not any("⚠" in ln for ln in head):
        return _res(False, "报告首三行没有 ⚠ 标记", {"head": head})
    return _res(True, "assumed 标注到位")


def c9_source_len(pkg: Path, pj: dict) -> dict:
    """防截断：`source_formula` 必须与入库原文等长。

    这里比的是**原始文本长度**（不 normalize）。原因：normalize 会压缩空格，
    而 P-B §三之二 的原意是"全文不截断"，比的是原文；比规范形会让"改了空格"
    和"截断了 3 个字"混在一起，反而看不出截断。
    """
    src = pkg / "src.txt"
    if not src.exists():
        return _res(None, "包内无 src.txt，无法比对原文长度（记 INCOMPLETE）")
    text, _ = normalize.decode_bytes(src.read_bytes())
    want = len(text.replace("\r\n", "\n").rstrip())
    got = len((pj.get("source_formula") or "").replace("\r\n", "\n").rstrip())
    if want != got:
        return _res(False, "source_formula 与入库原文长度不符（疑似截断）",
                    {"src_len": want, "field_len": got})
    return _res(True, f"原文长度一致：{got}")


def c10_formula_hash(pkg: Path, pj: dict) -> dict:
    text = pj.get("source_formula") or ""
    if not text:
        return _res(False, "source_formula 为空")
    calc = hashlib.sha256(normalize.normalize(text).encode("utf-8")).hexdigest()
    if (pj.get("formula_hash") or "") != calc:
        return _res(False, "formula_hash 与重算值不符（疑似手填）",
                    {"declared": pj.get("formula_hash"), "recalc": calc})
    return _res(True, "hash 可复现")


def c11_strip(pkg: Path, pj: dict) -> dict:
    p = _find(pkg, "01_strip.json", "strip.json")
    if p is None:
        return _res(False, "缺剥离结果文件")
    data, err = _load_json(p)
    if data is None:
        return _res(False, err)
    hits = data.get("residual_draw_hits", data.get("residual_hits"))
    if isinstance(hits, list):
        n = len(hits)
    elif hits is None:
        return _res(False, "剥离结果缺 residual_draw_hits 字段")
    else:
        n = int(hits)
    if n != 0:
        return _res(False, f"残留画图命中 {n} 处（P-B §四：有命中 = 漏剥）",
                    {"hits": (data.get("residual_hits") or [])[:5]})
    return _res(True, "残留 0")


# ---------------------------------------------------------------------------
# 主流程
# ---------------------------------------------------------------------------
def check_pkg(pkg_dir: str | Path, kh_root: str | Path | None = None) -> dict:
    pkg = Path(pkg_dir)
    if kh_root is None:
        base = os.environ.get("LOCALAPPDATA") or str(Path.home())
        kh_root = Path(base) / "khQuant" / "backtest_results"
    kh_root = Path(kh_root)

    pj_path = pkg / "package.json"
    pj, err = _load_json(pj_path)
    if pj is None:
        return {"pkg": str(pkg), "verdict": "FAIL",
                "results": [{"id": "C0", "ok": False, "detail": err, "evidence": {}}]}

    results: list[dict] = []

    def add(cid: str, fn, *args) -> None:
        try:
            r = fn(*args)
        except Exception as exc:                   # noqa: BLE001
            r = _res(False, f"校验自身异常：{type(exc).__name__}: {exc}")
        results.append({"id": cid, **r})

    add("C1", c1_fields, pkg, pj)
    add("C2", c2_official_fields, pkg, pj)
    add("C3", c3_rejected, pkg, pj)
    add("C4", c4_signal_map, pkg, pj)
    add("C5", c5_q9, pkg, pj)
    add("C6", c6_diff_report, pkg, pj)
    add("C7", c7_kh_run, pkg, pj, kh_root)
    add("C8", c8_timeframe, pkg, pj)
    add("C9", c9_source_len, pkg, pj)
    add("C10", c10_formula_hash, pkg, pj)
    add("C11", c11_strip, pkg, pj)

    any_fail = any(r["ok"] is False for r in results)
    any_skip = any(r["ok"] is None for r in results)
    if any_fail:
        verdict = "FAIL"
    elif any_skip:
        verdict = "INCOMPLETE"                     # 不许当 PASS
    else:
        verdict = "PASS"

    warns = [r for r in results if (r.get("evidence") or {}).get("warn")]
    return {
        "pkg": str(pkg),
        "package_id": pj.get("package_id"),
        "verdict": verdict,
        "n_pass": sum(1 for r in results if r["ok"] is True),
        "n_fail": sum(1 for r in results if r["ok"] is False),
        "n_skip": sum(1 for r in results if r["ok"] is None),
        "warns": warns,
        "results": results,
    }


def render_markdown(out: dict) -> str:
    icon = {True: "PASS", False: "FAIL", None: "SKIP→INCOMPLETE"}
    lines = [f"# 包校验报告：{out.get('package_id') or out['pkg']}", "",
             f"- 结论：**{out['verdict']}**",
             f"- 通过 {out['n_pass']} / 失败 {out['n_fail']} / 未完成 {out['n_skip']}", "",
             "| 项 | 结果 | 说明 |", "|---|---|---|"]
    for r in out["results"]:
        lines.append(f"| {r['id']} | {icon[r['ok']]} | {str(r['detail']).replace('|', '/')} |")
    if out.get("warns"):
        lines += ["", "## WARN（一致率双硬约束过但并集命中率低，须人工看 diff）", ""]
        for w in out["warns"]:
            lines.append(f"- {w['id']}：{w['detail']}")
    return "\n".join(lines) + "\n"


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description="P-B 包校验器（11 项）")
    ap.add_argument("--pkg", required=True, help="包目录")
    ap.add_argument("--kh-root", default=None, help="khQuant/backtest_results 目录")
    ap.add_argument("--json", action="store_true", help="输出 JSON")
    ap.add_argument("--report", default=None, help="同时写 markdown 报告到该路径")
    a = ap.parse_args(argv)
    out = check_pkg(a.pkg, a.kh_root)
    if a.report:
        Path(a.report).write_text(render_markdown(out), encoding="utf-8", newline="\n")
    if a.json:
        print(json.dumps(out, ensure_ascii=False, indent=2))
    else:
        print(render_markdown(out))
    return {"PASS": 0, "FAIL": 1, "INCOMPLETE": 2}[out["verdict"]]


# ---------------------------------------------------------------------------
# 自检：造一个合规包 + 逐个破坏，验证 11 项都抓得住
# ---------------------------------------------------------------------------
def _selftest() -> list[tuple[str, bool, str]]:
    import shutil
    import tempfile

    res: list[tuple[str, bool, str]] = []

    def check(name: str, cond: bool, detail: str = "") -> None:
        res.append((name, bool(cond), detail))

    formula = ("RSV:=(CLOSE-LLV(LOW,9))/(HHV(HIGH,9)-LLV(LOW,9))*100;\n"
               "K:SMA(RSV,3,1);\nD:SMA(K,3,1);\n"
               "BC:=CROSS(K,D) AND D<20;\nBSIG:FILTER(BC,4);\n"
               "STICKLINE(BSIG,L,L*0.99,3,0),COLORRED;\n")

    tmp = Path(tempfile.mkdtemp(prefix="pkgprobe_"))
    kh = tmp / "khresults"
    run_id = "strategy_abc12345_20200101_20241231_20261117_101500"
    (kh / run_id).mkdir(parents=True)

    # 40 天触发、完全一致的信号
    idx = pd.RangeIndex(250)
    orig = pd.Series(False, index=idx)
    orig.iloc[list(range(5, 245, 6))] = True
    sig_df = pd.DataFrame({"date": [f"2024-{i:04d}" for i in idx],
                           "orig_signal": orig.astype(int),
                           "strat_signal": orig.astype(int)})

    def make_pkg(name: str = "P20261117-B-0001", **over) -> Path:
        d = tmp / name
        if d.exists():
            shutil.rmtree(d)
        d.mkdir()
        norm = normalize.normalize(formula)
        pj = {
            "package_id": name, "rank": "official", "status": "graduated",
            "producer": "B", "signal_type": "timing",
            "pool_snapshot_id": "POOL-20261117", "config_json": {"timeframe": "1d"},
            "params_locked_at": "2026-11-17T10:00:00",
            "trial_ledger_id": "T-ledger-001",
            "backtest_run_id": run_id, "parent_package_id": None,
            "gate_report": {"Q1": "pass", "Q9": {"consistency": 1.0, "recall": 1.0,
                                                 "false_pos": 0.0}, "Q10": "pass"},
            "n_trials": 1, "created_at": "2026-11-17T10:05:00", "operator": "wb",
            "source_formula": formula, "formula_hash": normalize.formula_hash(formula),
            "func_used": ["LLV", "HHV", "SMA", "CROSS", "FILTER"],
            "rejected_funcs": [], "param_grid": {"grid": []},
            "diff_report": "06_diff_report.md", "kh_run_id": run_id,
        }
        pj.update(over)
        (d / "package.json").write_text(json.dumps(pj, ensure_ascii=False), encoding="utf-8", newline="\n")
        (d / "src.txt").write_bytes(formula.encode("utf-8"))
        s = C.diff_report([], [])
        (d / "06_diff_report.md").write_text(s, encoding="utf-8", newline="\n")
        (d / "03_signal_map.json").write_text(json.dumps(
            {"entry": "BSIG", "confirmed_by": "用户", "confirmed_at": "2026-11-17T11:00:00"}),
            encoding="utf-8", newline="\n")
        (d / "02_candidates.json").write_text(json.dumps(
            {"generated_at": "2026-11-17T10:30:00", "candidates": ["BSIG"]}), encoding="utf-8", newline="\n")
        (d / "01_strip.json").write_text(json.dumps(
            {"residual_draw_hits": 0, "residual_hits": []}), encoding="utf-8", newline="\n")
        sig_df.to_csv(d / SIGNALS_CSV, index=False, encoding="utf-8-sig")
        return d

    good = make_pkg()
    out = check_pkg(good, kh)
    check("K1 合规包 11 项全过且判 PASS", out["verdict"] == "PASS" and out["n_fail"] == 0
          and out["n_skip"] == 0, json.dumps(
              [(r["id"], r["ok"], r["detail"]) for r in out["results"]], ensure_ascii=False)[:400])

    # 逐项破坏
    d = make_pkg("P20261117-B-0002", rank="official", trial_ledger_id=None)
    r = {x["id"]: x for x in check_pkg(d, kh)["results"]}
    check("K2 C2 抓到 official 缺 trial_ledger_id", r["C2"]["ok"] is False, r["C2"]["detail"])

    d = make_pkg("P20261117-B-0003", rejected_funcs=["DMA"], status="graduated")
    r = {x["id"]: x for x in check_pkg(d, kh)["results"]}
    check("K3 C3 抓到 rejected_funcs 非空但 status≠failed", r["C3"]["ok"] is False,
          r["C3"]["detail"])

    d = make_pkg("P20261117-B-0004")
    (d / "03_signal_map.json").write_text(json.dumps(
        {"entry": "BSIG", "confirmed_at": "2026-11-17T11:00:00"}), encoding="utf-8", newline="\n")
    r = {x["id"]: x for x in check_pkg(d, kh)["results"]}
    check("K4 C4 抓到缺 confirmed_by", r["C4"]["ok"] is False, r["C4"]["detail"])

    d = make_pkg("P20261117-B-0005")
    (d / "03_signal_map.json").write_text(json.dumps(
        {"entry": "BSIG", "confirmed_by": "用户", "confirmed_at": "2026-11-17T09:00:00"}),
        encoding="utf-8", newline="\n")          # 早于 candidates 生成时间
    r = {x["id"]: x for x in check_pkg(d, kh)["results"]}
    check("K5 C4 抓到确认时间早于候选生成（伪造勾选）", r["C4"]["ok"] is False,
          r["C4"]["detail"])

    # C5：改一个信号让 recall 掉到 0.5
    d = make_pkg("P20261117-B-0006")
    bad = sig_df.copy()
    bad.loc[bad.index[:20], "strat_signal"] = 0
    bad.to_csv(d / SIGNALS_CSV, index=False, encoding="utf-8-sig")
    r = {x["id"]: x for x in check_pkg(d, kh)["results"]}
    check("K6 C5 复算抓到 recall 不达标", r["C5"]["ok"] is False, r["C5"]["detail"])

    # C5：声明值与复算不符
    d = make_pkg("P20261117-B-0007", gate_report={
        "Q9": {"consistency": 0.85, "recall": 0.9, "false_pos": 0.1}, "Q10": "pass"})
    r = {x["id"]: x for x in check_pkg(d, kh)["results"]}
    check("K7 C5 抓到声明与复算不符", r["C5"]["ok"] is False, r["C5"]["detail"])

    # C5：删掉 06_signals.csv → 必须 FAIL 而不是 SKIP
    d = make_pkg("P20261117-B-0008")
    (d / SIGNALS_CSV).unlink()
    r = {x["id"]: x for x in check_pkg(d, kh)["results"]}
    check("K8 C5 无原始信号 → FAIL（不许降级成 SKIP）", r["C5"]["ok"] is False,
          r["C5"]["detail"])

    d = make_pkg("P20261117-B-0009")
    (d / "06_diff_report.md").write_text("# 只有复权\n## 1. 复权\n", encoding="utf-8", newline="\n")
    r = {x["id"]: x for x in check_pkg(d, kh)["results"]}
    check("K9 C6 抓到差异报告缺三项", r["C6"]["ok"] is False, r["C6"]["detail"])

    d = make_pkg("P20261117-B-0010", kh_run_id="strategy_nonexistent_xxx")
    r = {x["id"]: x for x in check_pkg(d, kh)["results"]}
    check("K10 C7 抓到 kh 结果目录不存在", r["C7"]["ok"] is False, r["C7"]["detail"])

    d = make_pkg("P20261117-B-0011", config_json={"timeframe_assumed": True},
                 gate_report={"Q9": {"consistency": 1.0, "recall": 1.0, "false_pos": 0.0},
                              "Q10": "pass"})
    r = {x["id"]: x for x in check_pkg(d, kh)["results"]}
    check("K11 C8 抓到 assumed 被写成 pass", r["C8"]["ok"] is False, r["C8"]["detail"])

    d = make_pkg("P20261117-B-0012", source_formula=formula[:40])
    r = {x["id"]: x for x in check_pkg(d, kh)["results"]}
    check("K12 C9 抓到 source_formula 被截断", r["C9"]["ok"] is False, r["C9"]["detail"])

    d = make_pkg("P20261117-B-0013", formula_hash="0" * 64)
    r = {x["id"]: x for x in check_pkg(d, kh)["results"]}
    check("K13 C10 抓到 formula_hash 手填", r["C10"]["ok"] is False, r["C10"]["detail"])

    d = make_pkg("P20261117-B-0014")
    (d / "01_strip.json").write_text(json.dumps(
        {"residual_draw_hits": 2, "residual_hits": [{"line": 3, "pattern": "STICKLINE"}]}),
        encoding="utf-8", newline="\n")
    r = {x["id"]: x for x in check_pkg(d, kh)["results"]}
    check("K14 C11 抓到残留画图命中", r["C11"]["ok"] is False, r["C11"]["detail"])

    # INCOMPLETE 不许当 PASS
    d = make_pkg("P20261117-B-0015")
    (d / "src.txt").unlink()                       # C9 变 SKIP
    out2 = check_pkg(d, kh)
    check("K15 有 SKIP 时整体判 INCOMPLETE（不许 PASS）",
          out2["verdict"] == "INCOMPLETE" and out2["n_skip"] == 1,
          f"verdict={out2['verdict']} skip={out2['n_skip']}")

    # 缺 package.json
    d = tmp / "P20261117-B-9999"
    d.mkdir()
    check("K16 缺 package.json → FAIL", check_pkg(d, kh)["verdict"] == "FAIL")

    shutil.rmtree(tmp, ignore_errors=True)
    return res


if __name__ == "__main__":
    if "--selftest" in sys.argv:
        rows = _selftest()
        bad = [r for r in rows if not r[1]]
        for name, ok, detail in rows:
            print(("PASS " if ok else "FAIL ") + name
                  + (("  | " + detail) if detail and not ok else ""))
        print(f"\n{len(rows) - len(bad)}/{len(rows)} PASS")
        raise SystemExit(1 if bad else 0)
    raise SystemExit(main())
