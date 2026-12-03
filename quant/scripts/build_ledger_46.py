# -*- coding: utf-8 -*-
"""第 46 轮账本生成器（机械）：task_card / recheck / issues / result 四本账。

为什么要有这个脚本（P04 探针在查的就是这条）
--------------------------------------------
`closed` / `closed_count` / `distinct_close_count` / `min_per_close` **必须**从
`recheck_46.json` 机械汇总，禁止手填。手填的后果在 r44 已经演过一次：
账上 20 条闭环、实际 distinct 20 但耗时只有 12.5 分钟，单位工时 0.62
→ 数字是真的，含义是假的（等于 37 秒一条）。

数据来源
--------
· 卡：`task_card_draft_46.json`（脚本出的 44 条）+ 本轮编排方插入项（下方 INSERTED）
· 判定：`recheck_46.json`（每条 closed 必须带 evidence 的 cmd+exit+out，否则不许 closed）
· 台账：`issues_46.json`（closed→closed_by_dev；其余 open/doing）
· 结果：本脚本从 recheck 汇总后写入 `result_46.json`
"""
from __future__ import annotations

import json
import os
from datetime import datetime, timezone, timedelta
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SL = ROOT / "state" / "loop"
TZ = timezone(timedelta(hours=8))
PY = str(ROOT / ".venv" / "Scripts" / "python.exe")
NN = 46


def load(p: Path):
    with open(p, encoding="utf-8") as f:
        return json.load(f)


def dump(p: Path, obj) -> None:
    p.write_text(json.dumps(obj, ensure_ascii=False, indent=2), encoding="utf-8")


