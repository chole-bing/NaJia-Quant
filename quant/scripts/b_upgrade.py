"""R27-01（裁定 A_auto_chain）：点「升级正式包」时若 `b/packages` 为空，
先自动跑一次 translate（S3→S7），再 promote 最新包 —— 一条作业走完，不再让用户拿退出码 3。

为什么需要这一步：`b/package` 只认含 package.json 的单包目录；包里一个都没有时，
原来直接抛 NO_PKG。可用户点的是「升级」，他看到的是「失败」，而真正缺的是上游没出包。

行为约定：
  1. 有包 → 直接 promote 最新包（与旧行为一致，不再跑 translate）
  2. 没包 → 先 `b.batch run --from S3 --to S7`，再重新枚举；仍没包就把
     **每个工作项的终态码**打出来（X3 对拍不过 / X9 超边界 …），让「为什么没包」可读
  3. 任何一步失败都非 0 退出，不吞异常

退出码：0 升级成功；2 translate 失败；3 translate 完成但仍无可升级包；4 promote 失败。
"""
from __future__ import annotations

import argparse
import glob
import json
import os
import subprocess
import sys
from pathlib import Path

QUANT = Path(__file__).resolve().parents[1]
PY = QUANT / ".venv" / "Scripts" / "python.exe"
if not PY.exists():
    PY = Path(sys.executable)


def _packages() -> list[str]:
    return sorted(glob.glob(str(QUANT / "b" / "packages" / "*" / "package.json")))


def _terminal_states() -> list[str]:
    out = []
    for f in sorted(glob.glob(str(QUANT / "b" / "work" / "*" / "state.json"))):
        try:
            d = json.loads(Path(f).read_text(encoding="utf-8-sig"))
        except Exception:                                    # noqa: BLE001
            continue
        out.append(f"{Path(f).parent.name}={d.get('state')} {d.get('fail_reason') or d.get('reason') or ''}".strip())
    return out


def _run(argv: list[str], timeout: int) -> int:
    print("[b_upgrade] $", " ".join(argv), flush=True)
    p = subprocess.run(argv, cwd=str(QUANT), timeout=timeout)
    print(f"[b_upgrade] rc={p.returncode}", flush=True)
    return p.returncode


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--date", default="")
    ap.add_argument("--run-id", default="")
    a = ap.parse_args()

    pkgs = _packages()
    if not pkgs:
        print("[b_upgrade] b/packages 为空 → 先跑 translate（S3→S7），单飞锁由作业层保证", flush=True)
        rc = _run([str(PY), "-m", "b.batch", "run", "--from", "S3", "--to", "S7"], 900)
        pkgs = _packages()
        if not pkgs:
            print("[b_upgrade] translate 完成但**仍无可升级包**。各工作项终态：", flush=True)
            for line in _terminal_states():
                print("   -", line, flush=True)
            print("[b_upgrade] 结论：不是按钮坏了，是上游没有能出包的项（对拍未达阈值 / 超出模块边界）",
                  flush=True)
            return 3 if rc == 0 else 2

    pkg = str(Path(pkgs[-1]).parent)
    run_id = a.run_id or (f"ui-{a.date}" if a.date else "ui-auto")
    print(f"[b_upgrade] 升级 {Path(pkg).name}，run_id={run_id}", flush=True)
    rc = _run([str(PY), "-m", "b.batch", "promote-official", "--pkg", pkg,
               "--run-id", run_id, "--operator", "ui/job"], 300)
    return 0 if rc == 0 else 4


if __name__ == "__main__":
    sys.exit(main())
