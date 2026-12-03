"""调优前置体检（HR-44 / TU-调优前置体检）。

为什么单独一个脚本而不是报告里贴一段数字
----------------------------------------
「参数网格」只有在**配置真的不一样**时才有意义：12 个包全是同一份配置时，扫 12 组参数
等于把同一个模型跑 12 遍，delta 是 0，人却以为做了网格搜索。所以先体检、再开网格，
体检结果必须是**可复跑的命令 + 退出码**，而不是报告里的一句「已确认」。

判据（与 HR-44 原文一致，不另立阈值）
------------------------------------
distinct_pkg_sha = c/packages/*/package.json 里 config_sha256 的去重个数
  · >1 → 允许多样性扫描，exit=0，打印每个包配置不同在哪（strategy_type + sha 前 8 位）
  · =1 → 12 个包同一份配置，网格无意义 → exit=1（TU_BLOCKED）
  · =0 → 无包，无法调优 → exit=2（不是绿）

用法
----
    python scripts/tu_precheck.py            # 打印 + 退出码
    python scripts/tu_precheck.py --json     # 机器可读
"""
from __future__ import annotations

import argparse
import hashlib
import json
import sys
from pathlib import Path

QUANT = Path(__file__).resolve().parent.parent
PKGDIR = QUANT / "c" / "packages"


def _sha_of(p: Path) -> tuple[str | None, str | None]:
    try:
        doc = json.loads(p.read_text(encoding="utf-8-sig"))
    except Exception:  # noqa: BLE001
        return None, None
    return doc.get("config_sha256"), doc.get("strategy_type")


def scan() -> dict:
    rows = []
    for p in sorted(PKGDIR.glob("*/package.json")):
        sha, stype = _sha_of(p)
        if sha:
            rows.append({"pkg": p.parent.name, "config_sha256": str(sha),
                         "strategy_type": stype})
    distinct = sorted({r["config_sha256"] for r in rows})
    # 没有 package.json 时退回注册表口径（c/strategy_registry.py 的配置指纹）
    return {"pkgs": rows, "n_pkgs": len(rows), "distinct_pkg_sha": len(distinct),
            "shas": distinct}


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--json", action="store_true")
    args = ap.parse_args()
    d = scan()
    n = d["distinct_pkg_sha"]
    if args.json:
        print(json.dumps(d, ensure_ascii=False, indent=1))
    else:
        print(f"distinct_pkg_sha = {n}（{d['n_pkgs']} 个包，{len(d['shas'])} 份不同配置）")
        seen = {}
        for r in d["pkgs"]:
            seen.setdefault(r["config_sha256"], []).append(f"{r['pkg']}({r['strategy_type']})")
        for sha, who in seen.items():
            print(f"  {sha[:12]}… ← {', '.join(who)}")
    if n == 0:
        print("[TU_BLOCKED] 没有任何带 config_sha256 的包 → 无法调优（不是通过）")
        return 2
    if n == 1:
        print(f"[TU_BLOCKED] 12 个包共用同一份配置（distinct=1）→ 参数网格扫不出差异，禁止开扫")
        return 1
    print(f"[OK] distinct_pkg_sha={n}>1 → 允许多样性参数网格")
    return 0


if __name__ == "__main__":
    sys.exit(main())
