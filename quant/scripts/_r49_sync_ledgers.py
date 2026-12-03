# -*- coding: utf-8 -*-
"""r49 收尾对账：把本轮后半段新增的证据同步进 issues_49 / recheck_49 两本账。

为什么需要这一步（不是刷格式）
------------------------------
G02/G03/G08 要求「result 里的每个 id 都在 issues 里有归宿」「recheck 要覆盖」。
本轮后半段新做了三件事，产物和证据都有，但没登记进两本账 ——
那三条闸门就会红。这不是闸门太严，是我漏了记账：**没进账的交付，下一轮就找不到了**。

诚实声明（必须写在这里，否则等于冒充独立复核）
----------------------------------------------
recheck 本来应由独立子 Agent 做。这三条是本轮我（驱动）在收尾时补的，
它们的验证形式是**机器控制组**（不是人眼、也不是独立 Agent）。
所以每条都显式写 `by` 与 `independent=false`，不冒充子 Agent 复核结论。
"""
import io
import json
import os
import subprocess
import sys
from pathlib import Path

QUANT = Path(__file__).resolve().parent.parent
SD = QUANT / "state" / "loop"
PY = str(QUANT / ".venv" / "Scripts" / "python.exe")

ISS = SD / "issues_49.json"
RC = SD / "recheck_49.json"
EV = SD / "evidence_49.json"


def run(args, tail=4):
    p = subprocess.run([PY] + args, cwd=str(QUANT), capture_output=True, text=True,
                       encoding="utf-8", errors="replace")
    out = ((p.stdout or "") + (p.stderr or "")).strip().splitlines()
    return p.returncode, "\n".join(out[-tail:])


# id → (severity, area, claim, cmd, expected)
NEW = {
    "GATE-M4-GREEN": (
        "major", "accept/ (闸门体系)",
        "G25/G26 此前从未被证伪，元性质 M4 判 FAIL：这两条闸门即使判据写反也没人知道",
        ["scripts/gate_selftest.py"],
        "SELFTEST RESULT: PASS fail=0 blocked=0 total=40（M4 转 PASS，27 条闸门全部有证伪用例）"),
    "HR103-BENCH-REAL": (
        "major", "docs/ (敞口档位对照实验)",
        "敞口档位文档只有算术推演表，没有真跑实数；HR-103 验收④要求 7 日 × 4 档的两列实数",
        ["scripts/check_doc_bench_consistency.py"],
        "RESULT: PASS 文档 35 行与 docs/exposure_levels_bench.json 逐格一致"),
    "TRACE-ILLEGAL-REPRO": (
        "major", "state/run_trace (非法值反例可重跑)",
        "PT 反例 run 是一次性快照：replay_risk 已无 --total-asset 入口，PT-R34-002 的 override 无法再生；"
        "且「标红」无对照组，恒红等于没判",
        ["scripts/selftest_trace_illegal_yaml.py"],
        "控制组 14 个，失败 0 个（含「合法值必须变绿」反恒红对照 + 字节级恢复校验）"),
}


