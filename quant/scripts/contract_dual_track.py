"""契约双轨（UNFREEZE-R15-05 的第 2 轨：备份盘可核）。

第 1 轨（r35 已做）：`state/loop/contract_manifest_35.json` 只有**清单**——记了
每个契约文件的 sha256，但没有留副本。于是「清单说 sha=X」这件事只能证明文件现在是 X，
证明不了「昨天是 X」：文件被改了，清单跟着重生成一遍，历史就没了。

第 2 轨要解决的是：**变更必须留痕且可复原**。
  · 每次 `--snapshot` 把契约文件原样复制到 `state/loop/contract_snapshot/<round>/`
  · 清单里同时记 `sha256`（工作区）与 `snapshot`（副本相对路径）
  · `--verify` 同时校两件事：
      ① 工作区 vs 清单 → 列出「本轮之后又改了哪些文件」（这叫 drift，不是失败）
      ② 副本 vs 清单 → 副本被谁动过/丢了（这才是失败：备份不可信了）

为什么 drift 不算失败：契约本来就该能改，改完重 snapshot 即可。把 drift 判成红，
下一轮所有人都会去 `--snapshot` 一把过，备份盘就变成了「跟工作区一样的第二份工作区」，
一点用都没有。**红只留给「副本与清单对不上」**——那说明备份本身坏了。

用法
----
    python scripts/contract_dual_track.py --snapshot --round 48
    python scripts/contract_dual_track.py --verify            # 0=一致 / 1=副本受损
"""
from __future__ import annotations

import argparse
import hashlib
import json
import shutil
import sys
from datetime import datetime
from pathlib import Path

QUANT = Path(__file__).resolve().parent.parent
ROOT = QUANT.parent
SD = QUANT / "state" / "loop"
SNAP_ROOT = SD / "contract_snapshot"
MANIFEST = SD / "contract_manifest_48.json"

CONTRACTS = [
    "quant/accept/check.py",
    "quant/accept/_loop_gate.py",
    "quant/accept/params.yaml",
    "quant/d/config.yaml",
    "quant/e/config.py",
    "quant/d/f/registry.yaml",
]
CONTRACTS += [f"_AGENT-LOOP/contracts/{p.name}"
              for p in sorted((ROOT / "_AGENT-LOOP" / "contracts").glob("*.md"))]


def sha(p: Path) -> str:
    return hashlib.sha256(p.read_bytes()).hexdigest()


def snapshot(round_no: int) -> int:
    dst_dir = SNAP_ROOT / f"r{round_no}"
    rows, missing = [], []
    for rel in CONTRACTS:
        src = ROOT / rel
        if not src.is_file():
            missing.append(rel)
            continue
        dst = dst_dir / rel.replace("/", "__")
        dst.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(src, dst)
        rows.append({"path": rel, "sha256": sha(src), "bytes": src.stat().st_size,
                     "snapshot": str(dst.relative_to(ROOT)).replace("\\", "/")})
    doc = {"doc": "契约双轨清单（UNFREEZE-R15-05 第 2 轨）：工作区 sha + 备份副本路径",
           "round": round_no, "generated_by": "scripts/contract_dual_track.py",
           "generated_at": datetime.now().astimezone().isoformat(timespec="seconds"),
           "missing": missing, "files": rows}
    MANIFEST.write_text(json.dumps(doc, ensure_ascii=False, indent=1), encoding="utf-8")
    print(f"已快照 {len(rows)} 个契约文件 → {dst_dir.relative_to(ROOT)}")
    if missing:
        print(f"[WARN] {len(missing)} 个契约文件不存在，未入轨：{missing}")
    print(f"已写 {MANIFEST.relative_to(ROOT)}")
    return 0


def verify() -> int:
    if not MANIFEST.is_file():
        print(f"[FAIL] 清单不存在：{MANIFEST}")
        return 1
    doc = json.loads(MANIFEST.read_text(encoding="utf-8-sig"))
    drift, corrupt, gone = [], [], []
    for r in doc.get("files") or []:
        w = ROOT / r["path"]
        s = ROOT / r["snapshot"]
        if not s.is_file():
            gone.append(r["path"])
            continue
        if sha(s) != r["sha256"]:
            corrupt.append(f"{r['path']}（副本 sha 对不上清单）")
        if not w.is_file():
            drift.append(f"{r['path']}（工作区已删除）")
        elif sha(w) != r["sha256"]:
            drift.append(r["path"])
    print(f"契约文件 {len(doc.get('files') or [])} 个")
    if drift:
        print(f"[DRIFT] 快照之后工作区改过 {len(drift)} 个（需重新 --snapshot 才有新基线）：")
        for d in drift:
            print(f"        - {d}")
    if gone:
        print(f"[FAIL] 副本丢失 {len(gone)} 个：{gone}")
    if corrupt:
        print(f"[FAIL] 副本内容被改 {len(corrupt)} 个：{corrupt}")
    if gone or corrupt:
        print("结论：FAIL（备份盘不可信）")
        return 1
    print("结论：PASS（副本与清单逐文件 sha 一致）")
    return 0


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--snapshot", action="store_true")
    ap.add_argument("--verify", action="store_true")
    ap.add_argument("--round", type=int, default=48)
    a = ap.parse_args()
    if a.snapshot:
        return snapshot(a.round)
    if a.verify:
        return verify()
    print(__doc__)
    return 2


if __name__ == "__main__":
    sys.exit(main())