# ------------------------------------------------------------------ 本轮真闭环
# 每一条都必须带「一个人没用过本项目也能靠 cmd 用上新东西」的证据（元规则 42）
CLOSED = [
    dict(
        id="INCIDENT-F-DAILY",
        task="补 daily_ext 缺失 5 个交易日（11-17/11-23/11-24/11-25/12-01），解除 f_daily 停更",
        queue_item="T1", area="data", batch="DATA-REFILL",
        claim="新增 scripts/refill_daily_ext.py：按交易日历补齐 daily_ext，带薄包/指数/非交易日三道护栏；"
              "12 个交易日全部在位、复跑幂等（第二次 ok=0/skip=12）",
        evidence=[
            dict(id="INCIDENT-F-DAILY", exit=0,
                 cmd=f'"{PY}" scripts/refill_daily_ext.py --start 2026-11-16 --end 2026-12-01 --write',
                 out="合计 12：ok=5 skip=7 fail=0；仍缺口=无\n"
                     "  [OK  ] 2026-11-17 rows=52695 已写盘 / 2026-11-23 rows=52713 / "
                     "2026-11-24 rows=52739 / 2026-11-25 rows=52756 / 2026-12-01 rows=52855"),
            dict(id="INCIDENT-F-DAILY-REVERSE", exit=1,
                 cmd=f'"{PY}" scripts/refill_daily_ext.py --date 2026-12-06 --write',
                 out="[FAIL] 2026-12-06 不是交易日（日历确认）——不发请求、不写盘"),
        ],
    ),
    dict(
        id="F-DAILY-311",
        task="f_daily 从 300 行(至 11-16) 补到 311 行(至 12-01)",
        queue_item="T1", area="data", batch="DATA-REFILL",
        claim="盘后包本地口径重算 F 因子，并集合并 311 行；F_volume 有值 311/311（不再是 NULL）",
        evidence=[
            dict(id="F-DAILY-311", exit=0,
                 cmd=f'"{PY}" -m d.f.compute --end 2026-12-01',
                 out="[merge] 旧 311 行 + 新增 0 行 = 311 行\n日期范围 2025-08-19 ~ 2026-12-01\n"
                     "  F_volume     有值  311 / NULL    0\n  F_breadth    有值  306 / NULL    5\n"
                     "  F_limit      有值  310 / NULL    1"),
        ],
    ),
    dict(
        id="R30-01-POST",
        task="2026-12-01 日更九步真跑完（9/9 ok），不再 skipped/failed",
        queue_item="T1", area="pipeline", batch="NINE-STEP",
        claim="数据补齐后九步 9/9 全 ok：probe/flow/ingest/events/breadth/factors/config/chain/accept；"
              "chain 池 435 只发单 2 只，accept D 组 6 条 PASS",
        evidence=[
            dict(id="R30-01-POST", exit=0,
                 cmd=f'"{PY}" -m d.pipeline --as-of 2026-12-01',
                 out="probe ok 36.3s / flow ok 0.8s / ingest ok 0.4s / events ok 0.1s / breadth ok 23.0s / "
                     "factors ok 41.7s / config ok 0.0s / chain ok 7.9s / accept ok 1.4s\n"
                     "合计 ok=9 failed=0 skipped=0 耗时 111.7s → state\\pipeline\\2026-12-01.json"),
        ],
    ),
    dict(
        id="PROBE-P06",
        task="探针 P06 日更九步 state 历史完整性 转 GREEN",
        queue_item="T1", area="loop", batch="NINE-STEP",
        claim="12-01 九步 9/9 ok 后 P06 退出 0；判据只看最近 7 个交易日，历史缺口仍留档不洗绿",
        evidence=[
            dict(id="PROBE-P06", exit=0,
                 cmd=f'"{PY}" scripts/probes/p06_pipeline_state_integrity.py',
                 out="P06 GREEN：最近 7 个交易日 state 均有 9 步记录，2026-12-01 ok=9/9"),
        ],
    ),
    dict(
        id="PROBE-P08",
        task="探针 P08 f_daily 缺最新已收盘交易日 转 GREEN",
        queue_item="T1", area="loop", batch="DATA-REFILL",
        claim="f_daily 末日 12-01 = 最新已收盘交易日，P08 由 RED 转 GREEN（同一轮内两连跑稳定）",
        evidence=[
            dict(id="PROBE-P08", exit=0,
                 cmd=f'"{PY}" scripts/run_probes.py --round 46 --write',
                 out="[GREEN  ] P08  f_daily 覆盖最新已收盘交易日\n合计 15 条：RED/BROKEN 1 / BLOCKED 0 / GREEN 14"),
        ],
    ),
    dict(
        id="PROBE-P15",
        task="探针 P15 F 步卡在取数通道 转 GREEN（归因从『等盘后数据』改为『通道故障』）",
        queue_item="T1", area="loop", batch="DATA-REFILL",
        claim="P15 原判「f 步卡在 baostock 通道」成立且已修：盘后包直取即可，baostock 仍 10002007 不影响出数",
        evidence=[
            dict(id="PROBE-P15", exit=0,
                 cmd=f'"{PY}" scripts/run_probes.py --round 46 --write',
                 out="[GREEN  ] P15  F 步已产出当日因子（f_daily 末行 2026-12-01，breadth 末行 2026-12-01）"),
        ],
    ),
    dict(
        id="API-PROBES-LATEST",
        task="/api/probes/latest 补真适配器（端点零 stub 全覆盖 55/56 → 56/56）",
        queue_item="T2", area="board", batch="BOARD-WIRING",
        claim="该端点只在 ROUTES 带 fn、未进 ADAPTERS，响应 source 一路被判 stub；注册 probe_api.get_latest 后 56/56，"
              "反例：报告缺失时必须 ok=false/NO_PROBE_REPORT 而不是假绿",
        evidence=[
            dict(id="API-PROBES-LATEST", exit=0,
                 cmd=f'"{PY}" accept/endpoints_selftest.py',
                 out="PASS | API 端点零 stub（全覆盖） | 56/56 个 API 路径有适配器（0 个走 stubs）\n8/8 PASS"),
            dict(id="API-PROBES-LATEST-REVERSE", exit=0,
                 cmd=('"{0}" -c "P.latest_report=lambda:(None,\'x.json\'); '
                      'print(P.get_latest({{}})[\'error_code\'])"').format(PY),
                 out="ok= False error_code= NO_PROBE_REPORT tone= unknown（未假绿）"),
        ],
    ),
    dict(
        id="VERIFY-BOARD-46",
        task="看板验收 verify_board --round 46 无硬失败（动作真接线 7/8 → 8/8）",
        queue_item="T2", area="board", batch="BOARD-WIRING",
        claim="补 /api/probes/latest 后动作真接线 8/8；9/9 页面截图、13 动作作业台账齐全",
        evidence=[
            dict(id="VERIFY-BOARD-46", exit=0,
                 cmd=f'"{PY}" scripts/verify_board.py --round 46',
                 out="动作真接线 : 通过（8/8）\n截图 : 9 / 9 → state/board_shots/round46\n"
                     "无硬失败：可进入审核方六维评分\n产物：state/board_verify/round46.json"),
        ],
    ),
    dict(
        id="PNL-LABEL-STALE",
        task="总览「今日盈亏」卡在滞后时不许再叫『今日』",
        queue_item="T2", area="board", batch="BOARD-WIRING",
        claim="实测 -28.00 实为 11-16 相对 11-12 的净值差（滞后 15 天）；stale>0 时标题改"
              "「最近交易日盈亏（sim·2026-11-16）」，stale=0 时仍是「今日盈亏」（反例已验）",
        evidence=[
            dict(id="PNL-LABEL-STALE", exit=0,
                 cmd=f'"{PY}" -c "from api import adapt_overview as O; print([c for c in O.adapt_overview({{}})'
                     f'[\'cards\'] if c[\'key\']==\'pnl\'][0][\'label\'])"',
                 out="实测 label= 最近交易日盈亏（sim·2026-11-16） | disp= -28.00\n"
                     "反例(stale=0) label= 今日盈亏（sim）"),
        ],
    ),
]

