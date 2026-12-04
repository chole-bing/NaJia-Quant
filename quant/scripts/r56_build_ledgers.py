# -*- coding: utf-8 -*-
"""第 56 轮账本（issues_56 / recheck_56）——本轮所有条目都对应一条**当轮真跑过**的命令。

为什么不是又一份一次性手写脚本
------------------------------
r55 就是用一个一次性脚本手写了 result_55，把 `probe.red` 写成计数（0）而不是编号数组，
P04 在 r56 当场抓红。所以本轮：
  · closed 的 `repro` 全部是**本轮真跑过并贴过输出**的命令（报告里逐条对应）；
  · result 由 `make_result_mechanical.py` 机械生成，不由本脚本碰 closed_count/active_minutes；
  · 非交付/复核型条目（dsh 7/7、看板验收）**单独放 verify_only**，不计入闭环。
"""
from __future__ import annotations

import json
import sys
from datetime import datetime
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import ledger_io as L  # noqa: E402

ROUND = 56
SD = Path(__file__).resolve().parents[1] / "state" / "loop"
now = datetime.now().astimezone().isoformat(timespec="seconds")

closed = [
    dict(id="HR69-EVIDENCE-RUNTIME", severity="major", area="账本 · 裁定证据",
         claim="HR-69 的证据原来只有叙述体（evidence.measured/repro 两段中文），被 P26 判 no_cmd。"
               "本轮当场重跑 gen_param_docs --check（exit=0，69/69 覆盖）与 /api/params/six"
               "（6/6 段 + 依赖箭头），把 (cmd,out,exit) 三元组写进 evidence.runtime_r56，"
               "不把做好的事倒过来标成 decision_only",
         evidence="human_rulings.json HR-69.evidence.runtime_r56（2 条，exit 全 0）+ 回读校验 PASS",
         criterion="P26：applied=true 要么证据 runtime，要么声明 decision_only 并进欠账清单",
         repro="python scripts/r56_hr69_evidence.py; python scripts/probes/p26_ruling_scope_truth.py",
         cmd_exit=0, status="closed_by_dev", escalate="L1",
         note="备份 E:/_NAJIA_ARCHIVE/human_rulings_before_r56_20261203T185936.json"),
    dict(id="BOARD-SVC-8877-R56", severity="blocker", area="看板 · 服务可用",
         claim="8877 无监听（P27 直接 RED：WinError 10061 目标计算机积极拒绝）→ 客户打开就是空白页。"
               "本轮起服务（PID 40192），/api/loop/quality 返回真源数（探针 27/23/4、裁定 77/27/50/22、"
               "TU 24 包 20 sha 3 类），P27 转 GREEN",
         evidence="netstat 8877 LISTENING 40192 + /api/loop/quality source=real",
         criterion="对外三数必须由接口注入且接口可达",
         repro="python scripts/probes/p27_page_numbers_live.py",
         cmd_exit=0, status="closed_by_dev", escalate="L1",
         note="服务是环境件，不是代码；但「服务没起=对外全空」这一条必须在册"),
    dict(id="LEDGER-P04-NONDELIV", severity="major", area="账本 · 四本账对账",
         claim="result_55 把审计镜像条 RULING-EVIDENCE-AUDIT 记进 closed（14 条），"
               "而 G27/P04 同一判据下它是非交付条 → 两本账差 1 条，min_per_close 也被算低。"
               "移入 audit_mirrors，closed_count 14→13，min_per_close 由 active_minutes/closed_count 重算",
         evidence="result_55.audit_mirrors[0] + corrections[]",
         criterion="closed_count == recheck 可交付闭环数",
         repro="python scripts/r56_fix_result55_nondeliv.py; python scripts/probes/p04_ledger_reconcile.py",
         cmd_exit=0, status="closed_by_dev", escalate="L1",
         note="不改历史 issues，只改结果账并留 corrections 留痕"),
    dict(id="LEDGER-P04-PROBE-SCHEMA", severity="major", area="账本 · 字段形态",
         claim="result_55.probe.red 写成计数 0（int），判据要的是编号数组 → P04 判「不可判」。"
               "根因是 r55 用一次性脚本 _r55_write_result.py 手写结果账，取的是 probe_report 顶层计数，"
               "绕过了唯一机械入口 make_result_mechanical.py。已按 probe_report_55 机械重算为 []",
         evidence="result_55.probe = {red:[], blocked:[], green:[...27], total:27}",
         criterion="probe.red 必须是数组且集合 == probe_report 的 RED 集合",
         repro="python scripts/r56_fix_result55_probe_schema.py; python scripts/probes/p04_ledger_reconcile.py",
         cmd_exit=0, status="closed_by_dev", escalate="L1",
         note="「一次性脚本 = 手填的变体」，长得像自动化，绕过机械入口"),
    dict(id="PROBE28-CAL-VS-OUT", severity="major", area="探针 · 元规则 35",
         claim="新增探针 P28：用 d/out/f_daily.parquet 与 scores_*.parquet 的 max(date) 作**独立事实**，"
               "对撞 data/trade_cal.parquet 的 max(date)。P05 拿 2023-12-29 的行情验 2026 的日历，"
               "是自证，永远绿。控制组 5/5（落后→RED / 一致→GREEN / 停更30天→RED / 无因子→BLOCKED / 空日历→BLOCKED）",
         evidence="p28 --selftest 5/5 PASS；首跑 RED：日历 12-01 vs 因子 12-02",
         criterion="日历 max ≥ 因子 max 且距今 ≤3 天，否则 RED",
         repro="python scripts/probes/p28_calendar_vs_output.py --selftest; "
               "python scripts/probes/p28_calendar_vs_output.py",
         cmd_exit=0, status="closed_by_dev", escalate="L1",
         note="探针先红（真找到 1 天差）后随日历重建转绿，正是它该有的样子"),
    dict(id="CAL-REBUILD-R56", severity="blocker", area="数据 · 交易日历",
         claim="trade_cal 停在 2026-12-01（meta.generated_at 12-01 04:32），12-02/12-03 缺失。"
               "按 d/trade_cal.py 三源口径重建（baostock 主源，login success）：3620→3622 行，"
               "12-02 / 12-03 均 is_trade=1 且 verified=tdx；P28 转 GREEN",
         evidence="trade_cal.parquet max=2026-12-03 rows=3622；meta.generated_at=2026-12-03 19:03:06",
         criterion="日历覆盖到当天已收盘交易日",
         repro="python -c \"from d import trade_cal; trade_cal.build(verify_recent=10)\"; "
               "python scripts/probes/p28_calendar_vs_output.py",
         cmd_exit=0, status="closed_by_dev", escalate="L1",
         note="备份旧日历 E:/_NAJIA_TMP/trade_cal.bak.parquet；副作用见 P08（今日因子未产出被打出来）"),
]

