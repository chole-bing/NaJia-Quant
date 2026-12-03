"""收集 R52 证据：逐条跑真实命令，把 exit code + stdout 尾巴原样写进 evidence_r52.json。

为什么证据要现跑而不是抄报告里的句子：闸门 G27 第 ④ 类判「evidence 的 mtime 早于 task_card」
——事后补写的证据说明卡片退化了。现跑现写，mtime 天然晚于卡片。
"""
from __future__ import annotations

import json
import subprocess
import sys
from datetime import datetime
from pathlib import Path

QUANT = Path(__file__).resolve().parents[1]
PY = '"{0}"'.format(QUANT / ".venv" / "Scripts" / "python.exe")   # 带引号：路径含空格
OUT = QUANT / "state" / "loop" / "evidence_r52.json"


def run(cmd: str, key: str, note: str, tail: int = 1600) -> dict:
    cp = subprocess.run(cmd, shell=True, cwd=str(QUANT), capture_output=True,
                        text=True, encoding="utf-8", errors="replace", timeout=600)
    rec = {
        "cmd": cmd,
        "exit_code": cp.returncode,
        "note": note,
        "stdout_tail": (cp.stdout or "")[-tail:],
        "stderr_tail": (cp.stderr or "")[-400:] if cp.returncode != 0 else "",
    }
    print("[{0}] {1} exit={2}".format(key, cmd[:70], cp.returncode))
    return rec


def main() -> int:
    doc: dict = {
        "round": 52,
        "generated_at": datetime.now().isoformat(timespec="seconds"),
        "generator": "scripts/_r52_collect_evidence.py（现跑现写）",
    }

    doc["mining"] = {
        "note": "HR-70：工具目录 + 链路，两组控制组（C1-C3 工具 / D1-D3 链路）",
        "run": run("{0} scripts/test_mining_and_methods.py".format(PY), "mining",
                   "14 组控制组，含「移走 f_daily.parquet → factors failed 且点名缺文件」"),
        "gen_check": run("{0} scripts/gen_mining_tools.py --check".format(PY), "gen_check",
                         "磁盘 json 与现场重扫一致（104 个工具）"),
        "api_tools": run('curl -s -m 30 "http://127.0.0.1:8877/api/mining/tools"',
                         "api_tools", "真打接口，看 tools_n/doc_missing", tail=400),
        "api_pipe": run('curl -s -m 30 "http://127.0.0.1:8877/api/mining/pipeline"',
                        "api_pipe", "真打接口，看九步状态", tail=1200),
    }
    doc["methods"] = {
        "note": "HR-71：方法论库出口 + 自由文本三步闸门（A1-A3 / B0-B4 由上面同一脚本覆盖）",
        "api_methods": run('curl -s -m 20 "http://127.0.0.1:8877/api/c/methods"', "api_methods",
                           "count=5，executable 逐条标出", tail=600),
        "freeform": run(
            'curl -s -m 20 -X POST -H "Content-Type: application/json" '
            '-d "{\\"text\\":\\"510300.SH 突破 60 日新高买，跌破 20 日线卖，半仓，止损 8%\\"}" '
            '"http://127.0.0.1:8877/api/c/freeform"',
            "freeform", "草稿落盘 + unverified=true", tail=900),
    }
    doc["six"] = {
        "note": "HR-119：六段说明书（S1-S4 控制组）",
        "run": run("{0} scripts/test_param_six.py".format(PY), "six_run",
                   "含「缺段必须标缺」与「不存在参数 400」两组反例"),
        "sample": run('curl -s -m 20 "http://127.0.0.1:8877/api/params/six?path=chain.max_symbol_pos"',
                      "six_sample", "6/6 段有内容", tail=1200),
        "missing": run('curl -s -m 20 "http://127.0.0.1:8877/api/params/six?path=chain.min_order_amount"',
                       "six_missing", "④ 输出契约 missing=true（4/6）", tail=1000),
    }
    doc["graph"] = {
        "note": "NF72 依赖图：T1-T5 控制组 + 全图接口实数",
        "run": run("{0} scripts/test_param_graph.py".format(PY), "graph_run",
                   "含「整句不许混进 dangling」的反例组", tail=700),
        "api": run('curl -s -m 30 "http://127.0.0.1:8877/api/params/graph"', "graph_api",
                   "nodes/edges/dangling/prose 四个数", tail=400),
    }
    doc["p18"] = {
        "note": "P18 新探针 + 红绿控制组（造违规 config → RED；删除 → GREEN）",
        "green": run("{0} scripts/probes/p18_draft_isolation.py".format(PY), "p18_green",
                     "现状 GREEN", tail=900),
    }
    doc["g27"] = {
        "note": "HR-87 复验：G27 八个控制组 + r41 历史形态回放",
        "selftest": run("{0} scripts/gate_g27_selftest.py".format(PY), "g27_selftest",
                        "8 组全 OK", tail=800),
        "r41": run("{0} scripts/verify_hr87_r41.py".format(PY), "g27_r41",
                   "r41 回放判 FAIL 且点名", tail=800),
    }
    doc["p06"] = {
        "note": "HR-56 复验：P06 同时给历史缺口与当前连续两个数",
        "run": run("{0} scripts/probes/p06_pipeline_state_integrity.py".format(PY), "p06",
                   "facts.gap_days / facts.consecutive_ok_days", tail=900),
    }
    doc["pt"] = {
        "note": "HR-44 PT 复验：7 个 trace 全部 PASS",
        "run": run("{0} scripts/check_run_trace.py".format(PY), "pt", "7/7 PASS", tail=700),
    }
    doc["tu"] = {
        # 用独立脚本而不是 -c 一行：-c 里的嵌套引号在 bash → subprocess(shell=True) 两层
        # 转义下会碎，实测第一次收证据时这条就是 exit=1（假红）。写文件最稳。
        "cmd": "{0} scripts/_r52_sha.py".format(PY),
        "note": "HR-44 TU 前置体检：distinct_pkg_sha=16 >1，允许建参数网格（不产生调优结论）",
    }
    doc["tu"]["run"] = run(doc["tu"]["cmd"], "tu_sha", "distinct_pkg_sha 实测", tail=300)

    doc["errbody"] = {
        "note": "错误体新增 error.error_code，可被程序分支识别",
        "run": run('curl -s -m 20 "http://127.0.0.1:8877/api/params/six?path=nope.xx"',
                   "errbody", "400 + error.detail 里带业务码", tail=400),
    }
    doc["board"] = {
        "note": "看板验收（10 页可达 / 27 接口真数据 / 契约缺口 0）+ 截图",
        "run": run("{0} scripts/verify_board.py --round 52".format(PY), "board", "截图 10/10", tail=900),
    }

    OUT.write_text(json.dumps(doc, ensure_ascii=False, indent=1), encoding="utf-8")
    bad = [k for k, v in doc.items()
           if isinstance(v, dict) and v.get("run") and v["run"].get("exit_code") not in (0, None)]
    print("已写 {0}；非 0 退出码的分组：{1}".format(OUT, bad or "无"))
    return 0


if __name__ == "__main__":
    sys.exit(main())
