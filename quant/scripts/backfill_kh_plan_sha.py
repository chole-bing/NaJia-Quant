# -*- coding: utf-8 -*-
"""HR-32：给 c/packages/*/kh_plan.json 补 source_sha256，并全量复算校验。

背景：acceptance 写着「c/packages 下每个 kh_plan.json 带 source_sha256 且与真源一致」，
但实测 24/24 都没有这个字段（裁定却标了 applied=true）。这里先把生成器补上
（c/kh_plan.py: from_slots 落证 + verify_sources 复算、c/build.py C12 接线），
再对存量包做一次性补证，最后用同一套 verify 逻辑全量复算。

用法：
    .venv/Scripts/python.exe scripts/backfill_kh_plan_sha.py --check   # 只读，退出码即结论
    .venv/Scripts/python.exe scripts/backfill_kh_plan_sha.py --write   # 补证（先备份）
退出码：0 = 全部带指纹且一致；1 = 有包缺指纹或漂移；2 = 无可判目录
"""
from __future__ import annotations

import argparse
import hashlib
import json
import shutil
import sys
from datetime import datetime
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from c import kh_plan as KP  # noqa: E402

PKG_DIR = ROOT / "c" / "packages"
BAK = Path("E:/_NAJIA_ARCHIVE")


def load(p: Path) -> dict:
    return json.loads(p.read_text(encoding="utf-8"))


def dump(p: Path, d: dict) -> None:
    p.write_text(json.dumps(d, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")


def counter_drift() -> int:
    """反例：改动真源（param_ref.py 追加一行注释）而不更新副本 → 必须全量判红并点名。

    固化成一个开关的理由同项目宪法第 8 条：写不出可复现命令的判据不算判据。
    这里带 try/finally 还原，避免中途异常把真源留在被改状态。
    """
    target = ROOT / "c" / "param_ref.py"
    orig = target.read_bytes()
    try:
        target.write_bytes(orig + b"\n# HR-32 drift counter-example (temporary)\n")
        rc = main(["--check"])
    finally:
        target.write_bytes(orig)
        _h = hashlib.sha256(orig).hexdigest()[:12]
        print(f"已还原 {target.relative_to(ROOT)}（sha {_h}）")
    want = 1
    print(f"[反例] --check exit={rc}（期望 {want}）")
    if rc != want:
        print("[反例] FAIL：真源变了副本没跟上，居然没判红")
        return 1
    print("[反例] PASS：真源漂移被抓到并点名，还原后回到绿")
    return 0


def main(argv: list[str]) -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--check", action="store_true", help="只读校验")
    ap.add_argument("--write", action="store_true", help="补写 source_sha256（自动备份）")
    ap.add_argument("--counter-drift", action="store_true",
                    help="反例：改真源不改副本，必须判红（跑完自动还原）")
    a = ap.parse_args(argv)

    if a.counter_drift:
        return counter_drift()

    plans = sorted(PKG_DIR.glob("*/kh_plan.json"))
    if not plans:
        print(f"[BLOCKED] {PKG_DIR} 下没有 kh_plan.json，无法判定")
        return 2
    print(f"kh_plan 共 {len(plans)} 份")

    if a.write:
        ts = datetime.now().strftime("%Y%m%dT%H%M%S")
        bak_dir = BAK / f"kh_plan_before_sha_{ts}"
        bak_dir.mkdir(parents=True, exist_ok=True)
        for p in plans:
            shutil.copy2(p, bak_dir / f"{p.parent.name}.kh_plan.json")
        print(f"备份 → {bak_dir}")
        now_digests = KP.source_digests()
        if not now_digests:
            print("[FAIL] 一个真源都没找到，拒绝写入（不许写空指纹糊过去）")
            return 1
        for p in plans:
            d = load(p)
            # 每个包的真源不止那两张全局文件：还含它自己那块骨架。
            # 从包内 config.json 取 strategy_type，否则骨架指纹漏登（等于少证一半）。
            st = None
            cfgp = p.parent / "config.json"
            if cfgp.exists():
                try:
                    st = load(cfgp).get("strategy_type")
                except Exception:  # noqa: BLE001
                    st = None
            dig = KP.source_digests(st) if st else now_digests
            d["source_sha256"] = dict(dig)
            dump(p, d)
        print(f"已给 {len(plans)} 份写入 source_sha256（按包各自 strategy_type 取骨架）")

    miss, drift, ok = [], [], 0
    for p in plans:
        d = load(p)
        rel = str(p.parent.name)
        if not isinstance(d.get("source_sha256"), dict) or not d.get("source_sha256"):
            miss.append(rel)
            continue
        try:
            KP.verify_sources(d)
            ok += 1
        except KP.SourceDriftError as e:
            drift.append(f"{rel}: {e}")

    print(f"带指纹且一致 {ok}/{len(plans)}｜缺指纹 {len(miss)}｜漂移 {len(drift)}")
    for r in miss:
        print("  [MISS]", r)
    for r in drift:
        print("  [DRIFT]", r)

    if miss or drift:
        print("[FAIL] 未达 acceptance 第 2 条（每个 kh_plan 带 source_sha256 且与真源一致）")
        return 1
    print("[PASS] 全部 kh_plan 带 source_sha256 且与真源一致")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