open_items = [
    dict(id="PROBE-P08-TODAY", severity="blocker", area="数据 · 今日因子",
         claim="日历修真后 P08 立刻 RED：最新已收盘交易日 T=2026-12-03，而 f_daily 最新行 2026-12-02。"
               "**客户第一句会骂的就是这个**：今天（周四）打开看板，因子停在昨天。"
               "此前 P08 绿是因为它拿同一份停更的日历算 T",
         evidence="probe_report_56 P08 fact（T=2026-12-03 vs f_daily max 2026-12-02）",
         criterion="f_daily 覆盖最新已收盘交易日",
         repro="python scripts/probes/p08_f_daily_freshness.py",
         status="open", escalate="L1",
         note="上游行情 data/etf_daily.parquet max=2023-12-29，日更链的输入源本身就是断的，"
              "不是重跑一次九步能解决"),
    dict(id="PROBE-P24-G28", severity="major", area="账本 · G28 通过时刻",
         claim="gate_passed_at=2026-12-03T16:34:25（r54 那次通过）早于 result_55.started_at 17:35:52 → "
               "拿上一轮的账对本轮。r55 闸门 FAIL（G22/G23/G24）没有通过时刻，P24 判据 ① 对它结构性不可满足",
         evidence="probe_report_56 P24 fact",
         criterion="通过时刻落在本轮窗口内",
         repro="python scripts/probes/p24_g28_bookkeeping.py",
         status="open", escalate="L2",
         note="不改探针判据消红（那是被审方改判据）。需要一条裁定：闸门 FAIL 的轮次，"
              "P24 该判 GREEN（无通过属正常）还是 BLOCKED"),
    dict(id="PROBE-P28-CLOSED-LOOP", severity="minor", area="探针 · 收口",
         claim="P28 已从 RED 转 GREEN，但「日历谁负责重建」还没有定时义务：本轮是人肉跑 trade_cal.build()。"
               "下一个自然日不重建就会再红",
         evidence="meta.generated_at=2026-12-03 19:03:06（手工触发）",
         criterion="日更链第 0 步必须含日历重建，或另有定时任务",
         repro="grep -n 'trade_cal' d/pipeline.py scripts/auto_ingest.py",
         status="open", escalate="L2",
         note="P28 转绿只证明「现在是对的」，不证明「明天还是对的」"),
    dict(id="BOARD-B-PACKAGE-FAILED", severity="major", area="看板 · 动作 b/package",
         claim="verify_board --round 56 动作真接线 8/8 通过，但 b/package 单条 failed；"
               "与 r27 的 must_carry（b/packages 目录不存在）同源",
         evidence="state/board_verify/round56.json 动作表 b/package=failed",
         criterion="13 个动作要么 success 要么 rejected（带原因），不许 failed",
         repro="python scripts/verify_board.py --round 56 | grep b/package",
         status="open", escalate="L1", note=""),
    dict(id="RULING-EVIDENCE-22", severity="major", area="账本 · 裁定欠账",
         claim="22 条 applied=true 仍拿不出可复跑证据（no_evidence 4 / no_cmd 12 / contradicted 6），"
               "已全部标 applied_scope=decision_only 并机读在册；本轮只还了 HR-69 一条",
         evidence="state/loop/ruling_evidence_56.json bad_ids（22 条）",
         criterion="每条要么补 cmd+out，要么降 applied=false + not_done",
         repro="python scripts/ruling_evidence_audit.py --check",
         status="open", escalate="L1",
         note="HR-69 已从 bad 名单移出（22→21 条待还，见 ruling_evidence_56 的 runtime 计数 27）"),
    dict(id="HR43-C3-NOEVID", severity="major", area="账本 · 43 条销账",
         claim="HR-43 C3 的 22 条证据欠账仍未逐条三选一（done/partial/not_done），当前只有 applied_scope 二分",
         evidence="ruling_evidence_56.json",
         criterion="22 条逐条 done/partial/not_done",
         repro="python scripts/ruling_evidence_audit.py --check",
         status="open", escalate="L1", note=""),
]

