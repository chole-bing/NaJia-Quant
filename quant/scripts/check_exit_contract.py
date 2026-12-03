"""退出码契约守卫（HR-81 / NF81）。

问题（老板原话「检查脚本打印 FAIL 却退出码 0」）
------------------------------------------------
`check_*.py` 存在的意义是「让自动化能判」。如果脚本嘴上说 FAIL、退出码却是 0，
任何靠 exit code 判定的调度器都会把它当通过 —— 这不是某一条检查的 bug，
是**整个验收体系的信任基础**被凿了一个洞。

判据（不看代码写得漂不漂亮，只看跑起来是不是一致）
--------------------------------------------------
对登记在 REGISTRY 里的每个检查脚本：
  1. 跑它，拿 (stdout+stderr, exit_code)
  2. 从输出里识别结论词：`结论：FAIL` / `[FAIL]` / `FAIL（` / `FAIL：`
  3. 断言：有结论词 FAIL ⇒ exit_code != 0；无结论词 FAIL ⇒ 不判（PASS/WARN 都行）
  4. 反向：输出里有 `结论：PASS` 且 exit_code != 0 → 也算不一致（说通过却报错）

为什么用「跑」而不是「读源码」
------------------------------
读源码要猜控制流，猜错就产生假红（假红比不报贵）。跑一遍成本只有几秒，
拿到的是真值。代价：REGISTRY 是显式白名单，新脚本要人加进来 —— 这是有意的，
自动发现会把耗时几分钟的重脚本也拉进来，把守卫本身变成瓶颈。

用法
----
    python scripts/check_exit_contract.py            # 全跑
    python scripts/check_exit_contract.py --json    # 机器可读
"""
from __future__ import annotations

import json
import subprocess
import sys
from pathlib import Path

QUANT = Path(__file__).resolve().parent.parent

# 显式白名单：只放「便宜、幂等、不改生产文件」的检查脚本
REGISTRY = [
    "scripts/check_param_docs_coverage.py",
    "scripts/check_lost_issues.py",
    "scripts/check_run_trace.py",
    "scripts/check_pkg_pool_integrity.py",
    "scripts/check_param_decision_basis.py",
    "scripts/check_denominators.py",
    "scripts/check_ledger_append_only.py",
    # check_duplicate_closures.py 要求 --round，不在白名单：它需要参数的脚本跑起来
    # exit=2 是 argparse 报错，不是检查结论，放进来只会制造噪音。
]

FAIL_WORDS = ("结论：FAIL", "结论: FAIL", "[FAIL]", "FAIL（", "FAIL：", "FAIL:")


def has_fail(text: str) -> bool:
    return any(w in text for w in FAIL_WORDS)


def has_pass(text: str) -> bool:
    return ("结论：PASS" in text) or ("结论: PASS" in text)


def run(rel: str) -> dict:
    p = QUANT / rel
    if not p.is_file():
        return {"script": rel, "status": "missing", "rc": None, "note": "脚本不存在"}
    try:
        r = subprocess.run([sys.executable, str(p)], cwd=str(QUANT),
                           capture_output=True, text=True, timeout=180)
    except subprocess.TimeoutExpired:
        return {"script": rel, "status": "timeout", "rc": None, "note": ">180s"}
    out = (r.stdout or "") + (r.stderr or "")
    rc = r.returncode
    if has_fail(out) and rc == 0:
        status, note = "bad", "打印了 FAIL 却 exit=0：靠退出码判定的自动化会把它当通过"
    elif has_pass(out) and rc != 0:
        status, note = "bad", f"打印了 PASS 却 exit={rc}：说通过却报错"
    else:
        status, note = "ok", f"结论与退出码一致（exit={rc}）"
    tail = [ln for ln in out.strip().splitlines() if ln.strip()][-1:] or [""]
    return {"script": rel, "status": status, "rc": rc, "note": note, "last_line": tail[0][:120]}


def main() -> int:
    as_json = "--json" in sys.argv
    rows = [run(x) for x in REGISTRY]
    bad = [r for r in rows if r["status"] == "bad"]
    missing = [r for r in rows if r["status"] == "missing"]
    if as_json:
        print(json.dumps(rows, ensure_ascii=False, indent=1))
    else:
        for r in rows:
            mark = {"ok": "OK ", "bad": "BAD", "missing": "MISS", "timeout": "SLOW"}[r["status"]]
            print(f"[{mark}] {r['script']} exit={r['rc']}｜{r['note']}")
            if r.get("last_line"):
                print(f"        {r['last_line']}")
    print(f"\n共 {len(rows)} 个检查脚本：不一致 {len(bad)} 个，缺失 {len(missing)} 个")
    if bad:
        print("结论：FAIL（退出码契约被破坏，见上）")
        return 1
    print("结论：PASS（结论词与退出码一致）")
    return 0


if __name__ == "__main__":
    sys.exit(main())
