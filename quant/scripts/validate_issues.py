# coding: utf-8
"""R10 · R10-01：issues schema 校验（status=deferred 必须带 issue_ref）。

背景：issues_9 里 R1-08/R1-10/R1-18 三条 status=deferred 但 issue_ref=null，
Q06 的追溯链在机读层断了（闸门 G14 会查这个字段）。

约束：issues_<NN>.json 是审核方的不可变快照（00 §2.8），开发方不得改历史文件。
所以本脚本只做「写盘前/读入后」的校验器：谁写下一份 issues 就先过这里，
不满足就拒绝（exit 2）。判定逻辑不在 accept/check.py 里，不动闸门。

用法：python scripts/validate_issues.py state/loop/issues_10.json [...]
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

ALLOWED_STATUS = {"open", "doing", "deferred", "closed_by_dev"}


def check(path: Path) -> list[str]:
    d = json.loads(path.read_text(encoding="utf-8-sig"))
    errs: list[str] = []
    for i in d.get("issues", []):
        sid = i.get("id", "?")
        st = i.get("status")
        if st not in ALLOWED_STATUS:
            errs.append(f"{sid}: status={st!r} 不在枚举 {sorted(ALLOWED_STATUS)}（00 §2.1）")
        if st == "deferred":
            if not i.get("issue_ref"):
                errs.append(f"{sid}: status=deferred 但 issue_ref 为空（01 §9.2.3 / G14）")
            # DR11-03=A：旧版这条写反了（它把 deferred+escalate=L3 判成错，而 00 §2.1 与
            # G04 的口径正是「deferred 只装 L3」）。按裁定删掉该条，不在 issues 层再镜像
            # 一遍 G04 —— 现存 R1-08/R1-10/R1-18 三条是**已有裁定豁免**的 deferred/L2
            # （问题单 Q06），在 issues 层复刻 G04 会让闸门对协议自己认可的档案永久红。
            # G04 仍在 result 层生效，那才是「挂起」的实际发生处。
    return errs


def main(argv: list[str]) -> int:
    rc = 0
    for a in argv:
        p = Path(a)
        errs = check(p)
        print(f"[{'PASS' if not errs else 'FAIL'}] {p}  issues={len(json.loads(p.read_text(encoding='utf-8-sig')).get('issues', []))}")
        for e in errs:
            print("   -", e)
        rc = rc or (0 if not errs else 2)
    return rc


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    raise SystemExit(main(sys.argv[1:]))
