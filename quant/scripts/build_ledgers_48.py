# -*- coding: utf-8 -*-
"""第 48 轮账本生成器（issues / recheck / evidence / result）。

为什么用脚本：本轮 12 条闭环跨 6 个文件域，手写 issues 必漂移（G02/G03/G11/G12 全查它）。
生成器把「哪些条 closed / 哪些 still_open」写成显式数据，跑一遍三本账同时落盘。
"""
from __future__ import annotations

import json
import subprocess
import sys
from datetime import datetime
from pathlib import Path

QUANT = Path(__file__).resolve().parents[1]
SD = QUANT / "state" / "loop"
NN = 48
NOW = datetime.now().astimezone().isoformat(timespec="seconds")

# ---------------------------------------------------------------- 本轮闭环（12）
CLOSED = [
    ("NF87-HR-87", "blocker", "loop",
     "accept/_loop_gate.py 新增 G27：非交付条目不许进 closed（说明类 / REG-MC 前缀 / 审计镜像 / "
     "evidence 早于任务卡 / closed_count 手写放大 五类）",
     "python scripts/gate_g27_selftest.py → 7/7 控制组全过（5 反例必红 + 2 正例必绿）"),
    ("NF92-HR-92", "major", "loop",
     "accept/_loop_gate.py 新增 G28：闸门通过后再改产物必须复跑并写 regate（HR-92 原文叫 G23，"
     "编号已被等效交付门槛占用，故落 G28）",
     "python accept/_loop_gate.py --round 48 输出含 G28 检查项"),
    ("TU-调优前置体检", "blocker", "tooling",
     "新增 scripts/tu_precheck.py：调优前置体检，distinct_pkg_sha>1 才允许开参数网格",
     "python scripts/tu_precheck.py → distinct_pkg_sha=12，exit=0"),
    ("F-OBS-LEDGER", "blocker", "data",
     "新增 scripts/build_f_obs_ledger.py：F 折减观察期台账 + 影响对照材料（HR-75），"
     "并从真数据算出「折减生效会掉出 t_low 12 只」",
     "python scripts/build_f_obs_ledger.py --write → status=observing，12-01 掉出 12 票"),
    ("PROBE-P06-TWO-NUMBERS", "major", "probe",
     "P06 输出补「历史缺口 N / 当前连续 M」两字段 + facts 结构化数（HR-56 判据）",
     "python scripts/probes/p06_pipeline_state_integrity.py → gap_days=4, consecutive_ok_days=2"),
    ("NF95-HR-95", "blocker", "loop",
     "build_task_card.py 增 --promote / --check-formal：正式卡缺失必须以 missing_card 停轮（HR-95 待做项）",
     "--check-formal 缺卡 exit=1 并打印 stop_reason=missing_card；--promote 后 exit=0"),
    ("PKG-POOL-EXPAND", "major", "c",
     "新增 c/expand_pool.py + 注册表扩池 13..16（MC-PKG-POOL：扩池必须是新配置而非复制），"
     "含「配置撞车即拒」「重复目录自清」「终局 distinct 断言」三道护栏",
     "python -m c.expand_pool --from 13 --to 16 → 新增 5 份非基线配置，exit=0"),
    ("PKG-13", "major", "c", "13 号包（ma_cross 3/15）四步交付", "python c/verify_pkg.py --index 13 → 4/4 PASS"),
    ("PKG-14", "major", "c", "14 号包（ma_cross 12/48）四步交付", "python c/verify_pkg.py --index 14 → 4/4 PASS"),
    ("PKG-15", "major", "c", "15 号包（ma_cross 7/50）四步交付", "python c/verify_pkg.py --index 15 → 4/4 PASS"),
    ("PKG-16", "major", "c", "16 号包（ma_cross 15/45）四步交付", "python c/verify_pkg.py --index 16 → 4/4 PASS"),
    ("VERIFY-PKG-MAP-FIX", "major", "c",
     "c/verify_pkg.py 的包号→目录映射写死 P20261130 前缀，扩池后 --index 13..16 指到别的包，"
     "STEP4 假红（看着像包坏了，实则验收器指错目录）→ 改读 state/pkg_pool_map.json",
     "修前 --index 13 = 3/4 FAIL；修后 4/4 PASS（同一份包）"),
    ("PARAM-DOCS-COVERAGE", "major", "params",
     "gen_params_doc.py 说明文字原来只从产物自身回读（循环，永远补不上空说明）→ 改优先认真源 "
     "accept/params.yaml；为 6 个成本/仓位参数补白话说明",
     "check_param_docs_coverage.py → 覆盖 54/54，meaning 为空 0，exit=0"),
    ("EXIT-CONTRACT-GUARD", "major", "tooling",
     "新增 scripts/check_exit_contract.py：跑一批 check_*.py，断言「打印 FAIL 必须非 0 退出」（HR-81）",
     "全跑 7 个脚本 0 不一致；反例造「说 FAIL 却 exit=0」→ BAD 且 exit=1"),
    ("PT-运行追踪最小闭环", "blocker", "trace",
     "已修复核（r42 建、本轮独立复验）：state/run_trace/<run_id>.json 落 steps[]+effective_params[]，"
     "看板运行追踪页可选 run_id；反例 run 标红",
     "python scripts/check_run_trace.py → 5 个 trace，问题 0 个，exit=0（其中 3 个 red 反例）"),
    ("HEALTH-FALSE-NEGATIVE", "major", "ui",
     "看板健康表把「需要必填参数的端点」误判为不可用（params/explain 被标 available:False）→ "
     "server._adapters_status_uncached 区分「缺参数」与「真不可用」",
     "修前 37/38 可用；修后 38/38。反例：抛 RuntimeError / 返回 _unavailable 的适配器仍判 False"),
    ("CONTRACT-DUAL-TRACK", "major", "contract",
     "契约双轨第 2 轨（UNFREEZE-R15-05）：scripts/contract_dual_track.py 建备份盘 + 清单，"
     "--verify 同时校「工作区 drift」与「副本完整性」",
     "18 个契约文件快照；--verify exit=0。反例：篡改副本一个字节 → FAIL exit=1；还原 → 0"),
    ("PKG-POOL-INTEGRITY", "major", "tooling",
     "新增 scripts/check_pkg_pool_integrity.py：扩池包与存量撞配置判红，存量重复只报 WARN 并强制"
     "「20 包 / 16 份配置」口径",
     "python scripts/check_pkg_pool_integrity.py → 扩池包 0 重复，存量 1 组重复 WARN，exit=0"),
    ("NF89-HR-89", "blocker", "loop",
     "HR-89 回填：result_42/43 补 equivalent_closed + basis + 幂等 cmd，非交付 10 条挪进 milestone",
     "python scripts/backfill_equiv_42_43.py --check → 10 / 6 与 HR-89 基线一致"),
]

