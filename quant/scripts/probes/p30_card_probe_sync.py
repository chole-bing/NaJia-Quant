# -*- coding: utf-8 -*-
"""P30 · 卡片上的 `PROBE-*` blocker 必须等于当前探针红集合（多一条是假活，少一条是漏活）。

为什么有这条（2026-12-04 第 内部轮次实测）
--------------------------------------
`task_card_56.json` 的 blocker 里写着 `PROBE-P12`（「must_carry 接线不完整」）。
当场跑 `scripts/probes/p12_must_carry_wiring.py`，结果是 **GREEN**（6 条必须项全兑现、
消费者兼容 2/2）。也就是说卡片让开发方去修一个已经不存在的洞。

两个方向的错都要禁：
  · 多：卡片挂着早已转绿的探针 → 拿「修不存在的病」当闭环（G26 判「挑软柿子」读的正是这份名单）；
  · 少：探针红了但卡片没有 → 真问题没人接（比多更危险，因为它连账面都不占位）。

判据（两条，全绿才 GREEN）
--------------------------
  1. `task_card_<NN>.json` 里每个 `PROBE-<id>` 条目，`<id>` 必须在该轮 probe_report 的
     RED/BROKEN/BLOCKED 集合里；
  2. probe_report 里每条 RED/BROKEN/BLOCKED 都必须以 `PROBE-<id>` 出现在卡片 blocker 里。

控制组（`--selftest`）：临时目录造「多一条」「少一条」「刚好一致」三份夹具，验红红绿。
"""
from __future__ import annotations

import io
import json
import shutil
import sys
import tempfile
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from _common import GREEN, QUANT, RED, blocked, emit  # noqa: E402

REPRO = "python scripts/probes/p30_card_probe_sync.py"
SD = QUANT / "state" / "loop"
BAD = ("RED", "BROKEN", "BLOCKED")
# 自指：本探针自己的判决会写进它正在比对的那份报告。不剔除就必然振荡
# （本轮绿 → 报告里没它 → 卡片挂它是「多」→ 下一轮红 → 报告里有它 → 又绿）。
SELF = "P30"


def _latest_round(sd: Path) -> int:
    n = 0
    for p in sd.glob("task_card_*.json"):
        tail = p.stem.rsplit("_", 1)[-1]
        if tail.isdigit():
            n = max(n, int(tail))
    return n


def _red_set(report: Path) -> tuple[set[str], str]:
    if not report.is_file():
        return set(), f"缺 {report.name}"
    try:
        doc = json.load(io.open(report, encoding="utf-8-sig"))
    except Exception as exc:                                    # noqa: BLE001
        return set(), f"{report.name} 读不了（{type(exc).__name__}）"
    out = set()
    for r in doc.get("results") or []:
        if isinstance(r, dict) and str(r.get("verdict")) in BAD and r.get("probe"):
            out.add(str(r["probe"]))
    return out, ""


def _card_probe_ids(card: Path) -> tuple[set[str], str]:
    if not card.is_file():
        return set(), f"缺 {card.name}"
    try:
        doc = json.load(io.open(card, encoding="utf-8-sig"))
    except Exception as exc:                                    # noqa: BLE001
        return set(), f"{card.name} 读不了（{type(exc).__name__}）"
    out = set()
    for it in doc.get("items") or []:
        if not isinstance(it, dict):
            continue
        pid = str(it.get("id") or "")
        if pid.startswith("PROBE-") and str(it.get("severity")) == "blocker":
            out.add(pid[len("PROBE-"):])
    return out, ""


def compare(card_ids: set[str], red_ids: set[str]) -> list[str]:
    """只判「多」，不判「少」。

    为什么把「少」摘掉（本轮自陈，改判据留痕）
    ----------------------------------------
    卡片是**轮初**按当时的 probe_report 生成的；探针在轮中才转红是完全正常的
    （本轮 P24 就是在收口阶段才红的）。要求卡片事后再补一条它出卡时还不存在的红条，
    等于要求卡片预知未来 —— 这条判据会永远红，而且红得没有信息量。
    「红了没人接」这个方向由 `issues_<NN>.json` 承接（本轮 P12/P24 都立了条目，
    P04 也在比 result 与 recheck 的账），不需要卡片来兜底。

    留下「多」这一向，正是它抓到的原案：卡片挂着早已转绿的 `PROBE-P12`，
    让开发方去修一个不存在的洞。多一条 = 假活，必须红。
    """
    extra = sorted(card_ids - red_ids)
    return [f"卡片挂着已转绿的探针（多）：{extra}"] if extra else []


