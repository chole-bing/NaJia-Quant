# -*- coding: utf-8 -*-
"""把 CHECK-RUNNER 的 counterexample 换成**可复现**的 --selftest 输出。

原因：原来指向 --orphans 的「上线首跑 16 条」是历史事实，但不可复现——
复核方拿到 evidence 重跑会得到 exit=0，看起来像反例不成立。可复现的证伪是
`run_checks.py --selftest`，其中 C7 造一个未登记的 check_*.py 必须被抓出。
"""
import io
import json
import subprocess
import sys
from pathlib import Path

QUANT = Path(__file__).resolve().parent.parent
PY = str(QUANT / ".venv" / "Scripts" / "python.exe")
EV = QUANT / "state" / "loop" / "evidence_49.json"


def run(*args):
    p = subprocess.run([PY, *args], cwd=str(QUANT), capture_output=True, text=True,
                       encoding="utf-8", errors="replace")
    out = ((p.stdout or "") + (p.stderr or "")).strip()
    return p.returncode, out


def main():
    ev = json.load(io.open(EV, encoding="utf-8"))
    it = ev["items"].get("CHECK-RUNNER")
    if not it:
        print("[FAIL] evidence 里没有 CHECK-RUNNER")
        return 1

    c_st, o_st = run("scripts/run_checks.py", "--selftest")
    c_all, o_all = run("scripts/run_checks.py")
    it["positive"] = {"cmd": ".venv\\Scripts\\python.exe scripts/run_checks.py",
                      "exit": c_all, "out": o_all}
    it["counterexample"] = {
        "cmd": ".venv\\Scripts\\python.exe scripts/run_checks.py --selftest",
        "exit": c_st, "out": o_st,
        "note": "8 组控制组。C7 造一个未登记的 check_orphan_probe.py，孤儿审计必须抓出；"
                "C2/C4 造失败脚本必须判 FAIL 而不是绿；C6 脚本不存在必须 BLOCKED 而不是 PASS。"
                "这是可复现的证伪——复核方重跑会拿到同样的 8 组输出。",
    }
    it["orphan_history"] = ("上线首跑 --orphans 实测 16 条未接线：10 条直接接线、4 条当前为红转 issues "
                            "R49-08~11、2 条需参数或超时写豁免理由。该数是历史记录，不可复现"
                            "（现在已是 0 条），所以反例改用 --selftest。")

    json.dump(ev, io.open(EV, "w", encoding="utf-8", newline="\n"),
              ensure_ascii=False, indent=1)
    print("[OK] CHECK-RUNNER 证据已刷新：positive exit=%d / counterexample exit=%d" % (c_all, c_st))
    print("     selftest 末行：%s" % o_st.splitlines()[-1])
    return 0 if (c_all == 0 and c_st == 0) else 1


if __name__ == "__main__":
    sys.exit(main())
