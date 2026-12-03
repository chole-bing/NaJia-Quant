# -*- coding: utf-8 -*-
"""静态机检统一跑口（元规则 47：模块存在 ≠ 已接线）。

病根
----
`scripts/` 下已经躺着 30 多个 `check_*.py`，但没有任何一个地方把它们成批跑起来。
结果就是：**写的时候有人管，写完之后没人跑**。r49 这轮又新加了两个
（`check_doc_bench_consistency.py`、`selftest_trace_illegal_yaml.py`），
如果不接线，它们会在下一次配置变更时静默过期 ——
和 r49 修掉的「反例写死 0.36 静默过期」是同一类病。

设计
----
- 清单在 `checks/manifest.json`，一条一个 `{id, cmd, why, expect}`；
- `expect` 只能是 `0`（应当通过）或 `blocked_ok`（允许 exit=2 表示缺数据）；
- 三态退出码：0 全绿 / 1 有红 / 2 清单读不到（**2 不许当绿**）；
- 跑不到脚本 → 记 BLOCKED，不算 PASS（「文件不见了」是最常见的静默失效）。

用法（cwd=quant）：
    .venv/Scripts/python.exe scripts/run_checks.py            # 跑全部
    .venv/Scripts/python.exe scripts/run_checks.py --list
    .venv/Scripts/python.exe scripts/run_checks.py --id CHK-DOC-BENCH
    .venv/Scripts/python.exe scripts/run_checks.py --selftest
"""
from __future__ import annotations

import argparse
import json
import subprocess
import sys
from pathlib import Path

QUANT = Path(__file__).resolve().parent.parent
PY = str(QUANT / ".venv" / "Scripts" / "python.exe")
MANIFEST = QUANT / "checks" / "manifest.json"


def load_manifest(path: Path = MANIFEST) -> list[dict] | None:
    if not path.is_file():
        return None
    try:
        doc = json.loads(path.read_text(encoding="utf-8-sig"))
    except Exception:                                    # noqa: BLE001
        return None
    items = doc.get("checks") if isinstance(doc, dict) else doc
    return [x for x in (items or []) if isinstance(x, dict) and x.get("cmd")]


def run_one(item: dict) -> dict:
    script = item["cmd"]
    target = QUANT / script
    if not target.is_file():
        return {"id": item.get("id"), "verdict": "BLOCKED",
                "detail": "脚本不存在：%s" % script, "exit": None}
    p = subprocess.run([PY, script], cwd=str(QUANT), capture_output=True,
                       text=True, encoding="utf-8", errors="replace")
    out = ((p.stdout or "") + (p.stderr or "")).strip().splitlines()
    tail = out[-1] if out else ""
    expect = str(item.get("expect", "0"))
    if p.returncode == 0:
        verdict = "PASS"
    elif p.returncode == 2 and expect == "blocked_ok":
        verdict = "BLOCKED"
    else:
        verdict = "FAIL"
    return {"id": item.get("id"), "verdict": verdict, "exit": p.returncode,
            "detail": tail[:160], "why": item.get("why", "")}


def report(rows: list[dict]) -> int:
    w = max((len(str(r["id"])) for r in rows), default=8)
    for r in rows:
        flag = {"PASS": " ok ", "FAIL": "FAIL", "BLOCKED": "BLCK"}[r["verdict"]]
        print("[%s] %-*s exit=%-4s %s"
              % (flag, w, r["id"], r["exit"] if r["exit"] is not None else "-", r["detail"]))
    n = {k: sum(1 for r in rows if r["verdict"] == k) for k in ("PASS", "FAIL", "BLOCKED")}
    print("-" * 70)
    print("共 %d 条：PASS %d / FAIL %d / BLOCKED %d" % (len(rows), n["PASS"], n["FAIL"], n["BLOCKED"]))
    if n["FAIL"]:
        print("RESULT: FAIL")
        return 1
    if n["BLOCKED"]:
        print("RESULT: BLOCKED（缺数据不许当绿）")
        return 2
    print("RESULT: PASS")
    return 0


