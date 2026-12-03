"""R13-01 · baseline.json 唯一写入者（DR13-05，老板 2026-11-25 裁定 A）。

问题：quant/state/loop/baseline.json 里的 selftest.total / selftest_source / self_check
三处数字，之前是**人手**写的，第 13 轮就出现过三处互相矛盾（370/368）。
裁定 A：这个文件只由脚本写——跑完 _selftest_all 直接把真实输出 dump 进去，
人手不得编辑；文件头写生成命令与时间。

本脚本做的事（只有这一件）：
  1. 真跑 `python -m _selftest_all`（工作目录 quant/，沿用当前 KH_DATA_ROOT）；
  2. 从输出里取「合计 P/T」那一行，取不到或退出码非 0 就拒绝写文件（exit 2）；
  3. 用旧文件当模板保留环境/轮次等人工登记的上下文，只把 selftest 三处数字、
     self_check、selftest_source、时间戳换成本次实跑的值，并在**文件头**写入
     generated_by / generated_at / generate_cmd 三个字段。

不改任何判定阈值、不改检查集合、不改 _selftest_all.py。

用法：
  python scripts/write_baseline.py            # 跑自检并重写 baseline.json
  python scripts/write_baseline.py --check    # 只比对现有文件与本次实跑是否一致，不写
"""
from __future__ import annotations

import argparse
import io
import json
import os
import re
import subprocess
import sys
from datetime import datetime
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]                 # quant/
TARGET = ROOT / "state" / "loop" / "baseline.json"
SELFTEST = ROOT / "_selftest_all.py"

TOTAL_RE = re.compile(r"合计\s*(\d+)\s*/\s*(\d+)")
FAIL_GROUP_RE = re.compile(r"失败组：(\[.*\])\s*$", re.M)


def now_iso() -> str:
    return datetime.now().astimezone().strftime("%Y-%m-%dT%H:%M:%S+08:00")


def run_selftest() -> tuple[int, str, str]:
    cmd = [sys.executable, "-m", "_selftest_all"]
    env = dict(os.environ)
    env.setdefault("PYTHONIOENCODING", "utf-8")
    env.setdefault("PYTHONUTF8", "1")
    proc = subprocess.run(cmd, cwd=str(ROOT), env=env, capture_output=True)
    out = proc.stdout.decode("utf-8", errors="replace") + proc.stderr.decode("utf-8", errors="replace")
    # 记录用相对路径，避免把本机绝对路径写进仓库里的文件
    shown = Path(os.path.relpath(sys.executable, ROOT.parent)).as_posix()
    return proc.returncode, out, f"{shown} -m _selftest_all"


def parse(out: str) -> tuple[int, int, list[str]]:
    hits = TOTAL_RE.findall(out)
    if not hits:
        raise SystemExit("REFUSE: 自检输出里找不到「合计 P/T」行，拒绝写 baseline.json")
    passed, total = (int(x) for x in hits[-1])
    groups = FAIL_GROUP_RE.findall(out)
    failed = json.loads(groups[-1]) if groups else []
    return total, passed, failed


def build(out: str, rc: int, cmd: str, started: str) -> dict:
    total, passed, failed = parse(out)
    if rc != 0:
        raise SystemExit(f"REFUSE: _selftest_all 退出码 {rc}，自检未全通过，拒绝把红写成 baseline")
    if passed != total:
        raise SystemExit(f"REFUSE: 实跑 {passed}/{total} 未全通过，拒绝写 baseline")
    old = json.load(io.open(TARGET, encoding="utf-8")) if TARGET.exists() else {}
    merged = {"generated_by": "quant/scripts/write_baseline.py",
              "generated_at": started,
              "generate_cmd": cmd + "（cwd=quant/，KH_DATA_ROOT 沿用进程环境）",
              "human_edit_forbidden": "本文件只由上述命令生成；要改数字请改 selftest 或重跑，不要手改"}
    for k, v in old.items():
        merged.setdefault(k, v)
    merged["ts"] = started
    merged["selftest"] = {"total": total, "pass": passed, "failed": failed}
    merged["selftest_source"] = (
        f"{started} 由 {cmd} 实跑（cwd=quant/），末行「合计 {passed}/{total}」+「全部通过。」，EXIT={rc}。"
        "非引用任何历史记录。")
    merged["self_check"] = f"pass({passed}) + len(failed)({len(failed)}) == total({total}) → 自洽"
    merged["baseline_updated_at"] = now_iso()
    return merged


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--check", action="store_true", help="只比对，不写文件")
    args = ap.parse_args()

    started = now_iso()
    rc, out, cmd = run_selftest()
    print(out[-2000:])
    payload = build(out, rc, cmd, started)

    if args.check:
        cur = json.load(io.open(TARGET, encoding="utf-8"))
        same = (cur.get("selftest") == payload["selftest"]
                and cur.get("self_check") == payload["self_check"])
        print(f"CHECK: 现有文件与本次实跑 {'一致' if same else '不一致'}")
        return 0 if same else 1

    TARGET.parent.mkdir(parents=True, exist_ok=True)
    TARGET.write_text(json.dumps(payload, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(f"WROTE {TARGET.relative_to(ROOT.parent)}  selftest={payload['selftest']}")
    print(f"  self_check: {payload['self_check']}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
