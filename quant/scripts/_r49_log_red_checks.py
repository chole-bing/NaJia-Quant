# -*- coding: utf-8 -*-
"""把「统一检查入口」立为交付，并把分诊发现的四条红如实立成 issues。

为什么必须立 issue 而不是只写在 EXEMPT 里
----------------------------------------
我在 run_checks.py 的 EXEMPT 里写了「已立 issue R49-08/09/10/11」。
如果这些 issue 不存在，那就是**指向不存在问题单的引用** ——
比不写更糟：它看起来有出处，实际是空的。这正是本轮在修的「假归宿」那一类病。
所以这里现场把这四条真跑一遍、把真实输出写进 issues。
"""
import io
import json
import subprocess
import sys
from pathlib import Path

QUANT = Path(__file__).resolve().parent.parent
SD = QUANT / "state" / "loop"
PY = str(QUANT / ".venv" / "Scripts" / "python.exe")

EV = SD / "evidence_49.json"
ISS = SD / "issues_49.json"
RC = SD / "recheck_49.json"

REDS = [
    ("R49-08", "scripts/check_denominators.py", "major", "d/ (分母口径)",
     "分母口径检查为红：统计口径与实际样本分母不一致（该检查此前从未被批量跑过）"),
    ("R49-09", "scripts/check_m1_acceptance.py", "major", "accept/ (M1 验收)",
     "M1 验收检查为红（同时它会写 state/gate_report.json，属有副作用的检查）"),
    ("R49-10", "scripts/check_rulings_freshness.py", "major", "state/loop (裁定新鲜度)",
     "裁定账本与事实脱节：台账声称的状态与真源不一致"),
    ("R49-11", "scripts/check_lineage_anchors.py", "major", "state/params_lineage.json (参数血缘)",
     "23 条参数血缘锚点失效：config.yaml 行号漂移后锚点指不到原键，需重跑 build_params_lineage.py 重建"),
]


def run(script):
    import shlex
    # 注意：script 可能是 "scripts/run_checks.py --orphans"。
    # 直接 [PY, script] 会把整个字符串当成文件名 → 退 2（这不是产品的红，是我调用写错）。
    p = subprocess.run([PY] + shlex.split(script), cwd=str(QUANT), capture_output=True, text=True,
                       encoding="utf-8", errors="replace")
    out = ((p.stdout or "") + (p.stderr or "")).strip().splitlines()
    return p.returncode, "\n".join(out[-3:])