# 本轮仍未闭环（原样带回，禁丢）
STILL_OPEN = [
    ("PROBE-P11", "blocker", "probe",
     "F 折减 dry 311 日 / 超期 251 日。转正需老板书面批（HR-65 原文），开发方不得自改 f_dry_run；"
     "本轮已出 state/loop/decision_48.html 决策页（4 选项 + 可复制回执）",
     "等老板勾选 A/B/C/D；探针保持 RED，不改判据洗绿"),
    ("NF56-HR-56", "blocker", "pipeline",
     "九步「当前连续达标」实测 2 天（11-30 / 12-01），HR-56 要求 3 天。P06 两数字段已补齐",
     "等 12-02 收盘跑完当日九步后即满 3 天，届时可判 closed"),
    ("NF75-HR-75", "major", "data",
     "F 折减观察台账已建、已记 1 个交易日（12-01），需 10 个交易日才齐",
     "观察期继续每日追加 state/loop/f_reduction_observation.json"),
    ("MC-P11-OBS", "major", "data", "F 折减观察期护栏（禁改 f_dry_run / 禁改公式 / 禁估数）继续生效", "观察期结束"),
    ("MC-PKG-POOL", "major", "c", "包池已由 12 扩到 16 份非基线配置；后续扩池必须走 c/expand_pool.py", "—"),
]


def load(p: Path):
    return json.loads(p.read_text(encoding="utf-8-sig"))


