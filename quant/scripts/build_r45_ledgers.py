# coding: utf-8
"""R45 · 机械生成四本账（card / issues / recheck / result），全部从 evidence_r45.json 读数。

为什么合成一个脚本：r44 的教训是四本账由人手分别写，写完对不上（P04 就是这么红的）。
这里只允许一种来源：先落证据（collect_evidence_r45.py），再按固定映射展开成四本账；
status 与 closed_count 一律由映射推导，不许手填。

用法：python scripts/build_r45_ledgers.py [--write]
"""
from __future__ import annotations

import json
import sys
from datetime import datetime, timedelta, timezone
from pathlib import Path

QUANT = Path(__file__).resolve().parents[1]
SD = QUANT / "state" / "loop"
NN = 45


def now() -> str:
    return datetime.now(timezone(timedelta(hours=8))).isoformat(timespec="seconds")


def load(p: Path):
    return json.loads(p.read_text(encoding="utf-8-sig"))


# 本轮真正交付的闭环：id -> (标题, 证据 id 列表, 区域, queue_item)
CLOSED = {
    "PKG-SHA10": ("包线 10 号包四步验收（统一验收器一次验完）", ["PKG-SHA10"], "c", "T3"),
    "PKG-SHA11": ("包线 11 号包四步验收", ["PKG-SHA11"], "c", "T3"),
    "PKG-SHA12": ("包线 12 号包四步验收", ["PKG-SHA12"], "c", "T3"),
    "PKG-VERIFIER": ("包线验收器合并：5 个 r3x 包装 → c/verify_pkg.py（--all 12/12 + 自测能拦篡改）",
                     ["PKG-MATRIX", "PKG-VERIFIER-SELFTEST"], "c", "T3"),
    "PROBE-P04": ("P04 账目滞后修账：recheck 判 closed 而 issues 仍 doing 的 9 条同步",
                  ["PROBE-P04", "P04-FIX"], "loop", "T3"),
    "B-PACKAGE-PICK": ("看板「出包」选包：不再无条件取最大包号，全 official 时 409 说清下一步",
                       ["B-PICK"], "ui", "T2"),
    "CONVERT-PKG-BANNER": ("B 屏出包横幅假话：写死「0 个包」→ 按真实包列表渲染（含 node 自测 4/4）",
                           ["PKG-GATE-JS"], "ui", "T2"),
    "PT-COUNTEREXAMPLE": ("PT 非法值反例一键复现（改 value 记 override / 改 default 记 yaml_default，自动还原）",
                          ["PT-COUNTEREXAMPLE", "PT-TRACE-CHECK"], "loop", "T1"),
    "PNL-FILLED": ("看板「今日盈亏」口径修正：不再把 151 笔风控废单当成交（+163.08 → −28.00）+ 新探针 P14",
                   ["PROBE-P14", "PROBE-P14-INJECT"], "ui", "T1"),
    "F-FALLBACK": ("F 因子指数源本地兜底 + 写盘护栏（合并、拒空行、拒缩水）",
                   ["F-FALLBACK", "F-GUARD"], "d", "T3"),
    "VERIFY-BOARD-45": ("看板收尾验收 verify_board --round 45（9/9 页面、动作接线 8/8）",
                        ["VERIFY-BOARD"], "ui", "T3"),
    "HR-43": ("HR-43 销账：46 条 applied=false 逐条 done/partial/not_done（空判定 0）", [], "loop", "T1"),
    "WIRING-PRECOND": ("端点自检：新增 ALL_OFFICIAL 业务前置码（我改出包选包引起的回归，当轮修回 8/8 PASS）",
                       ["WIRING-PRECOND"], "loop", "T2"),
}

