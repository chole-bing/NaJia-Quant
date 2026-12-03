# -*- coding: utf-8 -*-
"""把「闸门后回写 state 再复跑」的结果登记进 gate_48.json 的 regate 数组（G28 / HR-92）。

为什么需要它：`accept/_loop_gate.py` 只写自己的 checks/summary，不写 regate，
而 G28 判据要读 `gate_<NN>.json` 的 `regate` 最新时间，来判断「PASS 验的是不是最新快照」。
没有这个登记，G28 永远 WARN/FAIL。

用法（在 update_loop_state 之后跑）：
    .venv\\Scripts\\python.exe accept/_loop_gate.py --round 48 --json state/loop/gate_48.re.json
    .venv\\Scripts\\python.exe scripts/write_regate_48b.py --round 48
"""
from __future__ import annotations

import argparse
import json
from pathlib import Path

QUANT = Path(__file__).resolve().parents[1]
SD = QUANT / "state" / "loop"


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--round", type=int, default=48)
    ap.add_argument("--note", default="loop_state 回写后复跑（G28 / HR-92）")
    a = ap.parse_args()
    NN = a.round

    final_p = SD / f"gate_{NN}.json"
    re_p = SD / f"gate_{NN}.re.json"
    final = json.loads(final_p.read_text(encoding="utf-8-sig"))

    entry = {"at": __import__("datetime").datetime.now().astimezone().isoformat(timespec="seconds"),
             "note": a.note}
    if re_p.is_file():
        re = json.loads(re_p.read_text(encoding="utf-8-sig"))
        # 复跑结果就是最终结论：checks 用复跑的，旧 checks 归档在 previous_checks，
        # 不许把两次结果混着用（混着用等于挑好看的段落）。
        final.setdefault("previous_checks", []).append(
            {"at": final.get("generated_at"), "verdict": final.get("verdict"),
             "summary": final.get("summary")})
        final["checks"] = re.get("checks")
        final["verdict"] = re.get("verdict")
        final["summary"] = re.get("summary")
        final["generated_at"] = re.get("generated_at")
        entry.update({"exit_code": 1 if re.get("verdict") != "PASS" else 0,
                      "verdict": re.get("verdict"), "summary": re.get("summary")})
        re_p.unlink(missing_ok=True)
    else:
        entry.update({"exit_code": 1 if final.get("verdict") != "PASS" else 0,
                      "verdict": final.get("verdict"), "summary": final.get("summary"),
                      "note": a.note + "（未找到复跑 JSON，沿用首跑结果，须人工确认）"})

    final.setdefault("regate", []).append(entry)
    final_p.write_text(json.dumps(final, ensure_ascii=False, indent=2), encoding="utf-8")
    print(f"regate 登记完成：{entry.get('verdict')} {entry.get('summary')} "
          f"（共 {len(final['regate'])} 条）")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
