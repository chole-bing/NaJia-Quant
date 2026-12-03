# -*- coding: utf-8 -*-
"""轮次账本一致性检查（R49-08 / R49-10 收口）。

P04 已经查「四本账 closed 集合一致」，但它不查三件更细的事：
  1. **写入顺序**：evidence 必须先于 result 落盘。先写 result 再补证据，
     等于结论先于证据——哪怕最后内容对，过程也是倒的。
  2. **must_carry 同步**：result.must_carry 必须等于 issues 里 status=open 的 id 集合。
     少一条就是「红条被悄悄吞了」。
  3. **consecutive_open 计数**：loop_state.consecutive_open 必须覆盖 result.must_carry
     里每一个 id，且计数 ≥1；缺项说明熔断计数没同步（R49-08 原症状）。

用法：python scripts/check_round_ledgers.py --round 53
退出码：0 全过 / 1 有 FAIL / 2 文件缺失无法判定
"""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

QUANT = Path(__file__).resolve().parents[1]
SD = QUANT / "state" / "loop"


def load(name: str):
    p = SD / name
    if not p.is_file():
        return None, p
    try:
        return json.loads(p.read_text(encoding="utf-8-sig")), p
    except ValueError:
        return None, p


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--round", type=int, required=True)
    a = ap.parse_args()
    nn = a.round

    result, rp = load("result_{0}.json".format(nn))
    issues, ip = load("issues_{0}.json".format(nn))
    recheck, cp = load("recheck_{0}.json".format(nn))
    evidence, ep = load("evidence_r{0}.json".format(nn))
    state, sp = load("loop_state.json")
    missing = [p.name for p, d in ((rp, result), (ip, issues), (cp, recheck),
                                   (ep, evidence), (sp, state)) if d is None]
    if missing:
        print("[BLOCKED] 缺文件：{0}".format(missing))
        return 2

    fails = []

    # 1) 写入顺序：evidence 早于 result
    if ep.stat().st_mtime > rp.stat().st_mtime:
        fails.append("evidence 晚于 result 落盘（{0:.0f}s）：结论先于证据".format(
            ep.stat().st_mtime - rp.stat().st_mtime))
    else:
        print("[OK] 写入顺序：evidence 早于 result（{0:.0f}s）".format(
            rp.stat().st_mtime - ep.stat().st_mtime))

    # 2) must_carry 与 issues.open 必须相等
    open_ids = {i["id"] for i in issues.get("issues", []) if i.get("status") == "open"}
    carry = set(result.get("must_carry") or [])
    if open_ids != carry:
        fails.append("must_carry 与 issues.open 不一致：多 {0} / 少 {1}".format(
            sorted(carry - open_ids), sorted(open_ids - carry)))
    else:
        print("[OK] must_carry == issues.open（{0} 条）".format(len(carry)))

    # 3) consecutive_open 覆盖
    cov = (state or {}).get("consecutive_open") or {}
    lack = [x for x in carry if x not in cov]
    zero = [x for x in carry if cov.get(x, 0) < 1]
    if lack:
        fails.append("consecutive_open 未登记 {0}".format(lack))
    elif zero:
        fails.append("consecutive_open 计数 <1：{0}".format(zero))
    else:
        print("[OK] consecutive_open 覆盖全部 must_carry（{0} 条，均已 ≥1）".format(len(carry)))

    # 4) recheck.closed 与 result.closed 必须一致（P04 的细化版，放在同一次检查里方便定位）
    rc = {i["id"] for i in recheck.get("items", []) if i.get("verdict") == "closed"}
    rc_result = set(result.get("closed") or [])
    if rc != rc_result:
        fails.append("recheck.closed 与 result.closed 不一致：多 {0} / 少 {1}".format(
            sorted(rc - rc_result), sorted(rc_result - rc)))
    else:
        print("[OK] recheck.closed == result.closed（{0} 条）".format(len(rc)))

    print("---")
    if fails:
        for f in fails:
            print("[FAIL]", f)
        return 1
    print("[PASS] 账本四项一致（顺序 / must_carry / 熔断计数 / closed 集合）")
    return 0


if __name__ == "__main__":
    sys.exit(main())
