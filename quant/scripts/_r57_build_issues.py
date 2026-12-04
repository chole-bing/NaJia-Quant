# -*- coding: utf-8 -*-
"""生成 r57 issues（续跑版）：保留上段 8 条已闭环 + 更新本轮新解决/新发现。"""
import io
import json
from datetime import datetime
from pathlib import Path

SD = Path(__file__).resolve().parents[1] / "state" / "loop"
NOW = datetime.now().astimezone().isoformat(timespec="seconds")
old = json.load(io.open(SD / "issues_57.json", encoding="utf-8-sig"))
by_id = {x["id"]: x for x in old["issues"]}

closed_now = {
    "PROBE-P06": dict(
        claim=("今日九步 factors 被 _end_date_gap 正确拦下（rc=4）：盘中源侧当日数据未发布。"
               "此前 12-04 未登记 → P06 永久红。本轮只读取证 f_daily 末日=2026-12-03（313 行），"
               "把它登记进 state/pipeline/_integrity.json 的 accepted（带 cmd/out/guard_msg），"
               "不补跑、不动已有记录"),
        evidence=("_integrity.json accepted 6 天；f_daily 末日 2026-12-03；"
                  "P06 exit=0 九步 10 天全查明"),
        repro=("python scripts/_r57_register_p06_gap.py && "
               "python scripts/probes/p06_pipeline_state_integrity.py")),
    "PROBE-P11": dict(
        claim=("F 折减判据用了 updated_at 判裁定先后，而 updated_at 是「记录被改动时刻」——"
               "HR-102 被 r56/r57 台账脚本刷成 12-04T09:56，HR-111（解除 dry，12-02T22:41 答）"
               "反而显得更早 → 合法的后续裁定被当成「擅改」→ 假红。"
               "修法：_ruling_when 按 asked_at→applied_at→updated_at 取作出时刻，全缺则 BLOCKED"),
        evidence=("P11 GREEN branch=released_ok；test_p11_rescope.py 7/7 控制组全过；"
                  "HR-102.asked_at=12-02T03:08 < HR-111.asked_at=12-02T22:41"),
        repro=("python scripts/probes/p11_f_dry_expiry.py && "
               "python scripts/test_p11_rescope.py")),
    "LOST-DETECT-FIX": dict(
        claim=("失联检测自 r56 起每次崩：recheck_*.json 的 closed 是计数整数（17/8），"
               "ids_of 抛 TypeError，裸 traceback 退出码也是 1 —— 与「真有失联」不可区分，"
               "判据整支静默失效。另 cur_round 取滞后 loop_state.round，把最新一轮活跃条目全判失联。"
               "修完首次跑出真相：175 条失联，最早丢在 r14"),
        evidence=("check_lost_issues exit=1 有输出无 traceback；P35 四组控制组 GREEN"
                  "（有 closed_ids→0 / 缺→exit2 定位字段 / 真失联→1 点名）；"
                  "recover_lost_issues 恢复 31 条进 backlog_frozen 27→58"),
        repro=("python scripts/probes/p35_lost_issues_trust.py && "
               "python scripts/check_lost_issues.py")),
    "BASELINE-399-FAKE": dict(
        claim=("baseline.selftest 原文只有 {total:399, pass:399, failed:[]}，无 cmd/无 generated_at/"
               "无分组。G07 只验 pass+len(failed)==total → 399=399+0 自洽永远绿。"
               "当场真跑 python -m _selftest_all 得 288/288，差 111 项。"
               "已重建 baseline（288，带 cmd/时间/13 组）并把 G07 升级为「分母可追溯」"),
        evidence=("refresh_baseline_selftest --write：399/399→288/288 13 组求和一致；"
                  "G07 PASS detail 带 cmd 与生成时刻；反例：抽掉 cmd → G07 转 FAIL"),
        repro=("python scripts/refresh_baseline_selftest.py && "
               "python accept/_loop_gate.py --round 57 --json /tmp/g.json")),
    "RUN-TRACE-UNWIRED": dict(
        claim=("state/run_trace/ 原有 7 个文件全是手造测试件（steps=5），d/ 与 e/ 下 0 处引用 "
               "run_trace —— 看板能读、校验能验，但没有任何真实运行会写。"
               "本轮把 _write_run_trace 接进 d/pipeline._run，真跑写出 9 步/57 参数的 trace"),
        evidence=("python -m d.pipeline --as-of 2026-12-04 --resume → "
                  "state/run_trace/RUN-20261204-121039.json；check_run_trace.py PASS "
                  "verdict=red steps=9 eff=57；接口 /api/trace 回读 source=real；"
                  "P36 双向控制组（移走真跑件→RED，移回→GREEN）"),
        repro=("python scripts/check_run_trace.py && "
               "python scripts/probes/p36_run_trace_live.py")),
    "VOL-LAYER-SWITCH": dict(
        claim=("exposure_throttle.json 的 vol_layer 缺 enabled 字段 → "
               "(th.get('vol_layer') or {}).get('enabled') 得 None → 静默走不生效分支。"
               "代码接了、配置写了、单测过了，HR-103 的「两层相乘」实际只有一层在跑。"
               "已显式声明 enabled:false + disabled_reason（隐式 None 变显式，行为零变化）"),
        evidence=("P37 GREEN（缺失 0 层）；run_day('2026-12-03', write=False) "
                  "池内 434/发单 2/E=1.0000/F_total=0.9 与改前逐项一致，vol_proof=None"),
        repro=("python scripts/probes/p37_switch_declared.py")),
    "HR78-OVERCLAIM": dict(
        claim=("HR-78 applied=true，但证据正文自述「未动…四页最小可用路径未开工」、"
               "repro「本轮未执行」——r57 把「老板答了」当「代码做了」。"
               "已改回 applied=false 并留 correction 痕迹；ruling_evidence 重生成，P26 转 GREEN"),
        evidence=("_r57_fix_hr78_overclaim.py：True→False；未 applied 46→47；"
                  "ruling_evidence_57 重生成 12 条 bad 全在册；P26 GREEN"),
        repro=("python scripts/_r57_fix_hr78_overclaim.py && "
               "python scripts/probes/p26_ruling_scope_truth.py")),
    "PT-RUN-TRACE-E2E": dict(
        claim=("HR-44 运行追踪最小闭环：入口 python -m d.pipeline → 落盘 state/run_trace/*.json"
               "（9 步 + 57 参数，每参数带 path/value/source/callsite 真行号）→ "
               "回读 check_run_trace PASS + /api/trace source=real"),
        evidence=("RUN-20261204-121039.json；callsite 57/57 命中 d/config.yaml 真实行号；"
                  "接口 diff_summary params_recorded=57；selftest_trace_illegal_yaml 14/14"),
        repro=("python scripts/check_run_trace.py && "
               "curl -s 'http://127.0.0.1:8877/api/trace?run_id=RUN-20261204-121039'")),
    "NF87-G27-CONTROL": dict(
        claim=("HR-87 要求的「非交付条目不许进 closed」落在 G27/G21"
               "（_NONDELIV_WORDS 含 顺延/入卡/applied=false/说明）。"
               "本轮跑 gate_g27_selftest 8 组控制组，含 r41 历史形态回放"),
        evidence=("gate_g27_selftest.py：8 组全过，⑧ 回放点名 9 条非交付（含那条「顺延」说明）；"
                  "closed_count 与 len(set(closed)) 恒等有 ⑤ 反例守着"),
        repro="python scripts/gate_g27_selftest.py"),
    "NF89-EQUIV-IDEMPOTENT": dict(
        claim=("HR-89 要求 result_42/43 的 equivalent_closed 带 basis+cmd 且幂等。"
               "本轮跑 backfill_equiv_42_43 --check 复核 10/6 与重算一致"),
        evidence=("--check exit=0：[OK] 幂等 两轮 10/6；r42 closed 不含 REG-KEEP42/BOARD42/MC-C3；"
                  "r43 closed 无 REG/MC 条"),
        repro="python scripts/backfill_equiv_42_43.py --check"),
}

