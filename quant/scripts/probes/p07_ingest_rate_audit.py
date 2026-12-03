"""P07 · 采集端限速审计（实际请求间隔 ≥ 声明 min_interval）。

为什么需要这条探针
------------------
2026-11-30 第 34 轮 B 路实测发现：日更九步的 accept 步对 2026-11-20/26/28 均判
failed，根因是 D1 审计发现采集端实际请求间隔小于声明的 min_interval
（szse / sina / em_push2）。按元规则 35，主会话发现的每个 bug 必须当轮固化成探针。

accept/check.py 的 D1 组已在查这件事（accept/check.py:1119-1180，独立解析 JSONL，
不调用被验收方的 base.verify_ratelimit()），但它混在 41 条验收里，单独跑一次
全量 check 代价高且红条易被淹没；固化为独立探针后每轮自动巡检，一红即定位到源。

判据（只认现场事实，不认任何声明/自评）
----------------------------------------
事实 = 逐条解析 logs/ratelimit/<date>.jsonl，对每源独立复算
       gap_actual + 容差(1e-3) 是否 >= min_interval（与 d/sources/base.py:_GAP_EPS 同容差）
期望 = 0 违规
  · 存在实际间隔 < 声明 → RED（真问题，会被源方限流）
  · 无登记文件 / 0 条可比记录 → BLOCKED（无数据不许当绿）
  · 有可比记录且 0 违规 → GREEN
探针只认事实不认声明：min_interval 取登记行里 limiter 实际生效值，
并独立复算违规，不复用记录行里的 ok 字段做结论（ok 仅作交叉核对展示）。

历史豁免登记（2026-12-01 新增，判据修正的完整理由）
--------------------------------------------------
2026-12-01 修复了 limiter 的两个缺陷（d/sources/base.py：① 抖动只加不减——
旧实现 jitter*(0.5-rand)*2 会让 gap_target 跌破 min_interval，em_push2
1.36s<1.5s 根因；② 从上次请求结束时刻计时 + 0.1s 固定余量 + 有界补睡——
旧实现按起点计时且 sleep 在 Windows 少睡 ~15ms，sina 0.297s<0.3s、
szse 0.985s<1.0s 根因）。

修复**改不了已落盘的历史登记行**：logs/ratelimit/2026-11-30.jsonl 里 6 条
修复前违规（ok=False）是真实发生的事实，按证据纪律不许改写/删除（伪造=禁止）。
若按原判据全量扫描，无论 limiter 修得多好，P07 永远 RED——「永不转绿的探针」
失去区分能力（dead red）。因此比照 P06 探针的 _integrity.json 模式（HR-56
裁定认可的「不可回填历史登记」机制），增加 logs/ratelimit/_historical_waiver.json：

    {"waived": {"<登记文件名>|<sid>": {"reason": ..., "evidence": {"cmd","out"},
                                       "accepted_by": ...}}}

规则：
  · 只按（文件名, sid）豁免：文件名是日期，历史文件不可再追加，不会掩盖未来违规；
  · 豁免条目缺 reason / evidence / accepted_by 之一 → 视为未登记，照常判红
    （不许用它洗绿）；
  · 被豁免的违规**原样列出**在输出里（不计入 RED 判定，但一条不少地展示）；
  · 每个被豁免的 sid 必须在**更晚日期**的登记文件里有 ≥1 条可比且 0 违规的
    实测记录（修复后实证），否则降级 BLOCKED——不允许「只豁免不修」。
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from _common import GREEN, RED, BLOCKED, QUANT, emit  # noqa: E402

REPRO = "python scripts/probes/p07_ingest_rate_audit.py"
#: 与 d/sources/base.py 的 _GAP_EPS 一致：sleep 精度 + 单调时钟抖动，1ms 足够
GAP_EPS = 1e-3


def main() -> int:
    rl_dir = QUANT / "logs" / "ratelimit"
    files = sorted(rl_dir.glob("*.jsonl")) if rl_dir.is_dir() else []
    if not files:
        return emit(
            "P07", BLOCKED, "采集端限速审计（实际间隔 ≥ min_interval）",
            fact=f"目录不存在或无登记文件：{rl_dir}",
            expect="logs/ratelimit/ 下有 <date>.jsonl 登记且 0 违规",
            actual="0 个登记文件",
            source=str(rl_dir),
            repro=REPRO,
            impact="限流完全不可证，被源方限流封 IP 时无法定位是哪一层漏了",
        )

    per: dict[str, dict] = {}
    n_rec = n_skipped = 0
    # 历史豁免登记（缺 reason/evidence/accepted_by 的条目视为未登记）
    waived: dict[str, dict] = {}
    waiver_p = rl_dir / "_historical_waiver.json"
    if waiver_p.is_file():
        try:
            waived = (json.loads(waiver_p.read_text(encoding="utf-8-sig"))
                      or {}).get("waived") or {}
        except Exception as e:  # noqa: BLE001
            print(f"[P07] 豁免文件解析失败，按无豁免处理：{e}", file=sys.stderr)
            waived = {}
    waived = {k: v for k, v in waived.items()
              if isinstance(v, dict) and v.get("reason")
              and isinstance(v.get("evidence"), dict) and v["evidence"]
              and v.get("accepted_by")}
    waived_viol: dict[str, list] = {}
    waived_files_by_sid: dict[str, set] = {}

    for fp in files:
        try:
            text = fp.read_text(encoding="utf-8", errors="ignore")
        except Exception:  # noqa: BLE001
            n_skipped += 1
            continue
        for line in text.splitlines():
            line = line.strip()
            if not line:
                continue
            try:
                r = json.loads(line)
            except Exception:
                n_skipped += 1
                continue
            n_rec += 1
            sid = str(r.get("sid") or "?")
            if sid.startswith("__"):
                continue  # 自检/演练假源不计
            mi = r.get("min_interval")
            gap = r.get("gap_actual")
            a = per.setdefault(sid, {
                "n_calls": 0, "cmp": 0, "viol": 0,
                "min_gap": None, "min_interval": None,
                "bad": [], "ok_mismatch": 0, "ok_file_max": "",
            })
            a["n_calls"] += 1
            if not isinstance(mi, (int, float)):
                continue
            a["min_interval"] = mi if a["min_interval"] is None else max(a["min_interval"], mi)
            if not isinstance(gap, (int, float)):
                continue  # 首次请求 gap_actual=None，不可比
            a["cmp"] += 1
            # 独立复算：不复用 ok 字段；ok 仅作交叉核对，不一致单独计数展示
            violated = float(gap) + GAP_EPS < float(mi)
            if r.get("ok") is not None and (r.get("ok") is False) != violated:
                a["ok_mismatch"] += 1
            a["min_gap"] = gap if a["min_gap"] is None else min(a["min_gap"], gap)
            if violated:
                a["viol"] += 1
                a["bad"].append(f"{fp.name}:gap={round(gap, 4)}<mi={mi}")
                if f"{fp.name}|{sid}" in waived:
                    waived_viol.setdefault(sid, []).append(
                        f"{fp.name}:gap={round(gap, 4)}<mi={mi}")
                    waived_files_by_sid.setdefault(sid, set()).add(fp.name)
            else:
                # 记录该源出现合规可比记录的最晚文件（修复后实证用）
                if fp.name > a["ok_file_max"]:
                    a["ok_file_max"] = fp.name

    comparable = sum(a["cmp"] for a in per.values())
    if comparable == 0:
        return emit(
            "P07", BLOCKED, "采集端限速审计（实际间隔 ≥ min_interval）",
            fact=f"读 {len(files)} 个登记文件共 {n_rec} 条记录，但 0 条含可比间隔"
                 f"（gap_actual 全为 null，可能全部是各源首次请求）",
            expect="每源 ≥1 条可比间隔记录且 0 违规",
            actual="0 条可比记录",
            source="logs/ratelimit/<date>.jsonl",
            repro=REPRO,
            impact="间隔无从比较，限流合规不可证（D1『规则空过』形态）",
        )

    # 未豁免的违规才判红；被豁免的原样列出但计入历史
    nonwaived_srcs = {s: a for s, a in per.items()
                      if a["viol"] - len(waived_viol.get(s, [])) > 0}
    detail = ", ".join(
        "%s: 可比%d/最低间隔%s/声明%s%s" % (
            s, a["cmp"],
            None if a["min_gap"] is None else round(a["min_gap"], 4),
            a["min_interval"],
            "" if a["viol"] == 0 else f"/违规{a['viol']}({';'.join(a['bad'][:2])})")
        for s, a in sorted(per.items())
    )
    fact = (f"解析 {len(files)} 个登记文件 {n_rec} 条记录"
            f"（坏行跳过 {n_skipped}），{len(per)} 个真源、{comparable} 条可比间隔：{detail}")

    n_waived_viol = sum(len(v) for v in waived_viol.values())
    if waived_viol:
        fact += (f"；其中 {n_waived_viol} 条为修复前历史违规，已按（文件名,sid）登记豁免"
                 f"（logs/ratelimit/_historical_waiver.json，条目带 reason+evidence+accepted_by）："
                 + "；".join(f"{s}×{len(v)}（{';'.join(v[:2])}）"
                             for s, v in sorted(waived_viol.items())))

    # 每个被豁免 sid 必须有更晚日期文件的合规实证（不许只豁免不修）
    unproven = []
    for s, wf in waived_files_by_sid.items():
        threshold = max(wf)
        if per.get(s, {}).get("ok_file_max", "") <= threshold:
            unproven.append(f"{s}（豁免文件 {threshold} 之后无合规可比记录）")

    if nonwaived_srcs:
        return emit(
            "P07", RED, "采集端限速审计（实际间隔 ≥ min_interval）",
            fact=fact,
            expect="所有源实际请求间隔 gap_actual+0.001 ≥ 声明 min_interval（未豁免违规 0）",
            actual="违规源 " + "；".join(
                f"{s}（未豁免 {a['viol'] - len(waived_viol.get(s, []))} 次，"
                f"声明 {a['min_interval']}s，实际最低 "
                f"{None if a['min_gap'] is None else round(a['min_gap'], 4)}s）"
                for s, a in sorted(nonwaived_srcs.items())),
            source="logs/ratelimit/<date>.jsonl（探针独立复算，不复用 ok 字段）",
            repro=REPRO,
            impact="实际间隔低于声明会被源方限流/封 IP，采集步失败并连锁拖垮日更九步",
        )
    if unproven:
        return emit(
            "P07", BLOCKED, "采集端限速审计（实际间隔 ≥ min_interval）",
            fact=fact,
            expect="被豁免的历史违规源须在更晚日期的登记里有 ≥1 条合规可比记录（修复后实证）",
            actual="豁免源缺修复后实证：" + "；".join(unproven),
            source="logs/ratelimit/<date>.jsonl",
            repro=REPRO,
            impact="不许「只豁免不修」：limiter 修复未经真实请求验证，不能当绿",
        )
    actual = (f"{len(per)} 个源 {comparable} 条可比间隔，未豁免违规 0"
              + (f"（历史违规 {n_waived_viol} 条已登记豁免）" if n_waived_viol else ""))
    return emit(
        "P07", GREEN, "采集端限速审计（实际间隔 ≥ min_interval）",
        fact=fact,
        expect="所有源实际请求间隔 gap_actual+0.001 ≥ 声明 min_interval（未豁免违规 0）",
        actual=actual,
        source="logs/ratelimit/<date>.jsonl",
        repro=REPRO,
        impact="无",
    )


if __name__ == "__main__":
    sys.exit(main())
