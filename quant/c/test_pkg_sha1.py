# -*- coding: utf-8 -*-
"""PKG-SHA1-3 反例测试：出包链路的四类"同类操作必须拦得住"。

    python -m c.test_pkg_sha1     # 全部反例都被拦住 → exit 0；放跑任何一条 → exit 1

对应 task_card_34 的 PKG-SHA1-1~4（第 1 个不同配置 = 注册表 1 号包
ma_cross fast=5/slow=20/510300.SH，cfg_id=8d63942ed08d）。

反例清单（每条都先制造违规，再断言**判据拦得住**，而不是断言脚本不炸）：
  CE1 缺槽位的非法 cfg → build 拒绝渲染（exit != 0）            [对应 STEP1]
  CE2 篡改 qa_trace.md → verify-trace 逐字节比对 FAIL           [对应 STEP2]
  CE3 篡改 strategy.py 字节 → check_pkg C5 sha 对不上 FAIL      [对应 STEP3]
  CE4 谎报 config_sha256 → check_pkg C4 FAIL（签名不许手改）    [对应 STEP4]
"""
from __future__ import annotations

import json
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

QUANT = Path(__file__).resolve().parents[1]
PY = QUANT / ".venv" / "Scripts" / "python.exe"
if not PY.exists():
    PY = Path(sys.executable)
PROTOTYPE = QUANT / "c" / "packages" / "P20261130-C-0013"


def _run(*argv: str) -> int:
    p = subprocess.run([str(PY), *argv], cwd=str(QUANT),
                       capture_output=True, text=True)
    return p.returncode


def _sandbox() -> Path:
    d = Path(tempfile.mkdtemp(prefix="pkgsha1_ce_")) / PROTOTYPE.name
    shutil.copytree(PROTOTYPE, d)
    return d


def main() -> int:
    res: list[tuple[str, bool, str]] = []
    ok_all = True

    def check(name: str, cond: bool, detail: str = "") -> None:
        nonlocal ok_all
        ok_all = ok_all and cond
        res.append((name, cond, detail))

    if not (PROTOTYPE / "package.json").exists():
        print(f"!! 原型包不存在：{PROTOTYPE}（先跑 PKG-SHA1-1 的出包命令）")
        return 1

    # CE1 非法 cfg（缺 entry 槽位）
    cfg = json.loads((QUANT / "c" / "work" / "_pkgsha1_cfg.json")
                     .read_text(encoding="utf-8"))
    del cfg["slots"]["entry"]
    bad = QUANT / "c" / "work" / "_pkgsha1_bad_cfg.json"
    bad.write_text(json.dumps(cfg, ensure_ascii=False, indent=2) + "\n",
                   encoding="utf-8")
    rc = _run("-m", "c.build", "--cfg", str(bad))
    check("CE1 缺槽位 cfg 被拒（exit!=0）", rc != 0, f"exit={rc}")

    # CE2 篡改 qa_trace.md
    d = _sandbox()
    q = d / "qa_trace.md"
    q.write_text(q.read_text(encoding="utf-8") + "| 篡改 |\n",
                 encoding="utf-8", newline="\n")
    rc = _run("-m", "c.build", "--verify-trace", str(d))
    check("CE2 篡改回溯表被 verify-trace 拦下（exit!=0）", rc != 0, f"exit={rc}")

    # CE3 篡改 strategy.py 字节
    d = _sandbox()
    s = d / "strategy.py"
    s.write_text(s.read_text(encoding="utf-8") + "\n# tampered\n",
                 encoding="utf-8", newline="\n")
    rc = _run("-m", "c.build", "--check", str(d))
    check("CE3 篡改产物被 check_pkg C5 拦下（exit!=0）", rc != 0, f"exit={rc}")

    # CE4 谎报 config_sha256
    d = _sandbox()
    pj_path = d / "package.json"
    pj = json.loads(pj_path.read_text(encoding="utf-8"))
    pj["config_sha256"] = "0" * 64
    pj_path.write_text(json.dumps(pj, ensure_ascii=False, indent=2) + "\n",
                       encoding="utf-8", newline="\n")
    rc = _run("-m", "c.build", "--check", str(d))
    check("CE4 谎报 config_sha256 被 check_pkg C4 拦下（exit!=0）", rc != 0, f"exit={rc}")

    for name, ok, det in res:
        print(f"{'PASS' if ok else 'FAIL'} {name}" + (f"  | {det}" if det else ""))
    print(f"\n{sum(1 for _, ok, _ in res if ok)}/{len(res)} PASS")
    return 0 if ok_all else 1


if __name__ == "__main__":
    sys.exit(main())