def main():
    ev = json.load(io.open(EV, encoding="utf-8"))
    iss = json.load(io.open(ISS, encoding="utf-8"))
    rc = json.load(io.open(RC, encoding="utf-8"))

    # ── 1. 统一检查入口立为交付 ────────────────────────────────────────
    if True:  # 每次重采都刷新，避免证据里留旧的 exit 码
        code_all, out_all = run("scripts/run_checks.py")
        code_orp, out_orp = run("scripts/run_checks.py --orphans")
        code_st, out_st = run("scripts/run_checks.py --selftest")
        ev["items"]["CHECK-RUNNER"] = {
            "what": "把 scripts/ 下 17 条静态机检接到一个统一入口（checks/manifest.json + "
                    "scripts/run_checks.py），并加「孤儿审计」自动找出没接线的检查",
            "why": "scripts/ 下已有 30 多个 check_*.py，但没有任何地方成批跑它们——写的时侯有人管，"
                   "写完之后没人跑。r49 这轮新加的两个机检（文档一致性、trace 非法值反例）如果不接线，"
                   "下次配置变更就会静默过期，和本轮修掉的「反例写死 0.36 静默过期」是同一类病。"
                   "元规则 47 已经把这条点名了：模块存在 ≠ 已接线。",
            "positive": {"cmd": ".venv\\Scripts\\python.exe scripts/run_checks.py",
                         "exit": code_all, "out": out_all},
            "counterexample": {
                "cmd": ".venv\\Scripts\\python.exe scripts/run_checks.py --orphans",
                "exit": code_orp, "out": out_orp,
                "note": "孤儿审计是这条交付的证伪器：第一次跑就抓出 16 条没人跑的检查。"
                        "它自己不绿，说明清单漏登记；现在我把它修到 0 条，"
                        "但机制留着——以后新写一个 check_*.py 忘了接线，它立刻会红。",
            },
            "orphan_history": "上线首跑 --orphans 实测：16 条未接线（/tmp 记录），"
                              "分诊后 10 条直接接线、4 条因当前为红转 issues、2 条需参数或超时写豁免理由",
            "findings": "分诊 16 条孤儿时发现 4 条**当前就是红的**（denominators / m1_acceptance / "
                        "rulings_freshness / lineage_anchors）。它们从来没被跑过，所以红着也没人知道。"
                        "四条已如实立成 issues R49-08~11，没有塞进日常清单假装绿。",
            "artifact": ["quant/checks/manifest.json", "quant/scripts/run_checks.py",
                         "quant/scripts/_r49_triage_checks.py"],
        }
        _c = [x for x in ev["header"]["closed"] if x != "CHECK-RUNNER"] + ["CHECK-RUNNER"]
        ev["header"]["closed"] = _c
        json.dump(ev, io.open(EV, "w", encoding="utf-8", newline="\n"),
                  ensure_ascii=False, indent=1)
        print("[OK] evidence 补 CHECK-RUNNER（run_checks exit=%d / orphans exit=%d）"
              % (code_all, code_orp))

    # ── 2. 四条红立成 issues（真跑，输出照抄）──────────────────────────
    have = {str(x.get("id")) for x in iss["issues"]}
    added = []
    for iid, script, sev, area, claim in REDS:
        code, out = run(script)
        if iid in have:
            continue
        iss["issues"].append({
            "id": iid, "severity": sev, "area": area, "claim": claim,
            "evidence": out,
            "criterion": "元规则 47（模块存在 ≠ 已接线）+ 三态退出码契约",
            "repro": ".venv\\Scripts\\python.exe " + script,
            "expected": "exit=0",
            "observed": "exit=%d" % code,
            "fix_hint": ("重跑 scripts/build_params_lineage.py 重建锚点后复查"
                         if "lineage" in script else "见脚本自身 FAIL 明细"),
            "ask": "无岔路口：先修到绿，再决定要不要接进日常清单",
            "escalate": "L1", "escalate_why": "",
            "queue_item": "T4", "status": "open",
        })
        added.append((iid, code))

    # 补进 recheck，判 still_open（如实：本轮没修）
    rhave = {str(x.get("id")) for x in rc["items"]}
    for iid, code in added:
        if iid in rhave:
            continue
        rc["items"].append({
            "id": iid, "verdict": "still_open",
            "rerun": {"cmd": "见 issues_49 对应条目 repro", "exit": code,
                      "out_head": "见 issues_49 observed"},
            "counterexample_ran": False, "counterexample_red": None,
            "artifact_exists": True, "half_step": False,
            "by": "driver（分诊时新发现）", "independent": False,
            "independence_note": "本轮只登记不修，如实判 still_open",
            "note": "r49 批量跑检查时暴露出来，此前从未被跑过因此无人知晓",
        })

    iss["new_findings_count"] = len(iss["issues"])
    json.dump(iss, io.open(ISS, "w", encoding="utf-8", newline="\n"),
              ensure_ascii=False, indent=1)
    json.dump(rc, io.open(RC, "w", encoding="utf-8", newline="\n"),
              ensure_ascii=False, indent=1)

    # 熔断计数
    st_p = SD / "loop_state.json"
    st = json.load(io.open(st_p, encoding="utf-8"))
    co = st.get("consecutive_open") if isinstance(st.get("consecutive_open"), dict) else {}
    for iid, _c in added:
        co[iid] = int(co.get(iid) or 0) + 1
    st["consecutive_open"] = co
    json.dump(st, io.open(st_p, "w", encoding="utf-8", newline="\n"),
              ensure_ascii=False, indent=1)

    print("[OK] 立 issue %d 条：%s" % (len(added),
                                       ", ".join("%s(exit=%d)" % a for a in added)))
    print("[OK] issues 现 %d 条 / recheck 现 %d 条" % (len(iss["issues"]), len(rc["items"])))
    print("RESULT: PASS")
    return 0


if __name__ == "__main__":
    sys.exit(main())
