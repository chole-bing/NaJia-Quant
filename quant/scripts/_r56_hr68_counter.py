# -*- coding: utf-8 -*-
"""HR-68 反例固化：把某块数据源改名 → 该块必须 missing + 指名，不许静默为空或 0。

为什么单独落一个脚本：acceptance 要「反例 cmd+out」，但原来那套是几条内联 python
拼出来的，下次没人复现得了。按项目宪法第 8 条（发现 bug 必须固化成探针，
写不出可复现命令 = 没定义清楚），这里给一条能跑的命令。

用法：
    .venv/Scripts/python.exe scripts/_r56_hr68_counter.py
退出码：0 = 反例按预期判红且指名；1 = 反例没判红（判据失效）；2 = 接口不可达
"""
from __future__ import annotations

import json
import subprocess
import sys
import tempfile
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
PY = str(ROOT / ".venv" / "Scripts" / "python.exe")
URL = "http://127.0.0.1:8877/api/overview"
TARGET = "ov-market"          # 被改名的块
FAKE = "breadth_daily_RENAMED.parquet"


def main() -> int:
    try:
        raw = urllib.request.urlopen(URL, timeout=20).read()
    except Exception as exc:  # noqa: BLE001
        print("[BLOCKED] 接口不可达 %s：%s: %s" % (URL, type(exc).__name__, exc))
        return 2
    doc = json.loads(raw)
    blocks = ((doc.get("data") or {}).get("sources") or {}).get("blocks") or {}
    if TARGET not in blocks:
        print("[BLOCKED] 快照里没有 %s，无法造反例" % TARGET)
        return 2
    before = blocks[TARGET].get("source")
    blocks[TARGET]["source"] = FAKE
    blocks[TARGET]["source_path"] = "E:/nonexistent/" + FAKE
    tmp = Path(tempfile.gettempdir()) / "hr68_counter_snapshot.json"
    tmp.write_text(json.dumps(doc, ensure_ascii=False), encoding="utf-8")

    print("[反例] %s.source: %r → %r（模拟源文件被改名）" % (TARGET, before, FAKE))
    r = subprocess.run([PY, "scripts/check_overview_blocks.py", "--json", str(tmp)],
                       cwd=str(ROOT), capture_output=True, text=True,
                       encoding="utf-8", errors="replace")
    out = (r.stdout or "") + (r.stderr or "")
    print(out.rstrip())
    print("[反例] check_overview_blocks exit=%d（期望 1）" % r.returncode)

    ok = r.returncode == 1 and TARGET in out and FAKE in out
    if ok:
        print("[反例] PASS：判红 + 点名 %s + 点名缺失源 %s" % (TARGET, FAKE))
        return 0
    print("[反例] FAIL：没按预期判红或没指名（exit=%d）" % r.returncode)
    return 1


if __name__ == "__main__":
    sys.exit(main())
