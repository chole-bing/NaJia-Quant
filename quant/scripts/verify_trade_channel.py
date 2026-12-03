"""P17 控制组（HR-115/116）。

一个只能变绿的探针等于没有探针。本脚本用**真数据 + 故障注入**验证它确实会红：

  S1 生产现状                      → 期望 0（GREEN）
  S2 缺 broker_config.json         → 期望 2（BLOCKED，不是绿）
  S3 channel 写成 ftp              → 期望 1（RED）
  S4 删掉 limits_*.json            → 期望 1（RED）
  S5 快照里单票上限 +0.05          → 期望 1（RED，复算对不上）
  S6 快照 analysis 清空            → 期望 1（RED，只给数字不给理由）
  S7 d/gate 里塞一个 import requests → 期望 1（RED，隐式下单）
  S8 LiveBroker 未配置时 submit    → 必须抛 BrokerNotConfigured（不能静默降级）

注入一律在临时副本上做（NAJIA_GATE_DIR / NAJIA_D_OUT / NAJIA_BROKER_CFG 三个环境变量），
不碰生产文件。跑完打印逐条期望 vs 实际，任何一条不符 exit=1。

用法：python scripts/verify_trade_channel.py
"""
from __future__ import annotations

import json
import os
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

QUANT = Path(__file__).resolve().parents[1]
PROBE = QUANT / "scripts" / "probes" / "p17_trade_channel.py"
PY = sys.executable
GATE = QUANT / "d" / "gate"
OUT = QUANT / "d" / "out"


def run_probe(env_extra: dict[str, str]) -> tuple[int, str]:
    env = dict(os.environ)
    env.update(env_extra)
    p = subprocess.run([PY, str(PROBE)], capture_output=True, text=True,
                       encoding="utf-8", errors="replace", env=env)
    return p.returncode, (p.stdout or "") + (p.stderr or "")


def _stage(tmp: Path) -> dict[str, str]:
    """把 gate 与 out 复制成两套可随意破坏的副本，返回环境变量。"""
    g = tmp / "gate"
    o = tmp / "out"
    shutil.copytree(GATE, g, ignore=shutil.ignore_patterns("__pycache__", "*_bak"))
    o.mkdir(parents=True, exist_ok=True)
    for f in OUT.glob("limits_*.json"):
        shutil.copy2(f, o / f.name)
    for f in OUT.glob("exec_receipt_*.json"):
        shutil.copy2(f, o / f.name)
    return {"NAJIA_GATE_DIR": str(g), "NAJIA_D_OUT": str(o),
            "NAJIA_BROKER_CFG": str(g / "broker_config.json")}


def _latest(out_dir: Path) -> Path:
    return sorted(out_dir.glob("limits_*.json"))[-1]


def _say(ok: bool, name: str, want: int, got: int, extra: str = "") -> bool:
    flag = "OK  " if ok else "FAIL"
    print(f"  [{flag}] {name}: 期望 exit={want} 实际={got}"
          + (f" ｜ {extra}" if extra else ""))
    return ok


def main() -> int:
    print("P17 控制组 —— 故障注入")
    tmp = Path(tempfile.mkdtemp(prefix="nj_p17_"))
    all_ok = True
    try:
        # S1 生产现状
        code, out = run_probe({})
        all_ok &= _say(code == 0, "S1 生产现状", 0, code,
                       "GREEN" if code == 0 else out.strip().splitlines()[0][:80])

        # S2 缺配置
        env2 = _stage(tmp / "s2")
        Path(env2["NAJIA_BROKER_CFG"]).unlink()
        code, _ = run_probe(env2)
        all_ok &= _say(code == 2, "S2 缺 broker_config.json", 2, code)

        # S3 channel 非法
        env3 = _stage(tmp / "s3")
        p = Path(env3["NAJIA_BROKER_CFG"])
        doc = json.loads(p.read_text(encoding="utf-8"))
        doc["channel"] = "ftp"
        p.write_text(json.dumps(doc, ensure_ascii=False, indent=2), encoding="utf-8")
        code, _ = run_probe(env3)
        all_ok &= _say(code == 1, "S3 channel=ftp", 1, code)

        # S4 无快照
        env4 = _stage(tmp / "s4")
        for f in Path(env4["NAJIA_D_OUT"]).glob("limits_*.json"):
            f.unlink()
        code, _ = run_probe(env4)
        all_ok &= _say(code == 1, "S4 删尽 limits_*.json", 1, code)

        # S5 单票上限被改大 0.05
        env5 = _stage(tmp / "s5")
        sp = _latest(Path(env5["NAJIA_D_OUT"]))
        snap = json.loads(sp.read_text(encoding="utf-8"))
        old = snap["limits"]["effective"]["max_symbol_pos"]
        snap["limits"]["effective"]["max_symbol_pos"] = round(float(old) + 0.05, 10)
        sp.write_text(json.dumps(snap, ensure_ascii=False, indent=2), encoding="utf-8")
        code, _ = run_probe(env5)
        all_ok &= _say(code == 1, f"S5 单票上限 {old}→{float(old) + 0.05:.4f}", 1, code)

        # S6 analysis 被清空
        env6 = _stage(tmp / "s6")
        sp = _latest(Path(env6["NAJIA_D_OUT"]))
        snap = json.loads(sp.read_text(encoding="utf-8"))
        snap["analysis"] = []
        sp.write_text(json.dumps(snap, ensure_ascii=False, indent=2), encoding="utf-8")
        code, _ = run_probe(env6)
        all_ok &= _say(code == 1, "S6 analysis 清空", 1, code)

        # S7 隐式下单客户端
        env7 = _stage(tmp / "s7")
        (Path(env7["NAJIA_GATE_DIR"]) / "sneaky_order.py").write_text(
            "import requests\n\ndef send():\n    return requests.post('https://broker.example/order')\n",
            encoding="utf-8")
        code, _ = run_probe(env7)
        all_ok &= _say(code == 1, "S7 gate 下 import requests", 1, code)

        # S8 实盘通道未配置必须抛错（不降级）
        sys.path.insert(0, str(QUANT))
        from d.gate.broker import BrokerNotConfigured, LiveBroker
        cfg = {"channel": "live", "live": {"enabled": False, "adapter": None,
                                           "endpoints": {}, "credentials_env": []}}
        raised = False
        try:
            LiveBroker(cfg).submit([{"symbol": "sh510300", "side": "buy",
                                     "qty": 100, "amount": 400.0}], as_of="2026-12-03")
        except BrokerNotConfigured:
            raised = True
        all_ok &= _say(raised, "S8 LiveBroker 未配置 submit 必抛错", 1, 1 if raised else 0,
                       "未降级到 local_csv" if raised else "居然没抛错")
    finally:
        shutil.rmtree(tmp, ignore_errors=True)

    print("结论：", "全部符合预期" if all_ok else "有用例不符预期")
    return 0 if all_ok else 1


if __name__ == "__main__":
    sys.exit(main())
