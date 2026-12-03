# -*- coding: utf-8 -*-
"""r49 · 查看 state/run_trace/*.json 的 verdict / invalid / override 摘要。"""
import glob
import io
import json
import os

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)

for f in sorted(glob.glob(os.path.join(ROOT, "state", "run_trace", "*.json"))):
    d = json.load(io.open(f, encoding="utf-8-sig"))
    ov = [p for p in (d.get("effective_params") or []) if p.get("source") == "override"]
    print("%-40s verdict=%-5s invalid=%r  override=%d  eps=%d"
          % (os.path.basename(f), d.get("verdict"), d.get("invalid"),
             len(ov), len(d.get("effective_params") or [])))
    for p in ov:
        print("    override: %-34s = %-10r  %s" % (p.get("path"), p.get("value"), p.get("callsite")))
