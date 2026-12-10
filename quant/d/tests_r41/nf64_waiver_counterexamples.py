"""NF64-内部编号 · D1 历史豁免机制反例自测（dev-B41 / 内部编号）。

只认事实：全部在 tempfile 临时目录上跑**真实 p07.main()**，monkeypatch
p07.QUANT 指向临时根，绝不碰生产 logs/ratelimit/，测完临时目录自动删除。

四个场景：
  A  豁免条目三项齐全（reason/evidence/accepted_by）→ 历史违规被豁免 → 期望 GREEN(0)
  A' 同一历史违规但不放豁免文件（对照）→ 期望 RED(1)，证明 A 的绿确由豁免带来
  B  条目删掉 accepted_by（三项不全）→ 照常判红 → 期望 RED(1)
  C  未来日期 2026-12-02 的违规（sid 已在历史豁免名单）→ 一律真判 → 期望 RED(1)

退出码：全场景符合期望 → 0；任一不符 → 1。
"""
from __future__ import annotations

import contextlib
import io
import json
import sys
import tempfile
from pathlib import Path

HERE = Path(__file__).resolve()
QUANT_ROOT = HERE.parents[2]  # d/tests_r41/ -> quant/
PROBES = QUANT_ROOT / "scripts" / "probes"
sys.path.insert(0, str(PROBES))

import p07_ingest_rate_audit as p07  # noqa: E402

SID = "em_push2"
HIST = "2026-11-30.jsonl"
FIXED = "2026-12-01.jsonl"
FUTURE = "2026-12-02.jsonl"


def rec(sid: str, mi: float, gap: float, ok: bool) -> dict:
    return {"sid": sid, "min_interval": mi, "gap_actual": gap, "ok": ok}


def write_jsonl(path: Path, rows: list[dict]) -> None:
    path.write_text(
        "\n".join(json.dumps(r, ensure_ascii=False) for r in rows),
        encoding="utf-8",
    )


def full_waiver() -> dict:
    return {"waived": {
        f"{HIST}|{SID}": {
            "reason": "反例自测：修复前历史违规 gap=1.36 < 声明 1.5",
            "evidence": {"cmd": "反例自测构造", "out": "gap=1.36<mi=1.5"},
            "accepted_by": "dev-B41 内部编号 反例自测",
        }
    }}


def base_logs(rl: Path) -> None:
    # 历史违规 1 条 + 更晚日期的修复后合规实证 1 条（满足"不许只豁免不修"）
    write_jsonl(rl / HIST, [rec(SID, 1.5, 1.36, False)])
    write_jsonl(rl / FIXED, [rec(SID, 1.5, 1.80, True)])


def case_a(rl: Path) -> None:
    base_logs(rl)
    (rl / "_historical_waiver.json").write_text(
        json.dumps(full_waiver(), ensure_ascii=False), encoding="utf-8")


def case_a_prime(rl: Path) -> None:
    base_logs(rl)  # 无豁免文件


def case_b(rl: Path) -> None:
    base_logs(rl)
    w = full_waiver()
    del w["waived"][f"{HIST}|{SID}"]["accepted_by"]  # 三项不全
    (rl / "_historical_waiver.json").write_text(
        json.dumps(w, ensure_ascii=False), encoding="utf-8")


def case_c(rl: Path) -> None:
    base_logs(rl)
    # 未来日期同 sid 再违规一条：豁免 key 是 (文件名,sid)，不含未来文件名 → 必须真判红
    write_jsonl(rl / FUTURE, [rec(SID, 1.5, 1.36, False)])
    (rl / "_historical_waiver.json").write_text(
        json.dumps(full_waiver(), ensure_ascii=False), encoding="utf-8")


def run_case(label: str, setup, expect_exit: int) -> bool:
    with tempfile.TemporaryDirectory(prefix="r41_nf64_") as td:
        root = Path(td)
        rl = root / "logs" / "ratelimit"
        rl.mkdir(parents=True)
        setup(rl)
        old = p07.QUANT
        p07.QUANT = root
        buf = io.StringIO()
        try:
            with contextlib.redirect_stdout(buf):
                code = p07.main()
        finally:
            p07.QUANT = old
        payload = json.loads(buf.getvalue())
        ok = code == expect_exit
        print(f"[{label}] verdict={payload['verdict']} exit={code} "
              f"期望exit={expect_exit} -> {'OK' if ok else 'FAIL'}")
        print(f"  fact   : {payload['fact']}")
        print(f"  actual : {payload['actual']}")
        return ok


def main() -> int:
    results = [
        run_case("A  三项齐全→豁免", case_a, 0),
        run_case("A' 无豁免对照→红", case_a_prime, 1),
        run_case("B  删accepted_by→红", case_b, 1),
        run_case("C  未来日期违规→真判红", case_c, 1),
    ]
    print(f"RESULT {sum(results)}/{len(results)} 场景符合期望")
    return 0 if all(results) else 1


if __name__ == "__main__":
    sys.exit(main())
