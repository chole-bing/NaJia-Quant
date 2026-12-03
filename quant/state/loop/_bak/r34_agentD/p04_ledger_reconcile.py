"""P04 · 四本账对账：task_card / recheck / result / issues 的闭环数必须互相对得上。

背景（这是「编排能力弱」的另一半）
--------------------------------
第 33 轮：recheck 记 8 条闭环，result_33.json 的 `closed` 却是空数组、`closed_count`
字段根本不存在（4 条 done 被写成顶层键）。四本账各说各话，且**没有任何一条闸门问
「两处是否一致」** —— G02 只问「有没有归宿」、G08 只问「覆盖没覆盖」。

后果：读 issues 会重复出题、读 result 会以为已修好，两边都能跑通、两边都不对。
这是典型的「自欺型账本」：每一本单独看都合规，合起来是假的。

判据
  recheck_<NN>.json 里 verdict=closed 的条数  ==  result_<NN>.json 的 closed_count
  且 issues_<NN>.json 里这些 id 的状态必须是 closed/fixed（不能还是 open）
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from _common import BLOCKED, GREEN, QUANT, RED, blocked, emit  # noqa: E402

REPRO = "python scripts/probes/p04_ledger_reconcile.py"


def _load(p: Path):
    if not p.is_file():
        return None
    try:
        return json.loads(p.read_text(encoding="utf-8-sig"))
    except Exception:
        return None


def main() -> int:
    sd = QUANT / "state" / "loop"
    rounds = []
    for f in sd.glob("recheck_*.json"):
        try:
            rounds.append(int(f.stem.split("_")[1]))
        except (IndexError, ValueError):
            continue
    if not rounds:
        return blocked("P04", "四本账对账", why="state/loop 下没有 recheck_*.json",
                       source=str(sd), repro=REPRO, impact="闭环数是否可信无法判定")

    NN = max(rounds)
    rc = _load(sd / f"recheck_{NN}.json")
    rs = _load(sd / f"result_{NN}.json")
    iss = _load(sd / f"issues_{NN}.json")
    if rc is None or rs is None:
        return blocked("P04", "四本账对账", why=f"第 {NN} 轮 recheck 或 result 缺失/不可解析",
                       source=str(sd), repro=REPRO, impact="闭环数是否可信无法判定")

    # recheck 里判 closed 的条目
    def _items(d):
        if isinstance(d, list):
            return d
        for k in ("checks", "items", "results", "recheck"):
            if isinstance(d.get(k), list):
                return d[k]
        return []

    closed_ids = sorted({
        str(it.get("id") or it.get("issue_id") or "").strip()
        for it in _items(rc)
        if str(it.get("verdict") or it.get("status") or "").strip().lower()
        in ("closed", "done", "fixed", "pass") and str(it.get("id") or it.get("issue_id") or "").strip()
    })
    rc_n = len(closed_ids)

    rs_n = rs.get("closed_count")
    rs_closed = rs.get("closed")
    rs_list_n = len(rs_closed) if isinstance(rs_closed, list) else None

    fact = (f"第 {NN} 轮：recheck 判 closed {rc_n} 条；"
            f"result.closed_count = {rs_n!r}；result.closed 数组长度 = {rs_list_n!r}")

    if rs_n is None:
        return emit("P04", RED, "result 缺 closed_count（闭环数不可机械核对）",
                    fact=fact, expect="result_<NN>.json 必须有 closed_count 且 == recheck 的 closed 条数",
                    actual=f"closed_count 缺失；closed 数组长度 {rs_list_n}",
                    source=f"quant/state/loop/result_{NN}.json",
                    repro=REPRO,
                    impact="推进门槛靠这个数判定，字段缺失＝门槛可被任意解释，"
                           "「本轮做了多少」变成谁写谁算")

    if int(rs_n) != rc_n:
        return emit("P04", RED, "result 与 recheck 的闭环数不一致",
                    fact=fact, expect=f"closed_count == {rc_n}",
                    actual=f"closed_count={rs_n}",
                    source=f"quant/state/loop/result_{NN}.json vs recheck_{NN}.json",
                    repro=REPRO,
                    impact="两本账各说各话：读 result 以为做了 N 条，读 recheck 是另一批；"
                           "复核时必然重复出题或漏修")

    # issues 状态一致性
    if isinstance(iss, dict):
        st = {str(it.get("id")): str(it.get("status") or "").lower()
              for it in (iss.get("issues") or []) if isinstance(it, dict)}
        still_open = [i for i in closed_ids if st.get(i) in ("open", "doing")]
        if still_open:
            return emit("P04", RED, "recheck 说已闭环，issues 里仍是 open",
                        fact=fact + f"；issues 仍 open 的：{still_open}",
                        expect="recheck 判 closed 的 id 在 issues 里状态须为 closed/fixed",
                        actual=f"{still_open} 仍为 open/doing",
                        source=f"quant/state/loop/issues_{NN}.json",
                        repro=REPRO,
                        impact="同一缺陷在 issues 里继续挂着，下一轮会被重新出题白做一遍")

    return emit("P04", GREEN, "四本账闭环数一致",
                fact=fact, expect=f"closed_count == {rc_n} 且 issues 状态一致",
                actual=f"closed_count={rs_n}", source=f"quant/state/loop/*_{NN}.json",
                repro=REPRO, impact="无")


if __name__ == "__main__":
    sys.exit(main())