EXEMPT = {
    # 不登记的理由必须写清楚，不许留空 —— 「懒得加」不是理由
    "scripts/check_exit_contract.py": "验收契约自检，由 accept/check.py 内部调用，不进日常清单",
    "scripts/check_test_isolation.py": "测试隔离策略自检，改动测试时才跑",
    "scripts/check_theme_contrast.py": "主题对比度，改前端样式时才跑（且需浏览器侧渲染）",
    "scripts/check_doc_bench_consistency.py": "已登记为 CHK-DOC-BENCH",
    "scripts/check_duplicate_closures.py": "需要 --round 参数，由 G21 在闸门内以代码方式调用（重复实现一遍没有意义）",
    "scripts/check_f_apply_mode.py": "单次 >25 秒（r49 分诊实测超时），不进日常清单；改 F 相关代码时手动跑",
    # 下面三条本轮分诊时是红的。**红的检查不许塞进清单假装绿，也不许悄悄豁免当没发生**：
    # 它们的红已如实立成 issues（R49-08/09/10），修好后再接入日常清单。
    "scripts/check_denominators.py": "r49 分诊 rc=1（red），已立 issue R49-08；修好后再接线",
    "scripts/check_m1_acceptance.py": "r49 分诊 rc=1（red），已立 issue R49-09；修好后再接线",
    "scripts/check_rulings_freshness.py": "r49 分诊 rc=1（red），已立 issue R49-10；修好后再接线",
    "scripts/check_lineage_anchors.py": "r49 分诊 RED（23 条锚点失效，config 行号漂移），已立 issue R49-11；修好后再接线（顺带修了它把 RED 报成 exit 2 的三态混用）",
}


def audit_orphans(manifest_items: list[dict], base: Path | None = None) -> list[str]:
    """找出 scripts/check_*.py 里「既没登记进清单、也没写豁免理由」的那些。

    元规则 47 的原话是「模块存在 ≠ 已接线」。靠人记「哪个检查该跑」必漏，
    所以让脚本自己数：漏的就列出来，逼下一轮要么接线、要么写理由。
    """
    registered = {str(x.get("cmd", "")).replace("\\", "/") for x in manifest_items}
    exempt = {k.replace("\\", "/") for k in EXEMPT}
    orphans = []
    root = base if base is not None else QUANT
    for p in sorted((root / "scripts").glob("check_*.py")):
        rel = "scripts/" + p.name
        if rel in registered or rel in exempt:
            continue
        orphans.append(rel)
    return orphans


