# coding: utf-8
"""W3 真实公式回归（2026-11-17 新增）。

为什么单独一个文件、不并进 `_selftest_all`：
  238/238 这个数是审计方与 61 号文档共同引用的验收基线，改它会让"换执行方都一样"
  这条设计失效。所以这里用**独立回归**补覆盖，不动 238 的口径：
      python -m b._regress_w3

覆盖的四类缺陷，全部来自真实通达信公式（布林带宽槽 / KDT15V5），
旧自检一条都没覆盖到，所以 238 全绿而真实公式一份都进不了库：
  D1 tokenize.py:87   裸等号 `=` 被重写成 `:=`
  D2 strip step6/7    文字拼接被抹空后留下 `X:=` 残句
  D3 strip step4      DRAWNULL → NaN 后 NaN 被当变量名
  D4 strip selftest   只断言字符串里出现 "NAN"，断言不了"能解析"
再加两条框架性回归：
  R7 `batch retry` 能把终态条目退回 S0（原实现无任何回退入口）
  R8 端到端自检在隔离根里跑，不碰真实 work/_ledger/packages
"""
from __future__ import annotations

import csv
import json
import sys
import tempfile
from pathlib import Path

from b import batch as B
from b.parser import tokenize as T
from b.parser import strip as S
from b.parser import funcs as F

_RES: list[tuple[str, bool, str]] = []


def check(name: str, cond: bool, detail: str = "") -> None:
    _RES.append((name, bool(cond), detail))


def _parses(text: str) -> tuple[bool, str]:
    try:
        T.parse(text)
        return True, ""
    except Exception as e:                       # noqa: BLE001
        return False, f"{e}"


def _undef(text: str) -> list[str]:
    try:
        prog = T.parse(text)
    except Exception:                            # noqa: BLE001
        return ["<无法解析>"]
    return T.undefined_refs(prog, allow=set(F.BASE_COLUMNS))


