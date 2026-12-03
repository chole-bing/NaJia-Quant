# -*- coding: utf-8 -*-
"""backfill_still_open_42_43.py · HR-89 ④ 的机读修复

问题：
  result_42.json 写 still_open_count=79、result_43.json 写 73，但两个文件都**没有
  still_open_basis**——读者无法判断 79 是怎么算出来的，也无法判断它和 73 的差是
  「真的多开了 6 条」还是「漏扣了一组」。
  HR-89 ④ 要求：result_42.still_open_count == 73，且 still_open_basis 写明算法。

算法（唯一口径，从 issues_<NN>.json 复算，不从 result 抄）：
  still_open_count = issues 总条数 − 状态属于 CLOSED_STATES 的条数
  CLOSED_STATES = {closed, closed_by_dev}
  这条口径把「closed_by_dev 但被降级成非交付条目搬去 milestone」仍算作已收口，
  因为收口与否看的是 issue 台账的状态流转，不是 result.closed 的记账动作。

为什么写成脚本而不是手改 json：
  手改没有反例。本脚本的 --selftest 造一组「台账 93 条 / 已收口 20 条 / result 写 79」
  的夹具，要求它必须判 FAIL —— 判据恒真就验不出错，这正是 HR-87 的教训。

用法：
  .venv/Scripts/python.exe scripts/backfill_still_open_42_43.py --check      # 只验
  .venv/Scripts/python.exe scripts/backfill_still_open_42_43.py --write      # 修 + 写 basis
  .venv/Scripts/python.exe scripts/backfill_still_open_42_43.py --selftest   # 控制组
退出码：0 = 通过 / 1 = 不一致或控制组失败
"""
from __future__ import annotations

import argparse
import json
import sys
import tempfile
from pathlib import Path

QUANT = Path(__file__).resolve().parent.parent
SD = QUANT / "state" / "loop"

CLOSED_STATES = ("closed", "closed_by_dev")
ROUNDS = (42, 43)
# HR-89 给的基线，用于「复算结果与基线不同时不许迁就」的自检
BASELINE = {42: 73, 43: 73}


def _issues(doc):
    its = doc.get("issues", doc if isinstance(doc, list) else [])
    return its or []


def recompute(issues_doc):
    """返回 (still_open, total, closed_n, basis)。"""
    its = _issues(issues_doc)
    total = len(its)
    closed_n = sum(1 for i in its if str(i.get("status", "")).strip() in CLOSED_STATES)
    still = total - closed_n
    basis = ("still_open_count = issues 总 %d 条 − 状态∈{%s} 的 %d 条 = %d；"
             "口径：按 issue 台账状态流转计，不按 result.closed 记账动作计"
             % (total, ",".join(CLOSED_STATES), closed_n, still))
    return still, total, closed_n, basis


def run(sd: Path, write: bool):
    bad = 0
    outs = []
    for n in ROUNDS:
        ip = sd / ("issues_%d.json" % n)
        rp = sd / ("result_%d.json" % n)
        if not ip.is_file() or not rp.is_file():
            outs.append("[SKIP] r%d 缺文件（%s / %s）" % (n, ip.name, rp.name))
            bad += 1
            continue
        iss = json.loads(ip.read_text(encoding="utf-8-sig"))
        res = json.loads(rp.read_text(encoding="utf-8-sig"))
        still, total, closed_n, basis = recompute(iss)
        cur = res.get("still_open_count")
        ok = (cur == still)
        if ok:
            outs.append("[OK ] r%d still_open=%d（issues %d − 已收口 %d）；basis %s"
                        % (n, still, total, closed_n,
                           "已存在" if res.get("still_open_basis") else "缺失"))
        else:
            outs.append("[MISMATCH] r%d result 写 %r，复算 %d（issues %d − 已收口 %d）"
                        % (n, cur, still, total, closed_n))
            bad += 1
        if write:
            res["still_open_count"] = still
            res["still_open_basis"] = basis
            res["still_open_basis_at"] = "r49 HR-89 ④ 回填"
            rp.write_text(json.dumps(res, ensure_ascii=False, indent=1), encoding="utf-8")
            outs.append("        → 已回写 still_open_count=%d + still_open_basis" % still)
        if still != BASELINE[n]:
            outs.append("[WARN] r%d 复算 %d ≠ HR-89 基线 %d：不许改数迁就，须在 evidence 说明差异"
                        % (n, still, BASELINE[n]))
    return bad, outs


def selftest():
    """控制组：造两条夹具，一条该红、一条该绿。"""
    cases = []
    with tempfile.TemporaryDirectory() as td:
        d = Path(td)
        # C1：台账 93 条 / 已收口 20 条 → 真值 73，result 写 79（r42 修复前的真实形态）
        iss = {"issues": [{"id": "x%d" % i, "status": "doing"} for i in range(73)]
               + [{"id": "c%d" % i, "status": "closed_by_dev"} for i in range(20)]}
        (d / "issues_42.json").write_text(json.dumps(iss), encoding="utf-8")
        (d / "result_42.json").write_text(json.dumps({"still_open_count": 79}), encoding="utf-8")
        (d / "issues_43.json").write_text(json.dumps(iss), encoding="utf-8")
        (d / "result_43.json").write_text(json.dumps({"still_open_count": 73}), encoding="utf-8")
        bad, _o = run(d, write=False)
        cases.append(("C1 result 写 79 而台账算出 73", bad >= 1, "bad=%d" % bad))

        # C2：把 result_42 改成 73 → 必须 0 不一致
        (d / "result_42.json").write_text(json.dumps({"still_open_count": 73}), encoding="utf-8")
        bad2, _o = run(d, write=False)
        cases.append(("C2 两轮都对齐 → 必须全绿", bad2 == 0, "bad=%d" % bad2))

    badn = 0
    for name, ok, detail in cases:
        print("[%s] %s（%s）" % ("OK  " if ok else "FAIL", name, detail))
        if not ok:
            badn += 1
    print("-" * 66)
    print("控制组 %d 个，失败 %d 个" % (len(cases), badn))
    return 0 if badn == 0 else 1


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--check", action="store_true")
    ap.add_argument("--write", action="store_true")
    ap.add_argument("--selftest", action="store_true")
    a = ap.parse_args()
    if a.selftest:
        return selftest()
    if not (a.check or a.write):
        ap.error("需 --check / --write / --selftest 之一")
    bad, outs = run(SD, write=a.write)
    for o in outs:
        print(o)
    print("-" * 66)
    print("不一致 %d 处" % bad)
    if a.write:
        print("已回写。复验请跑 --check（须 exit 0）")
        return 0
    return 0 if bad == 0 else 1


if __name__ == "__main__":
    sys.exit(main())