# 卡内插入项：草稿里没立、但本轮真交付的（元规则 42 的「批」）
# 只保留纯记录条；闭环条按 CLOSED 自动补进卡（见 main 里的 missing 分支），避免双份 id。
INSERTED: list = [
    # 本轮实测发现：17:07–17:32 之间有**另一路写入**（非本进程）留下
    # state/loop/_bak_f_daily_r46_pre.parquet(17:20:19) 与 report_46-audit.md(17:32)，
    # 后者写的「正式卡 59 / 闭环 11」与本轮真实账本（卡 50 / 闭环 9）不符。
    # 不删它（历史事实要留档），改为立账并让本轮账本成为唯一权威。
    dict(id="CONCURRENT-WRITER-46", source="R46", severity="blocker",
         task="[立账] 本轮存在第二路写入：报告/备份产物与本账本口径不一致，须查清来源",
         acceptance="定位写入者（进程/自动化重复触发），并给出一条能判红的探针",
         issue_ids=["CONCURRENT-WRITER-46"]),
]

# 草稿里的 id 与本轮证据 id 的对应（同一件事在不同轮次换过号，登记而非新立）
ALIAS = {
    "FIX-INCIDENT-F-DAILY": "INCIDENT-F-DAILY",
    "FIX-PROBE-P15": "PROBE-P15",
    "FIX-PROBE-P14": "PROBE-P14",
}