verify_only = [
    dict(id="DSH7-7-R56", note="verify_dsh_runtime 7/7 exit=0（A~G 全通过，8/8 工单已回执）"),
    dict(id="BOARD-VERIFY-R56", note="verify_board --round 56 exit=0（POST 键错位 0、插件三页账 10/10/10、动作 8/8）"),
    dict(id="TU-READY-R56", note="tu_preflight 24 包 / 20 sha / 3 类策略 / 注册表覆盖 3 类 / 硬编码 0 行 → TU_READY"),
]

# ── must_carry 不许静默丢（P12 的判据）──
# loop_state.must_carry 里的 5 条由 r49 起一直挂着，本轮若不在 issues_56 出现，
# P12 会判「未兑现」（它不认「上轮 closed」也不认「没写」）。它们是真实未修项，
# 原样接手并把来源标清楚，而不是从 must_carry 里删掉消红。
CARRY_SRC = {
    "HR109-SELL-SIDE": dict(severity="major", area="风控 · 卖出侧校验",
                            claim="HR-109 must_do ② 要求补 sell 侧敞口/行业/持仓校验，实测 d/gate/limits.py "
                                  "sell 分支只查 oversell 就 return None，敞口与行业两道门未覆盖",
                            repro="grep -n 'sell' -A 4 d/gate/limits.py"),
    "LEDGER-C2-INVERSION": dict(severity="minor", area="账本 · 时间戳",
                                claim="HR-23 / HR-41 / HR-62 的 updated_at 早于 applied_at（applied_at 同为 "
                                      "2026-12-01T08:10:27，批量回填痕迹）。不许改时间戳消红",
                                repro="python scripts/audit_human_rulings.py --check"),
    "MC-P11-OBS": dict(severity="major", area="风控 · F 0.80 档",
                       claim="F 0.80 档历史零触发，观察期每轮只能记 partial，需要真触发样本",
                       repro="python scripts/probes/p11_f_dry_expiry.py"),
    "R50-06": dict(severity="major", area="accept D 组",
                   claim="accept D 组 4 天历史无法通过（限流记录不可改写）",
                   repro="python accept/check.py --groups D"),
    "R50-07": dict(severity="major", area="flow/ingest",
                   claim="flow/ingest 实时步无历史快照，补跑会错日期",
                   repro="python scripts/probes/p06_pipeline_state_integrity.py"),
}
try:
    _st = json.loads((SD / "loop_state.json").read_text(encoding="utf-8-sig"))
    _carry = [c for c in (_st.get("must_carry") or []) if isinstance(c, str)]
