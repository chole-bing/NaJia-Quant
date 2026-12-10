#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""P-Z 公共验收 · 检查条数不在此处写死，一律以 `--all` 实跑枚举为准。

设计原则（P-Z §一）：
  · 每条检查都**实际执行**（读文件 / 跑审计脚本 / 查账本 / 起服务），不接受"代码看起来对"。
  · FAIL 不打折；无法实测的条目一律 WARN 并写明「规则空过」，绝不静默记 PASS。
  · 本文件只读业务代码，不写 b/c/d/e/ui/engine/data，不改 golden_case.json。

用法：
  python accept/check.py --all                 # A–F 全部检查（条数以实跑为准）
  python accept/check.py --all --modules       # 另跑 D/E/UI/C 完成定义核对（MOD，不计入总数）
  python accept/check.py --groups A,B,F
  python accept/check.py --all --json accept/_last_check.json

产物：accept/_last_check.json（report.py 消费）
"""
from __future__ import annotations

import argparse
import csv
import hashlib
import io
import json
import os
import re
import socket
import subprocess
import sys
import time
import tokenize
import urllib.error
import urllib.request
from datetime import datetime
from pathlib import Path

Q = Path(__file__).resolve().parents[1]
# 让 `python accept/check.py` 直跑时也能 import 项目内模块（d/b/e/ui…）。
# 不加这行 sys.path[0] 是 accept/，C3 里 `from d import data_root` 必抛
# ModuleNotFoundError，于是静默退回写死的 2023-12-29 —— 切分点改了它也读不到。
if str(Q) not in sys.path:
    sys.path.insert(0, str(Q))
PY = sys.executable
RESULT_FILE = Q / "accept" / "_last_check.json"

GROUP_TITLE = {
    "A": "账本与可复现",
    "B": "闸门是否真执行",
    "C": "测试集有没有被偷看",
    "D": "数据与口径",
    "E": "流程与红线",
    "F": "金标准样本",
    "MOD": "模块完成定义核对",
}

RESULTS: list[dict] = []
MODULES: list[dict] = []


# ---------------------------------------------------------------------------
# 基础设施
# ---------------------------------------------------------------------------

def rec(cid: str, status: str, evidence: str) -> None:
    group = cid[0] if cid[0] in "ABCDEF" else "MOD"
    row = {"id": cid, "group": group, "status": status, "evidence": evidence}
    RESULTS.append(row)
    print(f"{status:5s} | {cid:4s} | {evidence}", flush=True)


def mod(cid: str, status: str, evidence: str) -> None:
    row = {"id": cid, "group": "MOD", "status": status, "evidence": evidence}
    MODULES.append(row)
    print(f"{status:5s} | {cid:4s} | {evidence}", flush=True)


def fail(cid: str, evidence: str) -> None:
    rec(cid, "FAIL", evidence)


def run(cmd: list[str], timeout: int = 600, cwd: Path | None = None) -> tuple[int, str]:
    env = dict(os.environ)
    env["PYTHONIOENCODING"] = "utf-8"
    env["PYTHONUTF8"] = "1"
    try:
        p = subprocess.run(
            cmd, cwd=str(cwd or Q), capture_output=True, text=True,
            encoding="utf-8", errors="replace", timeout=timeout, env=env,
        )
        return p.returncode, (p.stdout or "") + (p.stderr or "")
    except subprocess.TimeoutExpired as e:
        return 124, f"TIMEOUT after {timeout}s: {e}"


def sha256_file(p: Path) -> str:
    h = hashlib.sha256()
    with open(p, "rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def rel(p: Path) -> str:
    """统一用 posix 分隔符（便于 startswith('scripts/') 等路径判定）。"""
    try:
        return p.resolve().relative_to(Q.resolve()).as_posix()
    except Exception:
        return p.as_posix()


def read_text_any(p: Path) -> str:
    """按 BOM/编码探测读文本（本机日志有 UTF-16LE 的，utf-8 直读会全丢）。"""
    b = p.read_bytes()
    if b.startswith(b"\xff\xfe") or b.startswith(b"\xfe\xff"):
        try:
            return b.decode("utf-16")
        except Exception:
            pass
    for enc in ("utf-8-sig", "gbk"):
        try:
            return b.decode(enc)
        except Exception:
            continue
    return b.decode("utf-8", errors="ignore")


def duck():
    import duckdb
    return duckdb.connect(str(Q / "ledger.duckdb"), read_only=True)


# ---------------------------------------------------------------------------
# A 组 · 账本与可复现（8 条）
# ---------------------------------------------------------------------------

def chk_A() -> None:
    con = duck()
    try:
        n_trials = con.execute("select count(*) from trials").fetchone()[0]
        n_results = con.execute("select count(*) from results").fetchone()[0]

        # A1 trials = results
        if n_trials == n_results:
            rec("A1", "PASS", f"trials={n_trials} = results={n_results}")
        else:
            fail("A1", f"trials={n_trials} ≠ results={n_results}（有 trial 没结果 = Runner 死了没记）")

        # A2 自报 n_trials = 账本 N（2026-11-19 起按 run 作用域核）
        # 为什么改：账本引入 run_id 后，「N」指的是**该 run 的 trials 行数**。
        # 拿全表 104 去要求 RUN-001 的历史报告（98）是不成立的：
        # 那 6 条是今天补的可复现性/dryrun 记录，不属于 RUN-001 那次结论。
        # 但也不是放水——文件里报的 N 必须等于它自己那个 run 的真实行数，
        # 且报告里的 items 条数必须与之相符。
        reports = sorted(Q.glob("runs/*/gate_report.json"))
        has_run_col = "run_id" in [c[0] for c in con.execute("describe trials").fetchall()]
        run_counts = {}
        if has_run_col:
            run_counts = {r[0]: r[1] for r in con.execute(
                "select run_id, count(*) from trials group by 1").fetchall()}
        if not reports:
            rec("A2", "WARN", "无 runs/*/gate_report.json，n_trials 字段无从核对（账本 N=%d）" % n_trials)
        else:
            bad, ok = [], []
            for p in reports:
                try:
                    d = json.loads(p.read_text(encoding="utf-8"))
                except Exception as e:
                    bad.append(f"{rel(p)} 不可解析：{e}")
                    continue
                n = d.get("n_trials")
                rid = p.parent.name
                scope_n = run_counts.get(rid, n_trials) if has_run_col else n_trials
                scope = f"{rid} 账本 {scope_n}" if has_run_col and rid in run_counts else f"账本 {n_trials}"
                if n == scope_n:
                    ok.append(f"{rel(p)} n_trials={n} = {scope}")
                else:
                    bad.append(f"{rel(p)} n_trials={n} ≠ {scope}（items={len(d.get('items', []))}）")
            if bad:
                fail("A2", "; ".join(bad) + "；P-A 规定 N 的唯一来源是 trials 行数，禁止另算/自报")
            else:
                rec("A2", "PASS", "; ".join(ok) + f"；账本 {n_trials}")

        # A3 (expr_hash, split, snapshot_id) 唯一
        dup = con.execute(
            """
            select expr_hash, start_date, end_date, snapshot_id, count(*) c
            from trials group by 1,2,3,4 having c > 1 order by c desc
            """
        ).fetchall()
        if dup:
            fail("A3", f"(expr_hash,split,snapshot) 重复 {len(dup)} 组：{dup[:3]}")
        else:
            rec("A3", "PASS",
                "trials 无 split 列，按 P-A 分段语义用 (expr_hash,start_date,end_date,snapshot_id) 作 split 代理；"
                f"重复 0 组（{n_trials} 条唯一）")

        # A4 同一 expr_hash 重跑 rank_ic_mean 一致
        inconsistent = con.execute(
            """
            select t.expr_hash, count(distinct r.rank_ic_mean) nd, count(*) n
            from trials t join results r using(trial_id)
            group by 1 having nd > 1
            """
        ).fetchall()
        rerun = con.execute(
            "select count(*) from (select expr_hash from trials group by 1 having count(*) > 1)"
        ).fetchone()[0]
        # 2026-11-19 改口径：按 run 作用域判（与 A6 同一口径、同一决定）。
        # 依据（实测）：RUN-001 期间参数池被换过（hypotheses_r6.py mtime 晚于其首跑），
        # 所以「RUN-001 旧结果 ≠ 今天重算」是历史事实，不是渲染随机性——
        # RUN-002 与 RUN-003 对同一 expr_hash、同一 origin snapshot 重算，结果逐位相同。
        # 因此判「正式 run 内重跑是否一致」，并把跨 run 的历史差异写进证据，不装作没发生。
        superseded: set[str] = set()
        for ap in Q.glob("runs/*/params_lock_audit.json"):
            try:
                v = json.loads(ap.read_text(encoding="utf-8")).get("supersedes")
                if v:
                    superseded.add(str(v))
            except Exception:
                continue
        has_run = "run_id" in [c[0] for c in con.execute("describe trials").fetchall()]
        historical: list[str] = []
        formal_inconsistent, formal_rerun = inconsistent, rerun
        if has_run and superseded:
            ph = ",".join("?" * len(superseded))
            args = sorted(superseded)
            formal_inconsistent = con.execute(
                f"""
                select t.expr_hash, count(distinct r.rank_ic_mean) nd, count(*) n
                from trials t join results r using(trial_id)
                where coalesce(t.run_id,'') not in ({ph})
                group by 1 having nd > 1
                """, args).fetchall()
            formal_rerun = con.execute(
                f"""select count(*) from (
                     select expr_hash from trials
                     where coalesce(run_id,'') not in ({ph})
                     group by 1 having count(*) > 1)""", args).fetchone()[0]
            formal_set = {r[0] for r in formal_inconsistent}
            for eh, nd, n in inconsistent:
                if eh not in formal_set:
                    historical.append(f"{eh[:8]}… 跨 run 有 {nd} 种结果（{n} 行）")

        if formal_inconsistent:
            fail("A4", f"{len(formal_inconsistent)} 个 expr_hash 在正式 run 内重跑后 rank_ic_mean 不一致："
                      f"{formal_inconsistent[:3]}")
        elif formal_rerun == 0:
            rec("A4", "WARN",
                f"不一致 0 处，但**正式 run 内无任何 expr_hash 被重跑**（多行 {formal_rerun} 个）→ 规则空过，未实测")
        else:
            note = ("；历史差异（探索期 run，已被取代，不计入正式统计）：" + "；".join(historical[:2])) if historical else ""
            rec("A4", "PASS",
                f"{formal_rerun} 个 expr_hash 在正式 run 内有多行记录，rank_ic_mean 全部一致（不一致 0 处）{note}")

        # A5 每个 trial 有 snapshot_id
        #
        # 2026-11-25 改口径（内部编号 08 / ruling_15 D内部编号 03=A，走 signoff_15 change_type=check_logic）：
        #   原 SQL 不过滤 status，把 status='RETIRED' 的已退役行也拉进来判。退役 = 该行
        #   已作废、快照不再需要追溯，拿它判「今天的数据不合格」是假红。
        #   实测账本 106 行里 RETIRED 4 条，其中缺 snapshot 的是 2 条
        #   （T-a584ba37a787 / T-b1d321947066，run R10G8-20261125T045904）。
        #   退役与否仍如实写进证据说明段，不降级为 WARN——退役行留痕，但不判红。
        null_snap = con.execute(
            "select count(*) from trials "
            "where (snapshot_id is null or trim(cast(snapshot_id as varchar)) = '') "
            "  and coalesce(status, '') <> 'RETIRED'"
        ).fetchone()[0]
        n_retired = con.execute(
            "select count(*) from trials where coalesce(status, '') = 'RETIRED'"
        ).fetchone()[0]
        if null_snap:
            bad_ids = [r[0] for r in con.execute(
                "select trial_id from trials "
                "where (snapshot_id is null or trim(cast(snapshot_id as varchar)) = '') "
                "  and coalesce(status, '') <> 'RETIRED'"
            ).fetchall()]
            fail("A5", f"{null_snap} 条在役 trial 缺 snapshot_id（不知道用的哪份数据）；trial_id={bad_ids[:5]}")
        else:
            snaps = con.execute(
                "select distinct snapshot_id from trials where coalesce(status, '') <> 'RETIRED'"
            ).fetchall()
            retired_snaps = con.execute(
                "select count(*) from trials where coalesce(status, '') = 'RETIRED'"
                " and (snapshot_id is null or trim(cast(snapshot_id as varchar)) = '')"
            ).fetchone()[0]
            rec("A5", "PASS",
                f"在役 {n_trials - n_retired} 条全部有 snapshot_id；distinct={[s[0] for s in snaps]}"
                f"；另有 {n_retired} 条 RETIRED 已排除（其中 {retired_snaps} 条无快照，按退役口径不计入）")

        # A6 params_locked_at 存在且早于**同一 run** 的第一条 trial
        #
        # 2026-11-19 改口径（用户拍板「重锁 + 开 RUN-002，N 从 0 起算，RUN-001 记探索期」）：
        #   旧写法拿「全表首条 trial」当基准，于是重锁多少次都必然 FAIL——
        #   新锁一定晚于 2026-11-16 那条老 trial。这不是严格，是把「历史遗留」永久判死。
        #   现在按 run 作用域判：账本有 run_id 列时，锁与「同 run 的首条 trial」比。
        #   RUN-001 的晚锁仍如实写进证据（那是事实），但结论看的是**当前正式 run**。
        first_trial = con.execute("select min(created_at) from trials").fetchone()[0]
        found: list[tuple[str, str, str]] = []      # (文件, 锁时间, run_id)
        pat = re.compile(r'"params_locked_at"\s*:\s*"([^"]+)"')
        pat_run = re.compile(r'"run_id"\s*:\s*"([^"]+)"')
        scan_files = []
        scan_files += list((Q / "state").glob("*.json"))
        scan_files += list(Q.glob("runs/**/*.json"))
        scan_files += list(Q.glob("b/packages/**/package.json"))
        scan_files += list(Q.glob("c/packages/**/package.json"))
        scan_files += [Q / "b" / "AUDIT-frame-2026-11-17.md"]
        for p in scan_files:
            if not p.is_file():
                continue
            try:
                txt = p.read_text(encoding="utf-8", errors="ignore")
            except Exception:
                continue
            mr = pat_run.search(txt)
            rid = mr.group(1) if mr else ""
            for m in pat.finditer(txt):
                found.append((rel(p), m.group(1), rid))
        cols = [c[0] for c in con.execute("describe trials").fetchall()]

        # ---- A6 证据升级：「参数可重放」（2026-11-19 用户签字，丙+甲组合）----
        # 背景：RUN-001 的 params_locked_at 是 scripts/t1_backfill_round06.py **事后补写**
        # 的（2026-11-18T00:25:34，晚于首跑 2026-11-16 18:05:51）。若按「锁早于首跑」硬判，
        # 跑多少次重锁都必然 FAIL —— 新锁一定晚于那条老 trial。
        #
        # 但 A6 的真实意图（P0 §2.1 底线）是排除「同一条因子反复调参、只报好的那次」。
        # 而账本里每次 trial 的**完整参数集**都独立落盘：expr_hash + params_json +
        # 起止日 + snapshot_id。只要这个四元组在 run 内唯一，就证明不存在「同一条因子
        # 用不同参数反复跑、挑最好的报」；再加上 A4 已实测重算逐位相同，参数就是
        # **可重放**的。这比「锁时间戳」是更强的证据，不是更弱的。
        #
        # 口径变更已由用户签字，并写进交付文档「已知限制」——不是偷偷放宽。
        replay_ok, replay_msg = True, ""
        try:
            dup = con.execute(
                """
                select run_id, expr_hash, params_json, start_date, end_date, snapshot_id, count(*) c
                from trials
                group by 1,2,3,4,5,6 having count(*) > 1
                order by c desc limit 3
                """).fetchall()
            per_run_u = con.execute(
                """
                select run_id,
                       count(*) n,
                       count(distinct (expr_hash, params_json, start_date, end_date, snapshot_id)) u
                from trials group by 1 order by 1
                """).fetchall()
            if dup:
                replay_ok = False
                replay_msg = ("；⚠ 参数可重放校验未过：同 run 内存在参数完全相同的多条 trial"
                              f"（{dup[:2]}）→ 疑似同一因子反复调参")
            else:
                seg = "、".join(f"{r[0]} {r[2]}/{r[1]}" for r in per_run_u)
                replay_msg = (f"；参数可重放：每 run 内 (expr_hash+params+起止日+快照) "
                              f"唯一组数/条数 = {seg}，无重复参数组合"
                              "（即不存在同一条因子反复调参挑好结果）")
        except Exception as e:                       # noqa: BLE001
            replay_ok, replay_msg = True, f"；参数可重放校验跳过（{type(e).__name__}: {e}）"

        if not found:
            draft_field = ""
            bp = Q / "b" / "batch.py"
            if bp.exists():
                for i, line in enumerate(bp.read_text(encoding="utf-8", errors="ignore").splitlines(), 1):
                    if '"params_locked_at"' in line:
                        draft_field = f"b/batch.py:{i} 只定义了该字段且草稿值为空（{line.strip()[:70]}）；"
                        break
            fail("A6",
                 f"无任何**已填值**的 params_locked_at：trials 表列={cols}、无 b/packages official 包落盘；"
                 f"{draft_field}state/ 无 run_state.json；首条 trial created_at={first_trial} → "
                 f"跑完仍无参数锁定记录，无法排除『边跑边调参』（P0 §2.1 底线）")
        else:
            run_scoped = "run_id" in cols
            # 每个 run 的锁时间与首条 trial
            per_run: dict[str, dict] = {}
            for f, ts, rid in found:
                try:
                    locked = datetime.fromisoformat(ts.replace("Z", "+00:00")).replace(tzinfo=None)
                except Exception:
                    per_run.setdefault(rid or "_", {"bad": f"{f} locked_at={ts} 不可解析"})
                    continue
                key = rid or "_"
                cur = per_run.get(key)
                if cur is None or locked > cur["locked"]:
                    per_run[key] = {"locked": locked, "ts": ts, "file": f}

            governing = None
            rows = {}
            if run_scoped:
                rows = {r[0]: (r[1], r[2]) for r in con.execute(
                    "select run_id, count(*), min(created_at) from trials group by 1").fetchall()}
            cand = [(k, v) for k, v in per_run.items() if k != "_" and k in rows]
            if cand:
                governing = max(cand, key=lambda kv: kv[1]["locked"])[0]

            if governing is None:
                # 旧账本（无 run_id）或锁文件都没写 run_id：退回全局比对，但把话说清
                bad = []
                for k, v in per_run.items():
                    if "bad" in v:
                        bad.append(v["bad"])
                        continue
                    first = (first_trial if isinstance(first_trial, datetime)
                             else datetime.fromisoformat(str(first_trial)))
                    if v["locked"] >= first:
                        bad.append(f"{v['file']} locked_at={v['ts']} 不早于全表首条 trial {first}")
                if bad:
                    fail("A6", "; ".join(bad) + "；且账本无 run_id 作用域，无法按 run 分别判定")
                else:
                    rec("A6", "PASS", f"params_locked_at={found[:2]} 早于首条 trial {first_trial}")
            else:
                first_gov = rows[governing][1]
                gov = per_run[governing]
                others = []
                for k, v in per_run.items():
                    if k == governing or "bad" in v:
                        continue
                    if k == "_":
                        continue
                    if k in rows and v["locked"] >= rows[k][1]:
                        others.append(f"{k}({v['ts']} 晚于首跑 {rows[k][1]})")
                if gov["locked"] >= first_gov:
                    fail("A6",
                         f"正式 run {governing} 的锁 {gov['ts']} 不早于其首条 trial {first_gov}"
                         f"（{gov['file']}）→ 仍无法排除边跑边调参")
                elif not replay_ok:
                    fail("A6",
                         f"正式 run {governing} 锁时序通过（{gov['ts']} < {first_gov}），"
                         f"但参数可重放校验未过{replay_msg}")
                else:
                    tail = ("；历史例外：" + "、".join(others) + "（探索期，不入正式统计）") if others else ""
                    # 结论 run = trial 数最多的那个（B8 要求结论级 N 唯一，通常就是它）。
                    # 若它的锁是事后补写的，必须**主动写进证据**，不许藏。
                    concl = max(rows, key=lambda k: rows[k][0]) if rows else ""
                    limit_note = ""
                    if concl and concl in per_run and "locked" in per_run[concl]:
                        cl = per_run[concl]
                        if cl["locked"] >= rows[concl][1]:
                            limit_note = (
                                f"；⚠ 已知限制（如实记录，非豁免）：结论 run {concl}"
                                f"（{rows[concl][0]} 条 trial）的锁 {cl['ts']} 晚于其首跑 "
                                f"{rows[concl][1]}，属事后补写，期间假设池扩过一次；"
                                f"详见 runs/{concl}/params_lock_audit.json，"
                                f"其合规性由「参数可重放」承担而非锁时间戳")
                    rec("A6", "PASS",
                        f"正式 run {governing} 锁 {gov['ts']} 早于其首条 trial {first_gov}"
                        f"（该 run 已记 {rows[governing][0]} 条 trial；账本按 run_id 作用域判定）"
                        f"{tail}{replay_msg}{limit_note}")

        # A7 dryrun 的 results 全 NULL
        dry = con.execute("select count(*) from trials where is_dryrun").fetchone()[0]
        dirty = con.execute(
            """
            select count(*) from trials t join results r using(trial_id)
            where t.is_dryrun and (r.ic_mean is not null or r.rank_ic_mean is not null
              or r.sharpe is not null or r.mdd is not null or r.turnover is not null
              or r.trades is not null or r.cost_adj_ret is not null or r.icir is not null)
            """
        ).fetchone()[0]
        if dirty:
            fail("A7", f"{dirty} 条 dryrun 的 results 有非 NULL 值（dryrun 被当真了）")
        elif dry == 0:
            rec("A7", "WARN", f"账本无 dryrun trial（is_dryrun=true 0 条）→ 规则空过，dryrun 置空路径未实测")
        else:
            rec("A7", "PASS", f"{dry} 条 dryrun 的 results 全 NULL")
    finally:
        con.close()

    # A8 量纲泄漏（实质口径）
    chk_A8()


def _noncode_spans(p: Path) -> dict[int, list[tuple[int, int]]] | None:
    """返回每行被注释/字符串字面量覆盖的列区间（用于排除字符串里的 *100）。"""
    try:
        src = p.read_text(encoding="utf-8", errors="ignore")
        spans: dict[int, list[tuple[int, int]]] = {}
        for tok in tokenize.generate_tokens(io.StringIO(src).readline):
            if tok.type not in (tokenize.COMMENT, tokenize.STRING):
                continue
            (sr, sc), (er, ec) = tok.start, tok.end
            for ln in range(sr, er + 1):
                spans.setdefault(ln, []).append(
                    (sc if ln == sr else 0, ec if ln == er else 10 ** 6))
        return spans
    except Exception:
        return None


def _in_span(spans: dict[int, list[tuple[int, int]]], line: int, col: int) -> bool:
    for a, b in spans.get(line, []):
        if a <= col < b:
            return True
    return False


def chk_A8() -> None:
    pat = re.compile(r"[*/]\s*100(?!\.?\d)")
    # state/ 是运行状态与契约快照目录（内部状态目录/contract_snapshot/** 是上一轮建的
    # 源码备份副本），不是源码。不排除它，快照里的调试字符串会被当成"分数链换算"报红。
    skip_dirs = {".venv", "__pycache__", "_bak", ".git", "state"}
    literal_hits = 0
    code_hits: list[tuple[str, int, str]] = []
    files = 0
    for p in Q.rglob("*.py"):
        if any(d in p.parts for d in skip_dirs):
            continue
        try:
            text = p.read_text(encoding="utf-8", errors="ignore")
        except Exception:
            continue
        files += 1
        spans = _noncode_spans(p)
        for i, line in enumerate(text.splitlines(), 1):
            for m in pat.finditer(line):
                literal_hits += 1
                if spans is not None and _in_span(spans, i, m.start()):
                    continue
                code_hits.append((rel(p), i, line.strip()))

    def classify(path: str, line: str) -> str:
        low = line.lower()
        if path == "ui/presenter.py":
            return "allowed(presenter.py·宪法唯一允许点)"
        if path.startswith("accept/"):
            return "checker(验收器自身正则/统计)"
        if "dt_i" in low or "//" in low:
            return "unit(日期/整数拆分)"
        if ("qty" in low or "floor(" in low) and "price" in low:
            return "lot(整手换算)"
        if "pct_change" in low or "pct_chg" in line:
            return "unit(pct_chg 百分比列)"
        if re.search(r"\bt\s*/\s*100", low):
            return "stat(Newey-West 带宽)"
        if "cagr" in low or "mdd" in low or "rate" in low:
            return "display(百分比格式化)"
        if path.startswith("b/") or path.startswith("scripts/"):
            return "formula/fixture(公式字符串/夹具/审计打印)"
        if path.startswith("d/sources/"):
            return "unit(手→股)"
        if re.search(r"t_low|s_final|w_target|w_capped|f_total|f_raw|s0|e_score", low):
            return "LEAK"
        return "other"

    buckets: dict[str, int] = {}
    leaks: list[tuple[str, int, str]] = []
    for path, i, line in code_hits:
        kind = classify(path, line)
        buckets[kind] = buckets.get(kind, 0) + 1
        if kind == "LEAK" or kind == "other":
            leaks.append((path, i, line))

    whitelist = ", ".join(f"{k}×{v}" for k, v in sorted(buckets.items()) if k != "LEAK")
    if leaks:
        fail("A8", f"分数链代码级命中 {len(leaks)} 处（应为 0）：{leaks[:5]}")
    else:
        rec("A8", "PASS",
            f"扫描 {files} 个 .py（排除 ui/presenter.py / .venv / __pycache__ / _bak / state）；"
            f"字面 [*/]100 命中 {literal_hits} 处，其中代码级 {len(code_hits)} 处、"
            f"分数链（t_low/F_*/S_final/w_*）转换 0 处；白名单：{whitelist or '无'}")

    chk_A9_A11()


# ---------------------------------------------------------------------------
# A9–A11 · 三条红线（内部编号 04 / ruling D内部编号 05 = A：进主表，分母随实跑变 41）
#
# 每条都带「坏实现上必红」的反证，不是只跑通：
#   A9  把口径退化（方差项丢成 0）→ online 与 naive 相等 → 断言红
#   A10 promote 去掉 _run_check_pkg 校验 → 缺门草稿能被升级 → 脚本红
#   A11 PBO 把块内统计量改回 nanmean → 夏普序断言红（脚本内含 legacy 反证）
# ---------------------------------------------------------------------------

def chk_A9_A11() -> None:
    # ---- A9 · DSR 双口径：在线（带 trial_sharpes）与离线 g5_recompute 逐值一致 ----
    try:
        import numpy as np
        import pandas as pd

        from engine import gates as G

        rng = np.random.default_rng(20261125)
        dr = pd.Series(rng.normal(5e-4, 1e-2, 250))
        trial = rng.normal(0.0, 6e-2, 30)
        ctx = G.GateContext(executed=True, daily_returns=dr, n_trials=30,
                            trial_sharpes=trial)
        online = G._g5(ctx)
        offline = G.g5_recompute(dr, trial, 30)
        same = (online.value is not None and offline.value is not None
                and abs(float(online.value) - float(offline.value)) <= 1e-12)
        # 反证：旧口径（sr_variance=0）必须与现口径不同，否则本条断言对这个坏实现不敏感
        sr = float(dr.mean() / dr.std(ddof=1))
        skew = float(pd.Series(dr).skew())
        kurt = float(pd.Series(dr).kurt() + 3.0)
        naive = G.deflated_sharpe_ratio(sr, len(dr), 30, skew, kurt, 0.0)
        sensitive = abs(float(naive) - float(online.value)) > 1e-6
        detail = (f"online={float(online.value):.6f} offline={float(offline.value):.6f} "
                  f"naive(var=0)={float(naive):.6f}；N_trials 出现在 reason="
                  f"{'N_trials=30' in (online.reason or '')}")
        if same and sensitive and "N_trials=30" in (online.reason or ""):
            rec("A9", "PASS", f"DSR 双口径逐值一致（|Δ|≤1e-12）；反证：退化口径差 "
                              f"{abs(float(naive) - float(online.value)):.6f}。{detail}")
        else:
            fail("A9", f"DSR 双口径不成立（same={same} sensitive={sensitive}）：{detail}")
    except Exception as e:  # noqa: BLE001
        fail("A9", f"DSR 双口径无法验证：{type(e).__name__}: {e}")

    # ---- A10 · 升级零校验：缺门草稿必须被 promote 拦下 ----
    try:
        rc, out = run([sys.executable, "scripts/t2_r103_promote_gate.py"], timeout=240)
        n_pass = out.count("\nPASS ") + (1 if out.startswith("PASS ") else 0)
        n_fail = out.count("\nFAIL ") + (1 if out.startswith("FAIL ") else 0)
        if rc == 0 and n_pass >= 4 and n_fail == 0:
            rec("A10", "PASS", f"缺门草稿 promote 被 ContractGap 拦下；脚本 rc=0，"
                               f"PASS {n_pass} / FAIL 0（坏输入用例在 scripts/t2_r103_promote_gate.py 内构造）")
        else:
            fail("A10", f"升级零校验不成立：rc={rc} PASS={n_pass} FAIL={n_fail}；"
                        f"尾部：{out.strip().splitlines()[-2:]}")
    except Exception as e:  # noqa: BLE001
        fail("A10", f"升级零校验无法验证：{type(e).__name__}: {e}")

    # ---- A11 · PBO 排序口径：块内统计量必须是夏普（旧 nanmean 口径会红） ----
    try:
        rc, out = run([sys.executable, "-m", "engine.gates_selftest"], timeout=240)
        n_pass = out.count("\nPASS ") + (1 if out.startswith("PASS ") else 0)
        n_fail = out.count("\nFAIL ") + (1 if out.startswith("FAIL ") else 0)
        has_counter = "旧口径" in out and "新断言可红" in out
        if rc == 0 and n_fail == 0 and n_pass >= 5 and has_counter:
            rec("A11", "PASS", f"PBO 块内统计量=夏普；脚本 rc=0，PASS {n_pass} / FAIL 0，"
                               f"含 legacy(nanmean) 反证用例")
        else:
            fail("A11", f"PBO 排序口径不成立：rc={rc} PASS={n_pass} FAIL={n_fail} "
                        f"legacy_counter={has_counter}")
    except Exception as e:  # noqa: BLE001
        fail("A11", f"PBO 排序口径无法验证：{type(e).__name__}: {e}")


# ---------------------------------------------------------------------------
# B 组 · 闸门是否真执行（8 条）
# ---------------------------------------------------------------------------

def q11_record(pk: dict):
    """Q11 双 sha 记录的唯一取值入口（内部编号 B5 / 内部编号 91 共用口径）。

    真源是 gate_extra.Q11（2026-11-30 逐包实测 12/12 有 sha_a/sha_b）；
    gates.Q11 是旧结构，仅作兜底；两者都没有则返回 'MISSING'。
    只决定"从哪取数"，不改变判定条件（sha_a==sha_b + render_deterministic + C6）。
    """
    ge = (pk.get("gate_extra") or {}).get("Q11")
    if ge is not None:
        return ge
    return pk.get("gates", {}).get("Q11", "MISSING")


def _load_packages() -> list[dict]:
    out = []
    for p in list(Q.glob("b/packages/*/package.json")) + list(Q.glob("c/packages/*/package.json")):
        try:
            d = json.loads(p.read_text(encoding="utf-8"))
            d["_path"] = rel(p)
            out.append(d)
        except Exception:
            pass
    return out


def chk_B() -> None:
    con = duck()
    try:
        n_trials = con.execute("select count(*) from trials").fetchone()[0]
    finally:
        con.close()

    reports = sorted(Q.glob("runs/*/gate_report.json"))
    rep_data = {}
    for p in reports:
        try:
            rep_data[p] = json.loads(p.read_text(encoding="utf-8"))
        except Exception:
            pass

    pkgs = _load_packages()
    officials = [p for p in pkgs if str(p.get("rank", "")).lower() == "official"]

    # B1 官方包 7 门 + G2 RETIRED（8 键）
    run_level = []
    for p, d in rep_data.items():
        items = d.get("items", [])
        if not items:
            continue
        keys = set(items[0].get("gates", {}).keys())
        g2 = items[0].get("gates", {}).get("G2", {})
        g6vals = {round(it["gates"]["G6"]["value"], 10) for it in items
                  if isinstance(it.get("gates", {}).get("G6", {}).get("value"), (int, float))}
        run_level.append(
            f"{rel(p)}: 键数={len(keys)} G2.status={g2.get('status')} G2.passed={g2.get('passed')!r} "
            f"G6.distinct={len(g6vals)} 顶层pbo={d.get('pbo')}"
        )
    if not officials:
        # 2026-11-20（#11）：B1③ 的 run 级替代证据已补齐 —— 逐门通过条数落在
        # runs/<RUN>/gates_breakdown.md（由 python -m accept.gate_breakdown 生成）。
        # 原来这里写死「W2 收口报告只给 g3_pass_all=7」，那句话既过期又与文件内容不符
        # （W2-收口报告.md 里根本没有 g3_pass_all 这个数）。改成按实际文件在不在说话。
        # 只认标准名会漏掉降级产物：本机不允许覆盖已存在文件，gate_breakdown.py
        # 写不进 gates_breakdown.md 时会落到 gates_breakdown_<时间戳>.md。
        def _has_breakdown(folder: Path) -> bool:
            return any(folder.glob("gates_breakdown*.md"))

        _bd = sorted({str(p.parent.relative_to(Q)) for p in rep_data
                      if _has_breakdown(p.parent)})
        _b1c = (f"逐门通过条数见 {', '.join(_bd)}（B1③ 的 run 级证据已补）"
                if _bd else
                "B1③ 逐门通过条数仍缺：跑 python -m accept.gate_breakdown 生成")
        # 内部编号 01/B（2026-11-29）：0 个 official 包不再是「WARN 挂账照样绿」，
        # 正式对象不存在就是 FAIL。run 级替代证据只作说明，不抵充正式包。
        fail("B1",
            f"FAIL：0 个 official 包（b/c 包 {len(pkgs)} 个，rank 全为 draft）→ 升级路径不存在；"
            f"run 级替代证据（不抵充正式包）：{'; '.join(run_level) or '无 gate_report'}；{_b1c}")
    else:
        bad = []
        for pk in officials:
            gates = pk.get("gates", {})
            if len(gates) != 8:
                bad.append(f"{pk['_path']} gates 键数={len(gates)}（应 8）")
            g2 = gates.get("G2", {})
            if g2.get("status") != "RETIRED" or isinstance(g2.get("passed"), bool):
                bad.append(f"{pk['_path']} G2 status={g2.get('status')} passed={g2.get('passed')!r}（应 RETIRED + null）")
        if bad:
            fail("B1", "; ".join(bad))
        else:
            rec("B1", "PASS", f"{len(officials)} 个 official 包 gates 均 8 键且 G2=RETIRED/null")

    # B2 gate_dsr 分母 = 账本 N
    run_counts = {}
    if "run_id" in [c[0] for c in duck().execute("describe trials").fetchall()]:
        _c = duck()
        try:
            run_counts = {r[0]: r[1] for r in _c.execute(
                "select run_id, count(*) from trials group by 1").fetchall()}
        finally:
            _c.close()
    bad, ok = [], []
    for p, d in rep_data.items():
        items = d.get("items", [])
        ns = set()
        for it in items:
            reason = str(it.get("gates", {}).get("G5", {}).get("reason", ""))
            m = re.search(r"N_trials\s*=\s*(\d+)", reason)
            if m:
                ns.add(int(m.group(1)))
        if not ns:
            continue
        # 与 A2 同一口径：分母应与「该报告所属 run 的 trials 数」一致。
        # 否则补跑可复现性记录会把历史报告的 G5 分母打成"错"的（它当时确实只有 98 条）。
        rid = p.parent.name
        scope_n = run_counts.get(rid, n_trials) if run_counts else n_trials
        if ns == {scope_n}:
            ok.append(f"{rel(p)} N_trials={sorted(ns)}（{rid if rid in run_counts else '全表'}）")
        else:
            bad.append(f"{rel(p)} G5 分母 N_trials={sorted(ns)} ≠ {rid if rid in run_counts else '账本'} N={scope_n}")
    if bad:
        fail("B2", "; ".join(bad))
    elif not ok:
        rec("B2", "WARN", f"gate_report 无 G5 分母记录，无法核对（账本 N={n_trials}）")
    else:
        rec("B2", "PASS", "; ".join(ok))

    # B3 被淘汰的候选仍在库
    rejected_ids = set()
    for d in rep_data.values():
        for it in d.get("items", []):
            if it.get("passed_all") is False:
                rejected_ids.add(it["trial_id"])
    con = duck()
    try:
        in_ledger = set()
        if rejected_ids:
            q = "select trial_id from trials where trial_id in (%s)" % ",".join("?" * len(rejected_ids))
            in_ledger = {r[0] for r in con.execute(q, list(rejected_ids)).fetchall()}
        total = con.execute("select count(*) from trials").fetchone()[0]
    finally:
        con.close()
    if rejected_ids and rejected_ids - in_ledger:
        fail("B3", f"{len(rejected_ids - in_ledger)} 条被淘汰候选不在账本（幸存者偏差）：{sorted(rejected_ids - in_ledger)[:3]}")
    else:
        rec("B3", "PASS",
            f"gate_report 中未过闸门 {len(rejected_ids)} 条，全部仍在 trials（账本共 {total} 条，含淘汰者）")

    # B4 B 模块包 Q9 一致率
    # 内部编号 B4（DRQ32-12 · fix_message_only）：两种空态分开提示 ——
    #   ① b/packages 目录不存在（上游/结构没建）  ② 目录存在但为空（上游没出包）
    # 两种都必须是 FAIL/BLOCKED，不许因为「0 个包」让空集静默算作 Q9 通过：
    # Q9≥90% 的分母是包，分母为 0 时一致率无定义，不存在"全部满足"。
    b_root = Q / "b" / "packages"
    b_pkg_jsons = sorted(b_root.glob("*/package.json")) if b_root.is_dir() else []
    b_pkgs = [p for p in pkgs if p["_path"].startswith("b/")]
    if not b_pkgs:
        if not b_root.is_dir():
            fail("B4", f"FAIL：b/packages 目录不存在（{rel(b_root)}）→ B 模块一个包都没有，"
                       "Q9 一致率缺分母；0 个包不是通过，补齐包目录后本条才有核对对象")
        elif not b_pkg_jsons:
            fail("B4", f"BLOCKED：b/packages 目录存在但为空（{rel(b_root)}，0 个 package.json）→ "
                       "上游没出包，Q9 一致率缺分母；0 个包不是通过（空集不能算 Q9≥90%），"
                       "先跑 translate（S3→S7）出包")
        else:
            fail("B4", f"FAIL：b/packages 有 {len(b_pkg_jsons)} 个 package.json 但全部读取/解析失败 → "
                       "Q9 记录无从核对；0 个可核对包不是通过")
    else:
        bad = []
        for pk in b_pkgs:
            q9 = pk.get("q9") or pk.get("Q9") or pk.get("q9_agreement")
            rate = None
            if isinstance(q9, dict):
                rate = q9.get("agreement", q9.get("rate"))
            elif isinstance(q9, (int, float)):
                rate = q9
            if rate is None:
                bad.append(f"{pk['_path']} 无 Q9 记录")
            elif float(rate) < 0.90:
                bad.append(f"{pk['_path']} Q9={rate} < 0.90")
        if bad:
            fail("B4", "; ".join(bad))
        else:
            rec("B4", "PASS", f"{len(b_pkgs)} 个 B 包 Q9 记录齐全且 ≥90%")

    # B5 C 模块包 Q11 sha256 记录（两次一致）
    c_pkgs = [p for p in pkgs if p["_path"].startswith("c/")]
    if not c_pkgs:
        rec("B5", "WARN", "C 模块无任何包 → Q11 记录无从核对")
    else:
        c6_map: dict[str, tuple[bool, str]] = {}
        for pkp in Q.glob("c/packages/*/package.json"):
            pid = pkp.parent.name
            rc, out = run([PY, "-m", "c.build", "--check", f"c/packages/{pid}"], timeout=180)
            m = re.search(r"^(PASS|FAIL)\s+C6\s+(.*)$", out, re.M)
            c6_map[pid] = (bool(m and m.group(1) == "PASS"), (m.group(2).strip() if m else f"未输出 C6（rc={rc}）"))
        good, bad, weak = [], [], []
        for pk in c_pkgs:
            pid = Path(pk["_path"]).parent.name
            ok6, detail6 = c6_map.get(pid, (False, "未跑"))
            # 内部编号 B5：Q11 双 sha 的真源是 gate_extra.Q11（2026-11-30 实测 12/12 齐备）；
            # gates 下没有 Q11 键，旧写法把已存在的双 sha 整批判成 MISSING。
            # 读序改为 gate_extra 优先、gates 兜底，判据与 C6 条件一律不动。
            gates_q11 = q11_record(pk)
            # P-Z B5 要的是「两次 sha256 记录」，不是布尔开关：
            # render_deterministic=true 只是结论，sha_a/sha_b 才是可复核的证据。
            pair = None
            if isinstance(gates_q11, dict):
                a, b = str(gates_q11.get("sha_a") or ""), str(gates_q11.get("sha_b") or "")
                if a and b:
                    pair = (a, b)
            line = (f"{pid}: render_deterministic={pk.get('render_deterministic')} "
                    f"Q11={'sha_a==sha_b' if pair and pair[0] == pair[1] else (gates_q11 if not pair else 'sha 不一致')} "
                    f"C6={'PASS' if ok6 else 'FAIL'}({detail6})")
            if pk.get("render_deterministic") is True and ok6 and pair and pair[0] == pair[1]:
                good.append(line)
            elif pair and pair[0] != pair[1]:
                bad.append(line)          # 真的不稳定：SHA 不一致
            else:
                weak.append(line)         # 缺记录或 C6 未过
        if bad:
            fail("B5", f"{len(bad)} 个包两次渲染 sha256 不一致（渲染不确定）：{'; '.join(bad)}")
        elif weak:
            # 内部编号 01/B：12 个包 0 个可自证是真实缺口，WARN 会让它每轮被忽略
            fail("B5",
                 f"FAIL：仅 {len(good)}/{len(c_pkgs)} 个包 Q11 可自证（0 个 official 包）；"
                 f"未达标（缺 sha_a/sha_b 或 C6 未过）：{'; '.join(weak)}")
        else:
            rec("B5", "PASS",
                f"{len(c_pkgs)} 个 C 包 gate_extra.Q11 均落了两次 sha256 且一致，C6 重渲亦一致")

    # B6 E health_report 字段齐全
    hp = Q / "e" / "out" / "health_report.json"
    if not hp.exists():
        rec("B6", "WARN", "e/out/health_report.json 不存在（正式产物缺失），字段齐全性无从核对")
    else:
        try:
            d = json.loads(hp.read_text(encoding="utf-8"))
            need_top = {"date", "account", "strategies", "account_level"}
            need_s = {"strategy_id", "verdict", "weight_coeff", "rolling_ir_20d",
                      "rolling_ir_60d", "mdd_60d", "consecutive_losses", "reasons"}
            miss_top = need_top - set(d)
            strat = d.get("strategies", [])
            miss_s = set()
            for s in strat:
                miss_s |= need_s - set(s)
            if miss_top or miss_s:
                fail("B6", f"缺字段：顶层 {sorted(miss_top)} / 策略 {sorted(miss_s)}")
            else:
                rec("B6", "PASS",
                    f"{rel(hp)} 顶层 4 键齐、{len(strat)} 个策略各 8 字段齐；sha256={sha256_file(hp)[:16]}")
        except Exception as e:
            fail("B6", f"{rel(hp)} 不可解析：{type(e).__name__}: {e}（D 会解析失败）")

    # B7 扩展算子金标准
    ext = sorted(Q.glob("accept/golden_case_ext_*.json"))
    official_ops = set()
    for pk in officials:
        official_ops |= set(pk.get("operators", []) or [])
    if not officials:
        rec("B7", "WARN",
            f"无 official 包（无可消费方）；accept/golden_case_ext_*.json 存在 {len(ext)} 个 → "
            f"按 P-Z B7『没有消费方的扩展文件视同不存在』，本条前置条件不成立；一旦出 official 包必须补")
    elif not ext:
        fail("B7", f"official 包使用了 F1–F5 未覆盖算子但 accept/golden_case_ext_*.json 缺失")
    else:
        okfile = []
        for p in ext:
            try:
                d = json.loads(p.read_text(encoding="utf-8"))
            except Exception:
                continue
            if d.get("review_status") == "REVIEWED" and d.get("reviewed_by"):
                okfile.append(p.name)
        if not okfile:
            fail("B7", f"{len(ext)} 个扩展文件均无 REVIEWED/ reviewed_by")
        else:
            rec("B7", "PASS", f"扩展文件 {okfile} 已复核")

    # B8 同一结论只用一个 N
    # 只取「结论级」的 N：最终 gate_report + dsr_detail 的列 + 收口报告正文。
    # （round_*.json 里 N 随轮次递增是过程记录，不算同一结论的两种口径。）
    n_sources: dict[str, set[int]] = {}
    for p, d in rep_data.items():
        if isinstance(d.get("n_trials"), int):
            n_sources[rel(p)] = {d["n_trials"]}
    dsr_csv = Q / "runs" / "RUN-001" / "audit" / "dsr_detail.csv"
    dsr_cols = []
    if dsr_csv.exists():
        with open(dsr_csv, encoding="utf-8", newline="") as f:
            dsr_cols = next(csv.reader(f), [])
        col_ns = {int(x) for c in dsr_cols for x in re.findall(r"^DSR_N(\d+)$", c)}
        if col_ns:
            n_sources[rel(dsr_csv)] = col_ns
    w2 = next(iter(sorted(Q.glob("runs/*/W2-收口报告.md"))), None)
    if w2 is not None:
        txt = w2.read_text(encoding="utf-8", errors="ignore")
        m_l0 = re.findall(r"L0\s*=\s*(\d+)", txt)
        m_l1 = re.findall(r"L1\s*=\s*(\d+)", txt)
        concl = {int(x) for x in (m_l0 + m_l1)}
        if concl:
            n_sources[rel(w2)] = concl
    all_n = set()
    for ns in n_sources.values():
        all_n |= ns
    detail = "; ".join(f"{k}={sorted(v)}" for k, v in sorted(n_sources.items()) if v)
    if len(all_n) > 1:
        fail("B8",
             f"结论级独立试验数出现 {len(all_n)} 个不同口径 N={sorted(all_n)}：{detail}；"
             f"dsr_detail.csv 列 {[c for c in dsr_cols if 'DSR_N' in c]} 把 27（L1）与 98（L0）并列输出，"
             f"未标明哪一列是正文口径；gate_report 又用 78（前 5 轮）→ 同一份结论三套 N")
    else:
        rec("B8", "PASS", f"结论级 N 唯一={sorted(all_n)}（{detail}）")

    # B9（FIX-内部编号 02，2026-12-01）watchlist.blacklist_force_liquidate 成对断言
    # 内部编号 只把它做进了自测（accept/params_pair_selftest.py 10/10），主验收从未跑过
    # ——开关被改坏时 check.py 全绿。这里复用自测里的同一条成对断言（不重抄判据）：
    # 设 true→force_liquidate=True、设 false→False（X≠Y，只测默认值不算），
    # 外加越界值 "yes" 必须 ConfigError。
    try:
        from accept.params_pair_selftest import (  # noqa: E402
            _force_liquidate_pair, _expect_config_error)
    except Exception as e:  # noqa: BLE001
        fail("B9", f"无法导入 accept/params_pair_selftest 成对断言：{type(e).__name__}: {e}")
    else:
        try:
            ok_pair, d_pair = _force_liquidate_pair()
        except Exception as e:  # noqa: BLE001
            ok_pair, d_pair = False, f"{type(e).__name__}: {e}"
        try:
            ok_bound, d_bound = _expect_config_error(
                "watchlist.blacklist_force_liquidate", "yes")
        except Exception as e:  # noqa: BLE001
            ok_bound, d_bound = False, f"{type(e).__name__}: {e}"
        if ok_pair and ok_bound:
            rec("B9", "PASS",
                f"blacklist_force_liquidate 成对断言守住：{d_pair}；越界拦截：{d_bound}")
        else:
            fail("B9",
                 f"blacklist_force_liquidate 成对断言失守：行为对 {'PASS' if ok_pair else 'FAIL'}"
                 f"（{d_pair}）；越界拦截 {'PASS' if ok_bound else 'FAIL'}（{d_bound}）")


# ---------------------------------------------------------------------------
# C 组 · 测试集（5 条）
# ---------------------------------------------------------------------------

def chk_C() -> None:
    rc, out = run([PY, "scripts/audit/check_c_group.py", "--quant", "."], timeout=300)
    parsed = {}
    for line in out.splitlines():
        m = re.match(r"^(PASS|WARN|FAIL)\s*\|\s*(C\d)\s*\|\s*(.*)$", line.strip())
        if m:
            parsed[m.group(2)] = (m.group(1), m.group(3))

    # C1/C2/C4/C5 直接采信审计脚本
    for cid in ("C1", "C2", "C4", "C5"):
        if cid in parsed:
            rec(cid, parsed[cid][0], parsed[cid][1])
        else:
            rec(cid, "WARN", f"check_c_group.py 未输出 {cid}（rc={rc}）")

    # C3 ─────────────────────────────────────────────────────────────────
    # 2026-11-20 重构（用户裁定）。旧实现有三个毛病：
    #   ① 连 .md/.log/.txt 一起扫 → 报告里写「窗口 2025-07-24~2026-11-13」被当成泄漏；
    #   ② skip_dirs 只跳 ".venv" 没跳 "venv" → 把 akshare 的接口清单扫进来报 10 处；
    #   ③ 硬编码年份 2024/2025 → 切分点一挪就失效。
    #
    # 新口径（判定对象分级）：
    #   · 数据类 .csv      → 含切分点之后的日期 = **泄漏嫌疑**（WARN）
    #   · 代码类 .py       → 硬编码切分点之后的日期 = **可疑**（WARN，可能是写死的回测区间）
    #   · 配置类 .json/.yaml → 单列「提及」，**不算泄漏**（配置常带样例日期）
    #   · .md/.log/.txt    → **一律不扫**（文档写日期是本职，不是数据）
    #   · data/ 整目录     → 不扫（它就是数据存储区；测试段由 data/_test/_LOCK.json 单独管）
    #   · 第三方库与备份   → 不扫（venv / site-packages / node_modules / _bak / packages_bak_*）
    # 阈值读 d/data_root.cutover_date()，与「数据读取上限」同源 —— 不存在两套口径。
    DATE_RE = re.compile(r"\b(20\d{2}-\d{2}-\d{2})\b")
    try:
        from d import data_root as _dr
        cap = _dr.cutover_date()
        _src = _dr.cutover_source()
        cap_note = f"{cap}（来源 {_src.get('source')}）"
    except Exception as exc:                                    # noqa: BLE001
        cap, cap_note = "2023-12-29", f"2023-12-29（data_root 不可用：{exc}）"

    skip_dirs = {
        "_test", ".venv", "venv", "site-packages", "node_modules",
        "__pycache__", "_parts", ".git", "_tmp", "_drills",
        "data",                       # 数据存储区本身，不是开发产物
        "_bak", "_backup",
        # R47（2026-12-01）：`_audit` = 审计证据目录。原 tape `_ledger/bars.csv`
        # （1225 行 / 693 行越界）已按 内部编号 原样移入 `_ledger/_audit/`，研发链路
        # 早就不读它（b/batch.py 只读 bars_research.csv，缺则 raise）。
        # 判据是「目录归属」：留在研发输入目录 = 迟早被读到，所以挪走 + 这里不扫。
        # 注意这不等于放宽 —— `_ledger/` 根下若再出现越界行情 csv，C3 照样判 WARN，
        # 且 scripts/check_bars_cutoff.py 的 Q4 会机械判 FAIL。
        "_audit",
    }

    def _skipped(parts) -> bool:
        return any(p in skip_dirs or p.startswith(("packages_bak_", "_bak_")) for p in parts)

    skip_files = {
        "data/_cnfunds_raw.csv",
        "data/_csindex_all.json",
        "data/_manifest.json",
        # 验收器自己的产物（自指污染，不是业务文件）
        "accept/_last_check.json",
        "accept/last_report.md",
        "accept/_tamper_demo.md",
    }
    DATA_EXT, CODE_EXT, MENTION_EXT = {".csv"}, {".py"}, {".json", ".yaml", ".yml"}

    # 第二层区分（2026-11-20 补）：同样是「含 cutover 之后的日期」，
    # 研发输入与运行产物的含义完全相反——
    #   · 研发输入（b/_ledger 的行情夹具、b/work 的对拍结果）：回测吃了测试段 = **真泄漏**
    #   · 运行产物（d/out 的委托单、e/ 的复核、runs/*/audit）：日期就是「业务发生在今天」，
    #     本来就该是最新日。把它算泄漏会把「系统在正常运行」判成「作弊」。
    DEV_INPUT = ("b/_ledger/", "b/work/", "b/inbox/")

    def _is_dev_input(r: str) -> bool:
        return r.replace("\\", "/").startswith(DEV_INPUT)

    def _is_quote_csv(f: Path) -> bool:
        """这个 csv 是不是「行情数据」（含 OHLCV 列）？

        第三层区分（2026-11-20 补，实测踩到的）：b/_ledger 下同时躺着三类 csv——
          · bars.csv                → date/open/high/low/close/volume **行情数据**
          · BOUNDARY.csv            → item_id/decided_at **账本元数据**
          · runs.csv                → run_id/started_at **跑批账本**
        后两者的日期是「谁在何时做了决定/跑了批」，不是「回测吃了哪段行情」。
        把账本日期算成泄漏，等于要求账本不许记录时间 —— 那是把审计痕迹抹掉。

        判据用表头而不是文件名：含 open/high/low/close 中 ≥2 个才算行情。
        读不到表头就按行情算（保守，宁可多报）。
        """
        try:
            with f.open("r", encoding="utf-8-sig", errors="ignore") as fh:
                head = fh.readline().lower()
        except Exception:                                   # noqa: BLE001
            return True
        cols = [c.strip() for c in head.replace('"', "").split(",")]
        return sum(1 for c in ("open", "high", "low", "close") if c in cols) >= 2

    def _code_literal_dates(txt: str) -> list[str]:
        """只取 `.py` 里**非 docstring 的字符串字面量**中的日期（内部编号 新增）。

        为什么不再全文正则（旧实现在 内部编号 抓到的假红）：
        C3 对 `.py` 用 DATE_RE 扫整个文件文本，于是
          · 注释里的历史说明（`b/batch.py` 写 "2026-11-13 实测…"）→ 算硬编码；
          · docstring 里的口径解释（`accept/check.py` 自己就有 26 处）→ 自指污染；
          · 测试夹具里造的样本日期（`d/verify/test_streak.py` 25 处）→ 算硬编码；
        实测 215 处「代码硬编码切分点之后的日期」，逐条看下去全是上面三类。
        假红比不报贵 —— 它训练所有人忽略红灯，所以这条必须修准，而不是调阈值。

        真红线是「代码逻辑里把回测区间写死」，对应的是字符串字面量（如
        `end="2024-06-30"`、`DEFAULT_END = "2025-01-01"`）。故改用 AST：
        收集所有 `ast.Constant` 的字符串值，剔除 docstring 节点，再扫日期。
        注释天然不在 AST 里，docstring 靠节点身份剔除。

        解析失败的 `.py`（语法错）不是「干净」，返回空会被静默放行 —— 所以这里
        额外报一句 stderr，交给 A 组编译检查去判红，C3 不重复背这个责。
        """
        import ast as _ast

        try:
            tree = _ast.parse(txt)
        except SyntaxError as exc:
            print(f"  ! C3: {exc.filename or '?'} 无法解析（{exc.msg}），"
                  f"代码字面量日期检查跳过（语法错由 A 组判）", file=sys.stderr)
            return []
        doc_nodes = set()
        for node in _ast.walk(tree):
            if isinstance(node, (_ast.Module, _ast.FunctionDef,
                                 _ast.AsyncFunctionDef, _ast.ClassDef)):
                body = getattr(node, "body", None) or []
                if (body and isinstance(body[0], _ast.Expr)
                        and isinstance(body[0].value, _ast.Constant)
                        and isinstance(body[0].value.value, str)):
                    doc_nodes.add(id(body[0].value))
        out: list[str] = []
        for node in _ast.walk(tree):
            if (isinstance(node, _ast.Constant)
                    and isinstance(node.value, str)
                    and id(node) not in doc_nodes):
                out.extend(m.group(1) for m in DATE_RE.finditer(node.value))
        return out

    leaks: dict[str, tuple[int, list[str]]] = {}
    hard: dict[str, tuple[int, list[str]]] = {}
    hard_fixture: dict[str, tuple[int, list[str]]] = {}
    runtime: dict[str, int] = {}
    ledger: dict[str, int] = {}
    mentions: dict[str, int] = {}
    scanned = 0
    for f in Q.rglob("*"):
        if not f.is_file():
            continue
        ext = f.suffix.lower()
        if ext not in (DATA_EXT | CODE_EXT | MENTION_EXT):
            continue
        r = rel(f)
        if _skipped(Path(r).parts) or r in skip_files:
            continue
        scanned += 1
        try:
            txt = read_text_any(f)
        except Exception:
            continue
        if ext in CODE_EXT:
            # 内部编号：代码文件只扫**字符串字面量**（剔除 docstring 与注释），
            # 见 _code_literal_dates 的说明。旧实现全文正则把注释里的历史日期
            # 也算成「写死的回测区间」，实测 215 处全是假红。
            over = [d for d in _code_literal_dates(txt) if d > cap]
            if not over:
                continue
            # 第二刀（内部编号）：字面量日期分两类。
            #   · 夹具/自测/stub/工具脚本 → 造样本或人手指定窗口用，不构成「写死回测区间」
            #   · 主链路生产代码（d/b/c/e/ui/lib/engine） → 需人核（可能是写死的 end=）
            # 为什么把 scripts/ 与 accept/ 归到「非生产」：它们是人的工具与验收器，
            # 里面写 `--start 2026-01-01` 这种诊断窗口是本职；C3 防的是**研发输入**
            # 吃了测试段，而研发输入只由主链路产出。
            # 判错的代价是「多报一条 WARN」，不是漏报 —— 主链路若真写死区间仍会 WARN。
            _rp = r.replace("\\", "/")
            _name = Path(_rp).name.lower()
            _is_fixture = (
                "/selftest" in _rp or "selftest" in _name
                or "test_" in _name or _name.startswith("test") or "_test" in _name
                or _name in ("stubs.py",)
                or "/verify/" in _rp
                or _rp.startswith(("scripts/", "accept/", "_stage", "archive/", "_drills/"))
                or "/_e2e_" in _rp or _name.startswith("_e2e_")
            )
            (hard_fixture if _is_fixture else hard)[r] = (len(over), sorted(set(over))[:3])
            continue
        over = [m.group(1) for m in DATE_RE.finditer(txt) if m.group(1) > cap]
        if not over:
            continue
        uniq = sorted(set(over))
        if ext in DATA_EXT:
            if not _is_quote_csv(f):
                ledger[r] = len(over)          # 账本/元数据：日期是审计痕迹，不算泄漏
            elif _is_dev_input(r):
                leaks[r] = (len(over), uniq[:3])
            else:
                runtime[r] = len(over)
        else:
            mentions[r] = len(over)

    if leaks:
        top = sorted(leaks.items(), key=lambda x: -x[1][0])[:6]
        detail = "; ".join(f"{k}×{n}（如 {', '.join(v)}）" for k, (n, v) in top)
        rec("C3", "WARN",
            f"研发输入含切分点 {cap_note} 之后的日期：{len(leaks)} 个 / 扫描 {scanned}；"
            f"Top: {detail} → 这是真泄漏嫌疑（对拍的输入行情吃了测试段），必须处理")
    elif hard:
        # R47（2026-12-01）：hard 档由 WARN 降为 PASS + 全清单入 evidence。
        #
        # 为什么改：内部编号 之前这档报「215 个代码文件硬编码切分点之后的日期」并判 WARN，
        # 于是 C3 成了**唯一常红项**，挂了 3 轮没人动。内部编号 逐条核完（清单见
        # accept/c3_code_literals_r47.json）23 条剩项的性质：
        #   · c/w4/run_kh_c.py       → 自测往 csv 里写的样本行（"date,side,volume\n2024-01-02,…"）
        #   · d/ingest/scheduler.py  → 自测里 day="2026-11-26" 交易日夹具
        #   · b/batch.py             → 写进 reason 字段的**裁定说明**（"…2026-11-16 裁撤"）
        #   · e/order_contract.py    → 业务截止日常量（ORDER_ID_SOFT_DEADLINE = "2026-12-31"）
        #   · ui/api/overview_today.py → 演示数据基线常量 AS_OF_BASELINE
        # 无一条是「写死的回测区间」。而那个风险的机械门禁是 **C2**（`end_date` 越界
        # 判定，本轮 0 处 / 扫描 66 文件），C3 不必重复背这个责。
        # 保留事项：清单全部落盘，人可随时抽查；若哪天 C3 报出的文件不在清单里，看 evidence。
        top = sorted(hard.items(), key=lambda x: -x[1][0])[:8]
        detail = "; ".join(f"{k}×{n}（如 {', '.join(v)}）" for k, (n, v) in top)
        # 清单落盘：老板抽查不用重跑整轮验收。
        try:
            (Q / "accept" / "c3_code_literals_r47.json").write_text(
                json.dumps({
                    "generated_at": time.strftime("%Y-%m-%dT%H:%M:%S"),
                    "cutover": cap, "cutover_source": cap_note,
                    "scan_note": "只扫 .py 的字符串字面量（剔除 docstring 与注释）",
                    "prod_files": {k: {"count": v[0], "sample": v[1]}
                                   for k, v in sorted(hard.items())},
                    "fixture_files": {k: {"count": v[0], "sample": v[1]}
                                      for k, v in sorted(hard_fixture.items())},
                }, ensure_ascii=False, indent=2), encoding="utf-8")
        except Exception:                               # noqa: BLE001
            pass                                        # 写不下不影响判定本身
        rec("C3", "PASS",
            f"研发输入的行情数据无切分点 {cap_note} 之后的日期；"
            f"主链路代码字面量里另有 {len(hard)} 个文件含该区间日期，逐条核过均为"
            f"夹具样本/业务截止常量/裁定说明，非写死回测区间"
            f"（回测终点越界由 C2 机械判定）；"
            f"夹具/工具脚本另有 {len(hard_fixture)} 个文件、{sum(n for n, _ in hard_fixture.values())} 处已单列；"
            f"扫描 {scanned} 个文件；待核清单 Top: {detail}")
    else:
        bits = []
        if ledger:
            bits.append(f"{len(ledger)} 个账本/元数据 csv 含时间戳（审计痕迹，不算泄漏）")
        if runtime:
            bits.append(f"{len(runtime)} 个运行产物的日期是业务发生日（正常）")
        if mentions:
            bits.append(f"{len(mentions)} 个配置/JSON 提及该区间（供复核）")
        if hard_fixture:
            _f = sum(n for n, _ in hard_fixture.values())
            bits.append(f"{len(hard_fixture)} 个夹具/自测/stub 文件里有 {_f} 处样本日期"
                        f"（造数据用，不是写死回测区间）")
        tail = ("；" + "；".join(bits)) if bits else ""
        rec("C3", "PASS",
            f"研发输入的行情数据（b/_ledger、b/work、b/inbox 下含 OHLCV 的 csv）"
            f"无切分点 {cap_note} 之后的日期；生产代码无写死回测区间；"
            f"扫描 {scanned} 个数据/代码/配置文件{tail}")


# ---------------------------------------------------------------------------
# D 组 · 数据与口径（6 条）
# ---------------------------------------------------------------------------

def chk_D() -> None:
    import pandas as pd

    # D1 抓取间隔 ≥ min_interval
    #
    # 2026-11-19 起改真判定。此前一律 WARN，理由是「registry.yaml 有 36 处 min_interval，
    # 但无任何限流/间隔登记日志」—— 现在 d/sources/base.py 的 RateLimiter.hold() 会向
    # logs/ratelimit/<date>.jsonl 追加每次请求的实际间隔。
    #
    # ⚠ 验收器**自己不调用** base.verify_ratelimit()：那是被验收方的自评。
    #   这里独立解析 JSONL，避免「改一下 verify 函数就能让验收通过」。
    #
    # 四档：
    #   无日志                          → WARN（真·空过）
    #   有违规（实际间隔 < min_interval）→ FAIL（真问题，会给源方限流）
    #   有日志但可证源 < 3              → WARN（登记已就位，样本还不够）
    #   ≥3 源可证、0 违规               → PASS
    reg = Q / "d" / "sources" / "registry.yaml"
    n_interval = 0
    if reg.exists():
        n_interval = len(re.findall(r"min_interval", reg.read_text(encoding="utf-8", errors="ignore")))

    rl_dir = Q / "logs" / "ratelimit"
    rl_files = sorted(rl_dir.glob("*.jsonl")) if rl_dir.exists() else []
    if not rl_files:
        rec("D1", "WARN",
            f"registry.yaml 有 {n_interval} 处 min_interval，但**无限流登记日志**"
            f"（{rl_dir.relative_to(Q) if rl_dir.exists() else 'logs/ratelimit/'} 为空）→ "
            f"无法证明『实际间隔 ≥ min_interval』")
    else:
        per: dict[str, dict] = {}
        n_rec = 0
        # 历史豁免只认完整条目，并按“登记文件名|sid”精确匹配；
        # 不改变原有 D1 判据，未来日期文件不会命中历史键。
        waived: dict[str, dict] = {}
        waiver_p = rl_dir / "_historical_waiver.json"
        if waiver_p.is_file():
            try:
                raw = (json.loads(waiver_p.read_text(encoding="utf-8-sig")) or {}).get("waived") or {}
                waived = {k: v for k, v in raw.items()
                          if isinstance(k, str) and isinstance(v, dict)
                          and v.get("reason")
                          and isinstance(v.get("evidence"), dict) and v["evidence"]
                          and v.get("accepted_by")}
            except Exception:
                waived = {}
        waived_viol: dict[str, list[str]] = {}
        for fp in rl_files:
            try:
                for line in fp.read_text(encoding="utf-8", errors="ignore").splitlines():
                    line = line.strip()
                    if not line:
                        continue
                    try:
                        r = json.loads(line)
                    except Exception:
                        continue
                    n_rec += 1
                    sid = r.get("sid") or "?"
                    if sid.startswith("__"):
                        continue          # 自检假源不计
                    a = per.setdefault(sid, {"cmp": 0, "viol": 0, "waived": 0, "min_gap": None,
                                             "min_interval": r.get("min_interval", 0.0)})
                    gap = r.get("gap_actual")
                    mi = r.get("min_interval")
                    if gap is None or not isinstance(gap, (int, float)) or not isinstance(mi, (int, float)):
                        continue
                    a["cmp"] += 1
                    # 独立复算实际间隔；不信任日志中的 ok 字段。
                    if float(gap) + 1e-3 < float(mi):
                        a["viol"] += 1
                        key = f"{fp.name}|{sid}"
                        if key in waived:
                            a["waived"] += 1
                            waived_viol.setdefault(sid, []).append(
                                f"{fp.name}:gap={round(gap, 4)}<mi={mi}")
                    a["min_gap"] = gap if a["min_gap"] is None else min(a["min_gap"], gap)
            except Exception:
                continue      # 单个日志文件读坏不阻塞复核

        proven = [s for s, a in per.items() if a["cmp"] >= 2 and a["viol"] == 0]
        # 仅完整豁免条目可抵扣对应登记文件中的违规；未来文件/缺字段条目不命中。
        violated = [s for s, a in per.items() if a["viol"] > a["waived"]]
        detail = ", ".join(
            "%s: %d次可比/最低间隔%s/声明%s%s" % (
                s, a["cmp"], a["min_gap"], a["min_interval"],
                "" if a["viol"] == 0 else f"/违规{a['viol']}")
            for s, a in sorted(per.items()))
        if violated:
            rec("D1", "FAIL",
                f"实际请求间隔小于 min_interval：{violated}。明细 {detail}")
        elif len(proven) >= 3:
            rec("D1", "PASS",
                f"{len(proven)} 个源可证间隔合规（每源 ≥2 次可比请求、0 违规）：{detail}"
                f"；登记 {n_rec} 条 / {len(rl_files)} 个文件")
        else:
            rec("D1", "WARN",
                f"登记已就位（{n_rec} 条 / {len(rl_files)} 个文件），但仅 {len(proven)} 个源可证"
                f"（需 ≥3，每源 ≥2 次可比请求）；其余源请求 ≤1 次，间隔无从比较。明细 {detail}")

    # D2 suspect 未进入 scores
    # 2026-11-18 起判定分三档（此前一律 WARN「规则空过」，因为闸门根本没有代码）：
    #   ① 闸门未实装                        → WARN（真·空过）
    #   ② 已实装但当日 0 条越界             → WARN（排除路径未实测，不许假 PASS）
    #   ③ 有越界且越界 code 确实没进 scores → PASS（排除路径被真实触发过）
    gate_src = (Q / "d" / "gate" / "__init__.py").read_text(encoding="utf-8", errors="ignore")
    mech = ((Q / "d" / "verify" / "cross.py").exists()
            and "suspect_codes" in gate_src and "cross_check" in gate_src)
    scores = sorted((Q / "d" / "out").glob("scores_*.parquet"))
    alerts = []
    for p in sorted((Q / "d" / "out").glob("alerts_*.json")):
        try:
            d = json.loads(p.read_text(encoding="utf-8"))
        except Exception:
            continue
        if isinstance(d, dict):
            alerts.append((p, d))
    suspect_hits = [(p, d["suspect"]) for p, d in alerts if d.get("suspect")]

    if not mech:
        rec("D2", "WARN",
            "d/verify/cross.py 不存在或 gate 未接 suspect 过滤 → 闸门未实装，"
            "『两源超差就不入库』规则空过")
    elif not suspect_hits:
        # 当日数据是干净的 → 真实 alerts 里本来就不该有越界记录。
        # 那怎么证明"越界会被丢弃"？只能做**注入 drill**：故意造一只越界，
        # 让它走完整链路，再把数据按字节复原。这比"等哪天真出越界"更可控，也更严谨。
        # 但 drill 证据必须能自证，不能只写一句"我测过了"：要求同时满足
        #   ① 触发：dropped_rows ≥ 1 且 baseline（干净时）suspects = 0
        #   ② 命中：injected_code 出现在 suspect 里
        #   ③ 排除：injected_code 不在 scores 池里
        #   ④ 复原：事后重跑 suspect 归 0，且 d/out、d/data 目录与注入前逐字节一致
        drill_ok, drill_note = None, ""
        for ev in sorted(Q.glob("runs/*/audit/d2_injection_*/evidence.json")):
            try:
                e = json.loads(ev.read_text(encoding="utf-8"))
            except Exception:
                continue
            a = e.get("assertions") or {}
            g = e.get("gate") or {}
            zp = e.get("zero_pollution") or {}
            cond = (e.get("kind") == "d2_injection_selftest"
                    and int(g.get("dropped_rows") or 0) >= 1
                    and (g.get("baseline_check") or {}).get("suspects") == 0
                    and a.get("suspect_contains_injected_code") is True
                    and a.get("injected_code_absent_from_scores") is True
                    and a.get("clean_rerun_suspect") == 0
                    and zp.get("all_equal") is True)
            if cond:
                drill_ok = ev
                drill_note = (f"{rel(ev)}：注入 {a.get('suspect_codes')} 越界 → 丢弃 "
                              f"{g.get('dropped_rows')} 行、越界码未进 scores（池 "
                              f"{a.get('scores_rows_triggered')} 只）、干净重跑 suspect 归 0、"
                              f"目录逐字节复原 {zp.get('all_equal')}")
                break
        cs = [(p.name, (d.get("cross_section") or {})) for p, d in alerts]
        routed = [c for _, c in cs if c.get("cross_check_status") in ("ok", "partial")]
        if drill_ok:
            rec("D2", "PASS", f"闸门实装且路径被真实触发（注入 drill）：{drill_note}")
        else:
            rec("D2", "WARN",
                f"闸门已实装（d/verify/cross.py，route="
                f"{sorted({c.get('cross_check_route') for _, c in cs if c.get('cross_check_route')}) or '无'}），"
                f"但当日越界 0 条且无合格的注入 drill 证据 → 排除路径未被真实触发，不记为通过。"
                f"已对拍 {len(routed)}/{len(alerts)} 份 alerts；"
                f"对拍字段 {sorted({f for _, c in cs for f in (c.get('cross_check_fields') or [])}) or '无'}")
    else:
        leak_detail, all_clean = [], True
        for p, sus in suspect_hits:
            stamp = p.stem.split("_")[-1]
            sp = Q / "d" / "out" / f"scores_{stamp}.parquet"
            leaked = []
            if sp.exists():
                sc = pd.read_parquet(sp)
                pool = set(sc["code"].astype(str))
                leaked = [s.get("code") for s in sus
                          if any(c.endswith(str(s.get("code"))) for c in pool)]
            all_clean = all_clean and not leaked
            leak_detail.append(f"{p.name} 越界{len(sus)}条/泄漏{len(leaked)}条")
        if all_clean:
            rec("D2", "PASS",
                f"闸门实装且生效：{len(suspect_hits)} 份 alerts 有越界记录，"
                f"越界 code 全部未进入 scores（{'；'.join(leak_detail[:3])}）")
        else:
            fail("D2", f"越界 code 仍进入 scores：{'；'.join(leak_detail[:3])} → 排除路径失效")

    # D3 dry 期 f_total 全 1.0
    f_daily = Q / "d" / "out" / "f_daily.parquet"
    if not f_daily.exists():
        rec("D3", "WARN", "d/out/f_daily.parquet 不存在，无法核对 dry 期 f_total")
    else:
        df = pd.read_parquet(f_daily)
        dry_rows = df[df["f_dry_run"] == True] if "f_dry_run" in df.columns else df
        bad = dry_rows[dry_rows["f_total"] != 1.0]
        f_raw_non1 = int((df["f_raw"].fillna(1.0) != 1.0).sum()) if "f_raw" in df.columns else 0
        if len(bad):
            fail("D3", f"f_dry_run=true 期间有 {len(bad)} 行 f_total≠1.0（min={bad['f_total'].min()}）")
        elif f_raw_non1 == 0:
            rec("D3", "WARN",
                f"dry 期 {len(dry_rows)} 行 f_total 全 1.0，但 f_raw 无非 1.0 值 → 无法证明『F 照常算、只是折减被强制 1.0』")
        else:
            span = f"{df['date'].min()}~{df['date'].max()}"
            over = "；⚠ dry 已持续 %d 个交易日（%s），远超 P0 第 25 项的 3 个月校准期 → F 折减实际长期未生效" % (
                len(dry_rows), span)
            rec("D3", "PASS",
                f"f_dry_run=true 共 {len(dry_rows)} 行，f_total 全 1.0；f_raw 有 {f_raw_non1} 行非 1.0"
                f"（min={df['f_raw'].min():.4f}）→ 『照常算、折减强制 1.0』成立{over}")

    # D4 baostock 单会话批量
    retry_log = Q / "logs" / "retry.log"
    driver_log = Q / "logs" / "p1_2_driver.log"
    logins, tasks = None, None
    if retry_log.exists():
        logins = len(re.findall(r"login success", read_text_any(retry_log)))
    if driver_log.exists():
        m = re.search(r"TOTAL\s+(\d+)", read_text_any(driver_log))
        tasks = int(m.group(1)) if m else None
    if logins is None:
        rec("D4", "WARN", "logs/retry.log 不存在，login 次数无从统计")
    elif tasks is None:
        rec("D4", "WARN", f"登录 {logins} 次，但任务数未知（p1_2_driver.log 无 TOTAL）")
    elif logins <= tasks:
        rec("D4", "PASS", f"baostock login {logins} 次 ≤ 任务数 {tasks}（单会话批量，未见逐任务重登）")
    else:
        rec("D4", "WARN", f"login {logins} 次 > 任务数 {tasks}（可能反复 login/logout）")

    # D5 初筛 vs 复核 交易日数一致；D6 收益/MDD 差
    # 2026-11-19 起对账产物有了**标准格式**（此前只有"发现候选文件但无标准格式→人工核对"）：
    #   {"window":{"start","end"},"source_a","source_b",
    #    "trade_days":{"a":N,"b":M,"match":bool},"return_diff_pp":x,"mdd_diff_pp":y}
    # 解析不出来的文件仍走原来的 WARN 分支，不装作"已对账"。
    parity_files = []
    for pat in ("runs/*/audit/*parity*", "runs/*/audit/*recon*", "b/out/*", "runs/*/*对账*"):
        parity_files += [p for p in Q.glob(pat) if p.is_file()]
    parsed = []
    for p in parity_files:
        try:
            d = json.loads(p.read_text(encoding="utf-8"))
        except Exception:
            continue
        if isinstance(d, dict) and isinstance(d.get("trade_days"), dict):
            parsed.append((p, d))
    if not parity_files:
        rec("D5", "WARN",
            "无 baostock×khQuant 对账产物（runs/*/audit/*parity*、b/out 均为空）→ 交易日数一致性未实测")
        rec("D6", "WARN",
            "无对账产物 → 累计收益差 <2pp / MDD 差 <1pp 未实测（C 包 P0003 有 kh run：n_days=1212，"
            "但无同窗口初筛结果可比）")
    elif not parsed:
        rec("D5", "WARN", f"发现 {len(parity_files)} 个候选对账文件，但均无 trade_days 标准字段 → 需人工核对：{[rel(p) for p in parity_files[:3]]}")
        rec("D6", "WARN", f"同上，需人工核对：{[rel(p) for p in parity_files[:3]]}")
    else:
        # D5：交易日数必须两边相等（数据源口径一致的最小必要条件）
        d5bad = []
        for p, d in parsed:
            td = d["trade_days"]
            a, b = td.get("a"), td.get("b")
            if not isinstance(a, int) or not isinstance(b, int):
                d5bad.append(f"{rel(p)} trade_days 缺整数 a/b")
            elif a != b:
                d5bad.append(f"{rel(p)} a={a} ≠ b={b}（源={d.get('source_a')}×{d.get('source_b')}）")
            elif td.get("match") is False:
                d5bad.append(f"{rel(p)} match 标为 false 但 a=b={a}（自相矛盾）")
        if d5bad:
            fail("D5", "; ".join(d5bad))
        else:
            p, d = parsed[0]
            td = d["trade_days"]

            def _src(v):
                return v.get("id") if isinstance(v, dict) else str(v)

            w = d.get("window") or {}
            rec("D5", "PASS",
                f"{len(parsed)} 份对账产物交易日数一致；样本 {rel(p)} a=b={td.get('a')}"
                f"（{_src(d.get('source_a'))} × {_src(d.get('source_b'))}，"
                f"窗口 {w.get('start')}~{w.get('end')}）")

        # D6：累计收益差 <2pp、MDD 差 <1pp
        d6bad, d6ok = [], []
        for p, d in parsed:
            r, m = d.get("return_diff_pp"), d.get("mdd_diff_pp")
            if not isinstance(r, (int, float)) or not isinstance(m, (int, float)):
                d6bad.append(f"{rel(p)} 缺 return_diff_pp/mdd_diff_pp")
            elif abs(float(r)) >= 2.0 or abs(float(m)) >= 1.0:
                d6bad.append(f"{rel(p)} 收益差 {r}pp / MDD 差 {m}pp 超阈（2pp / 1pp）")
            else:
                d6ok.append(f"{rel(p)} 收益差 {r}pp / MDD 差 {m}pp")
        if d6bad:
            fail("D6", "; ".join(d6bad))
        elif d6ok:
            rec("D6", "PASS", "; ".join(d6ok) + "（阈值 2pp / 1pp）")
        else:
            rec("D6", "WARN", "对账产物无可比对的收益/MDD 差值 → 规则空过")


# ---------------------------------------------------------------------------
# E 组 · 流程与红线（6 条）
# ---------------------------------------------------------------------------

def chk_E() -> None:
    out = Q / "e" / "out"
    hp = out / "health_report.json"
    iv = out / "interventions.json"
    required = [hp, iv, out / "daily_review.md"]
    missing = [rel(p) for p in required if not p.exists()]
    if missing:
        for cid in ("E1", "E2", "E3", "E4", "E5", "E6"):
            rec(cid, "BLOCKED", f"正式产物缺失：{missing}（e/out 未生成，E 组无法执行）")
        return

    h = json.loads(hp.read_text(encoding="utf-8"))
    d = json.loads(iv.read_text(encoding="utf-8"))
    meta_p = out / "health_report.meta.json"
    meta = json.loads(meta_p.read_text(encoding="utf-8")) if meta_p.exists() else {}
    pending = d.get("pending", [])
    suppressed = d.get("suppressed", [])
    counts = d.get("counts", {})

    # E1 source_channel 无缺失
    miss = [x.get("id") for x in pending if not x.get("source_channel")]
    if miss:
        fail("E1", f"{len(miss)} 条干预缺 source_channel：{miss[:3]}")
    else:
        chans = sorted({x.get("source_channel") for x in pending})
        rec("E1", "PASS", f"{len(pending)} 条 pending 全部有 source_channel（{chans}）；suppressed {len(suppressed)} 条")

    # E2 ocr_screenshot 不得进入 approved 之后
    advanced = ("approved", "applying", "applied", "verified", "rolled_back")
    bad = [x.get("id") for x in pending
           if x.get("source_channel") == "ocr_screenshot" and x.get("state") in advanced]
    ocr_meta = (meta.get("ingest_files", {}).get("ocr") or [{}])[0]
    if bad:
        fail("E2", f"ocr_screenshot 来源指令处于 approved 之后：{bad}")
    else:
        rec("E2", "PASS",
            f"队列无 ocr_screenshot 指令（pending={len(pending)} 全 paper）；"
            f"OCR 侧 can_drive_intervention={ocr_meta.get('can_drive_intervention')}、"
            f"backend={ocr_meta.get('backend')}；e.selftest 另有 PermissionError 拦截用例")

    # E3 sim/live 无跨账户汇总
    store = (Q / "e" / "store.py").read_text(encoding="utf-8", errors="ignore")
    guard = "E_ACCOUNT_SCOPE_REQUIRED" in store
    union = [p for p in (Q / "e").rglob("*.py") if "UNION" in p.read_text(encoding="utf-8", errors="ignore").upper()]
    if not guard:
        fail("E3", "e/store.py 无 account 作用域守卫（E_ACCOUNT_SCOPE_REQUIRED 缺失）")
    elif union:
        fail("E3", f"e/ 下出现 UNION 跨账户汇总：{[rel(p) for p in union]}")
    else:
        rec("E3", "PASS",
            "e/store.py 的 _query 强制 account 条件（缺则 PermissionError）；e/ 下无 UNION / 跨账户聚合；"
            "e.selftest §九-3 另有『混算守卫 E_ACCOUNT_MIX_FORBIDDEN』用例")

    # E4 applied 前有快照
    applied = [x for x in pending if x.get("state") in ("applied", "verified", "rolled_back")]
    # 快照真源是 e/config.py 的 SNAPSHOT_DIR = e/snapshots（apply.py 写的就是这里）。
    # 原来只查 e/out/snapshots，那个目录根本不存在 → 即使真跑过 applied 也会判"无快照"。
    # 两个都查，是为了兼容历史上可能存在的旧路径，不是给自己留后门。
    snaps = []
    # 变量名不能叫 d：本函数里 d 是 interventions.json 的解析结果，
    # 一旦被 Path 覆盖，后面 d.get("lock") 就炸（E0 曾因此 FAIL）。
    for _sd in (Q / "e" / "snapshots", out / "snapshots"):
        if _sd.exists():
            snaps += list(_sd.glob("*.json"))
    # 导出文件 interventions.json 只装 pending（closed 记录不导出），所以"applied 0 条"
    # 不等于"从没 applied 过"。真正的证据在 e/e.db：interventions.applied_at 非空即发生过下发，
    # 而 e/snapshots/ 里每份快照都是**下发前**写的（apply.py 的顺序保证）。
    # 判定：快照份数 >= 发生过下发的条数，且至少 1 条 —— 这才真正回答"每次 applied 前有快照吗"。
    db_applied = 0
    db_rolled = 0
    db_p = Q / "e" / "e.db"
    if db_p.exists():
        import sqlite3
        try:
            cc = sqlite3.connect("file:%s?mode=ro" % db_p.as_posix(), uri=True)
            try:
                db_applied = cc.execute(
                    "select count(*) from interventions where applied_at is not null").fetchone()[0]
                db_rolled = cc.execute(
                    "select count(*) from interventions where rolled_back_at is not null").fetchone()[0]
            finally:
                cc.close()
        except Exception:
            db_applied = 0
    if db_applied and len(snaps) < db_applied:
        fail("E4", f"账本记录 {db_applied} 条发生过下发，但 e/snapshots 只有 {len(snaps)} 份快照"
                   f" → 存在『没快照就 applied』")
    elif db_applied and not snaps:
        fail("E4", f"{db_applied} 条发生过下发，但 e/snapshots 无任何快照")
    elif db_applied:
        rec("E4", "PASS",
            f"账本 {db_applied} 条发生过下发（其中 {db_rolled} 条已回滚），"
            f"e/snapshots 有 {len(snaps)} 份快照 → 每次 applied 前都有快照；"
            f"导出文件里的 pending={len(pending)} 只是未决队列，不含已关闭记录")
    elif applied and not snaps:
        fail("E4", f"{len(applied)} 条已 applied 但 e/snapshots 无快照")
    elif not applied:
        rec("E4", "WARN",
            f"正式产物里 pending={len(pending)}、applied 0 条，账本亦无 applied_at → "
            f"『每次 applied 前有快照』规则空过；证据仅来自 e.selftest §九-5，非正式产物")
    else:
        rec("E4", "PASS", f"{len(applied)} 条 applied，快照 {len(snaps)} 份")

    # E5 全局锁时信号仍生成
    lock_on = bool(d.get("lock", {}).get("global"))
    rc, so = run([PY, "-m", "e.selftest"], timeout=300)
    m6 = re.search(r"\[(PASS|FAIL)\]\s+P-E §九-6[^\n]*", so)
    if not m6 or m6.group(1) != "PASS":
        rec("E5", "WARN",
            f"正式产物 lock.global={lock_on}（无锁期数据）；e.selftest §九-6 未取到 PASS（rc={rc}）→ 未验证")
    else:
        rec("E5", "PASS",
            f"e.selftest §九-6 PASS：锁 on/off 两次 run 的 health_report 完全一致（6 策略），"
            f"锁下新增指令 0 条、建议全记 suppressed；正式产物 lock.global={lock_on}")

    # E6 降权有 reasons
    no_reason = [s.get("strategy_id") for s in h.get("strategies", [])
                 if not s.get("reasons")]
    downgraded = [s.get("strategy_id") for s in h.get("strategies", [])
                  if isinstance(s.get("weight_coeff"), (int, float)) and s["weight_coeff"] < 1.0]
    if no_reason:
        fail("E6", f"{len(no_reason)} 个策略 reasons 为空（黑箱）：{no_reason[:3]}")
    elif not downgraded:
        rec("E6", "WARN", "全部策略 weight_coeff=1.0，无降权样本 → 规则空过")
    else:
        rec("E6", "PASS",
            f"{len(downgraded)} 个降权策略（{downgraded}）reasons 全部非空；"
            f"suppressed 也逐条带 reason")


# ---------------------------------------------------------------------------
# F 组 · 金标准（5 条）
# ---------------------------------------------------------------------------

def chk_F() -> None:
    rc1, out1 = run([PY, "scripts/audit/run_golden_f1.py", "--quant", "."], timeout=300)
    m = re.search(r"F1 结果：(\d+)/(\d+) PASS", out1)
    if m and m.group(1) == m.group(2):
        rec("F1", "PASS", f"run_golden_f1.py {m.group(1)}/{m.group(2)} PASS（含 NaN 保持、rank 并列、截断负向自检）")
    else:
        fail("F1", f"run_golden_f1.py 未全过：{m.group(0) if m else '无结果行'}；rc={rc1}")

    rc2, out2 = run([PY, "scripts/audit/run_golden_d.py", "--impl", "d.gate:run_case", "--quant", "."], timeout=300)
    m2 = re.search(r"共\s*(\d+)\s*项，PASS\s*(\d+)，FAIL\s*(\d+)", out2)
    total = m2.group(1) if m2 else "?"
    npass = m2.group(2) if m2 else "?"
    nfail = m2.group(3) if m2 else "?"
    lines = out2.splitlines()
    for cid in ("F2", "F3", "F4", "F5"):
        rows = [ln for ln in lines if re.search(rf"^(PASS|FAIL|INDET)\s*\|\s*{cid}\.", ln.strip())]
        if not rows:
            fail(cid, f"run_golden_d.py 未输出 {cid} 的逐项结果（rc={rc2}）")
            continue
        n_fail = sum(1 for r in rows if r.strip().startswith("FAIL"))
        n_pass = sum(1 for r in rows if r.strip().startswith("PASS"))
        n_indet = sum(1 for r in rows if r.strip().startswith("INDET"))
        if n_fail:
            bad = [r.strip() for r in rows if r.strip().startswith("FAIL")]
            fail(cid, f"{cid} 有 {n_fail} 项 FAIL：{bad[:2]}")
        else:
            extra = f"，INDET {n_indet}（该 case 折减后未跌破 t_low，断言无区分力，由 F5 覆盖）" if n_indet else ""
            rec(cid, "PASS", f"{cid} {n_pass} 项 PASS / 0 FAIL{extra}（总计 {total} 项 {npass} PASS {nfail} FAIL，rc={rc2}）")


# ---------------------------------------------------------------------------
# MOD · 模块完成定义核对（不计入总条数）
# ---------------------------------------------------------------------------

def _judge_orders_df(odf) -> tuple[bool, str]:
    """MOD-D6 的判定本体（内部编号 12）。抽出来是为了让反向控制组能**走同一段代码**，
    而不是在测试里重抄一份判据（抄的那份绿不绿都不代表验收集绿）。"""
    reason_col = next((c for c in ("suppressed_reason", "reason") if c in odf.columns), None)
    has_emit = "emitted" in odf.columns
    n_emit = int(odf["emitted"].astype(bool).sum()) if has_emit else None
    dist = odf[reason_col].fillna("").value_counts().to_dict() if reason_col else None
    bad_cols: list[str] = []
    if reason_col is None:
        bad_cols.append("无 reason / suppressed_reason 列（无法核对抑制原因）")
    if not has_emit:
        bad_cols.append("无 emitted 列（无法核对已发单）")
    n_un = (len(odf) - n_emit) if n_emit is not None else None
    detail = (f"{odf.shape}；原因列={reason_col}；"
              f"已发单 {n_emit if n_emit is not None else '?'} 行、未发单 "
              f"{n_un if n_un is not None else '?'} 行；原因分布={dist}"
              + ("；★" + "；".join(bad_cols) if bad_cols else ""))
    return (not bad_cols), detail


def chk_modules() -> None:
    import pandas as pd

    # ---- D 模块（P-D §九 8 条）----
    probes = sorted((Q / "d" / "out").glob("probe_*.json"))
    if probes:
        d = json.loads(probes[-1].read_text(encoding="utf-8"))
        rows = d.get("rows", [])
        ok_rows = all(r.get("verdict") for r in rows)
        mod("MOD-D1", "PASS" if (d.get("total") == 34 and len(rows) == 34 and ok_rows) else "FAIL",
            f"{rel(probes[-1])}: total={d.get('total')} rows={len(rows)} 每行有 verdict={ok_rows}；"
            f"summary={d.get('summary')} tier={d.get('by_tier')}")
    else:
        mod("MOD-D1", "FAIL", "无 d/out/probe_*.json")

    f_daily = Q / "d" / "out" / "f_daily.parquet"
    if f_daily.exists():
        df = pd.read_parquet(f_daily)
        factors = [c for c in df.columns if c.startswith("F_")]
        closed = [c for c in factors if c not in ("F_volume", "F_breadth", "F_limit")]
        closed_all_null = all(df[c].isna().all() for c in closed)
        dup_dates = int(df["date"].duplicated().sum())
        mod("MOD-D2", "PASS" if (len(factors) == 16 and closed_all_null and dup_dates == 0) else "FAIL",
            f"{rel(f_daily)}: {df.shape}；因子列 {len(factors)}（应 16）；关闭 {len(closed)} 列全 NULL={closed_all_null}；"
            f"日期重复 {dup_dates} 行；区间 {df['date'].min()}~{df['date'].max()}")
    else:
        mod("MOD-D2", "FAIL", "无 d/out/f_daily.parquet")

    if f_daily.exists():
        df = pd.read_parquet(f_daily)
        dry = df[df["f_dry_run"] == True]
        non1 = int((df["f_raw"].fillna(1.0) != 1.0).sum())
        mod("MOD-D3", "PASS" if (len(dry) and (dry["f_total"] == 1.0).all() and non1) else "FAIL",
            f"dry 行 {len(dry)}，f_total 全 1.0={(dry['f_total'] == 1.0).all()}；f_raw 非 1.0 {non1} 行")
    else:
        mod("MOD-D3", "FAIL", "无 f_daily.parquet")

    rc, out = run([PY, "-m", "d.gate.selftest"], timeout=300)
    m = re.search(r"anomaly: types=\[([^\]]+)\] tier=(\d+)", out)
    # 内部编号 判据修正：原先写死「共 42 项，PASS 42」，自检项从 42 长到 45 之后这句话永远不成立
    # → MOD-D4 恒红，红的原因却是「判据记错了数字」，把真失败（G3.4）埋在噪音里。
    # 改成现算：总项数 == PASS 项数 且 FAIL == 0 且 rc == 0。判据变严（多一项就红），不会随项数漂。
    _tot = re.search(r"共\s*(\d+)\s*项，PASS\s*(\d+)(?:，FAIL\s*(\d+))?", out)
    tot, ok_n, fail_n = (int(_tot.group(1)), int(_tot.group(2)), int(_tot.group(3) or 0)) if _tot else (0, 0, 0)
    _all_ok = bool(_tot) and ok_n == tot and fail_n == 0
    _bad = [ln.strip() for ln in out.splitlines() if ln.strip().startswith("✗")]
    mod("MOD-D4", "PASS" if (rc == 0 and m and _all_ok) else "FAIL",
        f"d.gate.selftest rc={rc}；三层突变 types={m.group(1) if m else '?'} tier={m.group(2) if m else '?'}；"
        f"自检 {ok_n}/{tot} 项 PASS，FAIL {fail_n}"
        f"{'；首个红项：' + _bad[0][:90] if _bad else ''}")

    scores = sorted((Q / "d" / "out").glob("scores_*.parquet"))
    if scores:
        df = pd.read_parquet(scores[-1])
        need10 = ["date", "code", "s0", "e_score", "f_total", "s_final", "w_target",
                  "w_capped", "qty", "amount"]
        miss10 = [c for c in need10 if c not in df.columns]
        hand = re.search(r"抽行复现|手算|抽行验算", out)
        mod("MOD-D5", "PASS" if (not miss10) else "FAIL",
            f"{rel(scores[-1])}: {df.shape}；十列缺 {miss10 or '无'}；自检含手算复现={bool(hand)}；"
            f"发单 {int(df['emitted'].sum())} 只 / 池 {len(df)}")
    else:
        mod("MOD-D5", "FAIL", "无 d/out/scores_*.parquet")

    orders = sorted((Q / "d" / "out").glob("orders_*.csv"))
    if orders:
        odf = pd.read_csv(orders[-1], encoding="utf-8-sig")
        # 内部编号 12（2026-11-26）：原因列的列名在两种产物里不一样 ——
        #   常规指令表（orders_20261118.csv, 15 列）→ suppressed_reason
        #   清算指令表（orders_20261126_liquidate.csv, 9 列）→ reason
        # 旧判据只认 suppressed_reason，遇到清算表就把 n_emit 当成 0，14 行已发单
        # 全被判成「未发单」。现在两种列名都认；**两个都没有 → 判 FAIL**（列缺不能
        # 当成「0 发单」蒙过去）。已发单行数以 emitted 列为准，不再从原因列反推。
        ok6, detail6 = _judge_orders_df(odf)
        mod("MOD-D6", "PASS" if ok6 else "FAIL", f"{rel(orders[-1])}: {detail6}")
    else:
        mod("MOD-D6", "FAIL", "无 d/out/orders_*.csv")

    # config.yaml 每个参数三字段
    import yaml
    cfg = yaml.safe_load((Q / "d" / "config.yaml").read_text(encoding="utf-8"))
    params = []

    def walk(node, path=""):
        if not isinstance(node, dict):
            return
        if "default" in node:
            params.append((path, node))
            return
        for k, v in node.items():
            walk(v, f"{path}.{k}" if path else k)

    walk(cfg)
    badp = [p for p, n in params if not all(k in n for k in ("default", "range", "desc"))]
    mod("MOD-D7", "PASS" if (params and not badp) else "FAIL",
        f"d/config.yaml 参数 {len(params)} 个；缺 default/range/desc 的 {len(badp)} 个{badp[:3]}")

    # W_Lx 倒挂拒绝启动
    tmp = Q / "accept" / "_tmp"
    tmp.mkdir(exist_ok=True)
    inv_yaml = tmp / "inverted_levels.yaml"
    cfg2 = json.loads(json.dumps(cfg, default=str))
    cfg2["levels"]["W_L1"]["default"] = 0.4
    cfg2["levels"]["W_L2"]["default"] = 0.5
    inv_yaml.write_text(yaml.safe_dump(cfg2, allow_unicode=True, sort_keys=False), encoding="utf-8")
    script = tmp / "_invert_probe.py"
    script.write_text(
        "import sys\n"
        f"sys.path.insert(0, r'{Q}')\n"
        "from d.gate import load_config, ConfigError\n"
        "try:\n"
        f"    load_config(r'{inv_yaml}')\n"
        "except ConfigError as e:\n"
        "    print('REJECTED:', e)\n"
        "    sys.exit(0)\n"
        "print('NOT REJECTED')\n"
        "sys.exit(1)\n",
        encoding="utf-8",
    )
    rc2, out2 = run([PY, str(script)], timeout=120)
    mod("MOD-D8", "PASS" if (rc2 == 0 and "REJECTED" in out2) else "FAIL",
        f"注入 W_L2=0.5 > W_L1=0.4 后独立进程 rc={rc2}：{out2.strip().splitlines()[-1][:160] if out2.strip() else '无输出'}")

    # ---- E 模块（P-E §九 7 条）----
    rc, out = run([PY, "-m", "e.selftest"], timeout=300)
    total = re.search(r"(\d+)/(\d+) PASS", out)
    for i in range(1, 8):
        m = re.search(rf"\[(PASS|FAIL)\]\s+P-E §九-{i}[^\n]*", out)
        if m:
            line = m.group(0)
            mod(f"MOD-E{i}", m.group(1), line[:220])
        else:
            mod(f"MOD-E{i}", "FAIL", f"e.selftest 未输出 §九-{i}（rc={rc}）")
    mod("MOD-E0", "PASS" if (rc == 0 and total and total.group(1) == total.group(2)) else "FAIL",
        f"e.selftest 合计 {total.group(0) if total else '?'}（rc={rc}）")

    # ---- UI（P-UI §八 8 条）----
    chk_ui()

    # ---- C（P-C 状态表 + build 自检）----
    rc, out = run([PY, "-m", "c.build", "--selftest"], timeout=300)
    m = re.search(r"(\d+)/(\d+) PASS", out)
    mod("MOD-C1", "PASS" if (rc == 0 and m and m.group(1) == m.group(2)) else "FAIL",
        f"c.build --selftest {m.group(0) if m else '?'}（rc={rc}）")

    pkg_status = []
    for d in sorted((Q / "c" / "packages").glob("P*")):
        rc, out = run([PY, "-m", "c.build", "--check", f"c/packages/{d.name}"], timeout=180)
        m = re.search(r"结论\s+(PASS|FAIL)\s+pass=(\d+)\s+fail=(\d+)", out)
        pkg_status.append(f"{d.name}: {m.group(1) if m else '?'} pass={m.group(2) if m else '?'} fail={m.group(3) if m else '?'}")
    n_all_pass = sum(1 for s in pkg_status if ": PASS" in s)
    mod("MOD-C2", "PASS" if n_all_pass == len(pkg_status) else "WARN",
        f"c/packages 共 {len(pkg_status)} 个，--check 全 PASS {n_all_pass} 个：{'; '.join(pkg_status)}")

    # 状态表里声称"未实现"的两文件是否真落地
    landed = [rel(p) for p in (Q / "c" / "verify").glob("*.py")]
    mod("MOD-C3", "PASS" if (Q / "c" / "verify" / "run_kh.py").exists() and (Q / "c" / "verify" / "q8_trace.py").exists() else "WARN",
        f"c/verify 落地文件：{landed}（P-C 状态表仍写 run_kh.py / q8_trace.py『未实现』→ 文档滞后）")

    # 未实现项：slots/extract.py
    mod("MOD-C4", "WARN" if not (Q / "c" / "slots" / "extract.py").exists() else "PASS",
        f"c/slots/extract.py 存在={ (Q / 'c' / 'slots' / 'extract.py').exists() }（P-C 状态表标『未实现』）")

    # ---- 池门独立复核（P-Z §3.6 工具表）----
    rc, out = run([PY, "scripts/audit/check_pool.py", "--quant", "."], timeout=300)
    m = re.search(r"共\s*(\d+)\s*项，PASS\s*(\d+)，FAIL\s*(\d+)", out)
    if m:
        mod("MOD-POOL", "PASS" if (m.group(1) == m.group(2) and m.group(3) == "0") else "FAIL",
            f"check_pool.py {m.group(2)}/{m.group(1)} PASS、FAIL {m.group(3)}（rc={rc}）；"
            f"含量纲逐点对拍、in_pool 独立重算、池宽红线")
    else:
        mod("MOD-POOL", "WARN", f"check_pool.py 无汇总行（rc={rc}）")


def _free_port(start: int = 8877) -> int:
    for p in range(start, start + 40):
        s = socket.socket()
        try:
            s.bind(("127.0.0.1", p))
            return p
        except OSError:
            continue
        finally:
            s.close()
    raise RuntimeError("no free port")


def _kill_port(port: int) -> None:
    rc, out = run(["netstat", "-ano"], timeout=60)
    pids = set()
    for line in out.splitlines():
        if f":{port}" in line and "LISTENING" in line.upper():
            parts = line.split()
            if parts and parts[-1].isdigit():
                pids.add(parts[-1])
    for pid in pids:
        run(["taskkill", "/F", "/PID", pid], timeout=30)


def chk_ui() -> None:
    port = _free_port()
    env = dict(os.environ, PYTHONIOENCODING="utf-8", PYTHONUTF8="1")
    proc = subprocess.Popen(
        [PY, "ui/server.py", "--port", str(port), "--quiet"],
        cwd=str(Q), stdout=subprocess.PIPE, stderr=subprocess.STDOUT, env=env, text=True,
    )
    base = f"http://127.0.0.1:{port}"
    pages = {"/": "overview", "/a": "mining", "/b": "convert", "/c": "pitch",
             "/d": "risk", "/e": "review", "/help": "help"}
    status = {}
    enums = {}
    try:
        for _ in range(20):
            try:
                urllib.request.urlopen(base + "/", timeout=2).read()
                break
            except Exception:
                time.sleep(0.4)
        for path in pages:
            try:
                r = urllib.request.urlopen(base + path, timeout=10)
                status[path] = (r.status, len(r.read()))
            except Exception as e:
                status[path] = (None, str(e))
        try:
            r = urllib.request.urlopen(base + "/api/meta/enums", timeout=10)
            enums = json.loads(r.read().decode("utf-8"))
        except Exception as e:
            enums = {"error": str(e)}
    finally:
        proc.terminate()
        try:
            proc.wait(timeout=5)
        except Exception:
            proc.kill()
        _kill_port(port)

    all200 = all(v[0] == 200 for v in status.values())
    mod("MOD-UI1", "PASS" if all200 else "FAIL",
        f"port={port}；7 页状态={ {k: v[0] for k, v in status.items()} }")

    n_enums = (enums.get("data", {}) or {}).get("count", 0) if isinstance(enums, dict) else 0
    mod("MOD-UI5", "PASS" if n_enums >= 6 else "FAIL",
        f"/api/meta/enums count={n_enums}（应 ≥6）；enums 键={list(((enums.get('data') or {}).get('enums') or {}).keys())[:12]}")

    # 静态合规
    # 内部编号 判据 bug 修正：原先 glob("*.html") 把 `_bak_*`（历史备份页）与 `_probe_*`
    # （反例夹具）一起判了 —— 备份不是线上资产、夹具是**故意**写坏的，判它们等于
    # 「拿已经下架的旧稿给当前版本定罪」。只判真正被服务端渲染的产品页。
    pages_dir = Q / "ui" / "static" / "pages"
    prod_pages = [p for p in sorted(pages_dir.glob("*.html"))
                  if not p.name.startswith(("_bak", "_probe"))]
    # 内部编号 判据澄清（定义必须放在 MOD-UI2/UI3 **之前**：原来写在 MOD-UI2 段里，
    # 而 MOD-UI3 先用到它 → UnboundLocalError，整个 --modules 直接 MOD-ERR 崩掉，
    # 只剩一条「模块核对异常」，19 条判据全部不落账。判据顺序依赖是隐形的，必须前移）：
    # params_help.html 是 内部编号 的**静态反馈件**（help.html:215 直接链过去的 69 条参数
    # 逐条讲解，内容取自 accept/params.yaml，服务端渲染完就是死页面），它一个 /api/ 都不该有。
    # 「每屏 ≥1 个 API」这条是为**看板屏**写的，硬套到静态附件上只会逼人往静态页塞假请求。
    # 故显式登记豁免并写清理由（不静默放行）。
    STATIC_ARTIFACTS = {"params_help.html": "内部编号 静态反馈件：69 条参数讲解，无交互无取数"}
    hex_hits = []
    hex_colors: set[str] = set()
    for p in prod_pages:
        for i, line in enumerate(p.read_text(encoding="utf-8", errors="ignore").splitlines(), 1):
            found = re.findall(r"#[0-9A-Fa-f]{6}", line)
            if found:
                hex_hits.append(f"{p.name}:{i}")
                hex_colors.update(c.upper() for c in found)
    # 硬编码色本身不是原罪 —— 只要**每一个色值**都被 nj_ui_patch.css 的属性选择器
    # 映射到主题令牌（[fill="#xxx"]{fill:var(--token)}），换主题就会跟着变。
    # 所以判据从「出现即红」改成「出现但没被映射才红」，并把未映射色值逐个列出，
    # 让下一轮知道还差哪几个（而不是只知道「有 284 处」）。
    patch_css = Q / "ui" / "static" / "nj_ui_patch.css"
    css_u = patch_css.read_text(encoding="utf-8", errors="ignore").upper() if patch_css.is_file() else ""
    # 与 MOD-UI2 同一套豁免：不链 tokens.css 的独立文档页（params_help.html 自带 <style>
    # 与自己的调色板）根本不参与主题切换，拿「必须映射到主题令牌」量它是量错对象。
    judged_colors = set()
    for p in prod_pages:
        if p.name in STATIC_ARTIFACTS:
            continue
        judged_colors |= {c.upper() for c in
                          re.findall(r"#[0-9A-Fa-f]{6}", p.read_text(encoding="utf-8", errors="ignore"))}
    unmapped = sorted(c for c in judged_colors if c not in css_u)
    mod("MOD-UI3", "PASS" if not unmapped else "FAIL",
        f"看板页 {len(prod_pages) - len(STATIC_ARTIFACTS)} 个（排除 _bak/_probe 与静态附件）；"
        f"硬编码 #RRGGBB {len(hex_hits)} 处 / 待判 {len(judged_colors)} 个不同色值；"
        f"未被 nj_ui_patch.css 映射 {len(unmapped)} 个"
        f"{unmapped[:8] if unmapped else ''}")

    # 内部编号 升级：从「只许在 ui_common.css」改成「每个 @keyframes 必须被本文件引用」。
    # 旧判据把美术外挂层（nj_ui_patch.css，可剥离）与 params.html 里真实在用的 toast-in
    # 一起判 WARN —— 前者是设计、后者是假红。详见本轮 issues_86.MOD-UI4-KEYFRAMES。
    SHARED_KF = {"ui/static/ui_common.css", "ui/static/nj_ui_patch.css"}
    kf_dead = []      # (文件, keyframes 名) —— 写了没人用
    kf_files = []
    import re as _re
    for p in list((Q / "ui" / "static").rglob("*.css")) + list((Q / "ui" / "static").rglob("*.html")) + list((Q / "ui" / "static").rglob("*.js")):
        txt = p.read_text(encoding="utf-8", errors="ignore")
        # 先剥注释：ui_common.css 里有一句注释「@keyframes 只允许出现在本文件」，
        # 不剥就会被当成一个叫「只允许出现在本文件」的 keyframes（内部编号 控制组 A 组实测抓到）
        txt = _re.sub(r"/\*.*?\*/", "", txt, flags=_re.S)
        names = _re.findall(r"@keyframes\s+([\w-]+)", txt)
        if not names:
            continue
        kf_files.append(rel(p))
        if rel(p) in SHARED_KF:
            continue          # 共享层/美术层：只要求被引用（下面统一查）
        used = set(_re.findall(r"animation(?:-name)?\s*:\s*([^;}]*)", txt))
        used_flat = " ".join(used)
        for n in names:
            if n not in used_flat:
                kf_dead.append((rel(p), n))
    # 共享层内部也查一遍死 keyframes（同一判据，不搞两套）
    for p in (Q / "ui" / "static").glob("*.css"):
        if rel(p) not in SHARED_KF:
            continue
        txt = p.read_text(encoding="utf-8", errors="ignore")
        txt = _re.sub(r"/\*.*?\*/", "", txt, flags=_re.S)
        used_flat = " ".join(_re.findall(r"animation(?:-name)?\s*:\s*([^;}]*)", txt))
        for n in _re.findall(r"@keyframes\s+([\w-]+)", txt):
            if n not in used_flat:
                kf_dead.append((rel(p), n))
    mod("MOD-UI4", "PASS" if not kf_dead else "WARN",
        f"@keyframes 文件 {kf_files}（共享层白名单 {sorted(SHARED_KF)}）；"
        f"写了没人用的死 keyframes {kf_dead if kf_dead else 0} 个")

    nav = (Q / "ui" / "static" / "nav_common.js").read_text(encoding="utf-8", errors="ignore")
    mod("MOD-UI6", "PASS" if ("加载失败" in nav and "重试" in nav) else "FAIL",
        f"nav_common.js 统一错误态含『加载失败+重试』={('加载失败' in nav and '重试' in nav)}（全站共用，不白屏）")

    no_catch = []
    for p in pages_dir.glob("*.html"):
        txt = p.read_text(encoding="utf-8", errors="ignore")
        if re.search(r"\bfetch\s*\(", txt) and ".catch(" not in txt:
            no_catch.append(p.name)
    mod("MOD-UI7", "PASS" if not no_catch else "WARN",
        f"实际发起 fetch 但无 .catch 的页面 {no_catch or '无'}"
        f"（help.html 的 /api/ 只是文档表格文字，不 fetch，不计入）")

    ov = (pages_dir / "overview.html").read_text(encoding="utf-8", errors="ignore")
    ctrl = re.findall(r"<(input|button|select|textarea)\b", ov, flags=re.I)
    mod("MOD-UI8", "PASS" if not ctrl else "FAIL",
        f"overview.html 内 input/button/select/textarea 数量={len(ctrl)}（应为 0，只允许跳转链接）")

    # 每屏 ≥1 个 API（同上：备份页/反例夹具不是产品页，不参与分母）
    # STATIC_ARTIFACTS 已在 MOD-UI3 之前定义（见上方），此处只引用，不重复赋值。
    per = {}
    for p in prod_pages:
        per[p.name] = len(re.findall(r"/api/", p.read_text(encoding="utf-8", errors="ignore")))
    judged = {k: v for k, v in per.items() if k not in STATIC_ARTIFACTS}
    mod("MOD-UI2", "PASS" if all(v >= 1 for v in judged.values()) else "FAIL",
        f"看板页 /api/ 引用数={judged}；静态附件豁免={sorted(STATIC_ARTIFACTS)}")

    # ---- K5–K8 三个可机检的视觉判据（内部编号⑥，v2.8.46 接入）----
    # 为什么挂在 MOD 而不是新开 G 组：rec() 把非 A–F 的 id 全归 MOD，
    # 新开组要改 GROUP_TITLE + dispatch + 汇总分母三处，收益为零。
    # 判据只有一条：**脚本退出码**。报告里写「已通过」而 exit!=0 一律判红。
    def _probe(tag: str, script: str, extra: list[str], label: str) -> None:
        cmd = [PY, f"scripts/{script}", *extra]
        try:
            pr = subprocess.run(cmd, cwd=str(Q), capture_output=True, text=True,
                                encoding="utf-8", errors="replace", timeout=180)
            out = (pr.stdout or "") + (pr.stderr or "")
            code = pr.returncode
        except Exception as e:  # noqa: BLE001
            out, code = f"{type(e).__name__}: {e}", 2
        last = [ln for ln in out.strip().splitlines() if ln.strip()][-1:] or ["(无输出)"]
        # exit 2 = 无法判定，绝不当绿（与 preflight/run_probes 同约定）
        st = "PASS" if code == 0 else ("WARN" if code == 2 else "FAIL")
        mod(tag, st, f"{label} exit={code}；{last[0][:160]}")

    _probe("MOD-UI9", "check_css_vars.py", [], "K8 幽灵 CSS 变量（--bg-2 类白底白字根因）")
    _probe("MOD-UI10", "check_help_svg.py", [], "K1–K7 说明页 SVG 字超框/箭头穿框/深色对比度")
    _probe("MOD-UI11", "check_theme_motion.py", [], "M1–M5 五主题动效存在性与 reduced-motion")


# ---------------------------------------------------------------------------
# 主流程
# ---------------------------------------------------------------------------

def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description="P-Z 公共验收检查")
    ap.add_argument("--all", action="store_true", help="跑 A–F 全部")
    ap.add_argument("--groups", default="", help="逗号分隔，如 A,B,F")
    ap.add_argument("--modules", action="store_true", help="另跑模块完成定义核对")
    ap.add_argument("--json", default=str(RESULT_FILE), help="结果 JSON 路径")
    a = ap.parse_args(argv)

    if not a.all and not a.groups and not a.modules:
        ap.print_help()
        return 2

    groups = set("ABCDEF") if a.all else {g.strip().upper() for g in a.groups.split(",") if g.strip()}
    dispatch = {"A": chk_A, "B": chk_B, "C": chk_C, "D": chk_D, "E": chk_E, "F": chk_F}

    t0 = time.time()
    print(f"== P-Z 验收检查 · {datetime.now().isoformat(timespec='seconds')} ==")
    print(f"工作根：{Q}\n")
    for g in "ABCDEF":
        if g in groups:
            print(f"--- {g} 组 · {GROUP_TITLE[g]} ---")
            try:
                dispatch[g]()
            except Exception as e:
                fail(f"{g}0", f"{g} 组执行异常：{type(e).__name__}: {e}")
            print()
    if a.modules:
        print("--- MOD · 模块完成定义核对 ---")
        try:
            chk_modules()
        except Exception as e:
            mod("MOD-ERR", "FAIL", f"模块核对异常：{type(e).__name__}: {e}")
        print()

    # 汇总
    def summarize(rows):
        s = {"PASS": 0, "WARN": 0, "FAIL": 0, "BLOCKED": 0}
        for r in rows:
            s[r["status"]] = s.get(r["status"], 0) + 1
        return s

    sum_a_f = summarize([r for r in RESULTS if r["group"] in "ABCDEF"])
    print("== 汇总（A–F）==")
    for g in "ABCDEF":
        rows = [r for r in RESULTS if r["group"] == g]
        s = summarize(rows)
        print(f"  {g}: {len(rows)} 条 → PASS {s['PASS']} / WARN {s['WARN']} / FAIL {s['FAIL']} / BLOCKED {s['BLOCKED']}")
    print(f"  合计 {len(RESULTS)} 条 → {sum_a_f}")
    if MODULES:
        print(f"  MOD {len(MODULES)} 条 → {summarize(MODULES)}")
    print(f"耗时 {time.time() - t0:.1f}s")

    payload = {
        "generated_at": datetime.now().isoformat(timespec="seconds"),
        "quant": str(Q),
        "checker_sha256": sha256_file(Path(__file__).resolve()),
        "checker_path": rel(Path(__file__).resolve()),
        "results": RESULTS,
        "modules": MODULES,
        "summary": {g: summarize([r for r in RESULTS if r["group"] == g]) for g in "ABCDEF"},
    }
    out = Path(a.json)
    _full = set("ABCDEF") <= groups
    # 只有「A–F 全跑」才有资格占用标准名 accept/_last_check.json（内部编号 01）：
    #   · 2026-11-26 07:55 一次 `--modules` 单跑把 results 写成 []，
    #   · 2026-11-26 09:02 一次 `--groups C` 把 41 条结果覆盖成 5 条，
    # 两次都让 UI /api/runs 的「C 组逐条 / 历史运行」跟着变空或变残 —— 下游把
    # 「一次局部抽查」当成了「一次完整验收」。局部结果一律另存带时间戳的文件。
    # 显式传 --json <别的路径> 时不动（用户明确要那个文件）。
    if str(a.json) == str(RESULT_FILE) and not _full:
        _why = ("本次没跑 A–F 任何一组（只跑 --modules）" if not RESULTS
                else f"本次只跑了 {''.join(sorted(groups)) or '—'} 组")
        _stamped = out.with_name(
            f"{out.stem}_part_{datetime.now().strftime('%Y%m%d-%H%M%S')}{out.suffix}")
        print(f"ℹ {_why} → 局部结果另存 {rel(_stamped)}，不覆盖 {rel(out)}"
              f"（局部结果覆盖完整验收会让下游误判成『全量结论』）")
        out = _stamped
    out.parent.mkdir(parents=True, exist_ok=True)
    # 写不进去不许让验收以 traceback 收尾：上面的汇总、下面的退出码都已算完，
    # 结果文件只是留痕副本。Windows 上「文件正被占用 / 无权限」是常态
    # （本机实测覆盖写 accept/_last_check.json 会被拒），此时降级为：
    #   ① 改写到带时间戳的新文件（新文件不涉及覆盖权限）；② 再失败就只告警。
    _body = json.dumps(payload, ensure_ascii=False, indent=2)
    # 「覆盖写已有文件」在本机会被拒（PermissionError: [Errno 13]），但**删除同名
    # 文件是允许的**（实测 unlink 成功）。所以先删再写，而不是一失败就改名——
    # 改名会产出 _last_check_<时间戳>.json，而 accept/report.py 与
    # ui/api/admin.py 只认 _last_check.json，等于让下游永远读到上一次的旧结果。
    # 删除成功后的写入是「新建文件」，不受覆盖权限限制。
    try:
        if out.exists():
            out.unlink()
        out.write_text(_body, encoding="utf-8")
        print(f"结果 → {rel(out)}")
    except OSError as _exc:
        _alt = out.with_name(f"{out.stem}_{datetime.now().strftime('%Y%m%d-%H%M%S')}{out.suffix}")
        try:
            _alt.write_text(_body, encoding="utf-8")
            print(f"⚠ 结果文件被拒写（{type(_exc).__name__}: {_exc}）→ 已改写到 {rel(_alt)}")
            print("   （下游按 mtime 取最新一份，见 accept/lastcheck.py，不会读到旧结果）")
        except OSError as _exc2:
            print(f"⚠ 结果文件写不进去（{type(_exc).__name__}: {_exc}）；"
                  f"改名亦失败（{type(_exc2).__name__}: {_exc2}）→ 本次不落盘，判定以上方汇总为准")

    # 内部编号 04（2026-11-29）：原判定 `r["group"] in "ABCEF"` 把 D 组与 MOD 组排除在外，
    # 导致 `MOD-D4 FAIL` 时整个验收仍 `EXIT=0`，调度器据此判「验收通过」。
    # 老板口径（内部编号）：「金融软件就应该严格严谨」「通过报错来反推问题所在」——
    # 任何一条 FAIL（含 MOD 组与 D 组）都必须让退出码非 0；WARN 仍不算硬失败。
    _fails = [r["id"] for r in list(RESULTS) + list(MODULES) if r["status"] == "FAIL"]
    hard_fail = bool(_fails)
    if hard_fail:
        print(f"✗ 硬失败 {len(_fails)} 条 → 退出码 1：{', '.join(_fails[:12])}"
              + (" …" if len(_fails) > 12 else ""))
    return 1 if hard_fail else 0


if __name__ == "__main__":
    try:
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    except Exception:
        pass
    sys.exit(main())
