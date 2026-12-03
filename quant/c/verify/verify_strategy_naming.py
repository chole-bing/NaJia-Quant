# coding: utf-8
"""HR-77 / NF77（A 路）· 对外策略口径命名校验 + 三数同框落盘。

为什么需要
----------
老板裁定 A：严格三分口径，对外只报「可交付生产 0 套」。最容易复发的两类错账是：
  ① 把「包数 / 配置指纹数」当「策略数」写进台账字段（strategy_count=16 之类）；
  ② 把 test_scaffold 的包标成 production（内部测试版对外当商品卖）。
本脚本只读扫描 c/packages/*/package.json，另确认 build.py / kh_plan.py 的
strategy_type 确实来自注册表，最后把三数同框结果落盘供看板/API 查。

判据
----
N1 至少 1 个包
N2 logic_class 只能取 test_scaffold / production / unspecified 三种
N3 logic_class 必须与 c/strategy_registry.py::logic_class_of(strategy_type) 一致
   （production 是合法枚举值，但当前真源里两套策略都是 test_scaffold，
    所以给 ma_cross 包写 production 必须报红 —— 这是反例的落点）
N4 包级台账里不许出现「策略数」字段；更不许其值等于包数（把包数当策略数）
N5 build.py / kh_plan.py 不硬编码单一 strategy_type 字面量，且都引用 SR

用法
----
  python -m c.verify.verify_strategy_naming
  python -m c.verify.verify_strategy_naming --packages-dir <临时目录>   # 反例
输出：c/verify/strategy_naming_report.json（三数同框，供 API/看板读取）
"""
from __future__ import annotations

import argparse
import json
import re
import sys
from collections import Counter
from datetime import datetime, timezone
from pathlib import Path

C_ROOT = Path(__file__).resolve().parents[1]
QUANT = C_ROOT.parent
sys.path.insert(0, str(QUANT))

from c import strategy_registry as SR                      # noqa: E402

ALLOWED_LOGIC_CLASS = ("test_scaffold", "production", "unspecified")
REPORT = C_ROOT / "verify" / "strategy_naming_report.json"

# 字段名里出现这些片段，就说明有人在包级台账里记「策略数」。
_COUNT_HINT = ("strategy_count", "n_strategies", "num_strategies",
               "strategies_count", "n_strategy", "策略数", "策略套数")
_LITERAL_TYPE = re.compile(r'["\']strategy_type["\']\s*:\s*["\']([a-z_0-9]+)["\']')


def _walk(obj, path=""):
    """递归遍历 JSON 的 (字段路径, 值)，用于抓嵌套字段里的策略数。"""
    if isinstance(obj, dict):
        for k, v in obj.items():
            yield from _walk(v, f"{path}.{k}" if path else str(k))
    elif isinstance(obj, list):
        for i, v in enumerate(obj):
            yield from _walk(v, f"{path}[{i}]")
    else:
        yield path, obj


def _read_packages(directory: Path) -> tuple[list[tuple[str, dict]], list[str]]:
    files = sorted(directory.glob("*/package.json"))
    rows, errs = [], []
    for f in files:
        try:
            rows.append((f.parent.name, json.loads(f.read_text(encoding="utf-8-sig"))))
        except (ValueError, OSError) as exc:
            errs.append(f"N1 {f.parent.name}: package.json 读不出来 {exc}")
    return rows, errs


