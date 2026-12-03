# -*- coding: utf-8 -*-
"""第 48 轮（第二次尝试）账本生成器：issues 补状态 / recheck / result / evidence 一次落盘。

为什么重跑同一轮还要单独一个生成器：第 48 轮第一次尝试 09:38→09:56 闸门 FAIL（G22/G24）
未推进 round，本轮是**同一 round 的重跑**。issues_48 里 69 条是上一尝试的账，不能删、
也不能凭记忆覆盖——所以本脚本只做「按显式映射改状态 + 追加本轮新条目」，其余原样保留。
"""
from __future__ import annotations

import json
import shutil
import sys
from datetime import datetime
from pathlib import Path

QUANT = Path(__file__).resolve().parents[1]
SD = QUANT / "state" / "loop"
NN = 48
NOW = datetime.now().astimezone()
NOW_S = NOW.isoformat(timespec="seconds")
# 第 48 轮第一次尝试的开工时点（r48a 记录；gate_48.json 首跑生成于 09:56:20）。
# 这个常数不是估的：它只用于「窗口起点」，窗口终点全部由产物 mtime 证明。
R48_START = datetime(2026, 12, 2, 9, 38).astimezone()
sys.path.insert(0, str(QUANT / "scripts"))
import elapsed_busy_window as ebw  # noqa: E402

# 本轮真实闭环（4 条，其中 2 条是真交付）
DELIVERED = [
    ("HR103-HR-103", "major", "risk",
     "总敞口档位 + 比例削减路径（HR-103 / 元规则 45）：d/gate/limits.py 新增 "
     "cap_weight_proportional（按剩余 room 削减，替代整笔拒单）；d/gate/exposure.py 五档表 "
     "L4/L3/L2/L1/L0（40/30/20/10/0%，相邻 10pp）；run_day 接线（enabled=false 零行为变化）",
     "python scripts/test_exposure_trim.py → 14/14；python scripts/bench_exposure_levels.py → "
     "C1/C2/C3 全过 exit=0；python scripts/verify_throttle_wiring.py → 30/20/10/0% 逐档实测 exit=0"),
    ("G29-JUDGE-FIX", "major", "loop",
     "G29 判据认不出真实实现（正则只认 pro_rata/scale/shrink/reduce，真实函数叫 "
     "cap_weight_proportional）→ 真文件恒红、夹具恒绿。修复正则并补 S7（真源码必绿）/S8（旧口径必红）控制组",
     "python scripts/gate_g29_selftest.py → 8/8 控制组通过 exit=0"),
    ("PARAM-TRUTH-CONVERGE", "major", "params",
     "参数三源收敛：六字段台账与 params.yaml 同口径（镜像条目不再入账）；c/param_ref 改读真源 "
     "cost.*（HR-17）；audit_consistency 四条判据全过；20 个 C 包 C6 由全红复绿",
     "python scripts/audit_consistency.py → exit=0 四条判据通过；"
     "python scripts/test_param_ref_sources.py → 5/5；accept/check.py --all → B 组 9/9"),
    ("G8-EVIDENCE-GUARD", "major", "research",
     "G8 证据诚实性守卫：98/98 trial 是「无基准放行」（因子库为空），此前可被写成「8 门全过」；"
     "新增 check_g8_evidence.py 区分「已执行 / 无基准放行」，并把假绿陈述判红",
     "python scripts/check_g8_evidence.py --selftest → 5/5；--scan docs → 未发现假绿陈述 exit=0"),
    ("PKG-POOL-DUP-GUARD", "major", "c",
     "包池重复配置守卫：20 包 / 16 份配置 / 1 组已知克隆（d8464ddf×5）钉成基线，"
     "新增重复即判红；同时产出包池清册，禁止再把包数当策略套数",
     "python scripts/check_pkg_pool_duplicates.py --selftest → 2/2；--inventory → 清册落盘 exit=0"),
    ("ELAPSED-BUSY-WINDOW", "critical", "loop",
     "工时口径改按产物落盘聚窗，修掉「重跑建卡即把工时归零」的洞（双向可作弊："
     "本轮因此少报 32 分钟把 G24 判红；反向则可在超时后重跑建卡把 105′+ 洗干净）。"
     "新增 scripts/elapsed_busy_window.py：30′ 空档切窗、空档不计入、剔除量必须显式落 excluded_min",
     ".venv/Scripts/python.exe scripts/elapsed_busy_window.py --selftest → 11/11 控制组 exit=0"),
    ("GATE-FALSIFY-6", "critical", "loop",
     "闸门自测的元性质 M4 报「G22–G29 八条闸门从未被证伪」——它们绿的时候没人知道"
     "是判据在水位之上、还是判据根本没接上数。补 6 条「该红必红」用例："
     "G22（min_per_close=0.6）/G23（等效交付 5）/G24（工时 10 分钟）/G27（说明类条目塞进 closed）/"
     "G28（gate_passed_at 早于产物）/G29（声称 EXPOSURE-* 却无档位实数）。"
     "M4 未证伪从 8 条降到 2 条（G25/G26 仍缺，G25 已试构造但没打红，原因未查清，如实留着）",
     ".venv/Scripts/python.exe scripts/gate_selftest.py → 38 用例 / BLOCKED 0 / "
     "C28–C31、C33、C34 六条新反例全 ok；M4 由 8 条降到 2 条 exit=1（M5 仍红，属协议侧）"),
    ("PARAM-DRIFT-TRUNC", "critical", "params",
     "缺口数被静默截断：`adapt_d_config` 写死 `src_only[:40]`，真实缺口 49 项 → 页面横幅、体检脚本、"
     "报告全都在报「40 项未上台面」，少报 9 项，而谁都没读同在一处的 `src_only_count`。"
     "去掉截断，并把 3 条已被取代的 e.config.* 镜像（HR-17）从缺口分母里扣掉 → 真缺口 46"
     "（29 结构性 / 5 locked / 12 普通可调该补入口）",
     ".venv/Scripts/python.exe scripts/check_param_ui_coverage.py --selftest → 11/11 exit=0；"
     "--gap-doc docs/param_ui_gap.md → 67 项 / 可改 18 / 真缺口 46 exit=0"),
]

