"""包池配置去重体检（P03 已知缺陷的守卫）。

为什么要这条
------------
`c/packages` 里有 5 个包共用同一份配置（config_sha256=d8464ddf…），这就是探针 P03
长期说的「16 个包 = 已开发 2 套策略」。它带来两个真实后果：
  ① 「包数」被当成「策略供给」向上汇报，实际可交付策略数远小于包数；
  ② 参数多样性扫描（TU）在重复配置上跑，delta 恒为 0，人却以为做了网格。

判据分两档，不混
----------------
· **扩池包（15 号之后新增的，见 state/pkg_pool_map.json）**：必须与任何存量包配置不同。
  一旦重复 → exit=1，这属于「这一轮把复制当交付」，必须挡。
· **存量包（P20261130 那批）**：已知缺陷，只报 WARN 不判红 —— 判红会变成一条永远关不掉的
  红灯，红灯天天亮就等于没有红灯。真实口径写进输出，让「16 包 / 2 套」不再被含糊描述。

用法
----
    python scripts/check_pkg_pool_integrity.py        # 0=通过（含 WARN）/ 1=扩池包重复
"""
from __future__ import annotations

import json
import sys
from collections import defaultdict
from pathlib import Path

QUANT = Path(__file__).resolve().parent.parent
PKGS = QUANT / "c" / "packages"
MAP = QUANT / "state" / "pkg_pool_map.json"


def main() -> int:
    rows = []
    for p in sorted(PKGS.glob("*/package.json")):
        try:
            d = json.loads(p.read_text(encoding="utf-8-sig"))
        except Exception as exc:  # noqa: BLE001
            print(f"[FAIL] {p.parent.name}/package.json 读不了：{exc}")
            return 1
        rows.append({"dir": p.parent.name, "sha": d.get("config_sha256"),
                     "type": d.get("strategy_type")})

    by_sha = defaultdict(list)
    for r in rows:
        by_sha[r["sha"]].append(r["dir"])

    new_dirs = set()
    if MAP.is_file():
        try:
            m = json.loads(MAP.read_text(encoding="utf-8-sig")).get("map") or {}
            new_dirs = {str(v).split("/")[-1] for v in m.values()}
        except Exception:  # noqa: BLE001
            new_dirs = set()

    n_dup_groups = sum(1 for v in by_sha.values() if len(v) > 1)
    print(f"包总数 {len(rows)}，不同配置 {len(by_sha)}，重复配置组 {n_dup_groups}，"
          f"扩池包 {len(new_dirs)} 个")

    bad = []
    for sha, dirs in sorted(by_sha.items(), key=lambda kv: -len(kv[1])):
        if len(dirs) <= 1:
            continue
        tag = "扩池" if any(d in new_dirs for d in dirs) else "存量"
        print(f"  [{tag}重复] {str(sha)[:12]}… × {len(dirs)}：{dirs}")
        if tag == "扩池":
            bad.append(dirs)

    if bad:
        print(f"[FAIL] 扩池包与其它包共用配置：{bad} → 扩池实为复制，不算新交付")
        return 1
    if n_dup_groups:
        print(f"[WARN] 存量有 {n_dup_groups} 组重复配置（P03 已知缺陷，未判红）。"
              f"对外口径必须写「{len(rows)} 个包 / {len(by_sha)} 份不同配置」，"
              f"不许把包数当策略套数")
    else:
        print("[OK] 无重复配置")
    return 0


if __name__ == "__main__":
    sys.exit(main())
