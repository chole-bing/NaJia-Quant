# coding: utf-8
"""R46 · 证据采集（每条都现跑，记 cmd + 真实 exit + 输出尾部）。

规矩（承接 r45 的教训）：
  · 不许把「我上一条命令的输出」抄进证据——那是回忆，不是证据；
  · 每条必须有 exit code；超时/异常也如实记，不写成 OK；
  · 采集器只读，不改业务代码、不改产物（唯一写入是 evidence 文件本身）。

用法：python scripts/collect_evidence_r46.py [--write]
"""
from __future__ import annotations

import json
import subprocess
import sys
from pathlib import Path

QUANT = Path(__file__).resolve().parents[1]
PY = str(QUANT / ".venv" / "Scripts" / "python.exe")
SD = QUANT / "state" / "loop"


def run(cid: str, argv: list[str], timeout: int = 300, cwd: Path | None = None) -> dict:
    try:
        r = subprocess.run(argv, cwd=str(cwd or QUANT), capture_output=True, text=True,
                           encoding="utf-8", errors="replace", timeout=timeout)
        out = (r.stdout + r.stderr).strip()
        rc = r.returncode
    except subprocess.TimeoutExpired:
        out, rc = f"TIMEOUT after {timeout}s", 124
    tail = "\n".join(out.splitlines()[-12:])
    return {"id": cid, "cmd": " ".join(str(a) for a in argv), "exit": rc, "out": tail}


CASES: list[tuple[str, list[str], int]] = [
    # 1 指数通道：baostock 打死后仍能取到 ≥260 行、末行 12-01
    ("F-AKSHARE", [PY, "-c",
                   "import sys;sys.path.insert(0,'.')\n"
                   "from d.sources import s_baostock\n"
                   "s_baostock.fetch_many=lambda *a,**k:(_ for _ in ()).throw(RuntimeError('sim 10002007'))\n"
                   "from d.f.compute import build_market_frame\n"
                   "d=build_market_frame('2025-11-01','2026-12-01')\n"
                   "print('rows',len(d),'last',d['date'].max(),'amount_sum',round(float(d['amount'].sum())/1e12,2),'万亿')\n"
                   "print('index_close_last',round(float(d['index_close'].iloc[-1]),2))"], 300),
    # 2 指数通道 + 写盘护栏四反例
    ("F-SELFTEST", [PY, "scripts/selftest_market_frame.py"], 420),
    # 3 P06 四控制组（运行中/挂死/全绿/skipped）
    ("P06-SELFTEST", [PY, "scripts/selftest_probe_p06.py"], 300),
    # 4 看板横幅四反例（node）
    ("BANNER-SELFTEST", ["node", "scripts/selftest_probe_banner.mjs"], 180),
    # 5 横幅接口真实输出
    ("BANNER-API", [PY, "-c",
                    "import sys,json;sys.path.insert(0,'ui');sys.path.insert(0,'.')\n"
                    "from api import probe_api\n"
                    "d=probe_api.get_latest()\n"
                    "print('ok',d['ok'],'round',d.get('round'),'counts',d.get('counts'))\n"
                    "print('banner',d['banner']['tone'],'|',d['banner']['text'])"], 120),
    # 6 包线全池
    ("PKG-MATRIX", [PY, "-m", "c.verify_pkg", "--all"], 300),
    # 7 探针全量终态
    ("PROBE-ALL", [PY, "scripts/run_probes.py", "--round", "46"], 300),
    # 8 f_daily 现状（行数/末日/事故缺口是否补齐）
    ("F-DAILY", [PY, "-c",
                 "import pandas as pd\n"
                 "d=pd.read_parquet('d/out/f_daily.parquet')\n"
                 "print('rows',len(d),'first',d['date'].min(),'last',d['date'].max())\n"
                 "gap=[x for x in ('2026-11-17','2026-11-20','2026-11-30','2026-12-01') if x in set(d['date'])]\n"
                 "print('回补命中',gap)\n"
                 "print('F_volume null',int(d['F_volume'].isna().sum()),'f_raw<1 行',int((d['f_raw']<1).sum()))"], 120),
    # 9 九步 state
    ("PIPELINE-9", [PY, "-c",
                    "import json\n"
                    "d=json.load(open('state/pipeline/2026-12-01.json',encoding='utf-8-sig'))\n"
                    "print('updated_at',d['updated_at'])\n"
                    "print('steps',len(d['steps']),'ok',sum(1 for s in d['steps'] if s['status']=='ok'))"], 60),
    # 10 运行追踪最小闭环
    ("PT-TRACE", [PY, "scripts/check_run_trace.py"], 120),
    # 11 失联检测（M-A）
    ("LOST-ISSUES", [PY, "scripts/check_lost_issues.py"], 120),
]


def main(argv: list[str]) -> int:
    items = []
    for cid, cmd, t in CASES:
        row = run(cid, cmd, t)
        items.append(row)
        print(f"{cid:<16} exit={row['exit']:<4} {row['out'].splitlines()[-1][:90] if row['out'] else ''}")
    doc = {"round": 46, "generated_by": "scripts/collect_evidence_r46.py（现跑）",
           "items": items}
    if "--write" in argv:
        (SD / "evidence_r46.json").write_text(
            json.dumps(doc, ensure_ascii=False, indent=1), encoding="utf-8")
        print(f"\n已写 {SD / 'evidence_r46.json'}（{len(items)} 条）")
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