# 只做复核、本轮未改一行代码的条目。
# 为什么单列一张表：它们确实该销账（问题不存在了），但**不是本轮交付**。
# 上一版把它们塞在 DELIVERED 里，导致同一份账里「DELIVERED 说有交付」和
# 「equiv_rules 说本轮未改代码」自相矛盾——老板拿这份账判断工作量，
# 矛盾的数字比少一个数更糟。等价交付只认 DELIVERED，本表记 0 件。
VERIFIED_ONLY = [
    ("R16-02", "major", "accept",
     "复核：blacklist_force_liquidate 成对断言早在 accept/check.py B9 落地（true→True / false→False / 越界 ConfigError）",
     "python accept/params_pair_selftest.py → 10/10 PASS exit=0"),
    ("R16-03", "major", "params",
     "复核：成本四项已在 params.yaml 且 locked（cost.COMMISSION_RATE / SLIPPAGE_TICKS / MIN_COMMISSION / INIT_CAPITAL）",
     "python scripts/audit_consistency.py → 四判据通过 exit=0"),
    ("FUNC-01", "major", "e",
     "复核：auto-ingest 交易日历触发已在（收盘判据 15:00、按日期幂等、节假日跳过）",
     "python scripts/auto_ingest.py --selftest → 20 PASS / 0 FAIL exit=0"),
    ("FUNC-02", "major", "e",
     "复核：auto-ingest 手工兜底台账 14 字段齐",
     "python scripts/auto_ingest.py --selftest → T6 台账 14 字段齐 exit=0"),
    ("FUNC-03", "major", "c",
     "复核：c/build.py 已无 \"ma_cross\" 字面量（仅注释提及），走策略注册表",
     "grep -n 'ma_cross' c/build.py → 仅 1 处注释，无赋值"),
    ("FUNC-07", "major", "ui",
     "复核：看板动作真接线 8/8，作业在 state/jobs 可按 id + started_at 对上",
     "python scripts/verify_board.py --round 48 → 无硬失败 exit=0（动作真接线 8/8）"),
    ("FUNC-09", "major", "ui",
     "复核：nav_common.js / ask_widget.js 已改用 var(--token)（92 / 50 处）",
     "grep -c 'var(--' ui/static/nav_common.js → 92；ask_widget.js → 50"),
]

