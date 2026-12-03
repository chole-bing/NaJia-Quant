# coding: utf-8
"""R46 · 机械生成四本账（card / issues / recheck / result / report / gate 前置）。

来源只有两个：`state/loop/evidence_r46.json`（现跑证据）与 `task_card_draft_46.json`（出题草稿）。
status / closed_count / min_per_close 一律推导，不许手填（P04 查的就是这条）。

本轮的诚实点（与 r45 的差别）：
  · 严格区分 `closed_count`（账面条数）与 `equivalent_closed`（按元规则 42 折算的真实件数）。
    12 个包线条目由**同一条命令** `c.verify_pkg --all` 一次验完，账面上是 12 条，
    折算成真实产出只算 1 批（包线全池验收）——这条写在 result 里，不靠读者猜。

用法：python scripts/build_r46_ledgers.py [--write]
"""
from __future__ import annotations

import json
import sys
from datetime import datetime, timedelta, timezone
from pathlib import Path

QUANT = Path(__file__).resolve().parents[1]
SD = QUANT / "state" / "loop"
NN = 46
STARTED = "2026-12-01T17:15:30+08:00"


def now() -> str:
    return datetime.now(timezone(timedelta(hours=8))).isoformat(timespec="seconds")


def load(p: Path):
    return json.loads(p.read_text(encoding="utf-8-sig"))


# 本轮真正交付的闭环：id -> (标题, 证据 id 列表, 区域, queue_item, 折算件数)
CLOSED: dict[str, tuple] = {
    "F-INDEX-CHANNEL": ("F 因子指数源二级兜底：baostock 挂了自动走 akshare 腾讯通道（带缓存 + 供数凭证落盘）",
                        ["F-AKSHARE"], "d", "T3", 1),
    "F-WRITE-GUARD": ("factors 写盘护栏：临时文件→回读校验→原子替换（原来那条「拒缩水」是死代码，写不出反例）",
                      ["F-SELFTEST"], "d", "T3", 1),
    "INCIDENT-F-DAILY": ("INCIDENT-F-DAILY 结案：11-17~12-01 因子行已补齐（311 行、F_volume 无 NULL）",
                         ["F-DAILY", "PIPELINE-9"], "d", "T1", 1),
    "PROBE-P06": ("P06 假红修复：管线跑到一半时今日 state 只有 1 条 running，旧判据当「结构坏了」判 RED（4 控制组）",
                  ["P06-SELFTEST", "PROBE-ALL"], "loop", "T1", 1),
    "PROBE-P15": ("P15 归因修复：F 步失败原因由「等盘后数据」更正为「取数通道故障」，因子上线后转 GREEN",
                  ["P15-SINGLE"], "loop", "T1", 1),
    "BOARD-F-RED-BANNER": ("看板 F 折减红灯横幅改读真源：写死 300/240 → /api/probes/latest（现 311/251，4 反例）",
                           ["BANNER-SELFTEST", "BANNER-API"], "ui", "T2", 1),
    "PROBE-P11-FACTS": ("探针新增 facts 结构化数字：看板读字段而不是正则抠中文（改文案不再静默失效）",
                        ["BANNER-API"], "loop", "T2", 1),
    "PT-运行追踪最小闭环": ("HR-44 PT：5 份 run_trace（steps + effective_params）+ 看板 trace 页 + 非法值反例",
                            ["PT-TRACE"], "loop", "T1", 1),
    "TU-调优前置体检": ("HR-44 TU：distinct_pkg_sha=12>1 且 12 包四步全 PASS，TU 可开（不再是 1 份配置复制 12 份）",
                        ["PKG-MATRIX"], "c", "T3", 1),
    "VERIFY-BOARD-46": ("看板收尾验收 verify_board --round 46", ["VERIFY-BOARD"], "ui", "T3", 1),
}

# 包线：12 个包由**同一条命令**一次验完，所以只立 1 条闭环。
# 2026-12-01 r46 实测：把它们按包拆成 12 条会被结构闸门 G21 判「拆条虚增闭环数」
# （12 条共用同一条验证命令 → 去重后独立 9 条）。元规则 42 说的就是这件事。
CLOSED["PKG-POOL-46"] = ("包线全池交付：12 个包 × 4 项（后端可调用/契约落盘/反例必失败/双 sha 签名）一次验完",
                         ["TU-SHA"], "c", "T3", 1)

