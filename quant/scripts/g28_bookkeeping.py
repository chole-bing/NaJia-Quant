# -*- coding: utf-8 -*-
"""G28 的账本维护器（轮次无关）—— 把「闸门结果」真正写进 loop_state。

为什么需要这个脚本（2026-12-03 r54/r55 实测，P24 探针亲手抓出来的）
------------------------------------------------------------------
G28 的判据是「闸门通过后若再改产物，必须复跑闸门并写 regate」。它读两个字段：
`loop_state.gate_passed_at` 与 `loop_state.post_gate_writes`。

问题不是判据错，而是**维护这两个字段的脚本轮次写死**（`scripts/r49_close_round.py`
里 `gate_49.json`），第 50 轮起根本跑不了 → `post_gate_writes` 永远 `[]` → G28 读到空就
报「之后无写入 → PASS 对应最新快照」。这就是 HR-92 那次事故的形状：账面上看不出来。

更隐蔽的一层：**闸门 FAIL 的那一轮，账本里没有任何痕迹**。
r55 的 gate_55.json 明明是 `verdict=FAIL`，但 loop_state 只留 r54 的 `gate_passed_at`，
于是任何人都无法从账本上区分「r55 没跑闸门」和「r55 跑了、没过」。
本脚本补的就是这两个字段：`gate_last_round` / `gate_last_verdict`。

用法
----
    # 收口：把本轮的闸门结果落账（PASS 才刷新 gate_passed_at）
    python scripts/g28_bookkeeping.py --round 56

    # 闸门通过后又改了文件：登记一条写入，供 G28 要求复跑
    python scripts/g28_bookkeeping.py --round 56 --write-log state/loop/report_56-driver.md

    # 只读校验，不写
    python scripts/g28_bookkeeping.py --round 56 --check

退出码
------
    0  账本已一致（或已成功写入）
    1  校验发现不一致（--check）
    2  无法判定（缺 gate_<NN>.json / 读不到 loop_state）

设计约束
--------
  · 轮次全部来自 `--round`，代码里**不许出现** `gate_NN.json` 这种写死的常量；
  · 写盘走 `write_json_safe`（原子替换 + 回读校验），不许直接 open(...,'w')；
  · FAIL 时**不改** `gate_passed_at`——上一次真通过是什么时候就说什么时候，
    撒谎的「最新通过」比没有更危险。
"""
from __future__ import annotations

import argparse
import json
import sys
from datetime import datetime
from pathlib import Path

QUANT = Path(__file__).resolve().parents[1]
SD = QUANT / "state" / "loop"
sys.path.insert(0, str(QUANT / "scripts"))

from write_json_safe import write_json_safe  # noqa: E402


def _load(p: Path) -> dict:
    try:
        return json.load(open(p, encoding="utf-8-sig"))
    except FileNotFoundError:
        return {}
    except Exception as exc:                                    # noqa: BLE001
        print(f"[FATAL] 读不了 {p.name}：{type(exc).__name__}: {exc}")
        raise SystemExit(2)


def _now() -> str:
    return datetime.now().astimezone().isoformat(timespec="seconds")


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description="G28 账本维护（轮次无关）")
    ap.add_argument("--round", type=int, required=True, help="本轮编号 NN")
    ap.add_argument("--write-log", default="", metavar="FILE",
                    help="登记一条「闸门通过后写入」，触发 G28 要求 regate")
    ap.add_argument("--check", action="store_true", help="只校验不写")
    ap.add_argument("--state-dir", default=str(SD), help="state/loop 目录（控制组测试用）")
    args = ap.parse_args(argv)

    sd = Path(args.state_dir)
    nn = args.round
    gate_p = sd / f"gate_{nn}.json"
    st_p = sd / "loop_state.json"

    gate = _load(gate_p)
    if not gate:
        print(f"[FATAL] 缺 {gate_p.name}：先跑 `accept/_loop_gate.py --round {nn}` 再来落账")
        return 2
    st = _load(st_p)
    if not st:
        print(f"[FATAL] 读不到 {st_p}")
        return 2

    verdict = str(gate.get("verdict") or "").upper()
    if verdict not in ("PASS", "WARN", "FAIL", "REJECT"):
        print(f"[FATAL] gate_{nn}.json 的 verdict={gate.get('verdict')!r} 不认识，拒绝落账")
        return 2
    exit_code = gate.get("exit")
    if exit_code is None:
        # 闸门脚本新版的字段名是 exit_code，旧版是 exit；两个都没有就不能声称知道通过与否
        exit_code = gate.get("exit_code")
    gen = str(gate.get("generated_at") or "")
    reg = gate.get("regate") if isinstance(gate.get("regate"), list) else []
    reg_at = [str(x.get("at")) for x in reg if isinstance(x, dict) and x.get("at")]

    # 通过时刻的锚点：PASS 才刷新；FAIL 一律不动上一次真通过的时刻
    passed = verdict in ("PASS", "WARN")
    anchor = max([gen] + reg_at) if passed and (gen or reg_at) else str(st.get("gate_passed_at") or "")

    problems: list[str] = []
    if args.check:
        cur_round = st.get("gate_last_round")
        cur_verdict = str(st.get("gate_last_verdict") or "").upper()
        if cur_round != nn:
            problems.append(f"gate_last_round={cur_round!r} ≠ 本轮 {nn}（本轮的闸门结果没落账）")
        if cur_verdict != verdict:
            problems.append(f"gate_last_verdict={cur_verdict!r} ≠ gate_{nn}.json 的 {verdict!r}")
        if passed and not anchor:
            problems.append("本轮闸门通过，但账本里没有可用的通过时刻")
        if problems:
            print("[check] 不一致：\n  - " + "\n  - ".join(problems))
            return 1
        print(f"[check] 一致：round={nn} verdict={verdict} gate_passed_at={anchor or '无'}")
        return 0

    st["gate_last_round"] = nn
    st["gate_last_verdict"] = verdict
    st["gate_last_exit"] = exit_code
    st["gate_last_at"] = anchor if passed else str(gate.get("generated_at") or _now())
    if passed:
        st["gate_passed_at"] = anchor
        st["gate_passed_round"] = nn
    else:
        # 显式写清楚：本轮没有通过，上一次通过是第几轮 —— 读账的人不该靠推理
        st["gate_last_no_pass_note"] = (
            f"第 {nn} 轮闸门 verdict={verdict}（exit={exit_code}），"
            f"gate_passed_at 仍指第 {st.get('gate_passed_round') or '?'} 轮，不是本轮"
        )

    if args.write_log:
        writes = st.get("post_gate_writes")
        if not isinstance(writes, list):
            writes = []
        writes.append({
            "at": _now(),
            "round": nn,
            "file": args.write_log,
            "what": f"闸门通过后的收口写入（{args.write_log}）",
        })
        st["post_gate_writes"] = writes
        print(f"[log] 登记写入 #{len(writes)}：{args.write_log}")

    write_json_safe(st_p, st)
    print(f"[ok] round={nn} verdict={verdict} exit={exit_code} "
          f"gate_passed_at={st.get('gate_passed_at')}（第 {st.get('gate_passed_round')} 轮）")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
