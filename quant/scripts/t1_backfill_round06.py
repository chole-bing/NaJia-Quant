"""T1 Step 5 · 把 round_06 的 20 条补录进 gate_report，并把 N 口径归一到 98。

**不重跑回测**：数据全部来自已有产物
  - `runs/RUN-001/rounds/round_06.json`   → 那 20 条的 gates / passed_all（现成的）
  - `runs/RUN-001/audit/dsr_detail.csv`   → 98 条的 SR / skew / kurt / n_obs / var_SR

做四件事（每件都带断言，改不动就报错退出，不静默跳过）：

 1. `gate_report.json`：items 78 → 98（追加 round_06 的 20 条），n_trials 78 → 98。
 2. G5 按 N_trials=98 全量重算（98 条，不是只补的 20 条）：
    用 dsr_detail 的 SR_daily/gamma3/gamma4/n_obs/var_SR_across_trials 调
    `gates.deflated_sharpe_ratio(..., n_trials=98)`，并与 dsr_detail 里已算好的
    `DSR_N98` 列**逐值比对**（相对误差 ≤ 1e-12），不一致就报错 —— 保证重算口径
    与审计产物同源，不是另起一套。
 3. `ledger.duckdb` 的 verdicts 表同步：98 条 trial 的 G5 行改成上面重算的值。
    否则账本里 G5 仍是 78 口径，会产生新的口径分裂。
 4. `audit/dsr_detail.csv` 只留正文口径列 `DSR_N98`；L1 口径的 `DSR_N27` 拆到
    `audit/dsr_detail_l1_reference.csv`（保留可查，但不再是正文口径）。

为什么要动 dsr_detail：B8 的正则是列名 `^DSR_N(\\d+)$`。把 27 与 98 并列输出，
等于在同一份结论里摆两套 N（27 是 L1 唯一骨架数，98 是 trial 数，不是同一件事）。

跑法（幂等，可反复跑）：
    cd "E:/Deepseek Harness Project/纳佳量化工作台/quant"
    .venv/Scripts/python.exe scripts/t1_backfill_round06.py --check   # 只校验，不写
    .venv/Scripts/python.exe scripts/t1_backfill_round06.py           # 执行
"""
from __future__ import annotations

import argparse
import csv
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from engine import gates  # noqa: E402
from engine.ledger import Ledger  # noqa: E402

RUN_DIR = ROOT / "runs" / "RUN-001"
GR_PATH = RUN_DIR / "gate_report.json"
R6_PATH = RUN_DIR / "rounds" / "round_06.json"
DSR_PATH = RUN_DIR / "audit" / "dsr_detail.csv"
DSR_L1_PATH = RUN_DIR / "audit" / "dsr_detail_l1_reference.csv"
LOCK_AUDIT = RUN_DIR / "params_lock_audit.json"

N_TARGET = 98
GATE_IDS = ["G1", "G2", "G3", "G4", "G5", "G6", "G7", "G8"]
ACTIVE = ["G1", "G3", "G4", "G5", "G6", "G7", "G8"]
TOL_REL = 1e-12


def _load(p: Path):
    return json.loads(p.read_text(encoding="utf-8"))


def _read_dsr() -> tuple[list[str], list[dict]]:
    with DSR_PATH.open(encoding="utf-8-sig", newline="") as f:
        rd = csv.DictReader(f)
        return list(rd.fieldnames or []), list(rd)


def _gates_list_to_dict(glist: list[dict]) -> dict:
    """round_06 的 gates 是 list（GateResult.as_dict 的数组形态），
    gate_report 的 items[i].gates 是 dict（by gate_id）—— 同源，只换容器。"""
    out = {}
    for g in glist:
        out[g["gate_id"]] = dict(g)
    missing = [g for g in GATE_IDS if g not in out]
    if missing:
        raise SystemExit(f"round_06 某条 trial 的 gates 缺 {missing}，拒绝补录")
    return out