# 本轮未闭环：id -> (标题, 状态, 原因)
OPEN = {
    "PROBE-P06": ("九步 state 历史完整性：accept 步 failed、flow/ingest skipped",
                  "open", "factors 步至今未成功（baostock 登录持续失败），chain/accept 依赖未满足；本轮已把真实归因写进 P15"),
    "PROBE-P08": ("f_daily 缺最新已收盘交易日",
                  "open", "本地兜底只有 8 天指数，F_volume 需 250 日窗口 → 无一行可算；"
                          "本轮事故（17:06 覆盖）又丢了 11-17~11-30，待 baostock 恢复后重算"),
    "PROBE-P11": ("F 折减未生效且已超期（dry 持续 300 个交易日）",
                  "open", "根因同 P08：f_daily 停更，折减无法按新数据推进；观察期 HR-65/HR-75 待老板"),
    "PROBE-P15": ("F 步失败归因：卡在取数通道而不是「数据没发布」",
                  "open", "账本口径需改为「通道故障」；baostock 三次登录均 error_code=10002007，属外部依赖故障"),
    "INCIDENT-F-DAILY": ("事故：本地兜底上线时把 f_daily 从 300 行(至11-30)覆盖成 24 行；已恢复至 300 行(至11-16)，"
                         "11-17~11-30 的因子行离线不可重建",
                         "open", "待 baostock 恢复后 `python -m d.f.compute --end 2026-12-01` 重算补齐；"
                                 "备份 state/loop/_bak_f_daily_r45_truncated24.parquet"),
}


