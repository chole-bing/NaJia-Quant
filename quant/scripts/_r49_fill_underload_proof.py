# -*- coding: utf-8 -*-
"""实测 r49 的「队列真空」三数，并回填 result_49.underload_proof（HR-91）。

口径唯一来源：accept/_loop_gate.py::_measure_queue_vacuum —— 这里只是调用它，
不在本文件重写一遍定义（HR-91 的病根就是「同一事实两套判据」）。

用法：
    .venv/Scripts/python.exe scripts/_r49_fill_underload_proof.py          # 打印
    .venv/Scripts/python.exe scripts/_r49_fill_underload_proof.py --write  # 写进 result
"""
import argparse
import io
import json
import os
import sys
from pathlib import Path

QUANT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(QUANT / "accept"))

from _loop_gate import _measure_queue_vacuum  # noqa: E402

SD = QUANT / "state" / "loop"
RES = SD / "result_49.json"
ROUND = 49


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--write", action="store_true")
    args = ap.parse_args()

    bl, hr, pb, note = _measure_queue_vacuum(SD, ROUND)
    res = json.loads(RES.read_text(encoding="utf-8-sig"))
    el = res.get("round_elapsed_min")

    proof = {"backlog_unfrozen": bl, "hr_unapplied": hr, "probes_red": pb}
    # HR-91：<45 分钟且三数任一非零 → underload=true；三数全 0 才允许提前收口
    underload = bool(isinstance(el, (int, float)) and el < 45 and (bl or hr or pb))

    print("实测三数：%s" % note)
    print("  backlog_unfrozen = %d" % bl)
    print("  hr_unapplied     = %d" % hr)
    print("  probes_red       = %d" % pb)
    print("round_elapsed_min  = %s" % el)
    print("按 HR-91 判据 → underload = %s" % underload)

    if args.write:
        res["underload_proof"] = proof
        res["underload_proof_src"] = ("accept/_loop_gate.py::_measure_queue_vacuum 实测；"
                                      "本文件不另立口径")
        res["underload"] = underload
        res["underload_rule"] = ("HR-91：round_elapsed_min < 45 且三数任一非零 → underload=true；"
                                 "三数全 0 才允许提前收口并在 early_close_reason 写「队列真空」")
        if underload and not res.get("early_close_reason"):
            res["early_close_reason"] = None
        RES.write_text(json.dumps(res, ensure_ascii=False, indent=1),
                       encoding="utf-8", newline="\n")
        print("[OK] 已回填 %s" % RES)
    return 0


if __name__ == "__main__":
    sys.exit(main())