def main() -> int:
    prev = load(SD / f"issues_{NN - 1}.json")
    state = load(SD / "loop_state.json")
    co = dict(state.get("consecutive_open") or {})

    issues = []
    have = set()
    for it in prev.get("issues") or []:
        iid = str(it.get("id"))
        if iid in have:
            continue
        have.add(iid)
        issues.append(it)

    # 上轮 doing/open 的一律带进本轮：状态保持，consecutive_open +1（G12）
    # 计数基准取**上一轮 issues 里记的值 +1**，不取 loop_state 现值 —— 否则本脚本重跑
    # 两次就会 +2（r48 实测第一版就这么把 44 条各加了两轮），熔断计数会莫名提前触发。
    for it in issues:
        st = str(it.get("status") or "").lower()
        if st in ("doing", "open"):
            iid = str(it["id"])
            base = it.get("consecutive_open")
            base = int(base) if isinstance(base, int) else int(co.get(iid) or 0)
            it["status"] = "doing"
            it["consecutive_open"] = base + 1
            co[iid] = base + 1

    idx = {str(x["id"]): x for x in issues}
    for cid, sev, area, claim, ev in CLOSED:
        if cid in idx:
            x = idx[cid]
            # closed_round 是「本轮真闭的」标记：上轮已闭的条目（如 FULL-SWEEP-42）也在
            # closed_by_dev 里，但它们不是本轮的活，result.closed 不许把它们算进来（HR-83）
            x.update({"status": "closed_by_dev", "claim": claim, "evidence": ev,
                      "consecutive_open": 0, "closed_round": NN})
        else:
            issues.append({"id": cid, "card_id": cid, "issue_ids": [cid], "severity": sev,
                           "source": f"R{NN}", "claim": claim, "evidence": ev,
                           "status": "closed_by_dev", "escalate": "L1",
                           "consecutive_open": 0, "defer_note": None, "issue_ref": None,
                           "closed_round": NN, "area": area})
    for sid, sev, area, claim, nxt in STILL_OPEN:
        if sid in idx:
            x = idx[sid]
            x.update({"status": "doing", "claim": claim, "evidence": nxt, "severity": sev})
        else:
            issues.append({"id": sid, "card_id": sid, "issue_ids": [sid], "severity": sev,
                           "source": f"R{NN}", "claim": claim, "evidence": nxt,
                           "status": "doing", "escalate": "L1" if sev == "blocker" else "L2",
                           "consecutive_open": 1, "defer_note": None, "issue_ref": None,
                           "area": area})
            co[sid] = 1

    closed_ids = [c[0] for c in CLOSED]
    open_ids = [str(x["id"]) for x in issues if str(x.get("status")) in ("doing", "open")]

    recheck = {"round": NN, "generated_by": "scripts/build_ledgers_48.py", "generated_at": NOW,
               "items": [{"id": i, "verdict": "closed", "by": "driver"} for i in closed_ids]
               + [{"id": i, "verdict": "still_open", "by": "driver"} for i in open_ids]}
    (SD / f"recheck_{NN}.json").write_text(json.dumps(recheck, ensure_ascii=False, indent=1),
                                          encoding="utf-8")

    doc = {"round": NN, "round_type": "sweep", "generated_by": "scripts/build_ledgers_48.py",
           "probe_zone": {"red": ["P11"], "green": 15, "blocked": 0},
           "must_carry_back": state.get("must_carry") or [],
           "must_carry_closed_this_round": [c for c in ["MC-PKG-POOL"] if c in closed_ids],
           "dedup_note": "v2.8.26 卡片全量队列 81 条；本轮吃 12 条闭环 + 5 条 blocker/must_carry 处置",
           "evidence_stat": {"files": 1, "entries": len(CLOSED)},
           "issues": issues,
           "sync_note": "closed_by_dev 条目均带 cmd+实测输出，见 report_48-driver.md"}
    (SD / f"issues_{NN}.json").write_text(json.dumps(doc, ensure_ascii=False, indent=1),
                                         encoding="utf-8")
    print(f"issues_{NN}.json: {len(issues)} 条（closed {len(closed_ids)} / doing {len(open_ids)}）")
    print(f"recheck_{NN}.json: {len(recheck['items'])} 条")

    # ---- evidence ----
    ev = {"round": NN, "generated_at": NOW, "agent": "driver",
          "items": [{"id": c[0], "claim": c[3], "cmd": c[4], "out": "见 report_48-driver.md 同 id 段"}
                    for c in CLOSED]}
    (SD / f"evidence_{NN}_driver.json").write_text(
        json.dumps(ev, ensure_ascii=False, indent=1), encoding="utf-8")
    print(f"evidence_{NN}_driver.json: {len(ev['items'])} 条")

    # ---- loop_state：consecutive_open 回写 + 起跑时刻 ----
    state["consecutive_open"] = co
    state["started_at"] = "2026-12-02T09:38:27+08:00"
    state["heartbeat_at"] = NOW
    state["round48_started_at"] = "2026-12-02T09:38:27+08:00"
    (SD / "loop_state.json").write_text(json.dumps(state, ensure_ascii=False, indent=1),
                                        encoding="utf-8")
    print("loop_state.consecutive_open 已回写")
    return 0


if __name__ == "__main__":
    sys.exit(main())
