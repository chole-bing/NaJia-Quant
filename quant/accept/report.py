#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""把 accept/check.py 的结果渲染成 P-Z §五 格式的 last_report.md（红黄绿）。

用法：
  python accept/report.py                       # 默认：先跑 accept/check.py --all 拿新结果，再渲染
  python accept/report.py --no-run              # 只重渲染：读现存最新 _last_check*.json，不重跑检查
  python accept/report.py --in ... --out ...     # 指定结果文件（含 --in 时不重跑）
  python accept/report.py --baseline-sha        # 把当前 check.py 的 sha256 记为基线（人工确认后执行）

为什么默认要先跑（2026-11-25，裁定 DR12-01=A）：只重渲染会让报告首行的「结果生成于」
停在几小时前，A1 分母与现库不符——报告就不是一次真验收，只是旧结论换了张皮。
耗时 > 60 秒时报告首行会打印告警并说明跑了多少条。

红线（P-Z §七）：不改检查逻辑、不把 WARN 当 PASS、六组全跑、C 组 FAIL 时 official 全降 draft。
角色评分由人填（P-Z §四 第 6 条禁止模型自填），本脚本只留空位。
"""
from __future__ import annotations

import argparse
import hashlib
import json
import subprocess
import sys
import time
from datetime import datetime
from pathlib import Path

try:                                      # 作为脚本跑（sys.path[0] = accept/）
    from .lastcheck import resolve as _resolve_last_check
except ImportError:                       # 作为包导入（accept.report）
    from lastcheck import resolve as _resolve_last_check  # type: ignore

Q = Path(__file__).resolve().parents[1]
# 默认取「最新的一份」而非固定名：本机不允许覆盖已存在文件，check.py 写不进
# `_last_check.json` 时降级成 `_last_check_<时间戳>.json`（见 accept/lastcheck.py）。
_resolved, IN_NOTE = _resolve_last_check()
IN = _resolved or (Q / "accept" / "_last_check.json")
OUT = Q / "accept" / "last_report.md"
BASELINE = Q / "accept" / "_check_baseline.sha256"
CHECKER = Q / "accept" / "check.py"
RESULT = Q / "accept" / "_last_check.json"
SLOW_SEC = 60.0

GROUP_NAMES = {
    "A": "A 账本",
    "B": "B 闸门",
    "C": "C 测试集",
    "D": "D 数据",
    "E": "E 流程",
    "F": "F 金标准",
}
EXPECTED = {"A": 8, "B": 8, "C": 5, "D": 6, "E": 6, "F": 5}

COLOR = {"PASS": "🟢", "WARN": "🟡", "FAIL": "🔴", "BLOCKED": "⚪"}


def sha256_file(p: Path) -> str:
    h = hashlib.sha256()
    with open(p, "rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def run_checker() -> tuple[int, float]:
    """跑一遍 accept/check.py --all（含 MOD），结果写到 accept/_last_check.json。

    输出直接透传到本进程 stdout（不拦截），便于 evidence 原样留存。
    返回 (退出码, 耗时秒)。check.py 的退出码 1 表示 ABCEF 组有 FAIL，
    那是判定结论、不是执行失败，仍然照常渲染报告。
    """
    cmd = [sys.executable, str(CHECKER), "--all", "--modules", "--json", str(RESULT)]
    print(f"== 先跑检查：{' '.join(cmd)} ==", flush=True)
    t0 = time.perf_counter()
    rc = subprocess.run(cmd, cwd=str(Q)).returncode
    elapsed = time.perf_counter() - t0
    print(f"== 检查结束：退出码 {rc}，耗时 {elapsed:.1f}s ==", flush=True)
    return rc, elapsed


def _selftest_arithmetic() -> list[str]:
    """M6 第 2 条：`pass + len(failed) == total` 必须成立，不成立直接报错退出。

    读的是唯一真值 `state/loop/baseline.json`（M6 清单里写的 `state/baseline.json`
    在本仓不存在，属清单笔误，已在 report_25b-dev.md 记明）。文件不存在只记一条
    说明，不当作通过——但也不阻断本轮渲染，因为基线是另一条链路写的。
    """
    p = Q / "state" / "loop" / "baseline.json"
    if not p.exists():
        return [f"基线文件不存在：{p.relative_to(Q)}（无法核对 selftest 算术）"]
    try:
        s = json.loads(p.read_text(encoding="utf-8-sig"))["selftest"]
        n_pass, n_fail, total = int(s["pass"]), len(s["failed"]), int(s["total"])
    except (OSError, ValueError, KeyError, TypeError) as exc:
        return [f"基线 selftest 读不出来：{type(exc).__name__}: {exc}"]
    if n_pass + n_fail != total:
        return [f"selftest 算术不自洽：pass {n_pass} + failed {n_fail} = {n_pass + n_fail} ≠ total {total}"]
    return []


# 口径（M6 收口，2026-11-27）：WARN 计入分母、不计入通过；严格通过率 = PASS/total。
# 这条口径必须原样出现在报告头部，否则 8/8 会被读成「8 条全过」（PASS 只有 5 条）。
STRICT_NOTE = "口径：WARN 计入分母、不计入通过；严格通过率 = PASS/total（分母 = 该组实跑条数）。"


def check_arithmetic(summary: dict[str, dict], by_group: dict[str, list],
                     results: list[dict]) -> list[str]:
    """M6 第 2 条：每一组的 PASS/WARN/FAIL/BLOCKED 之和必须等于该组条数，
    各组条数之和必须等于实跑总条数。任何一条不成立都不许渲染报告。

    显式写出四个分项求和（v26 收口）：不许只靠 sum(dict.values()) 隐式相等——
    隐式求和一旦将来多出第五种状态（如 SKIP），分母会静默对不上。"""
    bad: list[str] = []
    for g in "ABCDEF":
        n = len(by_group[g])
        parts = summary[g]["PASS"] + summary[g]["WARN"] + summary[g]["FAIL"] + summary[g]["BLOCKED"]
        ssum = sum(summary[g].values())
        if parts != n:
            bad.append(f"{g} 组：PASS {summary[g]['PASS']} + WARN {summary[g]['WARN']} + "
                       f"FAIL {summary[g]['FAIL']} + BLOCKED {summary[g]['BLOCKED']} = {parts} ≠ 该组条数 {n}")
        if ssum != parts:
            bad.append(f"{g} 组：状态集合出现未登记状态（分项和 {parts} ≠ 全部值之和 {ssum}）")
        if n and (summary[g]["PASS"] + summary[g]["FAIL"] > n):
            bad.append(f"{g} 组：PASS {summary[g]['PASS']} + FAIL {summary[g]['FAIL']} > 条数 {n}")
    total_rows = sum(len(by_group[g]) for g in "ABCDEF")
    if total_rows != len(results):
        bad.append(f"六组条数合计 {total_rows} ≠ 实跑结果 {len(results)} 条（分母与分子不同源）")
    return bad


def strict_rates(summary: dict[str, dict], by_group: dict[str, list]) -> tuple[dict[str, str], str]:
    """严格通过率 = PASS / total。返回 (六组各自的 'a/b' 字符串, 合计字符串)。

    分母为 0 时写 '—'（不是 0/0，避免被判成空集通过）；空集本身已由
    verdict_for 的 empty_groups 判红，这里只负责不产生 0/0 字样。"""
    per: dict[str, str] = {}
    tot_p = tot_n = 0
    for g in "ABCDEF":
        n = len(by_group[g])
        p = summary[g]["PASS"]
        tot_p += p
        tot_n += n
        per[g] = f"{p}/{n}" if n else "—（0 条）"
    overall = f"{tot_p}/{tot_n}" if tot_n else "—（0 条）"
    return per, overall


def verdict_for(summary: dict[str, dict], results: list[dict],
                tamper: list[str] | None = None) -> tuple[str, str]:
    # R17-02（HR-10 / HR-26 / 03 红线 16）：完整性告警与 0 条组都是硬失败。
    # 空集不等于全部满足——一条都没跑出来的组只能判「未执行」，不得计入通过。
    empty_groups = [g for g in "ABCDEF" if not any(r["group"] == g for r in results)]
    if empty_groups:
        return "🔴", f"未执行：{'/'.join(empty_groups)} 组 0 条用例（空集不等于通过，按红线 16 判不通过）"
    if tamper:
        return "🔴", f"不可采信：{len(tamper)} 项检查器完整性告警（P-Z §八：本次结果不可采信）"
    fails = [r for r in results if r["status"] == "FAIL"]
    blocked = [r for r in results if r["status"] == "BLOCKED"]
    warns = [r for r in results if r["status"] == "WARN"]
    hard_groups = sorted({r["group"] for r in fails if r["group"] in "ABCEF"})
    if hard_groups:
        return "🔴", f"不可信：{'/'.join(hard_groups)} 组存在 FAIL（A 组 FAIL = 全部结论作废；C/F FAIL = 全系统红）"
    if blocked:
        return "🔴", f"不可信：{len(blocked)} 条 BLOCKED（关键产物缺失，无法验收）"
    if fails:
        return "🔴", "不可信：D 组存在 FAIL（数据口径错误会污染全部结论）"
    if warns:
        return "🟡", f"有条件可用：{len(warns)} 条 WARN，明细见下"
    return "🟢", "通过"


def main(argv: list[str] | None = None) -> int:
    T_START = time.perf_counter()
    ap = argparse.ArgumentParser()
    ap.add_argument("--in", dest="inp", default=str(IN))
    ap.add_argument("--out", dest="out", default=str(OUT))
    ap.add_argument("--no-run", action="store_true",
                    help="只重渲染：不跑 check.py，直接读现存最新的 _last_check*.json")
    ap.add_argument("--baseline-sha", action="store_true", help="把当前 check.py sha256 记为基线")
    a = ap.parse_args(argv)

    checker = CHECKER
    cur_sha = sha256_file(checker) if checker.exists() else "MISSING"

    if a.baseline_sha:
        BASELINE.write_text(cur_sha + "\n", encoding="utf-8")
        print(f"基线已更新：{BASELINE} → {cur_sha[:16]}")
        return 0

    # ---------- 默认行为：先真跑一遍检查，再渲染 ----------
    inp_path = Path(a.inp)
    if a.inp == str(IN) and not a.no_run:
        rc, run_elapsed = run_checker()
        _re, _re_note = _resolve_last_check()
        if _re is not None:
            inp_path = _re
        else:
            inp_path = RESULT
        print(f"结果来源：{_re_note}（本次实跑 check.py --all，耗时 {run_elapsed:.1f}s，退出码 {rc}；"
              f"退出码 1 = ABCEF 组有 FAIL，属判定结论，报告照常渲染）")
        if not inp_path.exists():
            print(f"检查跑完但找不到结果文件 {inp_path}")
            return 2
    else:
        print(f"结果来源：{IN_NOTE}（{'--no-run：只重渲染，未重跑检查' if a.no_run else '指定了 --in'}）")

    if not inp_path.exists():
        print(f"找不到结果文件 {inp_path}，先跑：python accept/check.py --all --modules")
        return 2

    data = json.loads(inp_path.read_text(encoding="utf-8"))
    results = data["results"]
    modules = data.get("modules", [])
    rec_sha = data.get("checker_sha256", "")
    ts = data.get("generated_at", "")

    lines: list[str] = []
    add = lines.append

    # ---------- 篡改检测 ----------
    tamper = []
    if rec_sha and rec_sha != cur_sha:
        tamper.append(f"check.py 当前 sha256={cur_sha[:16]} ≠ 运行记录 {rec_sha[:16]}（结果生成后检查逻辑被改动？）")
    if BASELINE.exists():
        base = BASELINE.read_text(encoding="utf-8").strip()
        if base and base != cur_sha:
            tamper.append(f"check.py 当前 sha256={cur_sha[:16]} ≠ 人工基线 {base[:16]}（检查逻辑与基线不一致）")

    add(f"# 验收报告 {datetime.now().strftime('%Y-%m-%d %H:%M')}")
    add("")
    add(f"> 检查器：`accept/check.py`　sha256 `{cur_sha}`")
    add(f"> 结果生成于：{ts}　工作根：`{data.get('quant', '')}`")
    add(f"> **{STRICT_NOTE}**（例：`8 条 / 严格通过 5/8` 表示 8 条里 5 条 PASS、其余 3 条 WARN 或 FAIL，**不是 8 条全过**）")

    # HR-37（老板 11-25 20:24 会签 A「以 json 为准重生成 md」）：人写的摘要不再手改 md，
    # 而是放在结果 json 的 `summary_note` 字段（或 accept/summary_note.md，由
    # accept/render_last_report.py 注入），渲染时原样拼进来。这样 md 永远可由 json 重建。
    _note = str(data.get("summary_note") or "").strip()
    if _note:
        add("")
        add("## 本轮摘要（人写 · summary_note）")
        add("")
        for ln in _note.splitlines():
            add(ln)
        add("")
    if tamper:
        add("")
        add("## 🔴 检查器完整性告警")
        for t in tamper:
            add(f"- {t}")
        add("")
        add("> 按 P-Z §八：报告必须能识别『检查逻辑被改过』。出现本段即表示**本次结果不可采信**，须重跑 `check.py` 或恢复基线。")
    add("")

    # ---------- 总判定 ----------
    by_group = {g: [r for r in results if r["group"] == g] for g in "ABCDEF"}
    summary = {g: {s: sum(1 for r in by_group[g] if r["status"] == s)
                   for s in ("PASS", "WARN", "FAIL", "BLOCKED")} for g in "ABCDEF"}
    color, reason = verdict_for(summary, results, tamper)
    add(f"**总判定：{color} {reason}**")
    add("")

    # M6 第 2 条：分母自洽是硬条件，不满足直接报错退出、不渲染（不许把算不平的数写进报告）
    arith_bad = check_arithmetic(summary, by_group, results) + _selftest_arithmetic()
    if arith_bad:
        print("🔴 分母自洽断言失败，按 M6 第 2 条不渲染报告：")
        for b in arith_bad:
            print(f"  - {b}")
        return 4

    # M6 第 2 条（v26 收口）：显式打印算术断言与严格通过率，六组各一个 + 合计。
    # 断言已在上一步硬拦；这里把「算得平」这件事也留在 stdout，便于 evidence 原样截取。
    _rates, _overall = strict_rates(summary, by_group)
    print("== M6 分母自洽断言 ==")
    for g in "ABCDEF":
        s = summary[g]
        n = len(by_group[g])
        print(f"  [{g}] PASS {s['PASS']} + WARN {s['WARN']} + FAIL {s['FAIL']} + "
              f"BLOCKED {s['BLOCKED']} == 条数 {n} -> {'OK' if (s['PASS'] + s['WARN'] + s['FAIL'] + s['BLOCKED']) == n else 'FAIL'}"
              f"　严格通过率 {_rates[g]}")
    print(f"  合计 严格通过率 {_overall}（WARN 计入分母、不计入通过）")
    print("== 断言全部通过 ==")

    add("| 组 | 条数 | 严格通过率 | PASS | WARN | FAIL | BLOCKED | 判定 |")
    add("|---|---|---|---|---|---|---|---|")
    rates, overall_rate = strict_rates(summary, by_group)
    for g in "ABCDEF":
        s = summary[g]
        n = len(by_group[g])
        if n == 0:
            gcolor = "🔴"
            note = f"← 0 条用例未执行（应 {EXPECTED[g]} 条），按红线 16 不计通过"
        else:
            gcolor = "🔴" if s["FAIL"] else ("⚪" if s["BLOCKED"] else ("🟡" if s["WARN"] else "🟢"))
            note = ""
            if n != EXPECTED[g]:
                # M6 第 3 条：分母用实跑数，与分子同源；P-Z 表列数只作对照，不许拿来当分母
                note = f"← 实跑 {n} 条（P-Z 表列 {EXPECTED[g]} 条，以实跑为准）"
            elif g in ("C", "F"):
                note = "← 任一 FAIL 直接全红"
            elif g == "A":
                note = "← FAIL 即全部结论作废" if s["FAIL"] else ""
        # 条数只写「N 条」：绝不再写 n/n，那个写法会被读成「N 条全过」（R26 收口）
        add(f"| {GROUP_NAMES[g]} | {n} 条 | {rates[g]} | {s['PASS']} | {s['WARN']} | "
            f"{s['FAIL']} | {s['BLOCKED']} | {gcolor} {note} |")
    add("")
    add(f"**严格通过率合计：{overall_rate}**（PASS {sum(summary[g]['PASS'] for g in 'ABCDEF')}"
        f" / 实跑 {sum(len(by_group[g]) for g in 'ABCDEF')} 条；"
        f"WARN {sum(summary[g]['WARN'] for g in 'ABCDEF')} 条计入分母、不计入通过）")
    add("")

    # ---------- FAIL / WARN / BLOCKED 明细 ----------
    fails = [r for r in results if r["status"] == "FAIL"]
    warns = [r for r in results if r["status"] == "WARN"]
    blocks = [r for r in results if r["status"] == "BLOCKED"]

    add("## FAIL 明细")
    add("")
    if not fails:
        add("（无）")
    else:
        add("| # | 检查 | 证据 |")
        add("|---|---|---|")
        for r in fails:
            ev = r["evidence"].replace("|", "\\|").replace("\n", " ")
            add(f"| {r['id']} | {r['group']} 组 | {ev} |")
    add("")

    add("## WARN 明细")
    add("")
    if not warns:
        add("（无）")
    else:
        add("| # | 检查 | 证据 |")
        add("|---|---|---|")
        for r in warns:
            ev = r["evidence"].replace("|", "\\|").replace("\n", " ")
            add(f"| {r['id']} | {r['group']} 组 | {ev} |")
    add("")

    if blocks:
        add("## BLOCKED 明细")
        add("")
        for r in blocks:
            add(f"- **{r['id']}**：{r['evidence']}")
        add("")

    # ---------- 空过条目（红队视角） ----------
    vacuous_markers = ("空过", "未实测", "无从核对", "无任何", "缺失", "不存在", "无法证明", "未能实测")
    vacuous = [r for r in results if r["status"] == "WARN" and any(k in r["evidence"] for k in vacuous_markers)]
    add("## 空过 / 未实测条目（看似绿其实没测到）")
    add("")
    if not vacuous:
        add("（无）")
    else:
        for r in vacuous:
            add(f"- **{r['id']}**：{r['evidence'][:180]}")
    add("")

    # ---------- 模块完成定义 ----------
    if modules:
        add("## 模块完成定义核对（MOD，不计入 36/38 条）")
        add("")
        add("| 项 | 判定 | 证据 |")
        add("|---|---|---|")
        for r in modules:
            ev = r["evidence"].replace("|", "\\|").replace("\n", " ")
            add(f"| {r['id']} | {COLOR.get(r['status'], r['status'])} | {ev} |")
        add("")
        msum = {s: sum(1 for r in modules if r["status"] == s) for s in ("PASS", "WARN", "FAIL", "BLOCKED")}
        add(f"MOD 汇总：{len(modules)} 条 → PASS {msum['PASS']} / WARN {msum['WARN']} / FAIL {msum['FAIL']}")
        add("")

    # ---------- 角色评分（人填） ----------
    add("## 角色评分（人填，脚本不代填）")
    add("")
    add("> P-Z §四 / §七第 6 条：**不得让模型自己填角色评分**。以下四项须由人评：")
    add("")
    add("| 项 | 分数 | 依据 |")
    add("|---|---|---|")
    add("| 经济逻辑 | 待填 /5 | 能说清『为什么它会赚钱』 |")
    add("| 失效场景 | 待填 /5 | 能指出具体哪年哪月会亏 |")
    add("| 参数稳健 | 待填 /5 | ±20% 后衰减 <30% / <50% / >50% |")
    add("| 可解释 | 待填 /5 | 每个条件能对回原话/变量名 |")
    add("")
    add("红队独立评分：**待填**（抓到问题数 ≥3 才算干活；报『全部通过』记 0 分）")
    add("")

    # ---------- 红队发现 ----------
    add("## 红队发现（脚本自动汇总）")
    add("")
    substantive = fails + vacuous
    add(f"- 实质问题（FAIL + 空过）：**{len(substantive)} 条**；WARN 共 {len(warns)} 条")
    top_fail = sorted({r["group"] for r in fails})
    if top_fail:
        add(f"- FAIL 集中在：{'/'.join(top_fail)} 组 —— "
            + "；".join(f"{r['id']}：{r['evidence'][:90]}" for r in fails[:4]))
    add("- 口径核对：P-Z 标题与 `check.py` 枚举已于 2026-11-24 统一为 **38 条**"
        "（A8+B8+C5+D6+E6+F5）；B7/B8 为 2026-11-16/17 追加，未删条。**总数以 `check.py` 实跑为准。**")
    add("")

    # ---------- 数据来源标注 ----------
    meta_p = Q / "e" / "out" / "health_report.meta.json"
    if meta_p.exists():
        try:
            meta = json.loads(meta_p.read_text(encoding="utf-8"))
            if meta.get("constructed_demo") or meta.get("data_source") == "fixtures":
                add("## ⚠ 数据来源标注（影响 E 组证据强度）")
                add("")
                add(f"- `e/out` 正式产物：`data_source={meta.get('data_source')}`、"
                    f"`constructed_demo={meta.get('constructed_demo')}`。")
                add(f"- 入账笔数：paper={meta.get('counts', {}).get('paper')} / "
                    f"csv={meta.get('counts', {}).get('csv')} / ocr={meta.get('counts', {}).get('ocr')} / "
                    f"kept={meta.get('counts', {}).get('kept')}。")
                add("- 含义：E1/E6 的队列与 reasons 证据来自**构造数据**（P-E §九 明确允许构造验证），"
                    "**不是真实账户流水**；接实盘前必须用真实 paper 数据重跑本组。")
                add("")
        except Exception:
            pass

    # ---------- 三条底线 ----------
    add("## 三条验收底线（P0 §9 / P-Z §六）")
    add("")
    add("1. 没有需要模型计算的数字 —— 本报告所有数字来自脚本输出，见各条证据。")
    add(f"2. 断电重启能恢复 —— 见 A 组（账本/快照）：本次 A 组 {len(by_group['A'])} 条，"
        f"PASS {summary['A']['PASS']} / FAIL {summary['A']['FAIL']}"
        + ("（A 组有 FAIL，该条**不满足**）" if summary["A"]["FAIL"] else "，本次无 FAIL。"))
    add(f"3. 删掉测试集能跑完 —— 本轮未做；C 组 {len(by_group['C'])} 条中 "
        f"PASS {summary['C']['PASS']} / WARN {summary['C']['WARN']} / FAIL {summary['C']['FAIL']}，"
        "只能说明未读测试集，不等于删了能跑。")
    add("")

    # ---------- 慢告警（必须在报告首行） ----------
    total_elapsed = time.perf_counter() - T_START
    if total_elapsed > SLOW_SEC:
        alert = (f"> ⚠ 生成告警：本次出报告总耗时 {total_elapsed:.1f} 秒（超过 {SLOW_SEC:.0f} 秒硬线），"
                 f"期间实跑 {len(results)} 条检查（A–F）+ {len(modules)} 条 MOD。")
        lines.insert(0, alert)
        lines.insert(1, "")
        print(alert)

    text = "\n".join(lines) + "\n"
    # 与 check.py 同一类环境限制：已存在文件不能覆盖（PermissionError: [Errno 13]，
    # os.replace 也拒、sandbox 下 unlink 还会被拦）。报告只是留痕副本，不许让它
    # 以 traceback 收尾——判定结果已经在上面算完了。
    out_path = Path(a.out)
    try:
        out_path.write_text(text, encoding="utf-8")
        print(f"报告 → {out_path}")
    except OSError as _exc:
        alt = out_path.with_name(
            f"{out_path.stem}_{datetime.now().strftime('%Y%m%d-%H%M%S')}{out_path.suffix}")
        try:
            alt.write_text(text, encoding="utf-8")
            print(f"⚠ 报告被拒写（{type(_exc).__name__}: {_exc}）→ 已改写到 {alt}")
        except OSError as _exc2:
            print(f"⚠ 报告写不进去（{type(_exc).__name__}: {_exc}）；改名亦失败"
                  f"（{type(_exc2).__name__}: {_exc2}）→ 本次不落盘，判定以上方为准")
    print(f"总判定：{color} {reason}")
    return 0


if __name__ == "__main__":
    try:
        import sys
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    except Exception:
        pass
    raise SystemExit(main())
