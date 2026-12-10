# -*- coding: utf-8 -*-
"""_selftest_p17.py · P17（交易通道与限制/计划/分析快照）的反例控制组

为什么需要
----------
探针没有反例，就只能证明「它现在报绿」，证明不了「它会不会报红」——
一条恒绿的探针和一条恒红的探针一样，都不携带信息。P17 由 内部编号 审核新建，
代码里已留好 NAJIA_GATE_DIR / NAJIA_D_OUT / NAJIA_BROKER_CFG 三个注入点
（就是为控制组准备的），但一直没有对应的反例脚本，本文件补上。

控制组（每个都用临时目录真跑子进程，不 mock）：
  C1 缺 broker_config.json              → 期望 exit 2（BLOCKED，不许当绿）
  C2 channel 写成不认识的值              → 期望 exit 1（RED）
  C3 d/gate 下出现 `import requests`     → 期望 exit 1（RED，防偷偷发单）
  C4 d/out 里没有任何 limits_*.json      → 期望 exit 1（RED）

用法：
  .venv/Scripts/python.exe scripts/probes/_selftest_p17.py
退出码 0 = 四组全对；1 = 有不符合
"""
from __future__ import annotations

import json
import os
import subprocess
import sys
import tempfile
from pathlib import Path

QUANT = Path(__file__).resolve().parents[2]
PROBE = QUANT / "scripts" / "probes" / "p17_trade_channel.py"


def run_probe(gate: Path, out: Path, broker: Path) -> int:
    env = dict(os.environ)
    env["NAJIA_GATE_DIR"] = str(gate)
    env["NAJIA_D_OUT"] = str(out)
    env["NAJIA_BROKER_CFG"] = str(broker)
    r = subprocess.run([sys.executable, str(PROBE)], capture_output=True, text=True,
                       env=env, timeout=120)
    return r.returncode


def case(name: str, setup, want: int, why: str) -> bool:
    with tempfile.TemporaryDirectory() as td:
        root = Path(td)
        gate, out, broker = root / "gate", root / "out", root / "gate" / "broker_config.json"
        gate.mkdir()
        out.mkdir()
        setup(gate, out, broker)
        got = run_probe(gate, out, broker)
    ok = (got == want)
    print("[%s] %s\n      exit=%d（期望 %d）%s" % ("OK  " if ok else "FAIL", name, got, want,
                                                  "" if ok else " ← " + why))
    return ok


def _c1(gate, out, broker):
    """什么都不建：broker_config.json 缺失。"""
    return


def _c2(gate, out, broker):
    broker.write_text(json.dumps({"channel": "telepathy"}), encoding="utf-8")


def _c3(gate, out, broker):
    broker.write_text(json.dumps({"channel": "local_csv"}), encoding="utf-8")
    (gate / "sneaky.py").write_text("import requests\n", encoding="utf-8")


def _c4(gate, out, broker):
    broker.write_text(json.dumps({"channel": "local_csv"}), encoding="utf-8")


def main() -> int:
    if not PROBE.is_file():
        print("[FAIL] 探针文件不存在：%s" % PROBE)
        return 1
    cases = [
        ("C1 缺 broker_config.json → BLOCKED", _c1, 2, "缺配置必须 exit 2，不许当绿"),
        ("C2 channel 非法 → RED", _c2, 1, "通道语义不明必须判红"),
        ("C3 d/gate 下 import requests → RED", _c3, 1, "防偷偷发单"),
        ("C4 无 limits_*.json → RED", _c4, 1, "看板无限制快照必须判红"),
    ]
    bad = 0
    for name, setup, want, why in cases:
        if not case(name, setup, want, why):
            bad += 1
    print("-" * 66)
    print("控制组 %d 个，失败 %d 个" % (len(cases), bad))
    return 0 if bad == 0 else 1


if __name__ == "__main__":
    sys.exit(main())