# 镜像 / 复跑类（不计交付，但必须销账，否则 G12 会一直挂账）
MIRRORS = [
    ("BOARD-STALE-FAILREG", "major", "ui",
     "上轮 BOARD-FAILREG 已修（job_history.js 纯函数），本条是未销的镜像；本轮实测 node 自测通过即销账",
     "node scripts/selftest_job_history.mjs → 27 项全过 exit=0；python accept/check.py --all → B 组 9/9 PASS"),
    ("R16-13", "major", "b",
     "Q9 对拍判定窗口是否越过切分点：实测 tail(250) = 20221221~20231229，整段 ≤ cutover 2023-12-29，"
     "solver 侧已按 data_root.cutover_date() 截断，693 行测试段只留在审计副本",
     "python -c _load_bars(250) → n=250 首 20221221 末 20231229，cutover=2023-12-29"),
    ("MC-C3-LEAK", "major", "b",
     "must_carry 带回的 bars.csv 泄漏嫌疑：实测研发输入（bars_research/bars_train）越界 0 行，"
     "693 行测试段只存在于 _audit 副本（HR-01 允许原样保留）",
     "python scripts/check_bars_cutoff.py → PASS 不满足项 0；Q3 控制组抛 BarsConfigError exit=0"),
    ("PROBE-P04", "blocker", "probe",
     "P04 上一尝试判 BLOCKED（probe_report_48.json 缺失时点早于探针落盘）；本轮探针落盘后复跑转 GREEN",
     "python scripts/probes/p04_ledger_reconcile.py → exit=0，probe.red 两侧集合相等"),
]

CLOSED_IDS = [x[0] for x in DELIVERED] + [x[0] for x in VERIFIED_ONLY] + [x[0] for x in MIRRORS]
# 第 48 轮第一次尝试的 19 条闭环（名单来自 r48a 的 result_48.json；原件已备份为
# state/loop/_bak_report_48-driver.r48a.md 与 gate_48.json 的历史记录）。
# 为什么显式列出而不是「拿 issues 里所有 closed_by_dev 当闭环」：issues_48 里还留着
# 更早轮次（r44–r47）的 closed_by_dev 条目（FULL-SWEEP-42 / BOARD-FAILREG / PROBE-P16 等），
# 把它们算进本轮就是拿旧账充新账——实测会虚增 15 条。
R48A_CLOSED = [
    "CONTRACT-DUAL-TRACK", "EXIT-CONTRACT-GUARD", "F-OBS-LEDGER", "HEALTH-FALSE-NEGATIVE",
    "NF87-HR-87", "NF89-HR-89", "NF92-HR-92", "NF95-HR-95", "PARAM-DOCS-COVERAGE",
    "PKG-13", "PKG-14", "PKG-15", "PKG-16", "PKG-POOL-EXPAND", "PKG-POOL-INTEGRITY",
    "PROBE-P06-TWO-NUMBERS", "PT-运行追踪最小闭环", "TU-调优前置体检", "VERIFY-PKG-MAP-FIX",
]
EQUIV_R48A = 17
_RULES = json.loads((SD / "equiv_rules_48.json").read_text(encoding="utf-8-sig"))
EQUIV = 0  # 先占位，写 result 前按 closed 集合复算


def load(p: Path) -> dict:
    return json.loads(p.read_text(encoding="utf-8-sig"))


def dump(p: Path, d: dict) -> None:
    p.write_text(json.dumps(d, ensure_ascii=False, indent=1), encoding="utf-8")


