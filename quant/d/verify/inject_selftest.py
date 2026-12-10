# -*- coding: utf-8 -*-
"""D2 越界排除路径 · 注入自检（2026-11-19 · 对账与注入组）

accept D2 是三档判定：
  ① 闸门未实装                        → WARN
  ② 已实装但当日 0 条越界              → WARN（排除路径未实测，不许假 PASS）
  ③ 有越界且越界 code 确实没进 scores → PASS

现状卡在 ②：`d/verify/cross.py` 实装了，但两个源从来没真的吵过架，
「整行丢弃」这条路径**从未被执行过**。本脚本造一次真实触发，并把证据与复原
证明一起落盘：

  0. 预检：对**未改动**的当日补行做一次真对拍（qt 全池 / 日K抽样），确认
     基线 0 越界——否则后面分不清是谁的锅。
  1. 基线：对将被触碰的每个文件记 sha256（含「原本不存在」这一状态），
     并整目录快照 d/out、d/data/daily_ext。
  2. 注入：把目标 code 的 close 乘 `--factor`（默认 1.5），远超
     tol = max(tol_rel×|ref|, 1 tick=0.001 元)。
  3. 触发：删掉当日 verify 缓存（否则读到缓存的「已对过」结论），跑 `d.gate.run_day`。
  4. 断言：alerts.suspect 非空且含目标 code；scores 的 code 池里**没有**它；
     dropped_rows ≥ 1。
  5. 取证：触发那一次的三件产物 + 注入后的行 + 注入后的 verify 缓存
     → `runs/<RUN>/audit/d2_injection_<ts>/`（「真实触发的那一次产物」留在这里）。
  6. 复原：原文件按字节回拷；原本不存在的文件直接删除。逐个比 sha256 / 比对「不存在」。
  7. 复核：复原后再跑一次（write=False），断言 suspect=0 且目标 code 回到池内；
     复核期间被重新生成的中间文件一并清掉，最终目录快照必须与基线完全一致。

铁律
----
* 绝不改动 data/etf_daily*.parquet（sha256 已冻结）。
* 复原不完整 → 立刻非 0 退出，绝不把脏数据留在盘上。
* 只读 accept/check.py，不碰 ledger.duckdb。

用法
----
  .venv/Scripts/python.exe d/verify/inject_selftest.py --as-of 2026-11-19
"""
from __future__ import annotations

import argparse
import datetime as dt
import hashlib
import json
import shutil
import sys
from pathlib import Path

import pandas as pd

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))

EXT_DIR = ROOT / "d" / "data" / "daily_ext"
OUT_DIR = ROOT / "d" / "out"