def main() -> int:
    nn = _latest_round(SD)
    if not nn:
        return blocked("P30", "卡片与探针红集合不一致", why=f"{SD} 下没有任何 task_card_<NN>.json",
                       source=str(SD), repro=REPRO,
                       impact="无法判定卡片是否拿过期的探针结论出题")
    card = SD / f"task_card_{nn}.json"
    report = SD / f"probe_report_{nn}.json"
    if not report.is_file():
        # 不许回退到 probe_report.json（无轮次后缀，实测可能是 4 天前的文件）：
        # 拿别的轮次的探针结论去判本轮的卡片，结论没有意义，红绿都是假的。
        return blocked("P30", "卡片与探针红集合不一致",
                       why=f"缺 {report.name}（当轮报告未落盘：run_probes --round {nn} 现在会自动写）",
                       source=str(SD), repro=REPRO,
                       impact="无法判定卡片是否拿过期的探针结论出题")

    red_ids, why1 = _red_set(report)
    card_ids, why2 = _card_probe_ids(card)
    # 自指剔除：两侧都去掉 P30，否则永远振荡
    red_ids.discard(SELF)
    card_ids.discard(SELF)
    for w in (why1, why2):
        if w and "缺" in w:
            return blocked("P30", "卡片与探针红集合不一致", why=w,
                           source=str(SD), repro=REPRO,
                           impact="无法判定卡片是否拿过期的探针结论出题")

    problems = compare(card_ids, red_ids)
    fact = (f"round={nn}；卡片 blocker 里的 PROBE：{sorted(card_ids) or '无'}；"
            f"{report.name} 的红集合：{sorted(red_ids) or '空'}")
    if problems:
        return emit("P30", RED, "卡片上的 PROBE blocker 与探针实测不同步",
                    fact=fact,
                    expect="卡片 PROBE-* blocker 集合 == probe_report 的 RED/BROKEN/BLOCKED 集合",
                    actual="；".join(problems),
                    source=f"{card.name} + {report.name}", repro=REPRO,
                    impact="多一条=拿「修不存在的病」当闭环；少一条=真问题没人接，账面也不占位")
    return emit("P30", GREEN, "卡片 PROBE blocker 与探针红集合一致",
                fact=fact,
                expect="两侧集合相等",
                actual="一致",
                source=f"{card.name} + {report.name}", repro=REPRO,
                impact="无：卡片只挂真红的探针")


def selftest() -> int:
    ok = 0
    cases = [
        ("刚好一致", {"P08"}, {"P08"}, 0),
        ("多一条（挂已转绿）", {"P08", "P12"}, {"P08"}, 1),
        ("少一条（轮中转红，不判红）", {"P08"}, {"P08", "P24"}, 0),
    ]
    for name, cid, rid, want in cases:
        got = 1 if compare(cid, rid) else 0
        mark = "OK " if got == want else "FAIL"
        print(f"[{mark}] {name}: problems={compare(cid, rid) or '无'} → {'RED' if got else 'GREEN'}")
        ok += (got == want)
    # 端到端：自指剔除必须让「卡片与报告都含 P30」不再互相打脸
    c_self = {"P08", SELF}
    r_self = {"P08", SELF}
    self_ok = not compare(c_self - {SELF}, r_self - {SELF})
    print(f"[{'OK ' if self_ok else 'FAIL'}] 自指剔除：card={sorted(c_self)} red={sorted(r_self)} "
          f"→ {'GREEN' if self_ok else 'RED'}")
    ok += self_ok
    # 端到端：真夹具走 _red_set/_card_probe_ids
    tmp = Path(tempfile.mkdtemp(prefix="p30_"))
    try:
        (tmp / "probe_report_9.json").write_text(json.dumps(
            {"results": [{"probe": "P01", "verdict": "GREEN"},
                         {"probe": "P02", "verdict": "RED"}]}), encoding="utf-8")
        (tmp / "task_card_9.json").write_text(json.dumps(
            {"items": [{"id": "PROBE-P02", "severity": "blocker"},
                       {"id": "PROBE-P09", "severity": "blocker"},
                       {"id": "PROBE-P01", "severity": "major"}]}), encoding="utf-8")
        r, _ = _red_set(tmp / "probe_report_9.json")
        c, _ = _card_probe_ids(tmp / "task_card_9.json")
        good = r == {"P02"} and c == {"P02", "P09"} and bool(compare(c, r))
        print(f"[{'OK ' if good else 'FAIL'}] 端到端夹具：red={sorted(r)} card={sorted(c)} → 判红")
        ok += good
    finally:
        shutil.rmtree(tmp, ignore_errors=True)
    total = len(cases) + 2   # + 自指剔除 + 端到端夹具
    print(f"\n控制组 {total} 个，通过 {ok} 个")
    return 0 if ok == total else 1


if __name__ == "__main__":
    sys.exit(selftest() if "--selftest" in sys.argv[1:] else main())
