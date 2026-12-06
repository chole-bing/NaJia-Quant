# -*- coding: utf-8 -*-
"""r59 自查闭环 · 独立复核清单（G11 决策5=B：授权另一路 AI 复跑）。

用法（在 quant/ 下）：
    .venv/Scripts/python.exe scripts/verify_r59_checklist.py            # 全跑
    .venv/Scripts/python.exe scripts/verify_r59_checklist.py --only P08 # 只跑一条

设计原则：
- 每条都是**字面可重跑**的命令，退出码即判据（宪法第 6 条：PASS 只认退出码）。
- 依赖服务（8877/8990/8991）不自动拉起；缺服务即如实记 SKIP + 原因，不伪绿。
- 结果落 state/loop/recheck_r59_review.json，供复核方对照填写。
"""
import argparse
import json
import subprocess
import sys
import time
from datetime import datetime
from pathlib import Path

Q = Path(__file__).resolve().parents[1]
PY = ".venv/Scripts/python.exe"

ITEMS = [
    ("PROBE-P08", "12-04 日更补齐，f_daily 新鲜度探针转绿",
     f"{PY} scripts/probes/p08_f_daily_freshness.py"),
    ("PROBE-P10", "裁定册诚实性：applied 必须有证据，否则不许标真",
     f"{PY} scripts/probes/p10_ruling_honesty.py"),
    ("PROBE-P26", "裁定 applied_scope 与证据等级一致（decision_only 不许冒 implemented）",
     f"{PY} scripts/probes/p26_ruling_scope_truth.py"),
    ("PROBE-P27", "看板页面数字活取（非硬编码）",
     f"{PY} scripts/probes/p27_page_numbers_live.py"),
    ("PROBE-P32", "看板启动器可用（上游 8990 + 代理 8991）",
     f"{PY} scripts/probes/p32_board_launcher.py"),
    ("TU-调优前置体检", "调优前置体检可跑通",
     f"{PY} scripts/tu_precheck.py"),
    ("FIX-R57-TU-PKG-SHA", "策略包指纹去重后 distinct_config_sha > 1（非同一份复制 20 遍）",
     f"{PY} -c \"import json,glob;f=sorted(glob.glob('state/loop/tu_preflight_*.json'))[-1];"
     "d=json.load(open(f,encoding='utf-8-sig'));v=d.get('distinct_config_sha') or 0;"
     "print('file',f,'distinct_config_sha',v,'distinct_strategy_type',d.get('distinct_strategy_type'));"
     "assert v>1\""),
    ("PT-运行追踪最小闭环", "运行追踪账本无断链",
     f"{PY} scripts/check_run_trace.py"),
    ("FIX-R57-PT-TRACE-E2E", "追踪端到端：HTTP 回读 recorded=true 且 steps>=9",
     f"{PY} -c \"import urllib.request,json;d=json.loads(urllib.request.urlopen("
     "'http://127.0.0.1:8877/api/trace?run_id=RUN-20261204-192553',timeout=15).read().decode());"
     "x=d.get('data') or {};n=len(x.get('steps') or []);print('recorded',x.get('recorded'),'steps',n);"
     "assert x.get('recorded') is True and n>=9\""),
    ("FIX-R56-P11-F-DRY-HIST", "F 因子 dry-run 到期口径无回退",
     f"{PY} scripts/probes/p11_f_dry_expiry.py"),
    ("FIX-R57-G28-REGATE-OVERWRITE", "regate 不覆盖历史（可重跑幂等）",
     f"{PY} scripts/selftest_regate.py"),
    ("FIX-R58-FACTOR-SERIES-500", "因子序列接口不 500（8 例自检）",
     f"{PY} scripts/selftest_factor_series.py"),
    ("FIX-R58-ACTIONS-DRIFT", "动作清单与实现无漂移",
     f"{PY} scripts/check_actions.py"),
    ("R56-HR107-112-CONTRA", "风控 λ 四档 + 可调参数端到端一致",
     f"{PY} -c \"import json;d=json.load(open('d/gate/exposure_throttle.json',encoding='utf-8-sig'));"
     "lv=[l.get('lambda') for l in d.get('levels',[])];print('lambda',lv);assert lv[:4]==[1.0,0.85,0.65,0.5]\""
     f" && {PY} scripts/selftest_tunable_e2e.py"),
    ("HR120-HR-120", "方法论库可增删（yaml 上墙）+ 自由文本出未验证骨架",
     f"{PY} -c \"import urllib.request,json;d=json.loads(urllib.request.urlopen("
     "'http://127.0.0.1:8877/api/c/methods',timeout=10).read().decode());"
     "c=d['data']['count'];print('methods',c);assert c>=7\""),
    ("R58-EVIDENCE-MISMATCH-5", "裁定册审计零违规（时间序/证据/status 三态）",
     f"{PY} scripts/audit_human_rulings.py --check"),
]


def run_one(cmd: str, timeout: int = 300):
    """统一走 bash：Windows 的 cmd.exe 不认 `.venv/Scripts/python.exe` 正斜杠路径，
    会把命令当"不是内部或外部命令"直接 exit 1（r59 自踩一次，记在此处防复发）。"""
    t0 = time.time()
    cp = subprocess.run(["bash", "-c", cmd], cwd=str(Q), capture_output=True,
                        text=True, encoding="utf-8", errors="replace", timeout=timeout)
    lines = ((cp.stdout or "") + ("\n" + cp.stderr if cp.stderr else "")).strip().splitlines()
    tail = lines[-3:] if lines else ["(无输出)"]
    return cp.returncode, round(time.time() - t0, 1), " | ".join(tail)[-300:]


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--only", help="只跑 id 含该子串的条目")
    args = ap.parse_args()

    items = [i for i in ITEMS if not args.only or args.only.lower() in i[0].lower()]
    rows, bad, skipped = [], 0, 0
    for iid, claim, cmd in items:
        try:
            code, sec, tail = run_one(cmd)
        except subprocess.TimeoutExpired:
            code, sec, tail = 124, 0, "TIMEOUT"
        ok = code == 0
        if code == 127 or "No such file" in tail:
            skipped += 1
            verdict = "SKIP"
        else:
            verdict = "PASS" if ok else "FAIL"
            if not ok:
                bad += 1
        rows.append({"id": iid, "claim": claim, "cmd": cmd, "exit": code,
                     "sec": sec, "verdict": verdict, "tail": tail})
        print(f"[{verdict}] {iid:<28} exit={code:<4} {sec:>6.1f}s  {tail[:120]}")

    doc = {
        "round": 59, "generated_at": datetime.now().astimezone().isoformat(timespec="seconds"),
        "by": "main-agent (自查，供独立复核方复跑)",
        "gate": "G11 独立复核",
        "total": len(rows), "pass": sum(1 for r in rows if r["verdict"] == "PASS"),
        "fail": bad, "skip": skipped,
        "note": "退出码即判据；FAIL 条目不删，原样留给复核方",
        "items": rows,
    }
    out = Q / "state" / "loop" / "recheck_r59_review.json"
    out.write_text(json.dumps(doc, ensure_ascii=False, indent=1), encoding="utf-8")
    print(f"\n合计 {doc['total']} 条：PASS {doc['pass']} / FAIL {doc['fail']} / SKIP {doc['skip']}")
    print(f"明细 → {out}")
    return 0 if bad == 0 else 1


if __name__ == "__main__":
    sys.exit(main())