new_open = {
    "P04-PROBE-DRIFT": dict(
        claim=("P04：result_57.probe.red 与 probe_report_57 红集合不一致。"
               "属收尾时序——result 写在探针终态之前。按「产物齐→终跑→推进→复跑」"
               "顺序在闸门段收口"),
        escalate="L1"),
    "PROBE-P24-G28-SELFREF": dict(
        claim=("P24③：有写入必有更晚 regate。r56 遗留的工具自指——regate 由 "
               "close_round_postwrite 在闸门之后追加，判 G28 时它尚不存在。"
               "收尾按「终跑闸门→推进→复跑写 regate」走一遍，不为了变绿去抹掉 regate"),
        escalate="L1"),
    "LOST-144-OLDER": dict(
        claim=("175 条失联里 gap>10 轮的 144 条未自动复活：多为别名/包线拆件"
               "（HR-78-NF78 与 NF78-HR-78 同一件事、PKG-SHA3-2..4 是一个包线）。"
               "已出报告 state/loop/lost_recovery_57.json 逐条列 gap 与末态，"
               "需人确认哪些是被更名接管、哪些是真丢。盲目复活会挤掉真活"),
        escalate="L2"),
    "VOL-LAYER-ENABLE": dict(
        claim=("vol_layer 已显式 enabled:false。开启需老板定 target_vol＝20% 还是 15%"
               "（配置原文：20% 与样本中位实现波动 18.6% 接近，2926/5240 天封顶为 1.0，"
               "上层多数时间不介入；选 15% 会更常介入）。实测 20% 下最新一日 vol_exp=0.9771，"
               "敞口约 −2.3%。属裁定位，不擅自开"),
        escalate="L2"),
    "NF56-HR-56-UNREACHABLE": dict(
        claim=("HR-56 要「日更九步连续 3 个交易日 9/9」。结构上不可达：flow/ingest 是实时采集步，"
               "SkipStep 写死只服务当日，任何补跑的历史日最多 7/9；而当日盘中源侧未发布 → 6/9。"
               "实测连续达标 0 天。12-01/12-02 曾 9/9（当天真跑），12-03 当天没跑管線→7/9 永久。"
               "要达成只能连续三个交易日收盘后真跑，本时间盒（12:00-13:45）做不到"),
        escalate="L2"),
}

