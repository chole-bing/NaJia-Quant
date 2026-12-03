# coding: utf-8
"""R45 · P04 账目滞后修账：把 recheck_44 判 closed 但 issues_44 仍挂着的 id 同步为 closed_by_dev。

为什么这是修账不是洗红
----------------------
`recheck_44.json` 是上一轮的复核账（权威），它判 closed 的 20 条里，有 9 条在
`issues_44.json` 里还是 `doing`。P04 抓的就是这个矛盾：同一件事一本账说做完了、
另一本说没做。**两边都改不得结论**，能动的只有事实对齐——以 recheck 为准把 issues
的状态同步过去，并记下 `closed_in=recheck_44` 作为可回搜的出处。

这里既不删条目、也不改 claim、更不动任何历史 verdict，只改 status 一个字段，
且逐条打印改前改后，便于人工核对。

用法：python scripts/fix_issues_44_ledger.py [--write]
退出码：0 无需修 / 0 修完 / 1 无 recheck 或 issues
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

QUANT = Path(__file__).resolve().parents[1]
SD = QUANT / "state" / "loop"
NN = 44


def main(argv: list[str]) -> int:
    write = "--write" in argv
    rc_p, iss_p = SD / f"recheck_{NN}.json", SD / f"issues_{NN}.json"
    if not rc_p.is_file() or not iss_p.is_file():
        print(f"缺文件：{rc_p.name} / {iss_p.name}")
        return 1
    rc = json.loads(rc_p.read_text(encoding="utf-8-sig"))
    iss = json.loads(iss_p.read_text(encoding="utf-8-sig"))
    items = rc.get("items") or []
    closed_ids = {str(i.get("id")).strip() for i in items
                  if str(i.get("verdict") or "").lower() in ("closed", "done", "fixed", "pass")}
    rows = iss.get("issues") or []
    changed = []
    for it in rows:
        iid = str(it.get("id") or "").strip()
        if iid in closed_ids and str(it.get("status") or "").lower() in ("open", "doing"):
            changed.append((iid, it.get("status")))
            it["status"] = "closed_by_dev"
            it["closed_in"] = f"recheck_{NN}"
            it["sync_note"] = "R45 P04 修账：以 recheck_44 判定为准同步状态"
    for iid, old in changed:
        print(f"  {iid:<28} {old} -> closed_by_dev")
    print(f"recheck_{NN} 判 closed {len(closed_ids)} 条；issues 需同步 {len(changed)} 条")
    if write and changed:
        iss.setdefault("sync_note", "")
        iss["sync_note_r45"] = (f"R45 修账：{len(changed)} 条 recheck 判 closed 而 issues 仍 doing，"
                                f"已同步 closed_by_dev（closed_in=recheck_{NN}），未改任何 claim 与 verdict")
        iss_p.write_text(json.dumps(iss, ensure_ascii=False, indent=1), encoding="utf-8")
        print(f"已写 {iss_p}")
    elif changed:
        print("（未加 --write，仅试算）")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