def _passed_all(gd: dict) -> bool:
    """与 gates.all_passed 同口径：7 道 ACTIVE 门全 passed 才算过。"""
    return all(bool(gd[g]["passed"]) for g in ACTIVE)


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description="T1 Step 5 补录 + N 口径归一")
    ap.add_argument("--check", action="store_true", help="只校验，不写任何文件")
    ap.add_argument("--skip-ledger", action="store_true", help="不动 ledger.duckdb 的 verdicts")
    args = ap.parse_args(argv)

    gr = _load(GR_PATH)
    r6 = _load(R6_PATH)
    dsr_fields, dsr_rows = _read_dsr()

    items = gr["items"]
    have = {it["trial_id"] for it in items}
    r6_items = []
    for t in r6["trials"]:
        r6_items.append({
            "trial_id": t["trial_id"],
            "expr": t["expr"],
            "round_no": int(r6["round_no"]),
            "gates": _gates_list_to_dict(t["gates"]),
            "passed_all": bool(t["passed_all"]),
        })
    r6_ids = {it["trial_id"] for it in r6_items}

    print(f"gate_report 现有 items={len(items)}，round_06 有 {len(r6_items)} 条；"
          f"重叠 {len(have & r6_ids)} 条")
    if r6_ids <= have:
        # 幂等：已经补过，不再追加（重复追加会把 20 条算两遍，N 就假了）
        print("round_06 的 20 条已在 gate_report 里 → 跳过追加，只做重算与口径校验")
        merged = items
    elif have & r6_ids:
        raise SystemExit(
            f"round_06 只有部分 trial 在 gate_report 里（重叠 {len(have & r6_ids)} 条），"
            f"状态不一致，停下人工核对")
    else:
        merged = items + r6_items

    # ---- 口径同一性：dsr_detail 必须正好覆盖 78+20=98 条 ----
    dsr_by_id = {r["trial_id"].lstrip("\ufeff"): r for r in dsr_rows}
    all_ids = have | r6_ids
    if set(dsr_by_id) != all_ids:
        lack = all_ids - set(dsr_by_id)
        extra = set(dsr_by_id) - all_ids
        raise SystemExit(f"dsr_detail 与 78+20 条不一致：缺 {sorted(lack)[:5]} "
                         f"({len(lack)})、多 {sorted(extra)[:5]} ({len(extra)})")
    if len(all_ids) != N_TARGET:
        raise SystemExit(f"目标 N 应为 {N_TARGET}，实际 {len(all_ids)}")
    if len(merged) != N_TARGET:
        raise SystemExit(f"补录后 items 应为 {N_TARGET}，实际 {len(merged)}")

    # ---- G5 全量按 N=98 重算，并与 dsr_detail 的 DSR_N98 逐值比对 ----
    if "DSR_N98" not in dsr_fields:
        raise SystemExit(f"dsr_detail 缺 DSR_N98 列（现有 {dsr_fields}）")
    bad = []
    for it in merged:
        r = dsr_by_id[it["trial_id"]]
        sr = float(r["SR_daily"]); n_obs = int(r["n_obs"])
        skew = float(r["gamma3"]); kurt = float(r["gamma4"])
        var = float(r["var_SR_across_trials"])
        val = gates.deflated_sharpe_ratio(sr, n_obs, N_TARGET, skew, kurt, var)
        ref = float(r["DSR_N98"])
        if abs(val - ref) > TOL_REL * max(1.0, abs(ref)):
            bad.append(f"{it['trial_id']}: 重算 {val!r} ≠ dsr_detail {ref!r}")
            continue
        g5 = it["gates"]["G5"]
        g5["value"] = val
        g5["passed"] = bool(val > gates.DSR_MIN)
        g5["threshold"] = f"> {gates.DSR_MIN}"
        g5["reason"] = (f"DSR={val:.4f}（N_trials={N_TARGET}, SR_daily={sr:.4f}, "
                        f"skew={skew:.2f}, kurt={kurt:.2f}）")
    if bad:
        raise SystemExit("G5 重算与 DSR_N98 不一致，口径不同源：\n  " + "\n  ".join(bad[:5]))

    # passed_all 随 G5 重算
    changed_pass = 0
    for it in merged:
        new = _passed_all(it["gates"])
        if new != bool(it["passed_all"]):
            changed_pass += 1
        it["passed_all"] = new

    n_g5_pass = sum(1 for it in merged if it["gates"]["G5"]["passed"])
    print(f"G5 重算：98 条中 passed={n_g5_pass}；passed_all 变化 {changed_pass} 条")
    print(f"G5.value 区间：[{min(it['gates']['G5']['value'] for it in merged):.3e}, "
          f"{max(it['gates']['G5']['value'] for it in merged):.3e}]")

    if args.check:
        print("\n--check：仅校验，未写任何文件。校验全部通过。")
        return 0

    # ---- 1+2 写 gate_report ----
    gr["items"] = merged
    gr["n_trials"] = len(merged)
    gr["n_trials_note"] = (
        "T1（2026-11-18）补录：round_01..05 的 78 条 + round_06 的 20 条 = 98；"
        f"n_trials 取 ledger.dsr_denominator(RUN-001)，与 trials 表行数同源。"
        f"G5 全部按 N_trials={N_TARGET} 重算。"
    )
    GR_PATH.write_text(json.dumps(gr, ensure_ascii=False, indent=2),
                       encoding="utf-8", newline="\n")
    print(f"写入 {GR_PATH.relative_to(ROOT)}：n_trials={gr['n_trials']} items={len(merged)}")

    # ---- 3 同步 verdicts 的 G5 ----
    if not args.skip_ledger:
        led = Ledger()
        try:
            done = led.count_trials("RUN-001", done_only=True)
            if done != N_TARGET:
                raise SystemExit(f"账本 RUN-001 done trial={done} ≠ {N_TARGET}，拒绝写 verdicts")
            cur = 0
            for it in merged:
                g5 = it["gates"]["G5"]
                led.conn.execute(
                    "UPDATE verdicts SET passed=?, value=?, reason=? "
                    "WHERE trial_id=? AND gate_id='G5'",
                    [bool(g5["passed"]), float(g5["value"]), g5["reason"], it["trial_id"]],
                )
                cur += 1
            left = led.conn.execute(
                "SELECT count(*) FROM verdicts v JOIN trials t USING(trial_id) "
                "WHERE t.run_id='RUN-001' AND v.gate_id='G5'").fetchone()[0]
            print(f"verdicts G5 同步 {cur} 条（该 run G5 共 {left} 行）")
        finally:
            led.close()

    # ---- 4 dsr_detail 口径归一 ----
    if "DSR_N27" in dsr_fields:
        keep = ["trial_id", "expr", "n_obs", "SR_daily", "gamma3", "gamma4",
                "var_SR_across_trials", "DSR_N98"]
        lack = [c for c in keep if c not in dsr_fields]
        if lack:
            raise SystemExit(f"dsr_detail 缺列 {lack}，不拆")
        with DSR_L1_PATH.open("w", encoding="utf-8-sig", newline="") as f:
            w = csv.writer(f)
            w.writerow(["trial_id", "expr", "DSR_N27",
                        "note"])
            for r in dsr_rows:
                w.writerow([r["trial_id"], r["expr"], r["DSR_N27"],
                            "L1 口径（27 条唯一骨架）参考值，非结论级 N"])
        with DSR_PATH.open("w", encoding="utf-8-sig", newline="") as f:
            w = csv.writer(f)
            w.writerow(keep)
            for r in dsr_rows:
                w.writerow([r[c] for c in keep])
        print(f"dsr_detail.csv → 正文口径 {keep}")
        print(f"L1 参考 → {DSR_L1_PATH.relative_to(ROOT)}（DSR_N27，非结论级）")
    else:
        print("dsr_detail.csv 已无 DSR_N27 列，跳过拆分（幂等）")

    # ---- 4b W2 收口报告：把 L1 与 L0 的并列写法改成「唯一结论级 N」表述 ----
    # B8 只认结论级 N。原文「L0 = 98，L1 = 27」把 trial 数（98）和 L1 唯一骨架数（27）
    # 并列成两个"口径"，读起来像两套 N。这里不删任何数字，只把它们的身份写清楚。
    W2_PATH = RUN_DIR / "W2-收口报告.md"
    OLD = "L0 = 98，L1 = 27，L2 族 = 26，`sum(各族 L1) = 27 = L1 总数`（对账 PASS）。"
    NEW = ("L0 = 98（**唯一结论级 N** = ledger trials 行数 = 独立试验数；G5 的 DSR 分母也是 98），"
           "L1 口径的唯一骨架数 = 27、L2 族数 = 26（这两个是族内计数，"
           "**不是独立试验数**，不进结论级 N），"
           "`sum(各族 L1) = 27 = L1 总数`（对账 PASS）。")
    w2 = W2_PATH.read_text(encoding="utf-8")
    if OLD in w2:
        if w2.count(OLD) != 1:
            raise SystemExit("W2 里目标句子出现不止 1 次，停下核对")
        W2_PATH.write_text(w2.replace(OLD, NEW), encoding="utf-8", newline="\n")
        print(f"W2-收口报告：L0/L1 口径表述已改成「唯一结论级 N」")
    elif NEW in w2:
        print("W2-收口报告：口径表述已是新写法（幂等）")
    else:
        raise SystemExit("W2 里既没找到原文也没找到新文，报告被改过 → 停下核对，不猜")

    # ---- 5 参数锁事实记录（A6 用；不伪造时间戳）----
    led = Ledger()
    try:
        first = led.conn.execute(
            "SELECT min(created_at) FROM trials WHERE run_id='RUN-001'").fetchone()[0]
        ts = led.mark_params_locked("RUN-001")
    finally:
        led.close()
    from datetime import datetime as _dt
    first_s = str(first)
    satisfied = ts < first_s            # 同格式 ISO 字符串，可直接比
    # 参数池在 run 期间是否被改过：用真实 mtime，不硬编码任何时间戳
    param_files = ["engine/hypotheses.py", "engine/hypotheses_r6.py", "engine/mutate.py"]
    evidence = []
    for f in param_files:
        p = ROOT / f
        if not p.exists():
            continue
        mt = _dt.fromtimestamp(p.stat().st_mtime).isoformat(timespec="seconds")
        evidence.append({"file": f, "mtime": mt,
                         "after_first_trial": mt > first_s})
    payload = {
        "run_id": "RUN-001",
        "params_locked_at": ts,
        "first_trial_created_at": first_s,
        "a6_satisfied": bool(satisfied),
        "written_by": "scripts/t1_backfill_round06.py",
        "param_pool_mtime_evidence": evidence,
        "note": (
            "本时间戳是**真实写入时刻**，不是回填的历史时间。RUN-001 的 98 条 trial "
            "在 2026-11-16 18:05:51 起跑，当时无锁参记录；事后补写的锁必然晚于首条 "
            "trial，因此 A6（要求 locked_at 早于首条 trial）如实判 FAIL。"
            "附加事实：param_pool_mtime_evidence 里 hypotheses_r6.py 的 mtime 晚于"
            "首条 trial（round 6 换了假设池，见 scripts/pa4_round6.py），说明该 run "
            "期间参数池确实被替换过 —— A6 的 FAIL 指向的是真实发生的事，"
            "不是单纯的记录缺失。若要取得 A6 PASS，只能在**新 run** 的首条 trial "
            "之前调用 Ledger.mark_params_locked（b/batch.py promote-official 已挂该调用）。"
        ),
    }
    LOCK_AUDIT.write_text(json.dumps(payload, ensure_ascii=False, indent=2),
                          encoding="utf-8", newline="\n")
    print(f"参数锁事实记录 → {LOCK_AUDIT.relative_to(ROOT)}：locked_at={ts}，"
          f"首条 trial={first_s}，A6 满足={satisfied}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