issues = []
for x in old["issues"]:
    i = x["id"]
    if i in closed_now:
        x.update(closed_now[i])
        x["status"] = "closed_by_dev"
        x["closed_at"] = NOW
    issues.append(x)
have = {x["id"] for x in issues}
for i, meta in closed_now.items():
    if i in have:
        continue
    issues.append({"id": i, "severity": "blocker" if i in
                   ("RUN-TRACE-UNWIRED", "BASELINE-399-FAKE", "LOST-DETECT-FIX") else "major",
                   "area": "本轮交付", "escalate": "L1", "status": "closed_by_dev",
                   "closed_at": NOW, **meta})
for i, meta in new_open.items():
    if i in have:
        continue
    issues.append({"id": i, "severity": "major", "area": "本轮新发现",
                   "status": "open", "escalate": meta.get("escalate", "L1"),
                   "claim": meta["claim"]})

doc = {"round": 57, "generated_at": NOW, "updated_at": NOW, "issues": issues}
(SD / "issues_57.json").write_text(json.dumps(doc, ensure_ascii=False, indent=1),
                                   encoding="utf-8")
import collections
print("issues_57 共", len(issues), collections.Counter(x["status"] for x in issues))
print("closed_by_dev:", [x["id"] for x in issues if x["status"] == "closed_by_dev"])
print("open:", len([x for x in issues if x["status"] == "open"]))
