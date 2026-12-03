"""打印 distinct_pkg_sha（HR-44 TU 前置体检的唯一判据）。"""
import glob
import json

s = {json.load(open(p, encoding="utf-8-sig"))["config_sha256"]
     for p in glob.glob("c/packages/P*/package.json")}
print("distinct_pkg_sha=", len(s))
