# -*- coding: utf-8 -*-
"""r49：把本轮后半段新增的两件交付登记进 evidence_49.json。

原则：evidence 里的 cmd/exit/out 一律由本脚本**现场真跑捕获**，不许手抄。
      手抄一旦抄错，复核子 Agent 就会拿到假证据（r49 已踩过：两条 cmd 引号写坏，
      实为 exit=1 的 SyntaxError）。
"""
import io
import json
import os
import subprocess
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
EV = os.path.join(ROOT, "state", "loop", "evidence_49.json")
PY = os.path.join(ROOT, ".venv", "Scripts", "python.exe")


def run(args, tail=None):
    p = subprocess.run([PY] + args, cwd=ROOT, capture_output=True, text=True,
                       encoding="utf-8", errors="replace")
    out = (p.stdout or "") + (p.stderr or "")
    out = out.strip()
    if tail:
        lines = out.splitlines()
        out = "\n".join(lines[-tail:])
    return {"cmd": ".venv\\Scripts\\python.exe " + " ".join(args),
            "exit": p.returncode, "out": out}


def main():
    ev = json.load(io.open(EV, encoding="utf-8"))
    added = []

    # ── 1. GATE-M4-GREEN：G25/G26 证伪用例 + M4 转 PASS ──────────────────
    g_all = run(["scripts/gate_selftest.py"], tail=3)
    g27 = run(["scripts/gate_g27_selftest.py"], tail=2)
    ev["items"]["GATE-M4-GREEN"] = {
        "what": "补上 G25/G26 的证伪用例，让元性质 M4 从「27 条闸门里 2 条从未被证伪」转 PASS",
        "why": "M4 要求每条闸门都被「该红」用例证伪过。r48 末 G25 只有 WARN 分支、G26 完全没有用例，"
               "等于这两条闸门即使判据写反也没人知道。这是闸门体系的静默失效面。",
        "positive": g_all,
        "counterexample": {
            **g27,
            "note": "这是第二层控制组：G27 用 r41 历史快照回放，确认「10 条非交付」这类历史账不会被判 PASS。",
        },
        "how": [
            "新增 C36：注入 id=R99-BLK 的 blocker + 工时 100 分钟 → G26 必须 FAIL（真红，实测 FAIL）",
            "新增 C35：距上轮收工 5 分钟 → G25 报碎片化，但契约本身是 WARN 不是 FAIL",
            "引入 WARN_ONLY 白名单：M4 认可「03 速查卡原文就写明判 WARN」的闸门，"
            "由 WARN 用例充当证伪；不为了迁就元检查去把 G25 改判红（那等于改协议）",
        ],
        "artifact": ["quant/scripts/gate_selftest.py", "quant/scripts/gate_g27_selftest.py"],
    }
    added.append("GATE-M4-GREEN")

    # ── 2. HR103-BENCH-REAL：敞口档位对照实验真跑 + 进文档 + 防漂移 ──────
    bench_patch_sel = run(["scripts/_r49_patch_doc_bench.py", "--selftest"], tail=2)
    doc_check = run(["scripts/check_doc_bench_consistency.py"])
    doc_check_sel = run(["scripts/check_doc_bench_consistency.py", "--selftest"], tail=2)
    ev["items"]["HR103-BENCH-REAL"] = {
        "what": "HR-103 ④「至少 7 个交易日 × 4 个档位的对照实验，输出敞口变化/发单金额变化两列实数」"
                "真跑落表：7 日 × 5 档 × 2 种削减方式 = 35 行实数写进对标文档，并加一致性机检防文档漂移",
        "why": "文档原来写着「这张表不是真跑 cap_weight 的结果，是算术推演」——"
               "老板要的是实测，推演表不能当验收。而 35 行实数一旦与 bench 产物脱钩，"
               "就会重演「写死 0.36 静默过期」那一类坑。",
        "positive": doc_check,
        "counterexample": {
            **doc_check_sel,
            "note": "4 组控制组：手改一个敞口数 / 删一行 / 两列对调 / 原样，前三种必须红、最后一种必须绿",
        },
        "counterexample_generator": {
            **bench_patch_sel,
            "note": "生成器自身 11 组控制组：锚点缺失→1、产物缺失→1、正常→0、幂等→0、--force 重渲染不留 %d 占位",
        },
        "measured": {
            "reject_0.30": "敞口 29.9%（7 天）",
            "reject_0.20": "敞口 0.00%（7 天）—— 0.30→0.20 一次塌陷 30pp",
            "reject_0.10": "敞口 0.00%（7 天）—— 与 0.20 档完全相同",
            "trim_0.20": "敞口 20.00% ／ 发单 19,920~19,986 元（7 天）",
            "trim_0.10": "敞口 10.00% ／ 发单 9,914~9,993 元（7 天）",
            "trim_max_dev_pp": 0.0,
        },
        "artifact": [
            "quant/docs/exposure_throttle_benchmark.md",
            "quant/docs/exposure_levels_bench.json",
            "quant/scripts/bench_exposure_levels.py",
            "quant/scripts/_r49_patch_doc_bench.py",
            "quant/scripts/check_doc_bench_consistency.py",
        ],
    }
    added.append("HR103-BENCH-REAL")

    # 幂等去重：本脚本可重跑（用于刷新 exit/out），closed 不许因此长两遍
    seen = []
    for c in ev["header"]["closed"]:
        if c not in seen:
            seen.append(c)
    dup = len(ev["header"]["closed"]) - len(seen)
    ev["header"]["closed"] = seen + [c for c in added if c not in seen]
    ev["header"]["appended_at_r49_late"] = added
    json.dump(ev, io.open(EV, "w", encoding="utf-8", newline="\n"),
              ensure_ascii=False, indent=1)

    print("[OK] evidence_49.json 现有 items %d 条，本轮新增 %s（去重 %d 条）"
          % (len(ev["items"]), added, dup))
    bad = 0
    for k in added:
        it = ev["items"][k]
        print("  %s: positive exit=%s  counterexample exit=%s"
              % (k, it["positive"]["exit"], it["counterexample"]["exit"]))
        if it["positive"]["exit"] != 0 or it["counterexample"]["exit"] != 0:
            bad += 1
    print("RESULT: %s（新增条目里 exit 非 0 的：%d 条）"
          % ("PASS" if bad == 0 else "FAIL", bad))
    return 0 if bad == 0 else 1


if __name__ == "__main__":
    sys.exit(main())
