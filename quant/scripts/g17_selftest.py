# -*- coding: utf-8 -*-
"""G17 · must_carry 必带的控制组自检

为什么要这个脚本
----------------
一条 issue 可以走完「open → deferred → 从 issues 里消失」三步，全程零告警，
而 queue_state 里对应 T 项还显示 doing。实测：R1-15（T5 看板）第 1-4 轮 open、
第 5-9 轮 deferred、第 10 轮起从 issues 彻底消失，14 轮零进展。

loop_state.must_carry 是「必须原样带回本轮 issues 的 id 清单」，G17 强制兑现。
新增闸门必须先证明它会红，否则就是永远绿的装饰。

三个用例
--------
D. must_carry 含 R1-15，issues 里没有  → 必须 FAIL 且点名 R1-15
E. must_carry 含 R1-15，issues 里有    → 必须 PASS
F. must_carry 为空                     → 必须 PASS（不误报）

⚠ 首版教训：F 用例单独跑是绿的，但 D 用例直接抛 TypeError——因为
ids_of() 返回 list，代码却写成 list | list。空清单绕过了那一行，
于是测试通过掩盖了真 bug。**空输入用例必须和真数据用例一起跑。**

用法
----
    .venv\\Scripts\\python.exe scripts/g17_selftest.py [临时目录]

退出码
    0 = 三用例全部符合预期 / 1 = 有不符
"""
import io
import json
import shutil
import subprocess
import sys
from pathlib import Path

QROOT = Path(__file__).resolve().parent.parent
GATE = QROOT / "accept" / "_loop_gate.py"
SRC = QROOT / "state" / "loop"
D = Path(sys.argv[1]) if len(sys.argv) > 1 else Path(r"E:\_NAJIA_TMP\g17test")
NN = 15

# 准备目录：复制第 14 轮产物改名 15
if D.exists():
    shutil.rmtree(D)
D.mkdir(parents=True, exist_ok=True)
for pat in ["issues_{n}.json", "task_card_{n}.json", "report_{n}-audit.md",
            "decision_request_{n}.json", "ruling_{n}.json", "evidence_{n}.json",
            "result_{n}.json", "report_{n}-dev.md", "recheck_{n}.json"]:
    s = SRC / pat.format(n=14)
    if s.exists():
        shutil.copy2(s, D / pat.format(n=NN))
for name in ["baseline.json", "frozen.json"]:
    s = SRC / name
    if s.exists():
        shutil.copy2(s, D / name)

# 报告补七层，免得 G16 干扰观察
BLOCK = """
## 覆盖矩阵（七层）

| 层 | 检查项 | 方法 | 结论 |
|---|---|---|---|
| L1 统计 | a | b | c |
| L2 门 | a | b | c |
| L3 隔离 | a | b | c |
| L4 产物 | a | b | c |
| L5 流程 | a | b | c |
| L6 契约 | a | b | c |
| L7 看板 | stub 3 / 未接线 16 / 可溯源 69/120 | grep | 待修 |
"""
rep = D / f"report_{NN}-audit.md"
rep.write_text(io.open(rep, encoding="utf-8-sig", errors="replace").read() + BLOCK, encoding="utf-8")


def run():
    p = subprocess.run([sys.executable, str(GATE), "--round", str(NN), "--state-dir", str(D)],
                       capture_output=True, text=True, encoding="utf-8", errors="replace")
    return p.returncode, p.stdout or ""


def g17(out):
    lines = out.splitlines()
    idx = [i for i, l in enumerate(lines) if "G17" in l]
    return "\n".join(lines[idx[0]:idx[0] + 2]) if idx else "(无 G17，闸门没跑)"


def case(tag, must_carry, inject_issue, expect):
    ls = json.load(io.open(SRC / "loop_state.json", encoding="utf-8"))
    if must_carry:
        ls["must_carry"] = must_carry
    else:
        ls.pop("must_carry", None)
    (D / "loop_state.json").write_text(json.dumps(ls, ensure_ascii=False, indent=2), encoding="utf-8")

    iss = json.load(io.open(D / f"issues_{NN}.json", encoding="utf-8"))
    iss["issues"] = [x for x in iss["issues"] if x.get("id") != "R1-15"]
    if inject_issue:
        iss["issues"].append({
            "id": "R1-15", "severity": "major", "queue_item": "T5", "status": "open",
            "escalate": "L1", "claim": "看板首屏桩数据", "area": "ui/api",
        })
    (D / f"issues_{NN}.json").write_text(json.dumps(iss, ensure_ascii=False, indent=2), encoding="utf-8")

    code, out = run()
    blk = g17(out)
    ok = expect in blk
    print(f"--- {tag} ---")
    print(f"    期望 {expect} | 闸门退出码 {code}")
    for l in blk.splitlines():
        print(f"    {l}")
    print(f"    判定: {'符合预期' if ok else '不符预期 !!'}")
    return ok


MC = [{"id": "R1-15", "since_round": 1, "why": "T5 看板，14 轮零进展"}]
res = []
res.append(("用例D 必须带但没带", case("用例D must_carry 含 R1-15，issues 里没有（期望 FAIL）", MC, False, "FAIL")))
res.append(("用例E 已带回", case("用例E must_carry 含 R1-15，issues 里有（期望 PASS）", MC, True, "PASS")))
res.append(("用例F 空清单", case("用例F must_carry 为空（期望 PASS）", [], False, "PASS")))

print("\n===== 汇总 =====")
for n, ok in res:
    print(f"  {'PASS' if ok else 'FAIL'}  {n}")
allok = all(o for _, o in res)
print("\nG17 控制组: " + ("全部符合预期" if allok else "存在不符"))
sys.exit(0 if allok else 1)