def main() -> int:
    # ---- R1 裸等号必须是比较，不许被改写成赋值 ----
    toks = T.tokenize("A:=B=1;")
    ops = [t.value for t in toks if t.kind == "OP"]
    check("R1 裸等号保持为 '='，不被改写为 ':='", ops.count("=") == 1 and ":=" in ops,
          f"ops={ops}")

    # ---- R2 含等值比较的语句必须能解析 ----
    ok, err = _parses("VOK:=COUNT(RVALID AND PACT,2)=2;")
    check("R2 `X:=Y(...)=2` 可解析", ok, err)

    # ---- R3 等值比较不会被静默丢成普通赋值 ----
    prog = T.parse("R:=(A=B);\nS2:=(A>B);\n")
    names = {s.name for s in prog.stmts}
    check("R3 比较表达式建出两个赋值（没被提前截断）", names == {"R", "S2"}, str(names))

    # ---- R4 文字拼接抹空后的空赋值必须被剔除，且结果可解析 ----
    r = S.strip("PTXT:=STRCAT('x',CON2STR(CLOSE,2));\nK:CLOSE;\n")
    resid = "PTXT" in r.clean_text
    ok, err = _parses(r.clean_text)
    check("R4 step6 抹空残句 `X:=` 被剔除且净文本可解析",
          (not resid) and ok and "PTXT" in r.empty_assign_dropped,
          f"resid={resid} parse={ok} {err} dropped={r.empty_assign_dropped}")

    # ---- R5 DRAWNULL → NaN 后不许被当未定义变量 ----
    r5 = S.strip("X:IF(CLOSE>OPEN,CLOSE,DRAWNULL);")
    und = [u for u in _undef(r5.clean_text) if "NAN" in str(u).upper()]
    ok5, err5 = _parses(r5.clean_text)
    check("R5 DRAWNULL 转 NaN 可解析且 NaN 非未定义引用", ok5 and not und,
          f"parse={ok5} undef={und} {err5}")

    # ---- R6 四类缺陷叠加在一段迷你真实公式里，仍能走到候选 ----
    mini = (
        "MID:=MA(CLOSE,20);\n"
        "SDV:=STD(CLOSE,20);\n"
        "U1:=MID+SDV;\n"
        "BRDY:=BARSCOUNT(CLOSE)>=20;\n"
        "RIN:=BRDY AND CLOSE>U1;\n"
        "ROUT:=BRDY AND CLOSE<MID;\n"
        "REDBAR:=COUNT(RIN,0)>0 AND (COUNT(ROUT,0)=0 OR BARSLAST(RIN)<BARSLAST(ROUT));\n"
        "PTXT:=STRCAT('bw',CON2STR(SDV,2));\n"
        "BOLL:IF(BRDY,MID,DRAWNULL);\n"
    )
    r6 = S.strip(mini)
    ok6, err6 = _parses(r6.clean_text)
    cands = []
    if ok6:
        cands = [c["name"] for c in T.bool_candidates(T.parse(r6.clean_text))]
    check("R6 叠加用例剥离后无残留、可解析、抽得出布尔候选",
          r6.passed and ok6 and "RIN" in cands and "ROUT" in cands,
          f"passed={r6.passed} parse={ok6} {err6} cands={cands}")

    # ---- R7 retry 能把终态退回 S0（框架回退入口）----
    iso = Path(tempfile.mkdtemp(prefix="w3_reg_")).resolve()
    old = (B.B_ROOT, B.WORK, B.LEDGER, B.INBOX_CSV, B.AWAIT_CSV)
    B.B_ROOT = iso
    B.WORK = iso / "work"
    B.LEDGER = iso / "_ledger"
    B.INBOX_CSV = B.LEDGER / "INBOX.csv"
    B.AWAIT_CSV = B.LEDGER / "AWAITING_MAP.csv"
    try:
        B._ensure_ledger()
        d = B.WORK / "deadbeef0001"
        d.mkdir(parents=True, exist_ok=True)
        B.Item("deadbeef0001", "t.txt", "S0", d).save(
            {"item_id": "deadbeef0001", "src_name": "t.txt", "state": "S0", "history": []})
        it = B.Item("deadbeef0001", "t.txt", "S0", d)
        it.fail("X1", "语法解析失败：造出来的")
        B.cmd_retry("deadbeef0001", "R7", verbose=False)
        after = B.all_items()[0]
        hist = after.load().get("history", [])
        check("R7 batch retry 把 X1 退回 S0 且 history 记下上次失败原因",
              after.state == "S0" and hist and hist[-1].get("prev_fail_reason", "").startswith("语法解析失败"),
              f"state={after.state} hist={hist[-1:]}")
    finally:
        import shutil
        shutil.rmtree(iso, ignore_errors=True)
        (B.B_ROOT, B.WORK, B.LEDGER, B.INBOX_CSV, B.AWAIT_CSV) = old

    # ---- R8 端到端自检必须落在隔离根 ----
    from b import _e2e_w3 as E
    real = B.B_ROOT.resolve()
    iso8 = E._isolate()
    try:
        check("R8 _e2e_w3 把 work/_ledger 重定向到临时根，真实账本不动",
              B.WORK.resolve() != real / "work"
              and tempfile.gettempdir().lower() in str(B.WORK.resolve()).lower(),
              f"work={B.WORK}")
        E._clean()
        check("R8b 隔离后 _clean 可执行且不触碰真实目录", not B.WORK.exists())
    finally:
        import shutil
        shutil.rmtree(iso8, ignore_errors=True)
        B.B_ROOT = real
        B.WORK = real / "work"
        B.LEDGER = real / "_ledger"
        B.INBOX_CSV = B.LEDGER / "INBOX.csv"
        B.AWAIT_CSV = B.LEDGER / "AWAITING_MAP.csv"

    # ---- R9 / R10 人工闸：口令必填、已填 decision 不许被覆盖 ----
    iso2 = Path(tempfile.mkdtemp(prefix="w3_gate_")).resolve()
    old2 = (B.B_ROOT, B.WORK, B.LEDGER, B.INBOX_CSV, B.AWAIT_CSV)
    B.B_ROOT = iso2
    B.WORK = iso2 / "work"
    B.LEDGER = iso2 / "_ledger"
    B.INBOX_CSV = B.LEDGER / "INBOX.csv"
    B.AWAIT_CSV = B.LEDGER / "AWAITING_MAP.csv"
    try:
        B._ensure_ledger()
        d = B.WORK / "gate00000001"
        d.mkdir(parents=True, exist_ok=True)
        it2 = B.Item("gate00000001", "g.txt", "S0", d)
        it2.save({"item_id": "gate00000001", "src_name": "g.txt", "state": "S0",
                  "history": []})
        (d / "01_strip.json").write_text(json.dumps({"clean_text": "A:=CLOSE>OPEN;\n"}),
                                         encoding="utf-8", newline="\n")
        (d / "02_candidates.json").write_text(json.dumps({
            "item_id": "gate00000001", "src_name": "g.txt",
            "generated_at": "2026-11-17T00:00:00",
            "candidates": [{"name": "A", "kind": "COMPARE", "semantics": "CLOSE 大于 OPEN"}],
        }, ensure_ascii=False), encoding="utf-8", newline="\n")
        it2.advance("S2", n_candidates=1)

        n, p = B.build_awaiting_map()
        ok9 = False
        try:
            B.cmd_apply_map(p, token="", verbose=False)
        except B.ContractGap:
            ok9 = True
        check("R9 无口令 apply-map 抛 ContractGap（不许推进）", ok9 and n == 1)

        # 把 decision 填上，再重建表，必须保留
        with p.open("r", encoding="utf-8-sig", newline="") as f:
            rows2 = list(csv.DictReader(f))
        rows2[0]["decision"] = "BUY"
        with p.open("w", encoding="utf-8-sig", newline="") as f:
            w2 = csv.DictWriter(f, fieldnames=B.AWAIT_COLS)
            w2.writeheader()
            for r in rows2:
                w2.writerow({k: r.get(k, "") for k in B.AWAIT_COLS})
        B.build_awaiting_map()
        with p.open("r", encoding="utf-8-sig", newline="") as f:
            again = list(csv.DictReader(f))
        check("R10 重跑 S2 不许抹掉用户已填的 decision",
              again and again[0]["decision"] == "BUY", str(again[0]["decision"]) if again else "空表")
    finally:
        import shutil
        shutil.rmtree(iso2, ignore_errors=True)
        (B.B_ROOT, B.WORK, B.LEDGER, B.INBOX_CSV, B.AWAIT_CSV) = old2

    # ---- 汇总 ----
    print("=" * 66)
    print("W3 真实公式回归（独立于 238 基线，不改其口径）")
    print("=" * 66)
    for name, ok, det in _RES:
        print(f"{'PASS' if ok else 'FAIL'} {name}" + (f"   [{det}]" if det and not ok else ""))
    bad = [n for n, ok, _ in _RES if not ok]
    print("-" * 66)
    print(f"合计 {len(_RES) - len(bad)}/{len(_RES)}" + ("" if not bad else f"  失败：{bad}"))
    return 0 if not bad else 1


if __name__ == "__main__":
    sys.exit(main())