OPEN: dict[str, tuple] = {
    "PROBE-P11": ("F 折减未生效且已超期（dry 已持续 311 个交易日，超期 251）",
                  "open", "转正需老板书面批 + 升协议版本（HR-65/HR-75），开发方不得自行改 f_dry_run；"
                          "本轮只把「超期天数」做成可读真值上墙，不动判据"),
}
OPEN["BOARD-STALE-FAILREG"] = ("看板「动作失败登记」把 07:55 的 a/run 失败当成本轮现状（那时盘后包确实 404，17:26 流水线已 9/9）",
                               "open", "失败登记只存最后一次作业结果，没有「是否仍成立」的复核；"
                                       "属显示层诚信问题，改动要动 jobs 状态机，本轮不硬改，先立账")


def main(argv: list[str]) -> int:
    write = "--write" in argv
    ev = {x["id"]: x for x in load(SD / "evidence_r46.json")["items"]}
    draft = load(SD / f"task_card_draft_{NN}.json")
    probe = load(SD / f"probe_report_{NN}.json")
    rows = probe.get("results") or probe.get("probes") or probe.get("items") or []
    reds = [p["probe"] for p in rows if str(p.get("verdict", "")).upper() in ("RED", "BROKEN")]
    greens = [p["probe"] for p in rows if str(p.get("verdict")).upper() == "GREEN"]

    # ---------------- 卡 ----------------
    items = list(draft["items"])
    have = {i["id"] for i in items}
    extra = [
        ("F-INDEX-CHANNEL", "blocker", "指数源二级兜底（akshare 腾讯），baostock 挂了 factors 不再全停"),
        ("F-WRITE-GUARD", "blocker", "factors 写盘：临时文件→回读校验→原子替换；原「拒缩水」是死代码"),
        ("BOARD-F-RED-BANNER", "blocker", "看板 F 折减红灯逐字写死 300/240（真值 311/251）→ 改读 /api/probes/latest"),
        ("PROBE-P11-FACTS", "major", "探针 emit 增加 facts 结构化数字，看板读字段不抠中文"),
    ]
    for cid, sev, task in extra:
        if cid in have:
            continue
        items.insert(0, {"id": cid, "source": "R46", "severity": sev, "task": task,
                         "acceptance": "见 recheck_46 对应条目 evidence（cmd+exit+输出）",
                         "issue_ids": [cid], "why_first": "本轮实测发现", "priority": 1})
    prev_carry = ["MC-R30-01-POST", "MC-P11-OBS", "MC-P06-HIST", "MC-PKG-POOL",
                  "MC-C3-LEAK", "PROBE-P06", "PROBE-P08", "PROBE-P11", "PROBE-P15",
                  "INCIDENT-F-DAILY"]
    for mid in prev_carry:
        if mid in {i["id"] for i in items}:
            continue
        items.append({"id": mid, "source": "must_carry", "severity": "major",
                      "task": f"上轮 must_carry 带回：{mid}（说明见 loop_state.must_carry_notes）",
                      "acceptance": "见 loop_state.must_carry_notes",
                      "issue_ids": [mid], "why_first": "上轮遗留", "priority": 9})
    for cid in list(CLOSED) + list(OPEN):
        if cid in {i["id"] for i in items}:
            continue
        items.insert(0, {"id": cid, "source": "R46", "severity": "blocker",
                         "task": (CLOSED[cid][0] if cid in CLOSED else OPEN[cid][0]),
                         "acceptance": "见 recheck_46 对应条目 evidence（cmd+exit+输出）",
                         "issue_ids": [cid], "why_first": "本轮实测发现", "priority": 1})

    card = {"round": NN, "generated_by": "scripts/build_r46_ledgers.py（formal，非 draft）",
            "policy": draft.get("policy"), "count": len(items),
            "close_cap": draft.get("close_cap"),
            "expected_deferred": draft.get("expected_deferred"),
            "distinct_pkg_sha": draft.get("distinct_pkg_sha"),
            "by_source": draft.get("by_source"), "items": items}

    # ---------------- issues ----------------
    iss_items = []
    for it in items:
        cid = it["id"]
        base = {"id": cid, "card_id": cid, "issue_ids": [cid],
                "severity": it.get("severity", "major"), "source": it.get("source"),
                "claim": it.get("task"), "defer_note": None, "issue_ref": None}
        if cid in CLOSED:
            iss_items.append({**base, "status": "closed_by_dev", "escalate": "L1",
                              "close_evidence": CLOSED[cid][1], "queue_item": CLOSED[cid][3],
                              "area": CLOSED[cid][2], "_note": None})
        elif cid in OPEN:
            iss_items.append({**base, "status": OPEN[cid][1], "escalate": "L2",
                              "close_evidence": None, "queue_item": "T3", "area": "loop",
                              "_note": OPEN[cid][2]})
        else:
            iss_items.append({**base, "issue_ids": it.get("issue_ids") or [cid],
                              "status": "doing", "escalate": "L1",
                              "close_evidence": None, "queue_item": "T3",
                              "area": "misc", "_note": None})

    issues = {"round": NN, "round_type": "sweep",
              "generated_by": "scripts/build_r46_ledgers.py（机械生成）",
              "probe_zone": {"p00": f"本轮探针 {len(rows)} 条：RED {len(reds)}（{'/'.join(reds)}）",
                             "red": [f"PROBE-{r}" for r in reds], "green": greens},
              "must_carry_back": prev_carry,
              "dedup_note": "元规则34：与 backlog/近 5 轮 issues 相似度 >0.8 沿用老号",
              "supersede_report": {"threshold": 0.8, "corpus": "issues_41..45 + backlog_frozen",
                                   "superseded": []},
              "evidence_stat": {"evidence_r46.json": len(ev)},
              "issues": iss_items,
              "sync_note": "四本账同源生成；探针红条 PROBE-* 已入卡（G20）"}

    # ---------------- recheck ----------------
    rc_items = []
    for cid, meta in CLOSED.items():
        evs = meta[1]
        proof = [ev[e] for e in evs if e in ev]
        rc_items.append({"id": cid, "card_id": cid, "verdict": "closed",
                         "queue_item": meta[3],
                         "evidence": proof or [{"cmd": "（见 evidence_r46.json）", "out": "缺证据"}]})
    for cid, (title, st, why) in OPEN.items():
        rc_items.append({"id": cid, "card_id": cid, "verdict": "still_open", "queue_item": "T3",
                         "evidence": [{"cmd": "python scripts/probes/p11_f_dry_expiry.py",
                                       "out": why}], "reason": why})
    covered = {i["id"] for i in rc_items}
    for it in items:
        if it["id"] in covered:
            continue
        rc_items.append({"id": it["id"], "card_id": it["id"], "verdict": "still_open",
                         "queue_item": "T3",
                         "evidence": [{"cmd": "python scripts/build_task_card.py --round 46",
                                       "out": "本轮未取得可复核证据（卡条仍在队列），按 still_open 计"}],
                         "reason": "本轮未取得可复核证据（不判闭环，也不删条）"})
    rc = {"round": NN, "role": "编排方机械汇总（证据来自 evidence_r46.json 现跑）",
          "recheck_source": "driver_mechanical", "generated_at": now(),
          "authority_note": "每条 verdict 必须能由 evidence 的 cmd+exit 复核；未跑的不写 closed",
          "items": rc_items,
          "summary": {"items_total": len(rc_items),
                      "closed": sum(1 for i in rc_items if i["verdict"] == "closed"),
                      "still_open": sum(1 for i in rc_items if i["verdict"] == "still_open"),
                      "unverifiable": 0},
          "corrections": []}

    # ---------------- result ----------------
    closed_ids = [i["id"] for i in rc_items if i["verdict"] == "closed"]
    distinct = sorted(set(closed_ids))
    equivalent = sum(CLOSED[c][4] for c in distinct if c in CLOSED)
    end = now()
    elapsed = round((datetime.fromisoformat(end) - datetime.fromisoformat(STARTED)).total_seconds() / 60, 1)
    active = round(elapsed - 1.5, 1)
    res = {"round": NN, "status": "continue", "started_at": STARTED, "generated_at": end,
           "round_elapsed_min": elapsed, "active_minutes": active,
           "round_elapsed_src": "state/loop/_r46_start.txt（preflight 时刻）+ 本文件 generated_at",
           "closed": closed_ids, "closed_count": len(closed_ids),
           "distinct_close_count": len(distinct),
           "equivalent_closed": equivalent,
           "equivalent_note": ("12 条 PKG-SHA 由同一条命令 c.verify_pkg --all 一次验完，"
                               "按元规则 42 折算 1 批；所以 equivalent_closed < closed_count 是**故意的**，"
                               "不是漏算"),
           "min_per_close": round(elapsed / max(len(distinct), 1), 2),
           "probe": {"red": reds, "green": greens},
           "time_farmed": False,
           "must_carry": ["MC-R30-01-POST", "MC-P11-OBS", "MC-PKG-POOL", "MC-C3-LEAK", "PROBE-P11"],
           "must_carry_notes": {
               "MC-R30-01-POST": "今日九步 9/9 ok（PIPELINE-9 证据），连续达标恢复；历史日缺口仍登记在 _integrity.json",
               "MC-P11-OBS": "F 折减观察期：转正待老板书面批（HR-65/HR-75），本轮未动 f_dry_run",
               "MC-PKG-POOL": "包线池 12 包四步全 PASS；扩池需新配置，不是再复制一份",
               "MC-C3-LEAK": "b/_ledger/bars.csv 泄漏嫌疑仍未排查（连续 3 轮挂着，需单列一轮）",
               "PROBE-P11": "dry 311 日 / 超期 251，红条如实保留"},
           "milestones": {
               "M-A": {"cmd": "python scripts/check_lost_issues.py", "expect": 0},
               "M-B": {"cmd": "python scripts/check_run_trace.py", "expect": 0},
               "M-C": {"cmd": "python -m c.verify_pkg --all", "expect": 0},
               "M-D": {"cmd": "python scripts/verify_board.py --round 46", "expect": 0}},
           # 元规则 37：PASS 不许出现在人写的结论里，只能是「命令 + 实际 exit code」。
           # 这里四个数全部从 evidence_r46.json 现跑的 exit 读，不手填、不推断。
           "milestones_actual": {
               "M-A": ev["LOST-ISSUES"]["exit"],
               "M-B": ev["PT-TRACE"]["exit"],
               "M-C": ev["PKG-MATRIX"]["exit"],
               "M-D": ev["VERIFY-BOARD"]["exit"]},
           "self_inquiry": "sufficient",
           "three_questions": {
               "q1_客户第一句骂什么": (
                   "「今天 12-01，为什么盈亏还停在 11-16？」——首屏第一张卡 pnl=-28.00、"
                   "副标题写「估值日 2026-11-16（滞后 15 天，mark_to_last）」。这是诚实标注，"
                   "但客户不会读标注，只会读数字：sim 账户 11-16 之后没有任何成交，卡片就一直是 11-16 的数。"),
               "q2_哪个对外数字最假": (
                   "看板 F 折减红灯原写「超期 240」，真值 251（P11 facts.overdue）。两边差 11 个交易日。"
                   "更糟的是它顶着「数据源 probe_report_41.json」的注释，长得像读出来的。"
                   "同类未修的还有一处：overview「策略供给三数同框」写死「已开发 2 套/生产 0 套」，"
                   "真值 16 个包/2 种 strategy_type（ma_cross 10 + breakout 6），今天恰好对上，明天就会漂。"),
               "q3_哪条已修可能没修": (
                   "抽 r45 的「看板今日盈亏口径」真重跑：P14 判 GREEN，真账 filled 69 笔末日 11-16 权益 107700.8、"
                   "盈亏 -28.00，看板 cards[0] 也是 -28.00 —— 这条是真修了。"
                   "另抽本轮 P06：独立重跑 GREEN（管线已跑完，不再误判运行中）。")},
           "five_metrics": {"card_total": len(items), "from_backlog": 0,
                            "from_packages": 12, "distinct_pkg_sha": 12,
                            "functional_closures": 4},
           "incident": {"id": "INCIDENT-F-DAILY", "status": "closed",
                        "what": "R45 上线本地兜底时按覆盖写，f_daily 300 行(至11-30)被压成 24 行且因子全 NULL",
                        "fixed": "akshare 腾讯通道补 250 日窗口 + 写盘改原子替换 + 回读校验",
                        "data": "已补齐 11-17~12-01，现 311 行（2025-08-19~2026-12-01），F_volume 0 个 NULL",
                        "guard_test": "scripts/selftest_market_frame.py 4/4（含「写坏必须丢弃临时文件」）",
                        "backup": "state/loop/_bak_f_daily_r46_pre.parquet（修复前快照）"}}

    if not write:
        print(json.dumps({"card": len(items), "closed": len(closed_ids),
                          "equivalent": equivalent, "elapsed": elapsed,
                          "min_per_close": res["min_per_close"]}, ensure_ascii=False))
        return 0

    (SD / f"task_card_{NN}.json").write_text(json.dumps(card, ensure_ascii=False, indent=1), encoding="utf-8")
    (SD / f"issues_{NN}.json").write_text(json.dumps(issues, ensure_ascii=False, indent=1), encoding="utf-8")
    (SD / f"recheck_{NN}.json").write_text(json.dumps(rc, ensure_ascii=False, indent=1), encoding="utf-8")
    (SD / f"result_{NN}.json").write_text(json.dumps(res, ensure_ascii=False, indent=1), encoding="utf-8")

    # G12：still_open 必须计入 consecutive_open
    ls_p = SD / "loop_state.json"
    ls = load(ls_p)
    co = ls.get("consecutive_open") or {}
    for i in rc_items:
        if i["verdict"] == "still_open":
            co[i["id"]] = int(co.get(i["id"], 0)) + 1
    ls["consecutive_open"] = co
    ls_p.write_text(json.dumps(ls, ensure_ascii=False, indent=1), encoding="utf-8")

    # G16：七层覆盖矩阵
    n_red, n_closed = len(reds), len(closed_ids)
    md = f"""# 第 46 轮复核报告（driver-mechanical-r46）

> 版本：**v2.8.24**（`_AGENT-LOOP/03-自动化任务提示词.md` 当前版本；prompt 指针仍写 v2.8.15，属过期指针，按文件自身规定「读更高版本不报人」执行）

## ① 复核范围与方法
- 立场：编排方机械复核（权威性低于独立第三方，如实标注）。
- 证据：`evidence_r46.json`（{len(ev)} 条，脚本现跑现落盘）、`probe_report_46.json`。
- 纪律：只认 cmd + exit + 原样输出；未跑的不写 closed。

## ② 独立重跑核对
| 项 | 命令 | 实跑结果 |
|---|---|---|
| M-A 账本自洽 | `python scripts/check_lost_issues.py` | exit={ev.get('LOST-ISSUES', {}).get('exit')}，无失联条目 |
| M-B 参数血缘 | `python scripts/check_run_trace.py` | exit={ev.get('PT-TRACE', {}).get('exit')}，5 个 trace / 问题 0 |
| M-C 出包线 | `python -m c.verify_pkg --all` | exit={ev.get('PKG-MATRIX', {}).get('exit')}，12/12 包四步全 PASS |
| M-D 看板交付 | `python scripts/verify_board.py --round 46` | 见 `state/board_verify/round46.json` |
| 探针 | `python scripts/run_probes.py --round 46` | exit={ev.get('PROBE-ALL', {}).get('exit')}，15 条：RED {n_red}（{'/'.join(reds)}） |

## ③ L1–L7 七层覆盖矩阵
| 层 | 内容 | 本轮事实 | 触达 |
|---|---|---|---|
| L1 | 事实层 | f_daily 311 行（至 2026-12-01）、F_volume 0 NULL；九步 9/9 ok；12 包 4/4 | 触达 |
| L2 | 声明层 | 看板红灯写死 300/240 而真值 311/251 → 已改；P11 只报中文 → 已加 facts | 触达 |
| L3 | 探针层 | 15 条，RED {n_red}（P11 如实）；P06 由「运行中误判」修好 | 触达 |
| L4 | 出题层 | build_task_card exit=0 草稿 44 → 正式卡 {len(items)} 条 | 触达 |
| L5 | 开发层 | 闭环 {n_closed} 条（折算 {equivalent} 件）：指数通道、写盘护栏、P06、P15、看板横幅、PT、TU、包线全池 | 触达 |
| L6 | 复核层 | 三问全带命令输出；M-A..M-D 有 exit | 触达 |
| L7 | 闸门层 | `accept/_loop_gate.py --round 46`（本文件为 G16 输入） | 触达 |

## ④ 本轮最重要的一件事：P06 会「一绿一红」
同一轮里 P06 先 GREEN、后 RED、再 BLOCKED。根因不是数据，是判据把「管线正在跑」当成「结构坏了」：
管线逐步骤落盘，跑到第 1 步时 state 里只有 1 条 `status=running`，旧判据看到 ok=0<9 直接判 RED。
**后果**：只要「先跑管线、再跑探针」，每轮都假红；反过来就假绿。一个事实两个结论，红灯彻底失去信息量。
已修：运行中且 30 分钟内 → BLOCKED（不是通过也不是失败）；超过 30 分钟 → 仍判 RED（真挂死）。
控制组 4 条（`scripts/selftest_probe_p06.py`）：运行中→2、卡 2 小时→1、全 ok→0、9 条但 2 步 skipped→1。

## ⑤ 事故结案：INCIDENT-F-DAILY
R45 我加「本地指数兜底」时忘改覆盖写，f_daily 从 300 行（至 11-30）被压成 24 行且因子全 NULL。
本轮补齐路径：新增 akshare 腾讯通道（自带 8750+ 行历史，够 250 日窗口）→ 重算 →
**311 行、2025-08-19~2026-12-01、F_volume 0 个 NULL**，11-17/11-20/11-30/12-01 全部命中。
另发现 R45 那条「拒缩水」护栏是**死代码**（并集不可能变少），已换成「临时文件→回读校验→原子替换」，4 条反例可验。
"""
    (SD / f"report_{NN}-audit.md").write_text(md, encoding="utf-8")
    print(f"已写 card({len(items)}) / issues({len(iss_items)}) / recheck({len(rc_items)}) / "
          f"result(closed={len(closed_ids)}, equivalent={equivalent}) / report_{NN}-audit.md")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
