"""R32-B1（DRQ32-11 · audit_same_sha_first）：只读复核。

回答一个问题：12 个 c/packages/* 的 gate_extra.Q11.sha_a 为何完全相同 ——
是「12 份独立内容」，还是「1 份内容 12 个壳」？

做法（全程只读，不写包、不升 official）：
  1. 取每个包 Q11.sha_a / sha_b；
  2. 独立对包内 strategy.py 与 package.json 的 config_sha256 / strategy_sha256 重算指纹；
  3. 统计每列的 distinct 数，并列出 created_at / cfg_id / template_id 以便看出批次。

判读：
  sha_a distinct == 1 且 strategy.py 的 sha256 也全同、cfg_id 也全同
    → 同一份配置被重复导出 N 次（1 份内容 N 个壳），不是 N 个独立候选。

退出码：0 = 已给出结论（无论几份内容）；1 = 包目录不存在。
"""
from __future__ import annotations

import collections
import glob
import hashlib
import json
import pathlib
import sys

QUANT = pathlib.Path(__file__).resolve().parents[1]


def sha16(path: pathlib.Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()[:16] if path.exists() else "-"


def main() -> int:
    pkgs = sorted(glob.glob(str(QUANT / "c" / "packages" / "*" / "package.json")))
    if not pkgs:
        print("c/packages 下没有 package.json：无可复核对象")
        return 1
    rows = []
    for f in pkgs:
        pkg = pathlib.Path(f).parent
        d = json.loads(pkg.joinpath("package.json").read_text(encoding="utf-8"))
        q11 = (d.get("gate_extra") or {}).get("Q11") or {}
        rows.append({
            "id": d.get("package_id") or pkg.name,
            "sha_a": str(q11.get("sha_a") or "")[:16],
            "sha_b": str(q11.get("sha_b") or "")[:16],
            "cfg_id": d.get("cfg_id"),
            "template_id": d.get("template_id"),
            "config_sha256": str(d.get("config_sha256") or "")[:16],
            "strategy_sha256": str(d.get("strategy_sha256") or "")[:16],
            "n_lines": d.get("n_lines"),
            "strategy_py_sha256": sha16(pkg / "strategy.py"),
            "created_at": d.get("created_at"),
        })
    print(f"packages={len(rows)}")
    for key in ("sha_a", "sha_b", "cfg_id", "template_id", "config_sha256",
                "strategy_sha256", "n_lines", "strategy_py_sha256"):
        c = collections.Counter(r[key] for r in rows)
        print(f"{key:<20} distinct={len(c):<2} {dict(c)}")
    print("-" * 100)
    for r in rows:
        print(f"{r['id']:<22} sha_a={r['sha_a']} py={r['strategy_py_sha256']} "
              f"cfg={r['cfg_id']} tpl={r['template_id']} created={r['created_at']}")
    report = all(len({r[k] for r in rows}) == 1
                 for k in ("sha_a", "cfg_id", "strategy_py_sha256"))
    print("-" * 100)
    print("结论：" + ("同一份内容被重复导出 " + str(len(rows)) + " 次（1 份内容 N 个壳），"
                      "不是 " + str(len(rows)) + " 个独立候选"
                      if report else "存在多份不同内容，需逐包比对"))
    return 0


if __name__ == "__main__":
    sys.exit(main())