def sha256(p: Path) -> str:
    h = hashlib.sha256()
    with open(p, "rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def dir_sha(dirp: Path) -> dict[str, str]:
    if not dirp.exists():
        return {}
    return {str(p.relative_to(ROOT)): sha256(p) for p in sorted(dirp.rglob("*")) if p.is_file()}


class Log:
    def __init__(self, path: Path):
        path.parent.mkdir(parents=True, exist_ok=True)
        self.f = open(path, "w", encoding="utf-8")

    def __call__(self, msg: str = "") -> None:
        print(msg)
        self.f.write(msg + "\n")
        self.f.flush()

    def close(self) -> None:
        self.f.close()


def pool_codes(as_of: str) -> set[str]:
    """完全复刻 build_pool 的池过滤（etf_list + signal 配置 + list_date<=t_last）。"""
    from d import gate as G

    v = G.values(G.load_config())
    lst = pd.read_parquet(ROOT / "data" / "etf_list.parquet")
    # 跨境已在数据层删行；与 build_pool 同一条硬拒绝，任何塞回来的立刻抛错
    G.assert_no_cross_border(lst, where="inject_selftest/pool_codes")
    pool = lst.copy()
    if v["signal.pool_category"] == "股票":
        pool = pool[pool["category"] == "股票"]
    pool["list_date"] = pd.to_datetime(pool["list_date"], errors="coerce")
    _, t_last = G.trading_dates(as_of)
    pool = pool[pool["list_date"].isna() | (pool["list_date"] <= t_last)]
    return set(pool["code"].astype(str)), t_last


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--as-of", default="2026-11-19")
    ap.add_argument("--run", default="RUN-001")
    ap.add_argument("--factor", type=float, default=1.5)
    a = ap.parse_args(argv)

    ts = dt.datetime.now().strftime("%Y%m%dT%H%M%S")
    ev = ROOT / "runs" / a.run / "audit" / f"d2_injection_{ts}"
    ev.mkdir(parents=True, exist_ok=True)
    bak = ev / "bak"
    bak.mkdir(exist_ok=True)
    log = Log(ev / "run.log")

    stamp = a.as_of.replace("-", "")
    ext_p = EXT_DIR / f"{a.as_of}.parquet"
    ver_p = EXT_DIR / f"{a.as_of}.verify.json"
    out_p = {
        "scores": OUT_DIR / f"scores_{stamp}.parquet",
        "orders": OUT_DIR / f"orders_{stamp}.csv",
        "alerts": OUT_DIR / f"alerts_{stamp}.json",
    }
    log(f"== D2 注入自检 · as_of={a.as_of} ==")
    log(f"证据目录 {ev}")

    from d import gate
    from d.verify import cross as X

    # ---- 会话基线：必须在「补行文件被创建之前」先拍一次，否则 created 的文件会被当成基线，
    #      复原时就变成「保留」而不是「删除」，等于把本会话新增的缓存留在盘上。
    track = {"ext": ext_p, "verify_cache": ver_p, **out_p}
    base = {k: (sha256(v) if v.exists() else None) for k, v in track.items()}
    snap_before = {"d/out": dir_sha(OUT_DIR), "d/data/daily_ext": dir_sha(EXT_DIR)}
    log("\n-- 会话基线（None = 会话开始时不存在）--")
    for k, v in base.items():
        log(f"  {k:14s} {str(v)[:20]:22s} {track[k].relative_to(ROOT)}")

    # ---------------------------------------------------------------- 0 准备
    created_ext = base["ext"] is None
    if created_ext:
        from d.sources import s_tdx

        log("当日 daily_ext 不存在 → 由 tdx 盘后包补一次（与 gate.trading_dates 同路径）")
        df_ext = s_tdx.fetch_day(stamp)
        EXT_DIR.mkdir(parents=True, exist_ok=True)
        df_ext.to_parquet(ext_p, index=False)
        log(f"  已落盘 {ext_p.relative_to(ROOT)}：{len(df_ext)} 行 sha256={sha256(ext_p)[:16]}…"
            f"（干净原始包，非注入内容）")
    ext = pd.read_parquet(ext_p)
    ext["code"] = ext["code"].astype(str)
    ext["date"] = pd.to_datetime(ext["date"]).dt.normalize()

    codes, t_last = pool_codes(a.as_of)
    add0 = ext[ext["code"].isin(codes)].copy()
    log(f"池 {len(codes)} 只；当日补行命中池内 {len(add0)} 行；t_last={t_last.date()}")

    # ---------------------------------------------------------------- 0.5 基线
    log("\n-- 预检：未改动的当日补行做一次真对拍（证明基线干净）--")
    pre = X.verify_day(a.as_of, add0[["code", "close", "amount"]])
    log(f"  route={pre['route']} checked={pre['checked']} fields={pre['fields']} "
        f"suspects={len(pre['suspects'])}")
    if pre["suspects"]:
        log("BLOCKED 基线本身就有越界（真实数据不一致），不能拿来验注入")
        return 3
    if int(pre["checked"]) == 0:
        log("BLOCKED 基线 checked=0（源不可用），注入无法验证")
        return 3

    if pre["route"] == "qt_snapshot":
        target = sorted(add0["code"].astype(str))[0]
        target6 = target.replace("sh", "").replace("sz", "").replace("bj", "")[:6]
        covered = pre["checked"]
        log(f"  qt 全池路由：{covered}/{len(add0)} 只对拍 → 注入任意池内标的都会被看到")
    else:
        probe = add0.copy()
        probe["close"] = pd.to_numeric(probe["close"], errors="coerce") * a.factor
        res = X.verify_day(a.as_of, probe[["code", "close", "amount"]])
        sampled = sorted({s["code"] for s in res["suspects"]})
        log(f"  日K抽样路由：把整池改坏后回显命中的 {len(sampled)} 只：{sampled}")
        if not sampled:
            log("BLOCKED 抽样没拿到名单，不敢注入")
            return 3
        target6 = sampled[0]
        covered = len(sampled)

    mask = ext["code"].str.replace(r"^(sh|sz|bj)", "", regex=True) == target6
    if not mask.any():
        log(f"BLOCKED 目标 {target6} 不在 daily_ext")
        return 3
    target_code = str(ext.loc[mask, "code"].iloc[0])

    for k, p in track.items():
        if p.exists():
            shutil.copy2(p, bak / f"{k}__{p.name}")

    # ---------------------------------------------------------------- 1 注入
    old_close = float(ext.loc[mask, "close"].iloc[0])
    new_close = round(old_close * a.factor, 4)
    clean_sha = sha256(ext_p)          # 注入前的「干净包」hash（created 的文件也有这一条）
    ext.loc[mask, "close"] = new_close
    ext.to_parquet(ext_p, index=False)
    tol = max(abs(1e-4 * new_close), 0.001)
    log(f"\n-- 注入 --\n  {target_code}（{target6}）：close {old_close} → {new_close}（×{a.factor}）")
    log(f"  容差 max(1e-4×{new_close}, 0.001)={tol:.6f} 元；实际偏离 {abs(new_close - old_close):.4f} 元"
        f"（{abs(new_close - old_close) / tol:.0f}× 容差）")

    # ---------------------------------------------------------------- 2 触发
    if ver_p.exists():
        ver_p.unlink()
        log("  已删除当日 verify 缓存（原文件已备份），强制重新对拍")
    else:
        log("  当日无 verify 缓存（本日首次跑）")

    log("\n-- gate.run_day（真实链路：build_pool → 双源校验 → 丢行 → scores/orders/alerts）--")
    t0 = dt.datetime.now()
    run = gate.run_day(as_of=a.as_of, write=True)
    log(f"  完成 {(dt.datetime.now() - t0).total_seconds():.1f}s")

    alerts, scores = run["alerts"], run["scores"]
    sus = alerts.get("suspect") or []
    cs = alerts.get("cross_section") or {}
    sus_codes = sorted({str(s.get("code")) for s in sus})
    codes_in_scores = set(scores["code"].astype(str).str.replace(r"^(sh|sz|bj)", "", regex=True))
    leaked = target6 in codes_in_scores
    dropped = int(cs.get("cross_check_dropped_rows") or 0)
    log(f"  alerts.suspect={len(sus)} 条，涉及 {sus_codes}")
    log(f"  cross_section: status={cs.get('cross_check_status')} route={cs.get('cross_check_route')} "
        f"fields={cs.get('cross_check_fields')} checked={cs.get('cross_check_checked')} "
        f"dropped_rows={dropped} pool_size={cs.get('pool_size')}")
    log(f"  scores {len(scores)} 行；目标 {target6} 是否泄漏进 scores：{leaked}")

    ok = bool(sus) and target6 in sus_codes and not leaked and dropped >= 1
    if not ok:
        log("断言失败：注入没有被丢弃链路拦下")
        for k, p in track.items():
            if base[k] is None:
                p.unlink(missing_ok=True)
            else:
                shutil.copy2(bak / f"{k}__{p.name}", p)
        log("已按基线复原（断言失败路径）")
        log.close()
        return 4

    # ---------------------------------------------------------------- 3 取证
    for k, p in out_p.items():
        shutil.copy2(p, ev / f"triggered_{p.name}")
    inj = pd.read_parquet(ext_p)
    inj = inj[inj["code"].astype(str) == target_code]
    (ev / "injected_rows.json").write_text(json.dumps({
        "target": target6, "code": target_code, "old_close": old_close,
        "new_close": new_close, "factor": a.factor,
        "rows": inj.astype(str).to_dict("records"),
    }, ensure_ascii=False, indent=2), encoding="utf-8")
    if ver_p.exists():
        shutil.copy2(ver_p, ev / "triggered_verify_cache.json")

    # ---------------------------------------------------------------- 4 复原
    log("\n-- 复原 --")
    all_eq = True
    for k, p in track.items():
        if base[k] is None:
            p.unlink(missing_ok=True)
            now_absent = not p.exists()
            eq = now_absent
            log(f"  {k:14s} 基线=不存在 → 现在={'不存在' if now_absent else '仍存在'}  {eq}")
        else:
            shutil.copy2(bak / f"{k}__{p.name}", p)
            eq = sha256(p) == base[k]
            log(f"  {k:14s} {base[k][:16]}… vs {sha256(p)[:16]}…  {eq}")
        all_eq = all_eq and eq

    snap_after = {"d/out": dir_sha(OUT_DIR), "d/data/daily_ext": dir_sha(EXT_DIR)}
    diff1 = {}
    for d_ in snap_before:
        changed = sorted({p for p in set(snap_before[d_]) | set(snap_after[d_])
                          if snap_before[d_].get(p) != snap_after[d_].get(p)})
        diff1[d_] = changed
        log(f"  目录 {d_:20s} 变化 {len(changed)} 个 {changed[:6]}")
    if not all_eq or any(diff1.values()):
        log("BLOCKED 复原不完整，需人工介入")
        log.close()
        return 5

    # ---------------------------------------------------------------- 5 复核
    log("\n-- 复原后复核（write=False，不落 d/out）--")
    clean = gate.run_day(as_of=a.as_of, write=False)
    sus2 = clean["alerts"].get("suspect") or []
    cs2 = clean["alerts"].get("cross_section") or {}
    back = target6 in set(clean["scores"]["code"].astype(str)
                          .str.replace(r"^(sh|sz|bj)", "", regex=True))
    log(f"  suspect={len(sus2)} route={cs2.get('cross_check_route')} "
        f"dropped={cs2.get('cross_check_dropped_rows')} pool={len(clean['scores'])} "
        f"目标回池={back}")
    # 复核会重新生成当日补行/缓存（当天是「由本脚本新建」的日子时），一律清掉
    for p in (ext_p, ver_p):
        if base["ext" if p == ext_p else "verify_cache"] is None and p.exists():
            p.unlink()
            log(f"  清掉复核期间重新生成的 {p.relative_to(ROOT)}")
    snap_final = {"d/out": dir_sha(OUT_DIR), "d/data/daily_ext": dir_sha(EXT_DIR)}
    diff2 = {}
    for d_ in snap_before:
        changed = sorted({p for p in set(snap_before[d_]) | set(snap_final[d_])
                          if snap_before[d_].get(p) != snap_final[d_].get(p)})
        diff2[d_] = changed
        log(f"  最终目录 {d_:20s} 变化 {len(changed)} 个 {changed[:6]}")
    if sus2 or not back or any(diff2.values()):
        log("BLOCKED 复原后仍有残留")
        log.close()
        return 6

    # ---------------------------------------------------------------- 6 证据
    ext_now = ext_p.exists()
    evidence = {
        "kind": "d2_injection_selftest",
        "as_of": a.as_of,
        "generated_at": dt.datetime.now().isoformat(timespec="seconds"),
        "gate": {
            "file": "d/verify/cross.py",
            "route": cs.get("cross_check_route"),
            "fields": cs.get("cross_check_fields"),
            "checked": cs.get("cross_check_checked"),
            "status": cs.get("cross_check_status"),
            "dropped_rows": dropped,
            "pool_size_triggered": cs.get("pool_size"),
            "baseline_check": {"route": pre["route"], "checked": pre["checked"],
                               "suspects": len(pre["suspects"])},
        },
        "injection": {
            "file": str(ext_p.relative_to(ROOT)),
            "file_preexisting": not created_ext,
            "code": target6, "full_code": target_code,
            "close_before": old_close, "close_after": new_close,
            "factor": a.factor, "tol_yuan": round(tol, 6),
            "deviation_yuan": round(abs(new_close - old_close), 4),
            "sha256_before": base["ext"],
            "sha256_clean_before_injection": clean_sha,
            "sha256_after_restore": (sha256(ext_p) if ext_now else None),
            "restored": ((not ext_now) if base["ext"] is None else base["ext"] == sha256(ext_p)),
        },
        "assertions": {
            "suspect_non_empty": bool(sus),
            "suspect_contains_injected_code": target6 in sus_codes,
            "suspect_codes": sus_codes,
            "injected_code_absent_from_scores": not leaked,
            "scores_rows_triggered": int(len(scores)),
            "dropped_rows": dropped,
            "clean_rerun_suspect": len(sus2),
            "clean_rerun_pool": int(len(clean["scores"])),
            "clean_rerun_code_back": bool(back),
        },
        "zero_pollution": {
            "baseline_sha256": base,
            "after_restore_sha256": {k: (sha256(v) if v.exists() else None) for k, v in track.items()},
            "all_equal": all_eq,
            "dir_diff_after_restore": diff1,
            "dir_diff_final": diff2,
        },
        "artifacts": {
            "log": str((ev / "run.log").relative_to(ROOT)),
            "triggered_scores": str((ev / f"triggered_{out_p['scores'].name}").relative_to(ROOT)),
            "triggered_alerts": str((ev / f"triggered_{out_p['alerts'].name}").relative_to(ROOT)),
            "triggered_verify_cache": str((ev / "triggered_verify_cache.json").relative_to(ROOT)),
            "injected_rows": str((ev / "injected_rows.json").relative_to(ROOT)),
        },
        "note": ("注入一只越界 close → 真实链路整行丢弃并写入 alerts.suspect；"
                 "注入物已按字节复原（或原本不存在则删除），复核 0 越界、目标 code 回到池内。"
                 "触发那一次的产物只留在本目录，d/out 与 daily_ext 与注入前完全一致。"),
    }
    (ev / "evidence.json").write_text(json.dumps(evidence, ensure_ascii=False, indent=2),
                                      encoding="utf-8")
    log(f"\nOK 证据 → {ev / 'evidence.json'}")
    log(json.dumps(evidence["assertions"], ensure_ascii=False, indent=2))
    log.close()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