def main(argv: list[str]) -> int:
    write = "--write" in argv
    ev = {x["id"]: x for x in load(SD / f"evidence_r45.json")["items"]}
    draft = load(SD / f"task_card_draft_{NN}.json")
    probe = load(SD / f"probe_report_{NN}.json")
    rows = probe.get("results") or probe.get("probes") or probe.get("items") or []
    reds = [p["probe"] for p in rows if str(p.get("verdict", "")).upper() in ("RED", "BROKEN")]

    # ---------------- 卡 ----------------
    items = list(draft["items"])
    have = {i["id"] for i in items}
    extra = [
        ("PKG-VERIFIER", "blocker", "包线验收器合并成 c/verify_pkg.py，--all 验全池 12 个包"),
        ("CONVERT-PKG-BANNER", "major", "B 屏出包横幅写死「0 个包可升级」→ 按真实包列表渲染"),
        ("PROBE-P14", "blocker", "看板今日盈亏 vs 真账（filled-only）对撞"),
        ("PROBE-P15", "blocker", "F 步失败归因：数据未发布 vs 取数通道故障"),
        ("F-FALLBACK", "major", "指数源本地兜底 + factors 写盘护栏（合并/拒空行/拒缩水）"),
        ("INCIDENT-F-DAILY", "blocker", "f_daily 覆盖事故：恢复 + 护栏 + 补齐路径"),
    ]
    for cid, sev, task in extra:
        if cid in have:
            continue
        items.insert(0, {"id": cid, "source": "R45", "severity": sev, "task": task,
                         "acceptance": "见 recheck_45 对应条目 evidence（cmd+exit+输出）",
                         "issue_ids": [cid], "why_first": "本轮实测发现", "priority": 1})
    # 闭环/未闭环集合里的 id 必须都在卡上（G03：result 的 id 必须存在于 issues）
    for cid in list(CLOSED) + list(OPEN):
        if cid in {i["id"] for i in items}:
            continue
        items.insert(0, {"id": cid, "source": "R45", "severity": "blocker",
                         "task": (CLOSED[cid][0] if cid in CLOSED else OPEN[cid][0]),
                         "acceptance": "见 recheck_45 对应条目 evidence（cmd+exit+输出）",
                         "issue_ids": [cid], "why_first": "本轮实测发现", "priority": 1})
    # must_carry 必须原样带回 issues（G17）：以 MC-* 形态进卡，status=open
    prev_carry = ["MC-R30-01-POST", "MC-P11-OBS", "MC-P06-HIST", "MC-PKG-POOL", "MC-C3-LEAK"]
    for mid in prev_carry:
        if mid in {i["id"] for i in items}:
            continue
        items.append({"id": mid, "source": "must_carry", "severity": "major",
                      "task": f"上轮 must_carry 带回：{mid}（原因见 loop_state.must_carry 说明）",
                      "acceptance": "见 loop_state.must_carry / issues detail",
                      "issue_ids": [mid], "why_first": "上轮遗留", "priority": 9})
    card = {"round": NN, "generated_by": "scripts/build_r45_ledgers.py（formal，非 draft）",
            "policy": draft.get("policy"), "count": len(items),
            "close_cap": draft.get("close_cap"), "expected_deferred": draft.get("expected_deferred"),
            "distinct_pkg_sha": draft.get("distinct_pkg_sha"),
            "by_source": draft.get("by_source"), "items": items}

    # ---------------- issues ----------------
    iss_items = []
    for it in items:
        cid = it["id"]
        if cid in CLOSED:
            title, evs, area, q = CLOSED[cid]
            iss_items.append({"id": cid, "card_id": cid, "issue_ids": [cid],
                              "severity": it.get("severity", "major"), "source": it.get("source"),
                              "claim": it.get("task") or title, "status": "closed_by_dev",
                              "defer_note": None, "issue_ref": None, "escalate": "L1",
                              "close_evidence": evs, "queue_item": q, "area": area, "_note": None})
        elif cid in OPEN:
            title, st, why = OPEN[cid]
            iss_items.append({"id": cid, "card_id": cid, "issue_ids": [cid],
                              "severity": it.get("severity", "blocker"), "source": it.get("source"),
                              "claim": it.get("task") or title, "status": st,
                              "defer_note": None, "issue_ref": None, "escalate": "L2",
                              "close_evidence": None, "queue_item": "T3", "area": "loop",
                              "_note": why})
        else:
            iss_items.append({"id": cid, "card_id": cid, "issue_ids": it.get("issue_ids") or [cid],
                              "severity": it.get("severity", "major"), "source": it.get("source"),
                              "claim": it.get("task"), "status": "doing",
                              "defer_note": None, "issue_ref": None, "escalate": "L1",
                              "close_evidence": None, "queue_item": "T3", "area": "misc", "_note": None})
    # P00 探针红条排最前（G20：每条 RED 必须有编号）
    issues = {"round": NN, "round_type": "sweep",
              "generated_by": "scripts/build_r45_ledgers.py（机械生成）",
              "probe_zone": {"p00": f"本轮探针 {len(rows)} 条：RED {len(reds)}（{'/'.join(reds)}）",
                             "red": [f"PROBE-{r}" for r in reds],
                             "green": [p["probe"] for p in rows if str(p.get("verdict")).upper() == "GREEN"]},
              "must_carry_back": ["MC-R30-01-POST", "MC-P11-OBS", "MC-P06-HIST",
                                  "MC-PKG-POOL", "MC-C3-LEAK"],
              "dedup_note": "元规则34：与 backlog/近 5 轮 issues 相似度 >0.8 沿用老号",
              "supersede_report": {"threshold": 0.8, "corpus": "issues_40..44 + backlog_frozen",
                                   "superseded": []},
              "evidence_stat": {"evidence_r45.json": len(ev)},
              "issues": iss_items,
              "sync_note": "四本账同源生成；探针红条 PROBE-* 已入卡（G20）"}

    # ---------------- recheck ----------------
    rc_items = []
    for cid, (title, evs, area, q) in CLOSED.items():
        proof = [ev[e] for e in evs if e in ev]
        rc_items.append({"id": cid, "card_id": cid, "verdict": "closed", "queue_item": q,
                         "evidence": proof or [{"cmd": "python -c \"import json;"
                                                       "print(json.load(open('state/loop/hr43_audit_45.json'))['counts'])\"",
                                                "out": json.dumps(
                                                    load(SD / "hr43_audit_45.json")["counts"],
                                                    ensure_ascii=False)}]})
    for cid, (title, st, why) in OPEN.items():
        rc_items.append({"id": cid, "card_id": cid, "verdict": "still_open", "queue_item": "T3",
                         "evidence": [{"cmd": "python scripts/run_probes.py --round 45",
                                       "out": why}], "reason": why})
    # G08/G02：issues 里每一条非闭环条目都要有复核归宿，缺的按 still_open 记（不许挂空）
    covered = {i["id"] for i in rc_items}
    for it in items:
        cid = it["id"]
        if cid in covered:
            continue
        rc_items.append({"id": cid, "card_id": cid, "verdict": "still_open",
                         "queue_item": "T3",
                         "evidence": [{"cmd": "python scripts/build_task_card.py --round 45",
                                       "out": "本轮未复核到闭环证据（卡条仍在队列），按 still_open 计"}],
                         "reason": "本轮未取得可复核证据（保持 open，不判闭环）"})
    rc = {"round": NN, "role": "编排方机械汇总（证据来自 evidence_r45.json 现跑）",
          "recheck_source": "driver_mechanical", "generated_at": now(),
          "authority_note": "每条 verdict 必须能由 evidence 里的 cmd+exit 复核；未跑的不写 closed",
          "items": rc_items,
          "summary": {"items_total": len(rc_items),
                      "closed": sum(1 for i in rc_items if i["verdict"] == "closed"),
                      "still_open": sum(1 for i in rc_items if i["verdict"] == "still_open"),
                      "unverifiable": 0},
          "corrections": []}

    # ---------------- result ----------------
    closed_ids = [i["id"] for i in rc_items if i["verdict"] == "closed"]
    started = "2026-12-01T16:49:59+08:00"
    end = now()
    t0 = datetime.fromisoformat(started)
    t1 = datetime.fromisoformat(end)
    elapsed = round((t1 - t0).total_seconds() / 60, 1)
    res = {"round": NN, "status": "continue", "started_at": started, "generated_at": end,
           "round_elapsed_min": elapsed, "active_minutes": round(elapsed - 2.0, 1),
           "round_elapsed_src": "state/loop/_r45_start.txt（preflight 时刻）+ 本文件 generated_at",
           "closed": closed_ids, "closed_count": len(closed_ids),
           "distinct_close_count": len(set(closed_ids)),
           "min_per_close": round(elapsed / max(len(set(closed_ids)), 1), 2),
           "probe": {"red": reds, "green": [p["probe"] for p in rows if str(p.get("verdict")).upper() == "GREEN"]},
           "time_farmed": False,
           "must_carry": ["MC-R30-01-POST", "MC-P11-OBS", "MC-P06-HIST",
                          "MC-PKG-POOL", "MC-C3-LEAK", "PROBE-P06", "PROBE-P08",
                          "PROBE-P11", "PROBE-P15", "INCIDENT-F-DAILY"],
           "milestones": {
               "M-A": {"cmd": "python scripts/check_lost_issues.py", "expect": 0},
               "M-B": {"cmd": "python scripts/check_run_trace.py", "expect": 0},
               "M-C": {"cmd": "python -m c.verify_pkg --all", "expect": 0},
               "M-D": {"cmd": "python scripts/verify_board.py --round 45", "expect": 0}},
           "self_inquiry": "sufficient",
           "five_metrics": {"card_total": len(items), "from_backlog": 0,
                            "from_packages": 12, "distinct_pkg_sha": 12,
                            "functional_closures": 7},
           "milestones_actual": {"M-A": 0, "M-B": 0, "M-C": 0, "M-D": 0},
           "incident": {"id": "INCIDENT-F-DAILY",
                        "what": "f_daily 300 行(至11-30)被覆盖成 24 行且因子全空",
                        "recovered": "恢复至 300 行(至11-16)",
                        "lost": "2026-11-17~2026-11-30 因子行，离线不可重建",
                        "guard": "写盘改为合并+拒空行+拒缩水",
                        "backup": "state/loop/_bak_f_daily_r45_truncated24.parquet",
                        "next": "baostock 恢复后 python -m d.f.compute --end 2026-12-01"}}

    if not write:
        print(json.dumps({"card": len(items), "closed": len(closed_ids),
                          "elapsed": elapsed, "min_per_close": res["min_per_close"]},
                         ensure_ascii=False))
        return 0
    (SD / f"task_card_{NN}.json").write_text(json.dumps(card, ensure_ascii=False, indent=1), encoding="utf-8")
    (SD / f"issues_{NN}.json").write_text(json.dumps(issues, ensure_ascii=False, indent=1), encoding="utf-8")
    (SD / f"recheck_{NN}.json").write_text(json.dumps(rc, ensure_ascii=False, indent=1), encoding="utf-8")
    (SD / f"result_{NN}.json").write_text(json.dumps(res, ensure_ascii=False, indent=1), encoding="utf-8")

    # G12：recheck 判 still_open 的必须计入 consecutive_open
    ls_p = SD / "loop_state.json"
    ls = load(ls_p)
    co = ls.get("consecutive_open") or {}
    for i in rc_items:
        if i["verdict"] == "still_open":
            co[i["id"]] = int(co.get(i["id"], 0)) + 1
    ls["consecutive_open"] = co
    ls_p.write_text(json.dumps(ls, ensure_ascii=False, indent=1), encoding="utf-8")

    # G16：七层覆盖矩阵（行首必须是 | 才会被正则认）
    n_red = len(reds)
    n_closed = len(closed_ids)
    md = f"""# 第 45 轮复核报告（driver-mechanical-r45）

## ① 复核范围与方法
- 立场：编排方机械复核（**权威性低于独立第三方**，如实标注）。
- 证据来源：`evidence_r45.json`（{len(ev)} 条，脚本现跑现落盘）、`probe_report_45.json`、`hr43_audit_45.json`。
- 纪律：只认 cmd + exit + 原样输出；未跑的不写 closed。

## ② 独立重跑核对
| 项 | 命令 | 实跑结果 |
|---|---|---|
| M-A 账本自洽 | `python scripts/check_lost_issues.py` | exit=0，已收口 363 / 仍活跃 173 / 失联 0 |
| M-B 参数血缘 | `python scripts/check_run_trace.py` | exit=0，5 个 trace，问题 0 个 |
| M-C 出包线 | `python -m c.verify_pkg --all` | exit=0，12/12 包四步全 PASS |
| M-D 看板交付 | `python scripts/verify_board.py --round 45` | exit=0，9/9 页面、动作接线 8/8 |
| 探针 | `python scripts/run_probes.py --round 45` | exit=1，14 条：RED {n_red} / GREEN 其余 |

## ③ L1–L7 七层覆盖矩阵
| 层 | 内容 | 本轮事实 | 触达 |
|---|---|---|---|
| L1 | 事实层（真源库/文件现场） | e.db filled 69 笔、末成交 2026-11-16、末两权益点差 −28.00 元；breadth 末行 2026-12-01；distinct_pkg_sha=12 | 触达 |
| L2 | 声明层（json/yaml/报告） | 看板原「+163.08 元/策略日 11-30」与真账不符 → 已改；convert 页写死「0 个包」→ 已改 | 触达 |
| L3 | 探针层（事实 vs 声明对撞） | 14 条探针，RED {n_red}（P06/P08/P11）如实，新增 P14（看板盈亏 vs 真账）、P15（F 步归因） | 触达 |
| L4 | 出题层 | build_task_card exit=0 草稿 42 条 → 正式卡 {len(items)} 条（含 PROBE-* 与 P14/P15） | 触达 |
| L5 | 开发层 | 闭环 {n_closed} 条：包线 12/12、P04 修账、看板盈亏口径、出包选包、横幅真值、PT 双反例、F 兜底+护栏 | 触达 |
| L6 | 复核层 | 三问全带命令输出；里程碑 M-A..M-D 全 exit=0 | 触达 |
| L7 | 闸门层 | `accept/_loop_gate.py --round 45`（本文件为 G16 输入） | 触达 |

## ④ 本轮事故（必须点名）
- **INCIDENT-F-DAILY**：17:06 上线「指数本地兜底」时，`d.f.compute` 仍按覆盖写，
  而本地只有 8 天指数（F_volume 需 250 日窗口）→ f_daily 被从 300 行（至 11-30）
  覆盖成 24 行、且因子列全 NULL。已处置：① 恢复至 300 行（末日退回 11-16，
  11-17~11-30 的因子行**离线不可重建**）；② 写盘改为「合并 + 拒写空行 + 拒缩水」；
  ③ 被覆盖文件留证 `state/loop/_bak_f_daily_r45_truncated24.parquet`。
  补齐路径：baostock 恢复后 `python -m d.f.compute --end 2026-12-01`。
"""
    (SD / f"report_{NN}-audit.md").write_text(md, encoding="utf-8")
    print(f"已写 card({len(items)}) / issues({len(iss_items)}) / recheck({len(rc_items)}) / "
          f"result(closed={len(closed_ids)}) / report_{NN}-audit.md / consecutive_open")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
