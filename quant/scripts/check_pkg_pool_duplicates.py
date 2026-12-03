# -*- coding: utf-8 -*-
"""包池重复配置守卫：只允许「已知的那 1 组」，新增重复即判红。

前因（P03 老缺陷，挂了 10+ 轮）：
包池里 20 个包只对应 16 份不同配置，其中 `d8464ddf27c1…` 一份配置被 5 个包共用
（P20261130-C-0001 / P20261130-C-0013 / P20261201-C-0001..0003）。这是历史克隆留下的，
清掉要动 official 包，所以一直「知道但不修」。

问题是：**知道**不等于**守住**。没有守卫时，下一轮再扩池可以再造一组克隆，
而对外口径「20 个包」听上去仍然像 20 套策略。本脚本把已知的那一组钉成基线：
  · 基线内（同一 sha、同一批包号）→ PASS，只打印
  · 出现**新的**重复组，或基线组里多了包 → FAIL，点名是哪几个包、sha 是什么

用法：
    python scripts/check_pkg_pool_duplicates.py            # 判据模式
    python scripts/check_pkg_pool_duplicates.py --inventory  # 另写 docs/pkg_pool_inventory.md
"""
from __future__ import annotations

import argparse
import hashlib
import json
from collections import defaultdict
from pathlib import Path

QUANT = Path(__file__).resolve().parents[1]
PKGS = QUANT / "c" / "packages"

# 已知基线：这一组是 P03 历史克隆，老板未要求清理；只许不再扩大
KNOWN_DUP = {
    "d8464ddf27c1": {"P20261130-C-0001", "P20261130-C-0013",
                     "P20261201-C-0001", "P20261201-C-0002", "P20261201-C-0003"},
}


def sha_of(pkg_dir: Path) -> str | None:
    """优先取 package.json 里的 config_sha256；没有就按 config.json 字节算。"""
    pj = pkg_dir / "package.json"
    if pj.is_file():
        try:
            d = json.loads(pj.read_text(encoding="utf-8-sig"))
            s = ((d.get("gate_extra") or {}).get("Q11") or {}).get("config_sha256") \
                or d.get("config_sha256")
            if s:
                return str(s)[:12]
        except Exception:
            pass
    cfg = pkg_dir / "config.json"
    if cfg.is_file():
        return hashlib.sha256(cfg.read_bytes()).hexdigest()[:12]
    return None


def scan(root: Path | None = None) -> tuple[dict[str, list[str]], int]:
    groups: dict[str, list[str]] = defaultdict(list)
    n = 0
    for d in sorted((root or PKGS).glob("P*")):
        s = sha_of(d)
        if s:
            groups[s].append(d.name)
            n += 1
    return dict(groups), n


def selftest() -> int:
    """控制组：临时目录造 3 个包（2 个同配置）→ 必须判「新增重复」。"""
    import tempfile
    ok = 0
    bad = 0
    with tempfile.TemporaryDirectory() as td:
        root = Path(td)
        for name, cfgsha in (("PTEST-0001", "aaaa1111bbbb"), ("PTEST-0002", "aaaa1111bbbb"),
                             ("PTEST-0003", "cccc2222dddd")):
            d = root / name
            d.mkdir()
            (d / "config.json").write_text('{"x":1}', encoding="utf-8")
            (d / "package.json").write_text(json.dumps(
                {"config_sha256": cfgsha}), encoding="utf-8")
        groups, n = scan(root)
        dups = {s: v for s, v in groups.items() if len(v) > 1}
        cond1 = n == 3 and len(groups) == 2 and len(dups) == 1
        print(f"[{'OK ' if cond1 else 'MIS'}] S1 造 3 包 / 2 配置 → 识别 1 组重复（实得 {n}/{len(groups)}/{len(dups)}）")
        ok += 1 if cond1 else 0
        bad += 0 if cond1 else 1
        cond2 = "aaaa1111bbbb" not in KNOWN_DUP
        print(f"[{'OK ' if cond2 else 'MIS'}] S2 新 sha 不在基线 → 必判红（逻辑依赖这一条）")
        ok += 1 if cond2 else 0
        bad += 0 if cond2 else 1
    print()
    print(f"控制组 {ok}/{ok + bad}")
    return 0 if bad == 0 else 1


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--inventory", action="store_true")
    ap.add_argument("--selftest", action="store_true", help="控制组：造一组新克隆必须判红")
    ap.add_argument("--root", default="", help="控制组用的包目录")
    a = ap.parse_args()
    if a.selftest:
        return selftest()

    groups, n = scan(Path(a.root) if a.root else None)
    dups = {s: v for s, v in groups.items() if len(v) > 1}
    print(f"包 {n} 个 / 不同配置 {len(groups)} 份 / 重复配置组 {len(dups)} 组")
    for s, v in sorted(dups.items()):
        tag = "已知基线" if s in KNOWN_DUP else "**新增重复**"
        print(f"  [{tag}] {s}… × {len(v)}：{v}")

    bad = []
    for s, v in dups.items():
        if s not in KNOWN_DUP:
            bad.append(f"新增重复组 {s}×{len(v)}：{v}（扩池必须走 c/expand_pool.py 并换配置）")
        else:
            extra = set(v) - KNOWN_DUP[s]
            if extra:
                bad.append(f"基线组 {s} 又多了包：{sorted(extra)}（原 {sorted(KNOWN_DUP[s])}）")

    if a.inventory:
        out = QUANT / "docs" / "pkg_pool_inventory.md"
        lines = ["# 包池清册（自动生成，勿手改）", "",
                 f"- 生成命令：`python scripts/check_pkg_pool_duplicates.py --inventory`",
                 f"- 包 {n} 个 / 不同配置 {len(groups)} 份 / 重复配置组 {len(dups)} 组", "",
                 "| 配置 sha（前 12） | 包数 | 包号 | 状态 |", "|---|---|---|---|"]
        for s, v in sorted(groups.items(), key=lambda kv: (-len(kv[1]), kv[0])):
            status = "唯一" if len(v) == 1 else ("已知克隆（P03）" if s in KNOWN_DUP else "**新增重复**")
            lines.append(f"| `{s}` | {len(v)} | {'、'.join(v)} | {status} |")
        lines += ["", "> 对外口径只能写「{} 个包 / {} 份不同配置」，不许把包数当策略套数。".format(n, len(groups))]
        out.write_text("\n".join(lines) + "\n", encoding="utf-8")
        print(f"\n清册已写 {out}")

    if bad:
        print("\n[FAIL]")
        for b in bad:
            print("  -", b)
        return 1
    print("\n[PASS] 只有已知的 1 组克隆，没有新增重复")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
