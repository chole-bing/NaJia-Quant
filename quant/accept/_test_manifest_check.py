# -*- coding: utf-8 -*-
"""`quant/data/_test/` 逐文件指纹清单 —— 生成与比对（HR-01 裁定 C）。

清单：`quant/accept/_test_manifest.json`
  {"generated_at": ..., "dir": "data/_test", "files": [{path, sha256, bytes, mtime}]}

用法：
  python -m accept._test_manifest_check --build          # 生成/刷新清单
  python -m accept._test_manifest_check --check          # 比对，任何差异 exit 1
  python -m accept._test_manifest_check --check --manifest <临时清单>   # 反证用

比对红的三类：内容变了（sha256 不同）、文件多了、文件没了。
mtime 单独记为 changed_mtime（只提示，不单独判红——理由：复制/检出会改 mtime
但内容未变；内容才是证据）。
"""
from __future__ import annotations

import argparse
import hashlib
import json
from datetime import datetime, timedelta, timezone
from pathlib import Path

CST = timezone(timedelta(hours=8))
ROOT = Path(__file__).resolve().parents[1]
TEST_DIR = ROOT / "data" / "_test"
MANIFEST = ROOT / "accept" / "_test_manifest.json"


def _now() -> str:
    return datetime.now(CST).isoformat(timespec="seconds")


def sha256_file(p: Path) -> str:
    h = hashlib.sha256()
    with open(p, "rb") as f:
        for chunk in iter(lambda: f.read(1024 * 1024), b""):
            h.update(chunk)
    return h.hexdigest()


def scan(test_dir: Path = TEST_DIR) -> dict[str, dict]:
    out: dict[str, dict] = {}
    if not test_dir.is_dir():
        return out
    for p in sorted(test_dir.rglob("*")):
        if not p.is_file():
            continue
        rel = p.relative_to(test_dir).as_posix()
        st = p.stat()
        out[rel] = {
            "path": rel,
            "sha256": sha256_file(p),
            "bytes": st.st_size,
            "mtime": datetime.fromtimestamp(st.st_mtime, CST).isoformat(timespec="seconds"),
        }
    return out


def build(manifest: Path = MANIFEST) -> dict:
    files = scan()
    doc = {
        "schema": "test_manifest/v1",
        "generated_at": _now(),
        "dir": "data/_test",
        "file_count": len(files),
        "files": list(files.values()),
    }
    manifest.parent.mkdir(parents=True, exist_ok=True)
    manifest.write_text(json.dumps(doc, ensure_ascii=False, indent=2), encoding="utf-8")
    return doc


def check(manifest: Path = MANIFEST) -> tuple[bool, dict]:
    if not manifest.is_file():
        return False, {"error": f"清单不存在：{manifest}，先跑 --build"}
    old = json.loads(manifest.read_text(encoding="utf-8"))
    old_map = {f["path"]: f for f in old.get("files", [])}
    new_map = scan()

    changed = [r for r in old_map.keys() & new_map.keys()
               if old_map[r]["sha256"] != new_map[r]["sha256"]]
    mtime_only = [r for r in old_map.keys() & new_map.keys()
                  if old_map[r]["sha256"] == new_map[r]["sha256"]
                  and old_map[r].get("mtime") != new_map[r].get("mtime")]
    missing = sorted(old_map.keys() - new_map.keys())
    added = sorted(new_map.keys() - old_map.keys())
    ok = not (changed or missing or added)
    return ok, {
        "ok": ok,
        "manifest": str(manifest),
        "generated_at": old.get("generated_at"),
        "files": len(new_map),
        "changed_sha256": changed,
        "changed_mtime_only": mtime_only,
        "missing": missing,
        "added": added,
    }


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--build", action="store_true")
    ap.add_argument("--check", action="store_true")
    ap.add_argument("--manifest", default=str(MANIFEST))
    a = ap.parse_args(argv)
    m = Path(a.manifest)
    if a.build:
        doc = build(m)
        print(f"BUILT {m} files={doc['file_count']}")
        for f in doc["files"]:
            print(f"  {f['path']}\t{f['bytes']}\t{f['sha256'][:16]}")
        return 0
    ok, rep = check(m)
    print(json.dumps(rep, ensure_ascii=False, indent=2))
    print("RESULT:", "GREEN 指纹一致" if ok else "RED 测试集指纹不一致")
    return 0 if ok else 1


if __name__ == "__main__":
    raise SystemExit(main())
