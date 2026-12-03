# -*- coding: utf-8 -*-
"""第 8 步 · 归档：把本轮产物整份拷进 state/loop/archive/round49_<ts>/。

为什么要有归档而不是让文件自己混在一起
------------------------------------
一落盘就分不清「本轮产物」和「上轮残留」。历史上就吃过这个：
r41 的 closed 里混着 r40 的条目，跨轮对账全靠人记。
归档是「本轮到此刻为止的定格」，下一轮查证先看归档，不看活动目录。

注意：归档只**读**活动目录、只**写** archive/ 下的副本，不改任何判据输入。
所以它不构成 G28 意义上的「改产物」——但仍会登记到 post_gate_writes 里，不装没发生。

用法：
    .venv/Scripts/python.exe scripts/archive_round.py --round 49
"""
import argparse
import json
import shutil
import sys
from datetime import datetime, timedelta, timezone
from pathlib import Path

QUANT = Path(__file__).resolve().parent.parent
SD = QUANT / "state" / "loop"
TZ = timezone(timedelta(hours=8))

PATTERNS = [
    "task_card_*.json", "evidence_*.json", "recheck_*.json", "result_*.json",
    "issues_*.json", "report_*.md", "gate_*.json", "probe_report_*.json",
    "param_gap_*.md", "loop_state.json",
]


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--round", type=int, required=True)
    args = ap.parse_args()
    n = args.round

    ts = datetime.now(TZ).strftime("%Y%m%dT%H%M%S")
    out = SD / "archive" / ("round%d_%s" % (n, ts))
    out.mkdir(parents=True, exist_ok=True)

    copied, missing = [], []
    for pat in PATTERNS:
        for p in sorted(SD.glob(pat)):
            if p.parent != SD or not p.is_file():
                continue
            # 只归档本轮编号的，避免把上几轮的文件也拷进来
            if any(t in p.name for t in ("_bak_",)):
                continue
            # 只归档本轮编号的（`_49.` 与 `_49-` 两种写法都要算），
            # 也避免把上几轮的文件混进来。loop_state 是全局状态，单独放行。
            tagged = (("_%02d." % n) in p.name) or (("_%02d-" % n) in p.name)
            if not tagged and p.name != "loop_state.json":
                continue
            shutil.copy2(p, out / p.name)
            copied.append(p.name)

    manifest = {
        "round": n,
        "archived_at": datetime.now(TZ).isoformat(timespec="seconds"),
        "source": str(SD),
        "files": copied,
        "note": "本轮产物定格；只读活动目录，不改任何判据输入",
    }
    (out / "_archive_manifest.json").write_text(
        json.dumps(manifest, ensure_ascii=False, indent=1), encoding="utf-8", newline="\n")

    print("[OK] 归档 %d 个文件 → %s" % (len(copied), out))
    for f in copied:
        print("     " + f)
    if not copied:
        print("[WARN] 一个文件都没归档，检查 PATTERNS 与本轮编号是否匹配")
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