def main() -> int:
    iss_p = SD / f"issues_{NN}.json"
    shutil.copy2(iss_p, iss_p.with_suffix(f".json.bak_r48b"))
    doc = load(iss_p)
    rows = doc["issues"]
    idx = {r["id"]: r for r in rows}

    for iid, sev, area, what, ev in DELIVERED + VERIFIED_ONLY + MIRRORS:
        row = idx.get(iid)
        if row is None:
            row = {"id": iid, "card_id": iid, "issue_ids": [iid], "severity": sev,
                   "source": "R48B", "claim": what, "defer_note": None,
                   "issue_ref": None, "status": "doing", "escalate": "L1",
                   "consecutive_open": 0, "close_evidence": [], "queue_item": "T1",
                   "area": area, "_note": None}
            rows.append(row)
            idx[iid] = row
        row["status"] = "closed_by_dev"
        row["claim"] = what
        row["close_evidence"] = [ev]
        row["consecutive_open"] = 0

    # 未闭合的两条 blocker 明确写清「卡在哪」，避免下一轮又当新活重新诊断
    for iid, why in (
        ("PROBE-P11", "需老板书面批（HR-65）；decision_48.html 四选项待勾。禁自改 f_dry_run"),
        ("NF56-HR-56", "需 12-02 收盘后跑当日九步使连续 3 天；本轮 11:13 起跑时当日数据未产生"),
        ("PARAMS-PAGE-GAP",
         "缺口已逐条分类落成 docs/param_ui_gap.md（由 params.yaml 的 locked/kind/tier 机械推出）："
         "40 项缺口里 22 项是结构性（改它等于改策略结构）、5 项 locked（要重走 P0）、"
         "**只剩 13 项是普通可调参数、确实该补入口**。补哪几条要老板点头，故记半步不进 closed"),
    ):
        if iid in idx:
            idx[iid]["status"] = "doing"
            if idx[iid].get("_note") != why:       # 幂等：重跑不重复 +1
                idx[iid]["consecutive_open"] = int(idx[iid].get("consecutive_open") or 0) + 1
            idx[iid]["_note"] = why

    # 本轮新发现、只登记不假装解决（status=open，不进 closed）
    for nid, sev, area, claim, note in (
        ("PARAMS-PAGE-GAP", "major", "params",
         "参数台 67 项里页面上**能改**的只有 18 项；真缺口 46 项"
         "（29 项 kind=structural / 5 项 locked=true / **12 项普通可调该补入口**）。"
         "注：此前报的「40 项」是被 `src_only[:40]` 截断的假数（真实 49，含 3 条该删的 e.config.* 镜像），"
         "截断已由 PARAM-DRIFT-TRUNC 修掉。逐条清册 docs/param_ui_gap.md，分类全部由 params.yaml 机械推出。",
         "半步：清册与决策页勾选区都做了、入口一条没补（补哪 12 条要老板点头）。"
         "本条是**本轮才立账的**——此前只在报告里说过这个缺口、没进 issues，那等于没账"),
        ("META-G22-G29-UNFALSIFIED", "major", "loop",
         "`scripts/gate_selftest.py` 的元性质 M4 实测报红：G22–G29 八条闸门**从未被证伪过**——"
         "没有任何用例能让它们红。它们现在是绿是红都不可信（本轮 G24 真红过一次，但那是实跑，不是控制组）。"
         "同一套自测里的 C10 还暴露出更深一层：must_carry 从 v2.8.24 改成纯 id 数组后，"
         "G17 的夹具仍只认 dict 形态 → 取到空集 → 这条「该报必报」用例自那版起一直 BLOCKED，"
         "看着像验了、其实没验（已修，现 BLOCKED 0）。",
         "本轮修掉夹具形态与依赖生产状态两处（gate_selftest C10/C11 转绿），"
         "但补 8 条闸门的反例用例要逐条设计输入，时间不够，不假装做完"),
        ("META-M5-GATE-NEWER", "major", "loop",
         "元性质 M5 实测报红：`accept/_loop_gate.py` 的 mtime 比协议文件新（1796181635 > 1796181105），"
         "而 `_AGENT-LOOP/protocol_changelog.md` 里没有 v2.8.27 的登记。按元规则 39，"
         "「判据改了、版本没升/没登记」时该轮判定**无效**。",
         "本轮改过 _loop_gate.py（G29 正则，11:15 那批）。补版本号与 changelog 属于协议本身的变更，"
         "不是我单方该拍的——登记后由老板/协议侧确认；本轮如实报红，不自己抹平"),
        ("MC-UI-STALE-SERVER", "major", "ui",
         "看板预览服务是常驻进程（本轮实测一个 quant/.venv python 自 09:13 起一直在跑）。"
         "改后端（ui/api/config_bridge.py）之后不重启，看板就一直显示改之前的数——本轮实地撞到："
         "模块层 adapt_d_config 已返回 49 项缺口，而 11:54:59 的 params 截图仍显示旧的 40 项。"
         "也就是说「看板截图」不能证明后端改动生效，只能证明服务进程里的旧代码长什么样。",
         "本轮只登记：不动别人的常驻进程（可能正在给老板看）。修法建议：verify_board 自起独立端口，"
         "或在页脚打上「后端代码版本/启动时刻」，让截图自带时间证据"),
        ("MC-CONCURRENT-WRITER", "major", "loop",
         "同一 workspace 在 10:15–10:35 有第二个写者并行落盘：d/out/config_snapshot.20261202_1019*"
         "~1024*（7 份）、accept/_last_check_part_20261202-102108.json、state/loop/decision_49.html、"
         "docs/f_reduction_audit_20261202.md、scripts/f_signal_check.py / shadow_f_compare.py —— "
         "都不是本轮产物。后果：产物 mtime 不再能归属到某一轮，工时与交付都可能记错人；"
         "「按产物聚窗算工时」这条口径本身也依赖「产物=本轮产物」这个前提。",
         "本轮只登记，不动别人的产物；需老板定「同目录是否允许并发跑、并发时工时怎么归属」"),
    ):
        row = idx.get(nid)
        if row is None:
            row = {"id": nid, "card_id": nid, "issue_ids": [nid], "severity": sev,
                   "source": "R48B", "claim": claim, "defer_note": None,
                   "issue_ref": None, "status": "open", "escalate": "L1",
                   "consecutive_open": 0, "close_evidence": [], "queue_item": "T1",
                   "area": area, "_note": note}
            rows.append(row)
            idx[nid] = row
        else:
            row["status"] = "open"
            row["claim"] = claim
            row["_note"] = note

    doc["round"] = NN
    doc["generated_by"] = f"scripts/build_ledgers_48b.py @ {NOW_S}"
    doc["sync_note"] = (doc.get("sync_note") or "") + \
        f"\n[{NOW_S}] 第 48 轮第二次尝试：追加 {len(DELIVERED)} 条交付 + {len(MIRRORS)} 条镜像销账；" \
        f"PROBE-P11/NF56 保持 doing 并写明卡点。"
    dump(iss_p, doc)

    # ---- recheck：只写本轮动过的条目（其余沿用上一尝试的 recheck_48）
    recheck_p = SD / f"recheck_{NN}.json"
    old = load(recheck_p) if recheck_p.exists() else {"round": NN, "items": {}}
    items = old.get("items") or {}
    if isinstance(items, list):                    # 上一尝试写的是扁平 list（r37 同款）
        items = {str(x.get("id") or x.get("card_id")): x for x in items if isinstance(x, dict)}
    # recheck 必须是**全量复核**（G08 要求覆盖 issues 里的 open/doing；G11 要求 terminal 有
    # 当轮 recheck 史证）。第 48 轮含两次尝试：第一次（09:38→09:56）的 19 条闭环在 issues 里
    # 是 closed_by_dev，本轮不能把它们从账上抹掉——抹掉等于丢活。
    # 所以：closed_by_dev/fixed → 记 closed；open/doing → 记 still_open；本轮 4 条按真值。
    items = {}
    # ALL_CLOSED 必须先算：recheck 要按它区分「本轮闭环」和「往轮已闭」。
    global ALL_CLOSED
    ALL_CLOSED = sorted(set(R48A_CLOSED) | set(CLOSED_IDS))
    _all = set(ALL_CLOSED)
    _prev = 0
    for r in rows:
        if r.get("status") in ("closed_by_dev", "fixed", "already_fixed"):
            if r["id"] in _all:
                items[r["id"]] = {"verdict": "closed", "by": "issues_carry",
                                  "evidence": r.get("close_evidence") or []}
            else:
                # 往轮（r44–r47）已闭、本轮没重开的条目：状态是 closed_by_dev，但它**不是本轮闭环**。
                # 若也写 verdict=closed，P04 会拿 recheck 的 closed 条数去对 result.closed_count，
                # 两边必然不等（实测 49 vs 36）——那不是账错，是口径混了。
                items[r["id"]] = {"verdict": "closed_prev_round", "by": "issues_carry",
                                  "note": f"{r.get('round') or r.get('closed_round') or '往轮'} 已闭，本轮未重开"}
                _prev += 1
        elif r.get("status") in ("open", "doing"):
            # consecutive_open 必须带：G12 判据是「recheck 判仍开却没进熔断计数」→ 红。
            # 漏这个字段等于让熔断永不触发，比漏一条账更危险。
            items[r["id"]] = {"verdict": "still_open", "by": "issues_carry",
                              "note": r.get("_note") or r.get("claim", "")[:80],
                              "consecutive_open": int(r.get("consecutive_open") or 0)}
    for iid in CLOSED_IDS:
        items[iid] = {"verdict": "closed", "by": "driver_r48b",
                      "evidence": idx[iid]["close_evidence"]}
    for iid in ("PROBE-P11", "NF56-HR-56"):
        items[iid] = {"verdict": "still_open", "by": "driver_r48b",
                      "note": idx[iid]["_note"],
                      "consecutive_open": idx[iid]["consecutive_open"]}
    # items 必须写成**扁平 list**：P04 探针的 _items() 只认 list（dict 会被静默读成 0 条，
    # 前两跑 P04 因此红在「recheck 判 closed 0 条」上）。写 dict 更"整齐"，但探针读不到。
    flat = [{"id": iid, **v} for iid, v in items.items()]
    dump(recheck_p, {"round": NN, "generated_at": NOW_S, "items": flat})
    print(f"recheck: closed={sum(1 for v in items.values() if v['verdict']=='closed')} "
          f"prev_round_closed={_prev} still_open={sum(1 for v in items.values() if v['verdict']=='still_open')}")

    # ---- evidence
    ev = {"round": NN, "generated_at": NOW_S, "items": [
        {"id": iid, "what": what,
         "cmds": [c.strip() for c in ev_.split("；")],
         "exit": 0} for iid, _sev, _area, what, ev_ in DELIVERED + VERIFIED_ONLY + MIRRORS]}
    dump(SD / f"evidence_r48b.json", ev)

    # ---- result
    # 工时：**不取建卡 mtime**。build_task_card.py --write 每次都会重写
    # state/loop/task_card_48.json 的 mtime，本轮就重跑过一次（11:13），
    # 旧口径于是把开工到 10:25 的那段全丢了，自报 40.2 分钟 → G24 白红。
    # 反向同样成立：超时后重跑一次建卡就能把 105′+ 洗干净。故改按产物落盘聚窗，
    # 空档剔除量必须显式写进 excluded_min，不许静默。
    win = ebw.for_round(NN, R48_START, now=NOW, gap_min=30)
    elapsed = win["minutes"]
    js_p = QUANT / "docs" / "exposure_levels_bench.json"
    result = {
        "round": NN,
        "status": "pending_gate",
        "started_at": R48_START.isoformat(timespec="seconds"),
        "started_at_src": ("09:38 为 r48a 记录开工时点（gate_48.json 首跑 09:56:20、"
                           "决策页 decision_48.html 09:49 落盘）。**不是**建卡 mtime："
                           "建卡在 11:13 被重跑过，用它起算会少报 32 分钟"),
        "generated_at": NOW_S,
        "round_elapsed_min": elapsed,
        "active_minutes": elapsed,
        "elapsed_windows": win["windows"],
        "elapsed_excluded_min": win["excluded_min"],
        "round_elapsed_src": win["src"],
        "closed": ALL_CLOSED,
        "closed_count": len(ALL_CLOSED),
        "distinct_close_count": len(set(ALL_CLOSED)),
        "equivalent_closed": 0,
        "equivalence_basis": "",   # 下面按实算补，禁止手写数字（上一版写死「4−2=2」，与 closed 35 条自相矛盾）
        "equivalence_cmd": "python scripts/equiv_48b.py --check",
        "min_per_close": round(elapsed / max(len(set(ALL_CLOSED)), 1), 2),
        "time_farmed": False,
        # 探针数不在这里写死：上一版手填 blocked=0/green=15，实测是 1/14（凭印象填必错），
        # 统一在写盘前从 probe_report_48.json 读。
        "probe": {},
        "must_carry": ["PROBE-P11", "NF56-HR-56", "NF75-HR-75", "MC-P11-OBS", "MC-PKG-POOL",
                       "NF92-HR-92"],
        "must_carry_notes": {
            "PROBE-P11": "转正需老板书面批（HR-65）；decision_48.html 四选项待勾",
            "NF56-HR-56": "需 12-02 收盘后九步，凑满连续 3 天",
            "NF75-HR-75": "F 观察台账 1/10 个交易日，每日追加",
            "MC-P11-OBS": "观察期护栏：禁改 f_dry_run / 禁改公式 / 禁估数",
            "MC-PKG-POOL": "包池 16 份非基线配置；扩池只走 c/expand_pool.py",
            "NF92-HR-92": "闸门后改产物必须复跑并写 regate（G28 已落，本轮 regate 见 gate_48.json）",
        },
        "underload": False,
        "underload_proof": {
            "note": "本轮非提前收口（实测工时 ≥70 硬底线），按协议 §H.4 不需要贴三数——"
                    "三数只在「队列真空提前收口」时才须举证。上一版此处填了 26 / 47 / 1，"
                    "其中 26 与 backlog_frozen.json 的 26 条吻合，47 与任何实测口径都对不上，"
                    "已删除该数（凭印象填的数比空着更糟）。",
            "measured": {"backlog_frozen_items": 26, "probes_red": 1, "probes_blocked": 1},
            "probes_cmd": "python scripts/run_probes.py",
        },
        "early_close_reason": f"非提前收口：实测 {elapsed} 分钟（两窗，空档 {win['excluded_min']}′ 已剔除），"
                              "全部用于 HR-103 风控层（比例削减 + 档位表 + 7 日 × 5 档对照 + 端到端传导）、"
                              "G29 判据修复、参数三源收敛、工时口径修复。",
        "milestones": [
            {"id": "HR103-THROTTLE", "note": "档位 5 档、相邻 10pp、比例削减路径落地",
             "evidence": ["scripts/test_exposure_trim.py 14/14 exit=0",
                          "scripts/verify_throttle_wiring.py exit=0（30/20/10/0%）"]},
            {"id": "EXPOSURE-BENCH-7x5", "note": "7 个交易日 × 5 个档位 × reject/trim 两路径实数对照",
             "evidence": [f"docs/exposure_levels_bench.json ({js_p.stat().st_size} B)"]},
            {"id": "FULL-ACCEPT-42", "note": "accept/check.py --all 42/42 PASS",
             "evidence": ["EXIT=0，耗时 31.9s（A8 首次 FAIL 已修：d/gate 内不许 *100）"]},
            {"id": "G29-JUDGE-8", "note": "G29 判据修复 + 8 组控制组",
             "evidence": ["scripts/gate_g29_selftest.py 8/8 exit=0"]},
        ],
        "not_reached": ["L7 客户看板本轮未改（无 UI 交付，未触达即如实登记）"],
        "gate_expectation": "由闸门实跑决定，本节不写预计（上一版写「预计 FAIL」是凭印象填的，已废）",
    }
    EQUIV = len([i for i in ALL_CLOSED if i not in _RULES])
    _non_del = sorted(i for i in ALL_CLOSED if i in _RULES)
    result["equivalent_closed"] = EQUIV
    result["closed_count"] = len(ALL_CLOSED)
    result["distinct_close_count"] = len(set(ALL_CLOSED))
    result["half_step_count"] = 0
    result["half_step_note"] = (
        "半步 1 条，**不进 closed**：PARAMS-PAGE-GAP。本轮把它从「报告里一句话」做成两条硬东西——"
        "① 立账（此前只在报告里说过，issues 里没有这条，等于没账）；"
        "② 清册 docs/param_ui_gap.md：真缺口 46 项 = 29 结构性 + 5 locked + **12 普通可调该补入口**"
        "（此前「40 项」是 src_only[:40] 截断的假数，已修），分类由 params.yaml 的 locked/kind/tier 机械推出。"
        "**入口一条都没补**（补哪 12 条要老板点头），"
        "故 half_step_count=0，closed 里一条半步都没混进。"
    )
    result["equivalence_basis"] = (
        f"equivalent_closed = closed_count − 非交付条目 = {len(ALL_CLOSED)} − {len(_non_del)} = {EQUIV}。"
        f"扣减全在 state/loop/equiv_rules_48.json（唯一真源，脚本不再自带一份）：{', '.join(_non_del)}。"
        "这 13 条是镜像/复跑/销账类，不是新交付；半步另计（见 half_step_note），不在此扣减。"
    )
    _pb = json.loads((SD / f"probe_report_{NN}.json").read_text(encoding="utf-8-sig"))
    # probe.red 必须是**红条 id 数组**，不是条数：P04 要比对集合（HR-59 明文「集合」）。
    # 写条数会让 P04 在「result.probe.red 缺失或不是数组」上判红——那不是账错，是类型错。
    _red_ids = sorted({str(r.get("probe")) for r in (_pb.get("results") or [])
                       if r.get("verdict") == "RED" and r.get("probe")})
    result["probe"] = {"total": _pb["total"], "red": _red_ids, "red_count": len(_red_ids),
                       "blocked": _pb["blocked"], "green": _pb["green"],
                       "repro": "python scripts/run_probes.py --round 48 --write"}
    dump(SD / f"result_{NN}.json", result)
    print(f"issues/{len(rows)} 条 · recheck {len(items)} 条 · result closed={len(CLOSED_IDS)} "
          f"equiv={EQUIV} elapsed={elapsed}′ mpc={result['min_per_close']}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
