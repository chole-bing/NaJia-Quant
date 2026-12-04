# -*- coding: utf-8 -*-
"""r57c · 三处台账订正：①自我纠正 SHOT-BROKEN ②补 PT 截图证据 ③登记步骤级参数为空。"""
import io
import json
from datetime import datetime, timedelta, timezone
from pathlib import Path

SD = Path(__file__).resolve().parent.parent / "state/loop"
TZ = timezone(timedelta(hours=8))
NOW = datetime.now(TZ).isoformat(timespec="seconds")

REPRO_SHOT = ('.venv/Scripts/python.exe -c "import sys;from pathlib import Path;'
              "sys.path.insert(0,'scripts');import verify_board as vb;"
              "print(vb.shot(vb.find_edge(),8877,'/trace',Path('docs/shots/x.png').resolve()))\"")
REPRO_STEP = ('.venv/Scripts/python.exe -c "import json,io;'
              'd=json.load(io.open(\'state/run_trace/RUN-20261204-121039.json\',encoding=\'utf-8-sig\'));'
              "print([len(s.get('params') or []) for s in d['steps']])\"")

NEW = dict(
    id="R57-TRACE-STEP-PARAMS-EMPTY", severity="major",
    area="运行追踪 · 步骤级参数归属",
    claim=("看板「运行步骤」表的「用到的参数」列，在真实 pipeline run（RUN-20261204-121039）的 9 步里"
           "**全是**「本次运行未记录该步参数明细」；而手工样本 run（PT-R49-C2-legal-asset）5 步都填了。"
           "即「某参数被哪一步用走」这半个需求目前只靠参数表的调用点(file:line)兜着，步骤级归属没有数据。"),
    evidence=("截图 docs/shots/r57_trace_pipeline_run.png：9 行步骤的「用到的参数」列全为未记录；"
              "对照 docs/shots/r57_trace.png：PT-R49-C2 的 5 步均列出 chain.max_total_pos 等。"
              "check_run_trace.py 只验 steps 数量与 callsite 可解析，不验 steps[].params 非空，"
              "所以 8/8 PASS 没抓到。"),
    criterion=("真实 run 的 steps[].params 非空（至少每个调用点声明它读了哪些路径），"
               "否则「被谁用走」只有文件行号没有步骤"),
    repro=REPRO_STEP,
    status="open", escalate="L1", round=57,
    status_note="r57c 看截图时发现：截图验收的价值正在这里 —— check_run_trace 全绿但页面 9 行「未记录」",
)


def main() -> int:
    p = SD / "issues_57.json"
    d = json.load(io.open(p, encoding="utf-8-sig"))
    items = {x["id"]: x for x in d["issues"]}

    s = items.get("R57-SHOT-BROKEN")
    if s:
        s["claim"] = ("【自我纠正】截图通路没坏 —— 12:32 换成**绝对路径**重跑 verify_board.shot() 成功"
                      "（173 KB / 198 KB 两张）。12:26 那次失败是调用方传了相对路径 "
                      "docs/shots/xxx.png：Edge 的 cwd 不是 quant/，相对路径被解析到别处。"
                      "原判「本机拍不出图」是错的，已改判。")
        s["severity"] = "minor"
        s["status_note"] = "r57c 自我纠正：失败在调用方（相对路径），不在截图通路"
        s["evidence"] = ("docs/shots/r57_trace.png（173,335 B）与 docs/shots/r57_trace_pipeline_run.png"
                         "（197,940 B）均已生成；图上可见 run_id 下拉、9 步步骤表、"
                         "生效参数表（path / 本次取值 / yaml默认 / 来源 / 调用点）。")
        s["criterion"] = "用绝对路径调用 shot() 必须出图且 >1000 B"
        s["repro"] = REPRO_SHOT

    t = items.get("R57-PT-TRACE-E2E")
    if t:
        t["evidence"] = (t["evidence"] + " ｜r57c 补：docs/shots/r57_trace_pipeline_run.png 显示 "
                         "run_id=RUN-20261204-121039、标红、9 步（probe/flow/ingest/events/breadth/"
                         "factors/config/chain/accept，调用点 d/pipeline.py:131…267）、生效参数 57 条带调用点"
                         "（如 anomaly.cusum_h=4 → d/config.yaml:301）。")

    if NEW["id"] not in items:
        d["issues"].append(NEW)
        print("[+] %s" % NEW["id"])
    d["updated_at"] = NOW
    p.write_text(json.dumps(d, ensure_ascii=False, indent=1), encoding="utf-8")
    print("[OK] issues_57 现 %d 条" % len(d["issues"]))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
