# -*- coding: utf-8 -*-
"""R53 证据收集：把本轮每条交付的可复现命令与真实输出落盘（不接受「我记得跑过」）。

产物：state/loop/evidence_r53.json
每条 = {cmd, exit_code, stdout_tail}；命令原样保存，任何人可重跑。
"""
from __future__ import annotations

import json
import shutil
import subprocess
import sys
from datetime import datetime
from pathlib import Path

QUANT = Path(__file__).resolve().parents[1]
PY = '"{0}"'.format(QUANT / ".venv" / "Scripts" / "python.exe")
SD = QUANT / "state" / "loop"


def run(cmd: str, key: str, note: str = "", tail: int = 900) -> dict:
    print("[RUN]", key)
    cp = subprocess.run(cmd, cwd=str(QUANT), shell=True, capture_output=True,
                        text=True, encoding="utf-8", errors="replace")
    out = (cp.stdout or "") + (("\n[stderr]\n" + cp.stderr) if cp.stderr else "")
    return {"key": key, "note": note, "cmd": cmd, "exit_code": cp.returncode,
            "stdout_tail": out[-tail:]}


def main() -> int:
    doc: dict = {"round": 53,
                 "collected_at": datetime.now().astimezone().isoformat(timespec="seconds")}

    doc["tests"] = run("{0} scripts/test_round53.py".format(PY), "tests",
                       "五组 23 条控制组（A 因子 / B 区间 / C 敞口 / D 追踪 / E 可点性）")
    doc["actions13"] = run("{0} scripts/check_actions.py".format(PY), "actions13",
                           "HR-72：13 动作逐个 dry-run")
    doc["expand_pool"] = run("{0} -m c.expand_pool --from 17 --to 20 --dry-run".format(PY),
                             "expand_pool",
                             "M-C：17..20 池内轮动（dry-run 校验，真包已出在 c/packages）")
    doc["param_docs"] = run("{0} scripts/gen_params_doc.py --check".format(PY), "param_docs",
                            "PARAMS：outputs 自动派生后产物与真源一致")
    doc["equiv_backfill"] = run("{0} scripts/backfill_equiv_42_43.py --check".format(PY),
                                "equiv_backfill", "NF89：r42/r43 等效数与重算一致")
    doc["probe_p03"] = run("{0} scripts/probes/p03_strategy_diversity.py".format(PY),
                           "probe_p03", "P03：24 包 → 3 套策略")
    doc["probe_p19"] = run("{0} scripts/probes/p19_interval_params.py".format(PY),
                           "probe_p19", "P19：区间参数真生效")
    doc["probe_p06"] = run("{0} scripts/probes/p06_pipeline_state_integrity.py".format(PY),
                           "probe_p06", "P06：历史缺口/当前连续双数")
    # 第 53 轮新增（元规则 35：人工发现的 bug 当轮固化成探针）
    doc["probe_p20"] = run("{0} scripts/probes/p20_title_brand_dup.py".format(PY),
                           "probe_p20",
                           "P20（新）：HR-67 标题品牌名重复——9 个页面 title 仍带品牌后缀")
    doc["probe_p21"] = run("{0} scripts/probes/p21_exposure_ladder.py".format(PY),
                           "probe_p21",
                           "P21（新）：敞口档位退化档——reject 声明 5 档实际只 3 档")
    doc["probe_p22"] = run("{0} scripts/probes/p22_overview_staleness.py".format(PY),
                           "probe_p22",
                           "P22（新）：落后天数必须按最差块报——整体 1 天 vs 最差 7 天")
    doc["theme_contrast"] = run("{0} scripts/check_theme_contrast.py --all".format(PY),
                                "theme_contrast", "HR-67：5 套主题对比度 40 项全达标")
    doc["overview_blocks"] = run("{0} scripts/check_overview_blocks.py".format(PY),
                                 "overview_blocks", "HR-68：总览七块 7/7 有源")
    doc["overview_blocks_ctl"] = run("{0} scripts/check_overview_blocks.py --selftest".format(PY),
                                     "overview_blocks_ctl",
                                     "HR-68 反例：改数据源名 → 该块 missing 并指名")
    doc["run_trace"] = run("{0} scripts/check_run_trace.py".format(PY), "run_trace",
                           "PT-运行追踪最小闭环：7 份 trace + 非法值反例")
    doc["trace_focus"] = run("{0} scripts/selftest_trace_focus.py".format(PY), "trace_focus",
                             "PT：参数反查「被哪步用走」控制组 3 条")
    doc["backlog_sync"] = run("{0} scripts/sync_backlog.py --check".format(PY), "backlog_sync",
                              "G30：看板两账一致（认领 2 + 回执 2）")
    doc["dom_baseline"] = run("{0} scripts/dom_baseline.py --round 53".format(PY), "dom_baseline",
                                "L4 补洞：10 页 DOM 锚点回归（id/sha 硬判，节点数只报不判）")
    doc["sync_repair"] = run("{0} scripts/sync_backlog.py --repair".format(PY), "sync_repair",
                             "R50-08：两账自动修复入口（无缺时可修则 exit=0）")
    doc["probe_p24"] = run("{0} scripts/probes/p24_g28_bookkeeping.py --round 53".format(PY),
                           "probe_p24",
                           "P24（新）：G28 的账有轮次无关工具维护，通过时刻锚在本轮窗口")
    doc["gate_g28"] = run("{0} scripts/close_round_postwrite.py --round 53 --regate".format(PY),
                          "gate_g28",
                          "G28：复跑闸门并写 regate（工具轮次无关；先红后绿两条都在 gate_53.json）")

    # 红绿控制组：P19 必须能红（模拟「收下参数但不理」的旧行为）
    try:
        ctl = subprocess.run(
            [str(QUANT / ".venv" / "Scripts" / "python.exe"), "-c",
             "import sys,importlib.util;sys.path.insert(0,'ui');sys.path.insert(0,'.');"
             "from api import live_adapters as L;o=L.adapt_e_report;"
             "L.adapt_e_report=lambda p=None:o({});"
             "s=importlib.util.spec_from_file_location('p19','scripts/probes/p19_interval_params.py');"
             "m=importlib.util.module_from_spec(s);s.loader.exec_module(m);"
             "sys.exit(m.main())"],
            cwd=str(QUANT), capture_output=True, text=True, encoding="utf-8",
            errors="replace")
        doc["p19_control"] = {"key": "p19_control",
                              "note": "P19 红色控制组：把适配器换成「忽略参数」→ 必须 exit 1",
                              "exit_code": ctl.returncode,
                              "stdout_tail": (ctl.stdout or "")[-500:]}
    except Exception as e:                                     # noqa: BLE001
        doc["p19_control"] = {"key": "p19_control", "error": str(e)}

    (SD / "evidence_r53.json").write_text(json.dumps(doc, ensure_ascii=False, indent=1),
                                          encoding="utf-8")
    for k, v in doc.items():
        if isinstance(v, dict) and "exit_code" in v:
            print("{0:16s} exit={1}".format(k, v["exit_code"]))
    print("written", SD / "evidence_r53.json")
    return 0


if __name__ == "__main__":
    sys.exit(main())