def selftest() -> int:
    import tempfile

    cases = []
    tmp = Path(tempfile.mkdtemp(prefix="chk_"))
    ok = tmp / "ok.py"
    ok.write_text("print('fine')\n", encoding="utf-8")
    bad = tmp / "bad.py"
    bad.write_text("import sys\nprint('nope')\nsys.exit(1)\n", encoding="utf-8")
    blocked = tmp / "blocked.py"
    blocked.write_text("import sys\nprint('no data')\nsys.exit(2)\n", encoding="utf-8")

    def rel(p):
        try:
            return str(p.relative_to(QUANT))
        except ValueError:
            return str(p)

    # 用绝对路径时 QUANT/script 会拼坏，所以这里直接构造 mft 项并绕过 is_file 检查
    def probe(cmd_path, expect):
        p = subprocess.run([PY, str(cmd_path)], cwd=str(QUANT), capture_output=True, text=True)
        if p.returncode == 0:
            return "PASS"
        if p.returncode == 2 and expect == "blocked_ok":
            return "BLOCKED"
        return "FAIL"

    cases.append(("C1 正常脚本 exit=0 → PASS", probe(ok, "0") == "PASS", probe(ok, "0")))
    cases.append(("C2 失败脚本 → FAIL（不许当绿）", probe(bad, "0") == "FAIL", probe(bad, "0")))
    cases.append(("C3 exit=2 且 expect=blocked_ok → BLOCKED",
                  probe(blocked, "blocked_ok") == "BLOCKED", probe(blocked, "blocked_ok")))
    cases.append(("C4 exit=2 但 expect=0 → FAIL（缺数据默认不许放行）",
                  probe(blocked, "0") == "FAIL", probe(blocked, "0")))

    # C5 清单缺失 → load_manifest 必须返回 None（调用方据此 exit 2）
    cases.append(("C5 清单缺失返回 None", load_manifest(tmp / "nope.json") is None, None))

    # C6 清单存在但条目 cmd 指向不存在的脚本 → BLOCKED
    mf = tmp / "m.json"
    mf.write_text(json.dumps({"checks": [
        {"id": "X1", "cmd": "scripts/__no_such_check__.py", "why": "selftest"}]}), encoding="utf-8")
    items = load_manifest(mf) or []
    r = run_one(items[0]) if items else {"verdict": "?"}
    cases.append(("C6 脚本不存在 → BLOCKED（不是 PASS）", r.get("verdict") == "BLOCKED",
                  r.get("verdict")))

    # C7 孤儿审计必须能真红：临时造一个 check_orphan_probe.py，不进清单、不写豁免
    probe_dir = tmp / "scripts"
    probe_dir.mkdir(parents=True, exist_ok=True)
    (probe_dir / "check_orphan_probe.py").write_text("print('hi')\n", encoding="utf-8")
    orp = audit_orphans([], base=tmp)
    cases.append(("C7 未登记的 check_*.py 必须被孤儿审计抓出",
                  orp == ["scripts/check_orphan_probe.py"], orp))
    # C8 登记过就不算孤儿（验不误报）
    orp2 = audit_orphans([{"cmd": "scripts/check_orphan_probe.py"}], base=tmp)
    cases.append(("C8 已登记的不算孤儿（验不误报）", orp2 == [], orp2))

    bad_n = 0
    for name, okk, got in cases:
        print("[%s] %s%s" % ("PASS" if okk else "FAIL", name,
                             "" if okk else "  实际=%r" % (got,)))
        bad_n += 0 if okk else 1
    print("SELFTEST RESULT: %s fail=%d total=%d"
          % ("PASS" if bad_n == 0 else "FAIL", bad_n, len(cases)))
    return 0 if bad_n == 0 else 1


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--list", action="store_true")
    ap.add_argument("--id", default=None)
    ap.add_argument("--selftest", action="store_true")
    ap.add_argument("--orphans", action="store_true",
                    help="只审计 scripts/check_*.py 里没登记也没豁免的孤儿检查")
    args = ap.parse_args()

    if args.selftest:
        return selftest()

    items = load_manifest()
    if items is None:
        print("[BLOCKED] 读不到 checks/manifest.json（清单缺失或不可解析）→ 不许当绿")
        return 2

    if args.orphans:
        orp = audit_orphans(items)
        if orp:
            print("未接线的检查 %d 个（既不在 checks/manifest.json，也没在 EXEMPT 写理由）：" % len(orp))
            for x in orp:
                print("  - " + x)
            print("RESULT: FAIL —— 写了没人跑的检查，等于没写（元规则 47）")
            return 1
        print("RESULT: PASS —— scripts/check_*.py 全部已接线或有豁免理由")
        return 0
    if args.list:
        for it in items:
            print("%-22s %-34s %s" % (it.get("id"), it["cmd"], it.get("why", "")))
        return 0
    if args.id:
        items = [x for x in items if x.get("id") == args.id]
        if not items:
            print("[BLOCKED] 清单里没有 id=%s" % args.id)
            return 2
    return report([run_one(it) for it in items])


if __name__ == "__main__":
    sys.exit(main())