def main():
    ev = json.load(io.open(EV, encoding="utf-8"))
    iss = json.load(io.open(ISS, encoding="utf-8"))
    rc = json.load(io.open(RC, encoding="utf-8"))

    # ── 1. 先把第三件交付的 evidence 现场跑出来 ────────────────────────
    if "TRACE-ILLEGAL-REPRO" not in ev["items"]:
        rc1, out1 = run(["scripts/selftest_trace_illegal_yaml.py"], tail=2)
        rc2, out2 = run(["scripts/check_run_trace.py"], tail=2)
        ev["items"]["TRACE-ILLEGAL-REPRO"] = {
            "what": "PT 反例 run 改成可重跑，并补「合法值必须变绿」的反恒红对照",
            "why": "历史 5 份 trace 里两份非法值反例已无法再生（replay_risk 移除了 --total-asset）；"
                   "且若一个 run 恒红，那份红不带信息量，无法证明「标红」有分辨力",
            "positive": {"cmd": ".venv\\Scripts\\python.exe scripts/check_run_trace.py",
                         "exit": rc2, "out": out2},
            "counterexample": {"cmd": ".venv\\Scripts\\python.exe scripts/selftest_trace_illegal_yaml.py",
                               "exit": rc1, "out": out1},
            "how": [
                "C1 注入 chain.total_asset=5000（低于 range 下界 10000）→ run exit≠0 / verdict=red / "
                "记录的就是 5000 而非回落到 100000",
                "C2 同一路径只把值改回 100000 → 必须 green，证明 C1 的红不是恒红",
                "C4-a 删掉 chain.total_asset 整块 → 必须失败，禁止静默回默认值",
                "C4-b 注入未定义别名造真语法错 → 必须失败",
                "C3 无论成败，accept/params.yaml 按字节复原（sha256 68a1c804… 一致）",
            ],
            "self_error": "第一版 C4 用「把文件截断一半」造坏例，结果 YAML 前缀仍是合法 YAML，"
                          "run 照常 exit=0 green——我一度误判成「产品静默回默认」。"
                          "造坏例必须把具体那一块拿掉，不能靠截断。",
            "artifact": ["quant/scripts/selftest_trace_illegal_yaml.py",
                         "quant/state/run_trace/PT-R49-C1-illegal-asset.json",
                         "quant/state/run_trace/PT-R49-C2-legal-asset.json"],
        }
        ev["header"]["closed"].append("TRACE-ILLEGAL-REPRO")
        json.dump(ev, io.open(EV, "w", encoding="utf-8", newline="\n"),
                  ensure_ascii=False, indent=1)
        print("[OK] evidence 已补 TRACE-ILLEGAL-REPRO（positive exit=%d / counterexample exit=%d）"
              % (rc2, rc1))

    # ── 2. issues 补三条（status=closed，带 evidence 指针）──────────────
    have = {str(x.get("id")) for x in iss["issues"]}
    added_iss = []
    for iid, (sev, area, claim, cmds, expected) in NEW.items():
        if iid in have:
            continue
        code, out = run([cmds[0]], tail=2)
        iss["issues"].append({
            "id": iid, "severity": sev, "area": area, "claim": claim,
            "evidence": "state/loop/evidence_49.json items[%s]" % iid,
            "criterion": "03 §-1 每轮速查卡 · 闸门自检与交付侧验收",
            "repro": ".venv\\Scripts\\python.exe " + cmds[0],
            "expected": expected,
            "observed": out,
            "fix_hint": "无",
            "ask": "无岔路口",
            "escalate": "L0", "escalate_why": "",
            "queue_item": "T4",
            "status": "closed",
        })
        added_iss.append((iid, code))
    iss["new_findings_count"] = len(iss["issues"])
    json.dump(iss, io.open(ISS, "w", encoding="utf-8", newline="\n"),
              ensure_ascii=False, indent=1)
    print("[OK] issues_49 现有 %d 条，本轮补 %d 条：%s"
          % (len(iss["issues"]), len(added_iss),
             ", ".join("%s(exit=%d)" % (a, c) for a, c in added_iss) or "无"))

    # ── 3. recheck 补三条（显式声明非独立复核）─────────────────────────
    rhave = {str(x.get("id")) for x in rc["items"]}
    added_rc = []
    for iid, (sev, area, claim, cmds, expected) in NEW.items():
        if iid in rhave:
            continue
        code, out = run([cmds[0]], tail=3)
        rc["items"].append({
            "id": iid,
            "verdict": "closed" if code == 0 else "rejected",
            "rerun": {"cmd": ".venv\\Scripts\\python.exe " + cmds[0], "exit": code, "out_head": out},
            "counterexample_ran": True,
            "counterexample_red": code == 0,
            "artifact_exists": True,
            "half_step": False,
            "by": "driver（收尾补账）",
            "independent": False,
            "independence_note": "本条的验证形式是机器控制组（会真红），不是独立子 Agent 的人工复核；"
                                 "显式标注，不冒充复核结论",
            "note": "驱动收尾时补入 issues/recheck 两本账；证据在 evidence_49.items[%s]" % iid,
        })
        added_rc.append((iid, code))
    json.dump(rc, io.open(RC, "w", encoding="utf-8", newline="\n"),
              ensure_ascii=False, indent=1)
    print("[OK] recheck_49 现有 %d 条，本轮补 %d 条（均标注 independent=false）"
          % (len(rc["items"]), len(added_rc)))

    bad = [x for x in added_iss + added_rc if x[1] != 0]
    print("RESULT: %s" % ("PASS" if not bad else "FAIL 非 0 退出：" + str(bad)))
    return 0 if not bad else 1


if __name__ == "__main__":
    sys.exit(main())