def check(rows: list[tuple[str, dict]], n_pkg: int,
          build_file: Path, plan_file: Path) -> tuple[list[tuple[str, bool, str]], dict]:
    checks: list[tuple[str, bool, str]] = []

    def add(name: str, ok: bool, detail: str = "") -> None:
        checks.append((name, bool(ok), str(detail)))

    add("N1 至少 1 个包", n_pkg >= 1, f"包数={n_pkg}")

    bad_enum, bad_source, bad_count = [], [], []
    for pkg, d in rows:
        st = str(d.get("strategy_type") or "")
        lc = str(d.get("logic_class") or "unspecified")
        if lc not in ALLOWED_LOGIC_CLASS:
            bad_enum.append(f"{pkg}:{lc}")
        expected = SR.logic_class_of(st)
        if lc != expected:
            bad_source.append(f"{pkg}: st={st} logic_class={lc} 真源={expected}")
        for keypath, val in _walk(d):
            leaf = keypath.split(".")[-1].split("[")[0]
            if any(h in leaf for h in _COUNT_HINT):
                bad_count.append(f"{pkg}:{keypath}={val!r}（包数={n_pkg}）")

    add("N2 logic_class 三种合法取值", not bad_enum,
        f"非法={bad_enum}；允许={list(ALLOWED_LOGIC_CLASS)}")
    add("N3 logic_class 与注册表真源一致", not bad_source,
        f"不一致={bad_source}")
    add("N4 无「包数当策略数」字段", not bad_count,
        f"可疑字段={bad_count}")

    hard = []
    referenced = []
    for label, f in (("build.py", build_file), ("kh_plan.py", plan_file)):
        if not f.is_file():
            add(f"N5 {label} 存在", False, str(f))
            continue
        text = f.read_text(encoding="utf-8", errors="replace")
        hits = [f"{label}:{i}:{m.group(1)}"
                for i, line in enumerate(text.splitlines(), 1)
                if (m := _LITERAL_TYPE.search(line))]
        if hits:
            hard.extend(hits)
        has_sr = bool(re.search(r"\bSR\.(default_cfg|default_key|logic_class_of|cfg_for_package)", text))
        referenced.append(f"{label}:SR={'yes' if has_sr else 'no'}")
    types = {h.split(":")[-1] for h in hard}
    add("N5 strategy_type 走注册表（非单一硬编码）",
        (not hard or len(types) > 1) and all("SR=yes" in r for r in referenced),
        f"硬编码={hard}；引用={referenced}")

    # 三数同框（与 P03 探针同一口径，不改判据、只做展示）
    type_cnt = dict(Counter(str(d.get("strategy_type") or "") for _, d in rows))
    class_cnt = dict(Counter(str(d.get("logic_class") or "unspecified") for _, d in rows))
    three = {
        "已开发_套数": len(type_cnt),
        "用途分级": class_cnt,
        "可交付生产_套数": class_cnt.get("production", 0),
        "包数": n_pkg,
        "strategy_type分布": type_cnt,
    }
    return checks, three


def main() -> int:
    ap = argparse.ArgumentParser(description="HR-77 策略命名与用途分级校验")
    ap.add_argument("--packages-dir", default=str(C_ROOT / "packages"),
                    help="包目录（默认 c/packages；反例指向临时目录）")
    ap.add_argument("--no-report", action="store_true", help="不写落盘报告")
    args = ap.parse_args()

    pkg_dir = Path(args.packages_dir)
    rows, errs = _read_packages(pkg_dir)
    checks, three = check(rows, len(rows), C_ROOT / "build.py", C_ROOT / "kh_plan.py")
    for e in errs:
        checks.append((e.split(" ", 1)[0], False, e))

    for name, ok, detail in checks:
        print(f"{'PASS' if ok else 'FAIL'} {name}" + (f"  | {detail}" if detail else ""))
    print("\n三分口径：" + f"已开发 {three['已开发_套数']} 套（{three['strategy_type分布']}）；"
          f"用途分级 {three['用途分级']}；"
          f"可交付生产 {three['可交付生产_套数']} 套；包数 {three['包数']}")
    n_ok = sum(1 for _, ok, _ in checks if ok)
    print(f"\n{n_ok}/{len(checks)} PASS")

    if not args.no_report:
        REPORT.parent.mkdir(parents=True, exist_ok=True)
        REPORT.write_text(json.dumps({
            "generated_at": datetime.now(timezone.utc).astimezone().isoformat(),
            "packages_dir": str(pkg_dir),
            "checks": [{"name": n, "ok": ok, "detail": d} for n, ok, d in checks],
            "three_way": three,
            "verdict": "PASS" if n_ok == len(checks) else "FAIL",
        }, ensure_ascii=False, indent=1), encoding="utf-8")
        print(f"报告落盘：{REPORT}")

    return 0 if n_ok == len(checks) else 1


if __name__ == "__main__":
    sys.exit(main())
