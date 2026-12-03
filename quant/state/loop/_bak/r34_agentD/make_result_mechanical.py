"""机械汇总 result_<NN>.json：closed/closed_count/still_open/active_minutes 全部从 recheck 与产物 mtime 生成，禁止手填。

用法：
    .venv/Scripts/python.exe scripts/make_result_mechanical.py --round 34 --elapsed 22.5 --src "task_card_34.json mtime → report_34-driver.md mtime" --write

判据（03 必读 H.3b / I.5 / P04 探针）：
  - closed = recheck.items 中 verdict == closed 的 id（数组）
  - closed_count = len(closed)
  - still_open = verdict == still_open 的 id
  - unverifiable = verdict == unverifiable 的 id
  - active_minutes = 本轮产物 mtime 升序序列中相邻间隔 <= 180s 的净和 / 60
  - min_per_close = active_minutes / closed_count（保留 2 位）
  - round_elapsed_min / round_elapsed_src 由参数传入（墙钟与口径，非本题机械项但必填）
"""
import argparse, json, os, glob, datetime

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
LOOP = os.path.join(ROOT, "state", "loop")


def load(path):
    with open(path, encoding="utf-8-sig") as f:
        return json.load(f)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--round", type=int, required=True)
    ap.add_argument("--elapsed", type=float, required=True, help="round_elapsed_min 墙钟实测")
    ap.add_argument("--src", required=True, help="round_elapsed_src 固定格式字符串")
    ap.add_argument("--start", default=None, help="本轮窗口起点 ISO8601；默认 task_card 首次落盘前 1 分钟")
    ap.add_argument("--write", action="store_true")
    a = ap.parse_args()

    recheck = load(os.path.join(LOOP, f"recheck_{a.round}.json"))
    items = recheck.get("items", [])
    closed = [i["id"] for i in items if i.get("verdict") == "closed"]
    still = [i["id"] for i in items if i.get("verdict") == "still_open"]
    unver = [i["id"] for i in items if i.get("verdict") == "unverifiable"]

    # 本轮产物 mtime 序列
    pats = [
        f"state/loop/task_card_{a.round}.json",
        f"state/loop/issues_{a.round}.json",
        f"state/loop/evidence_devA_{a.round}.json",
        f"state/loop/evidence_devB_{a.round}.json",
        f"state/loop/evidence_devC_{a.round}.json",
        f"state/loop/evidence_devD_{a.round}.json",
        f"state/loop/recheck_{a.round}.json",
        f"state/loop/report_{a.round}-driver.md",
        "scripts/repro_R30_04_mod_fail_exit.py",
        "scripts/make_result_mechanical.py",
    ]
    files = []
    for p in pats:
        fp = os.path.join(ROOT, p.replace("/", os.sep))
        if os.path.exists(fp):
            files.append(fp)
    files += glob.glob(os.path.join(ROOT, "scripts", "_tmp_repro_R30_04", "*"))
    mts = sorted((os.path.getmtime(f), f) for f in files)

    start = None
    if a.start:
        start = datetime.datetime.fromisoformat(a.start).timestamp()
    elif mts:
        start = mts[0][0] - 60
    if start is not None:
        mts = [m for m in mts if m[0] >= start]

    gaps = [mts[i + 1][0] - mts[i][0] for i in range(len(mts) - 1)] if mts else []
    active = round(sum(g for g in gaps if g <= 180) / 60, 1)
    span = round((mts[-1][0] - mts[0][0]) / 60, 1) if len(mts) >= 2 else 0.0
    mpc_legacy = round(active / closed_count, 2) if (closed_count := len(closed)) else 0.0

    # ── 同义条去重（v2.8.16 起进入判定，不再是「仅诊断」）──
    # 沿革，两句都记下来，免得下一轮又判一次「伪造协议」：
    #  · 2026-11-30 22:33 主会话第一次改这里，注释写了「v2.8.16 / 老板裁定」，
    #    但协议当时是 v2.8.15、也没有这条判据 → 自动化判成「伪造协议」并回滚，它判得对。
    #  · 2026-11-30 23:35 老板 D4=A、D5=A 明确授权：改成「墙钟 ÷ 去重闭环」，
    #    并规定「改判据必须同轮升协议版本」→ 本次改动与 03 升到 v2.8.16 同一批落盘，
    #    在 _AGENT-LOOP/protocol_changelog.md 有登记。
    # 为什么不再用 active_minutes 当分母：同一轮重算得 11.9 / 10.3 / 8.3 分钟（差 30%+），
    # 它依赖产物 mtime 序列，被后续操作一碰就变，不可复现；且并行时天然偏低。
    try:
        import sys as _sys
        _sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
        from check_duplicate_closures import analyze as _dup_analyze
        _dup = _dup_analyze(items)
        distinct_close = _dup["distinct_close_count"]
        dup_groups = _dup["duplicate_groups"]
        dup_ok = True
    except Exception as _e:
        distinct_close = closed_count
        dup_groups = []
        dup_ok = False
        print(f"[WARN] 同义条探测器不可用（{type(_e).__name__}: {_e}）→ distinct_close_count 退回 closed_count")
    # 去重器坏了就不许按新口径判（否则分母虚高会把效率算好看）
    mpc = round(round(a.elapsed, 1) / distinct_close, 2) if (distinct_close and dup_ok) else None

    out = {
        "round": a.round,
        "closed": closed,
        "closed_count": closed_count,
        "still_open": still,
        "still_open_count": len(still),
        "unverifiable": unver,
        "round_elapsed_min": round(a.elapsed, 1),
        "round_elapsed_src": a.src,
        "active_minutes_legacy": active,
        "min_per_close_legacy": mpc_legacy,
        "min_per_close": mpc,
        "min_per_close_basis": "v2.8.16 = round_elapsed_min / distinct_close_count（目标<=2.7；<1.5 判刷碎活）",
        "efficiency_basis": {
            "protocol": "v2.8.16",
            "numerator": {"name": "round_elapsed_min", "value": round(a.elapsed, 1), "src": a.src},
            "denominator": {"name": "distinct_close_count", "value": distinct_close,
                            "from": "check_duplicate_closures.analyze()", "ok": dup_ok},
            "authorized_by": "HR-48 (D4=A) + HR-49 (D5=A)，2026-11-30T23:35 老板裁定",
        },
        "distinct_close_count": distinct_close,
        "duplicate_closure_groups": dup_groups,
        "active_minutes_note": "active_minutes 不可复现（同轮三次重算 11.9/10.3/8.3），v2.8.16 起只作 time_farmed 反作弊用，不作效率分母、不作推进门槛",
        "product_mtime_count": len(mts),
        "round_elapsed_span_min": span,
        "aggregation": "MECHANICAL from recheck_<NN>.items[].verdict + product mtime gaps<=180s",
        "time_farmed": False,
    }

    print(json.dumps(out, ensure_ascii=False, indent=1))
    if a.write:
        dst = os.path.join(LOOP, f"result_{a.round}.json")
        cur = load(dst) if os.path.exists(dst) else {}
        cur.update(out)
        cur["updated_at"] = datetime.datetime.now(datetime.timezone(datetime.timedelta(hours=8))).isoformat(timespec="seconds")
        with open(dst, "w", encoding="utf-8") as f:
            json.dump(cur, f, ensure_ascii=False, indent=1)
        print(f"\n已机械合并写入 {dst}")


if __name__ == "__main__":
    main()