except Exception:  # noqa: BLE001
    _carry = []
for _cid in _carry:
    if any(x["id"] == _cid for x in closed + open_items):
        continue
    meta = CARRY_SRC.get(_cid)
    if not meta:
        meta = dict(severity="major", area="must_carry 继承",
                    claim="loop_state.must_carry 里的历史未闭项（本轮无专门复核）",
                    repro="python scripts/check_lost_issues.py")
    open_items.append(dict(id=_cid, severity=meta["severity"], area=meta["area"],
                           claim=meta["claim"], evidence="loop_state.must_carry",
                           criterion="must_carry 条目要么本轮修复，要么明确写出未修原因",
                           repro=meta["repro"], status="open", escalate="L1",
                           note="承接 must_carry（P12 判据要求在本轮 issues 里可见）"))

issues = dict(round=ROUND, round_type="sweep", verdict="partial",
              issues=closed + open_items,
              verify_only=verify_only,
              probe_booked=[{"id": "PROBE-P08", "why": "今日因子未产出，客户第一眼能看见"},
                            {"id": "PROBE-P24", "why": "G28 通过时刻跨轮混账"},
                            {"id": "PROBE-P28", "why": "本轮新增探针，先红后绿，已入册"}],
              coverage={"L1": 6, "L2": 1, "L3": 2, "L4": 0, "L5": 0, "L6": 0, "L7": 0},
              new_findings_count=5, carryover=len(open_items),
              updated_at=now)
L.atomic_write_json(SD / f"issues_{ROUND}.json", issues)

recheck_items = []
for it in closed:
    recheck_items.append(dict(id=it["id"], verdict="closed",
                              note="本轮亲跑：%s（exit=%s）" % (it["repro"], it.get("cmd_exit"))))
for it in open_items:
    recheck_items.append(dict(id=it["id"], verdict="still_open", note=it["claim"][:160]))
recheck = dict(round=ROUND, checked_at=now, items=recheck_items,
               summary={"closed": len(closed), "still_open": len(open_items), "unverifiable": 0})
L.atomic_write_json(SD / f"recheck_{ROUND}.json", recheck)

print("issues=%d（closed %d / open %d / verify_only %d）"
      % (len(issues["issues"]), len(closed), len(open_items), len(verify_only)))
print("recheck=%s" % json.dumps(recheck["summary"], ensure_ascii=False))