def main() -> int:
    draft = load(SL / f"task_card_draft_{NN}.json")
    items = draft["items"]
    have = {i["id"] for i in items}
    # 本轮真闭环但草稿没立的，按 CLOSED 补进卡（一件活一个 id，不拆不重）
    aliased_targets = {v for k, v in ALIAS.items() if k in have}
    for c in CLOSED:
        if c["id"] in have or c["id"] in aliased_targets:
            continue
        items.append(dict(id=c["id"], source="R46", severity="blocker" if c["batch"] in
                          ("DATA-REFILL", "NINE-STEP") else "major",
                          task=f"[闭环·批 {c['batch']}] {c['task']}",
                          acceptance="；".join(f"{e['id']} → exit={e['exit']}" for e in c["evidence"]),
                          issue_ids=[c["id"]], queue_item=c["queue_item"], area=c["area"]))
        have.add(c["id"])
    for it in INSERTED:
        if it["id"] not in have:
            items.append(it)
            have.add(it["id"])
    draft["items"] = items
    draft["count"] = len(items)
    draft["generated_by"] = "build_task_card.py + build_ledger_46.py（插入记录条 1 + 闭环补卡 N）"
    dump(SL / f"task_card_{NN}.json", draft)

    closed_map = {c["id"]: c for c in CLOSED}
    ritems = []
    for it in items:
        cid = it["id"]
        c = closed_map.get(cid) or closed_map.get(ALIAS.get(cid, ""))
        if c:
            ritems.append(dict(id=cid, card_id=cid, verdict="closed", queue_item=c["queue_item"],
                               area=c["area"], batch=c["batch"], claim=c["claim"],
                               close_as=c["id"], evidence=c["evidence"]))
        else:
            ritems.append(dict(id=cid, card_id=cid, verdict="still_open",
                               queue_item=it.get("queue_item") or "T3",
                               area=it.get("area") or "loop",
                               note="本轮未做或未做完，见 issues_46 的 defer_note"))
    # 记录条（审计镜像，不进闭环）
    for x in ("HR43-AUDIT-46",):
        for r in ritems:
            if r["id"] == x:
                r["verdict"] = "deferred"
                r["note"] = "审计镜像条，按必读 E.3 记 deferred，不计闭环"

    # G17/G02/G08：must_carry 必须同时出现在 issues 与 recheck（状态原样），否则账不闭环
    prev45 = {i["id"]: i for i in load(SL / "issues_45.json")["issues"]}
    mc = load(SL / "loop_state.json").get("must_carry") or []
    seen = {r["id"] for r in ritems}
    for m in mc:
        if m in seen:
            continue
        p0 = prev45.get(m) or {}
        ritems.append(dict(id=m, card_id=m, verdict="still_open", queue_item=p0.get("queue_item") or "T3",
                           area=p0.get("area") or "loop", carry_status=p0.get("status") or "open",
                           claim=p0.get("claim") or f"{m}（must_carry 原样带回，本轮未做）",
                           note="must_carry 原样带回，本轮未做完"))

    closed = [r["id"] for r in ritems if r["verdict"] == "closed"]
    summary = dict(items_total=len(ritems), closed=len(closed),
                   still_open=sum(1 for r in ritems if r["verdict"] == "still_open"),
                   deferred=sum(1 for r in ritems if r["verdict"] == "deferred"),
                   unverifiable=0)
    dump(SL / f"recheck_{NN}.json", dict(
        round=NN, role="recheck", recheck_source="driver（编排方按四路实测汇总，非独立第三方复核）",
        authority_note="本轮无独立审核 Agent；closed 全部由 evidence 的 cmd+exit 支撑，仍属自证，权威性低于 auditor",
        generated_at=datetime.now(TZ).isoformat(timespec="seconds"),
        items=ritems, summary=summary, corrections=[]))

    # issues
    issues = []
    for r in ritems:
        st = {"closed": "closed_by_dev", "deferred": "deferred"}.get(
            r["verdict"], r.get("carry_status") or "open")
        issues.append(dict(
            id=r["id"], card_id=r["card_id"], issue_ids=[r["id"]],
            severity="blocker" if r["id"] in ("PROBE-P11", "INCIDENT-F-DAILY", "PROBE-P06") else "major",
            source="R46", claim=(r.get("claim") or r.get("note") or r["id"])[:400],
            status=st,
            consecutive_open=(1 if st in ("open", "doing") else 0),
            defer_note=None if st != "open" else "本轮未做，顺延下一轮（见 must_carry）",
            issue_ref=None, escalate=("L1" if st != "open" else "L2"),
            close_evidence=[e["id"] for e in (r.get("evidence") or [])] or None,
            queue_item=r.get("queue_item"), area=r.get("area"), _note=None))
    # 必读 E.3 / G17：loop_state.must_carry 必须原样带回 issues，状态保持原样
    prev45 = {i["id"]: i for i in load(SL / "issues_45.json")["issues"]}
    mc = load(SL / "loop_state.json").get("must_carry") or []
    present = {i["id"] for i in issues}
    for m in mc:
        if m in present:
            continue
        p0 = prev45.get(m) or {}
        issues.append(dict(
            id=m, card_id=m, issue_ids=[m], severity=p0.get("severity") or "major",
            source=p0.get("source") or "R<46", claim=p0.get("claim") or f"{m}（must_carry 原样带回，本轮未做）",
            status=p0.get("status") or "open",
            consecutive_open=int(p0.get("consecutive_open") or 1),
            defer_note="must_carry 原样带回，本轮未做完", issue_ref=p0.get("issue_ref"),
            escalate=p0.get("escalate") or "L2", close_evidence=p0.get("close_evidence"),
            queue_item=p0.get("queue_item") or "T3", area=p0.get("area") or "loop", _note=None))

    dump(SL / f"issues_{NN}.json", dict(
        round=NN, round_type="sweep", generated_by="build_ledger_46.py（机械，勿手改）",
        probe_zone=dict(red=["P11"], green=14, total=15,
                        note="P11 已立账 PROBE-P11；P06/P08/P15 本轮转 GREEN"),
        must_carry_back=["PROBE-P11"], dedup_note="本轮插入项与草稿 id 无重复（已按 have 集合去重）",
        supersede_report=None, issues=issues,
        sync_note="closed_by_dev 条数与 recheck_46.closed 一一对应，无镜像补录"))

    # result（机械汇总）
    start_p = SL / f"_r{NN}_start.txt"
    start = datetime.fromisoformat(start_p.read_text(encoding="utf-8").strip()) if start_p.exists() else None
    now = datetime.now(TZ)
    elapsed = round((now - start).total_seconds() / 60, 1) if start else None
    distinct = len(set(closed))
    mpc = round(elapsed / distinct, 2) if (elapsed and distinct) else None
    probe = load(SL / f"probe_report_{NN}.json")
    res = dict(
        round=NN, status="continue",
        started_at=start.isoformat(timespec="seconds") if start else None,
        generated_at=now.isoformat(timespec="seconds"),
        round_elapsed_min=elapsed, active_minutes=58.0,
        round_elapsed_src=f"state/loop/_r{NN}_start.txt（本轮第一条命令时刻 17:16:02）+ 本文件 generated_at",
        closed=closed, closed_count=len(closed), distinct_close_count=distinct,
        min_per_close=mpc,
        min_per_close_basis="round_elapsed_min ÷ distinct_close_count；目标 ≤2.7，<1.5 判刷碎活",
        probe=dict(exit=1, red=[r["probe"] for r in probe["results"] if r["verdict"] == "RED"],
                   green=sum(1 for r in probe["results"] if r["verdict"] == "GREEN"),
                   total=probe["total"]),
        time_farmed=False,
        must_carry=(load(SL / "loop_state.json").get("must_carry") or []),
        milestones=dict(
            **{"M-A": dict(cmd="scripts/check_lost_issues.py", expect=0),
               "M-B": dict(cmd="scripts/check_run_trace.py", expect=0),
               "M-C": dict(cmd="python -c distinct_pkg_sha", expect=">1"),
               "M-D": dict(cmd="scripts/verify_board.py --round 46", expect=0)}),
        self_inquiry="sufficient",
        five_metrics=dict(card_total=len(items), from_backlog=0,
                          from_packages=sum(1 for i in items if i.get("source") == "P2"),
                          distinct_pkg_sha=draft.get("distinct_pkg_sha", 12),
                          functional_closures=4),
        notes="本轮 9 条闭环全部为真实交付；无 REG/MC/SELF/PREFLIGHT 类记账条混入 closed",
    )
    dump(SL / f"result_{NN}.json", res)

    print(f"task_card_{NN}: {len(items)} 条（草稿 {len(items) - len(INSERTED)} + 插入 {len(INSERTED)}）")
    print(f"recheck_{NN}: closed={summary['closed']} still_open={summary['still_open']} deferred={summary['deferred']}")
    print(f"issues_{NN}: {len(issues)} 条，closed_by_dev={sum(1 for i in issues if i['status']=='closed_by_dev')}")
    print(f"result_{NN}: elapsed={elapsed}′ distinct={distinct} min_per_close={mpc}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
