# -*- coding: utf-8 -*-
"""第7步状态更新（编排方机械处理，不改判据）。

- consecutive_open：recheck still_open/unverifiable 的 id +1；closed/rejected 删除
- must_carry：本轮 5 条全部顺延（无闭环命中）
- status 收口 running -> continue；last_round_verdict 由 result 决定（此处写 REJECT/PASS 由 result 同步）
- skip_log 追加 reason=ok
"""
from __future__ import annotations
import datetime, json
from pathlib import Path

SD = Path(__file__).resolve().parents[1] / "state" / "loop"
TZ = datetime.timezone(datetime.timedelta(hours=8))


def load(p):
    return json.loads(p.read_text(encoding="utf-8-sig"))


def main():
    now = datetime.datetime.now(TZ).isoformat()
    rec = load(SD / "recheck_40.json")
    st = load(SD / "loop_state.json")

    co = st.get("consecutive_open") or {}
    for it in rec["items"]:
        iid, v = it["id"], it.get("verdict")
        if v in ("still_open", "unverifiable"):
            co[iid] = int(co.get(iid) or 0) + 1
        elif v in ("closed", "rejected_by_dev"):
            co.pop(iid, None)
    st["consecutive_open"] = co

    # must_carry 本轮无闭环命中 → 全部顺延；记录原因
    st["must_carry"] = st.get("must_carry") or []  # 保持原样
    st["status"] = "continue"
    st["heartbeat_at"] = now
    st["last_full_check_round"] = 40
    st["last_round_verdict"] = "PENDING_RESULT"  # 由 result 生成后统一回写

    (SD / "loop_state.json").write_text(
        json.dumps(st, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")

    sl = SD / "skip_log.csv"
    with sl.open("a", encoding="utf-8") as f:
        f.write(f"{now}, reason=ok, round=40, heartbeat={now}\n")

    print(f"第7步状态更新完成：consecutive_open 条目={len(co)}，status=continue，skip_log 已追加")
    print(f"still_open/unverifiable 本轮 +1 的条数="
          f"{len([i for i in rec['items'] if i.get('verdict') in ('still_open','unverifiable')])}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
