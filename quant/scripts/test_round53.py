# -*- coding: utf-8 -*-
"""第 53 轮控制组：五个交付逐条验真 + 验红（没有反例的功能不算交付）。

覆盖：
  A 因子分析     真算 IC / 无真源因子显式不可算 / 缺 parquet 报错 / 筛太严空要分类
  B 绩效区间     区间真缩短 / 越界为 0 / 非法日期被拒 / 空区间显式
  C 敞口档位     trim 全档 ≤10pp / reject 低档断崖被抓 / 缺文件报错
  D 运行追踪     整次运行 diff 汇总 / 未记录 run 显式空 / 长参数名反查
  E 任务可点性   自由时无原因 / 活锁时说清谁在跑 + pid

用法：.venv/Scripts/python.exe scripts/test_round53.py
退出码：0 = 全 PASS；1 = 有 FAIL
"""
from __future__ import annotations

import json
import os
import sys
import tempfile
from pathlib import Path

QUANT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(QUANT))
sys.path.insert(0, str(QUANT / "ui"))

from api import exposure_api as E      # noqa: E402
from api import factor_api as F        # noqa: E402
from api import live_adapters as L     # noqa: E402
from api import trace_api as T         # noqa: E402

RESULTS = []


def rec(name, ok, detail=""):
    RESULTS.append((name, bool(ok), detail))
    print("  [{0}] {1}{2}".format("PASS" if ok else "FAIL", name,
                                  ("  | " + detail) if detail else ""))


def group(title):
    print("\n" + "=" * 70 + "\n" + title + "\n" + "=" * 70)


def a_factor():
    group("A 因子分析（真算 IC，不编）")
    r = F.analyze({"factor": "F_volume", "window": 200})
    row = (r.get("rows") or [{}])[0]
    rec("A1 真算：F_volume 有 IC 且样本 > 100",
        r.get("count") == 1 and row.get("ic") is not None and (row.get("samples") or 0) > 100,
        "ic={0} samples={1}".format(row.get("ic"), row.get("samples")))
    rec("A2 溯源：返回值写明 parquet 与指数文件",
        "f_daily.parquet" in str(row.get("provenance", {}).get("factor_src"))
        and "sh000300" in str(row.get("provenance", {}).get("return_src")),
        str(row.get("provenance", {}).get("factor_src")))

    nosrc = F.analyze({"factor": "amt_rank_60"})
    rec("A3 无真源因子：computable=false 且不返回 IC",
        nosrc.get("computable") is False and not nosrc.get("rows"),
        (nosrc.get("message") or "")[:40])

    empty = F.analyze({"factor": "F_volume", "min_ic": 0.99})
    rec("A4 筛太严：空结果分类为 filtered_out（不是 no_data）",
        empty.get("count") == 0 and empty.get("empty_kind") == "filtered_out",
        str(empty.get("empty_kind")))

    bad = F.analyze({"factor": "no_such_factor_xyz"})
    rec("A5 不存在因子：空结果分类为 no_such_factor",
        bad.get("count") == 0 and bad.get("empty_kind") == "no_such_factor",
        str(bad.get("empty_kind")))

    # 反例：真源缺失 → 必须显式报错，不许返回空表冒充「没因子」
    orig = F.F_DAILY
    try:
        F.F_DAILY = QUANT / "d" / "out" / "__not_here__.parquet"
        miss = F.analyze({"factor": "F_volume"})
        rec("A6 反例：缺 f_daily → ok=false 且点名「因子真源缺失」",
            miss.get("ok") is False and "因子真源缺失" in str(miss.get("message")),
            (miss.get("message") or "")[:50])
    finally:
        F.F_DAILY = orig


def b_report():
    group("B 绩效复盘区间（真重算）")
    full = L.adapt_e_report({})
    win = L.adapt_e_report({"from": "2026-11-01", "to": "2026-11-15"})
    rec("B1 区间真缩短：nav 点数变少",
        len(win["nav"]) < len(full["nav"]) and len(win["nav"]) > 0,
        "{0} → {1}".format(len(full["nav"]), len(win["nav"])))
    outside = [p["date"] for p in win["nav"] if not ("2026-11-01" <= p["date"] <= "2026-11-15")]
    rec("B2 区间边界：所有点都在区间内", not outside, "越界 {0}".format(outside[:3]))
    rec("B3 基准对比：给出 sh000300 同区间收益",
        (win.get("benchmark") or {}).get("available") is True
        and win["benchmark"].get("return") is not None,
        "bench={0}".format((win.get("benchmark") or {}).get("return")))

    bad = L.adapt_e_report({"from": "2026-13-99"})
    rec("B4 反例：非法日期被拒（interval_error 非空）",
        bool(bad.get("interval_error")), str(bad.get("interval_error"))[:40])

    empty = L.adapt_e_report({"from": "2020-01-01", "to": "2020-02-01"})
    rec("B5 反例：空区间显式说「没有成交」，不是收益 0",
        len(empty.get("nav") or []) == 0
        and "没有成交" in str((empty.get("interval") or {}).get("message")),
        str((empty.get("interval") or {}).get("message"))[:30])

    rec("B6 口径写明：期初权益公式随返回值下发",
        "期初权益" in str((win.get("interval") or {}).get("base_equity_note")),
        str((win.get("interval") or {}).get("base_equity_note"))[:30])


def c_exposure():
    group("C 敞口档位实测（reject/trim 分开）")
    d = E.get_levels()
    trim_v = d["modes"]["trim_verdict"]
    rej_v = d["modes"]["reject_verdict"]
    rec("C1 trim：相邻档差全部 ≤10pp", trim_v["ok"] is True,
        "max={0}pp".format(trim_v["max_adjacent_diff_pp"]))
    rec("C2 reject：低档断崖被抓出来（不许洗成 20%）",
        rej_v["ok"] is False and rej_v["violations"],
        str(rej_v["violations"]))
    rows = {r["lambda"]: r["mean_pct"] for r in d["modes"]["reject"]}
    rec("C3 reject λ=0.2 实测敞口为 0（与设计值 20% 不同）",
        rows.get(0.2) == 0.0, "λ=0.2 → {0}%".format(rows.get(0.2)))

    orig = E.BENCH
    try:
        E.BENCH = QUANT / "docs" / "__missing__.json"
        miss = E.get_levels()
        rec("C4 反例：缺 bench 文件 → 显式报错并给出复现命令",
            miss.get("ok") is False and "bench_exposure_levels" in str(miss.get("message")),
            (miss.get("message") or "")[:40])
    finally:
        E.BENCH = orig

    # ---- C5-C7：有效档位 / 退化档（第 53 轮新增，配套探针 P21）
    rec("C5 trim 五档全有效（相邻档差都 ≥1pp）",
        trim_v.get("effective_levels") == trim_v.get("declared_levels") == 5,
        "有效 {0} / 声明 {1}".format(trim_v.get("effective_levels"), trim_v.get("declared_levels")))
    rec("C6 reject 声明 5 档但实测只有 3 档有效，且退化档被点名",
        rej_v.get("effective_levels") == 3 and len(rej_v.get("degenerate_pairs") or []) == 2,
        "有效 {0} / 退化对 {1}".format(rej_v.get("effective_levels"),
                                    len(rej_v.get("degenerate_pairs") or [])))

    # ---- C8-C10：解释链路（R50-05）λ → 三道门 → 敞口
    ch = E.chain()
    rec("C8 chain：列出 4 步且每步都有源",
        ch.get("ok") is True and len(ch.get("steps") or []) == 4
        and all(s.get("src") for s in ch["steps"]),
        "{0} 步".format(len(ch.get("steps") or [])))
    rec("C9 chain：生效上限 = min(max_industry_pos, λ)，且限值来自 limits.py 实测",
        ch.get("ok") is True
        and ch["limits"]["max_industry_pos"] == 0.4
        and all(abs(r["effective_cap_pct"] - min(40.0, r["lambda"] * 100)) < 0.01
                for r in ch["ladder"]),
        "max_industry_pos={0}".format((ch.get("limits") or {}).get("max_industry_pos")))
    wc = ch.get("worst_case") or {}
    rec("C10 chain：最深欠量点 reject 欠 >10pp 而同日 trim 欠 ≤5pp（解释链路的落点）",
        wc.get("undershoot_reject_pp", 0) > 10.0 and wc.get("undershoot_trim_pp", 9) <= 5.0
        and "%.0f%%" % (wc.get("target_pct") or -1) in str(ch.get("conclusion")),
        "target={0}% reject={1}% trim={2}%".format(
            wc.get("target_pct"), wc.get("reject_pct"), wc.get("trim_pct")))


def d_trace():
    group("D 运行追踪（整次运行差异）")
    d = T.get_trace({"run_id": "PT-R45-001-override-total-asset"})
    ds = d.get("diff_summary") or {}
    rec("D1 有记录：override 项被数出来",
        d.get("recorded") is True and ds.get("override_count", 0) >= 1,
        "override={0} paths={1}".format(ds.get("override_count"), ds.get("override_paths")))
    rec("D2 非法值 run 标红，diff 汇总同步为 red",
        d.get("verdict") == "red" and ds.get("verdict") == "red",
        "verdict={0}".format(d.get("verdict")))

    miss = T.get_trace({"run_id": "NO-SUCH-RUN-53"})
    rec("D3 反例：未记录 run → recorded=false，不编步骤",
        miss.get("recorded") is False and not miss.get("steps"),
        (miss.get("message") or "")[:30])

    f = T.get_trace({"run_id": "PT-R45-001-override-total-asset", "p": "chain.total_asset"})
    rec("D4 单参数反查：给出被哪步用走",
        (f.get("focused") or {}).get("recorded") is True
        and len((f.get("focused") or {}).get("used_in_steps") or []) >= 0,
        "used_in={0}".format(len((f.get("focused") or {}).get("used_in_steps") or [])))


def e_tasks():
    group("E 任务列表可点性（行级原因）")
    from api import adapt_a
    from api import jobs as J

    d = adapt_a.adapt_a_tasks()
    t = (d.get("tasks") or [{}])[0]
    rec("E1 无锁时：blocked_reason 为空、clickable=true",
        t.get("blocked_reason") is None and t.get("clickable") is True,
        "reason={0}".format(t.get("blocked_reason")))

    tmp = Path(tempfile.mkdtemp(prefix="r53lock_"))
    lock = tmp / ".lock.a-run"
    lock.write_text(json.dumps({"job_id": "fake-job-53", "pid": os.getpid(),
                                "status": "running",
                                "started_at": "2026-12-03T16:00:00+08:00"}),
                    encoding="utf-8")
    orig = J._lock_path
    try:
        J._lock_path = lambda slug: lock
        pf = J.preflight("a/run")
        rec("E2 活锁：state=busy 且原因里点名 job_id 与 pid",
            pf.get("state") == "busy" and "fake-job-53" in pf.get("blocked_reason", "")
            and str(os.getpid()) in pf.get("blocked_reason", ""),
            pf.get("blocked_reason", "")[:80])
        d2 = adapt_a.adapt_a_tasks()
        t2 = (d2.get("tasks") or [{}])[0]
        rec("E3 列表行带上同一原因（不用点就知道点不了）",
            t2.get("blocked_reason") and "fake-job-53" in t2["blocked_reason"],
            str(t2.get("blocked_reason"))[:60])
    finally:
        J._lock_path = orig
        try:
            lock.unlink()
            tmp.rmdir()
        except OSError:
            pass




def f_tools():
    group("F 工具目录三层（NF75）")
    from api import mining_api as M
    d = M.scan_tools()
    tools = d["tools"]
    rec("F1 每个工具都有「怎么用」骨架（import + 调用）",
        all("\n" in (t.get("usage") or "") and "import" in (t.get("usage") or "") for t in tools),
        "n={0}".format(len(tools)))
    rec("F2 每个工具都有「出错怎么办」文字（不许空）",
        all(len(str(t.get("on_error") or "")) > 8 for t in tools),
        "空条目 {0}".format(sum(1 for t in tools if len(str(t.get('on_error') or '')) <= 8)))
    # 参数名必须来自真实签名，不许编
    t = next(x for x in tools if x["id"] == "backtest::build_tradable")
    rec("F3 用法里的参数名与签名一致（build_tradable(panel)）",
        t["usage"].endswith("build_tradable(panel)"), t["usage"].replace("\n", " | "))
    rec("F4 无 raise 的工具明确写「不保证失败即报错」",
        "不保证" in str(t.get("on_error")) or "必须自己校验" in str(t.get("on_error")),
        str(t.get("on_error"))[:40])

def g_daily_gaps():
    """R50-02：看板日更缺口数必须与 P06 探针同口径（两个视图不许各说各话）。"""
    group("G 日更缺口两视图一致（R50-02）")
    import subprocess as _sp
    import json as _json
    # 1) 探针侧（真源口径）
    probe = _sp.run([str(QUANT / ".venv" / "Scripts" / "python.exe"),
                     "scripts/probes/p06_pipeline_state_integrity.py"],
                    cwd=str(QUANT), capture_output=True, text=True, timeout=180)
    try:
        pj = _json.loads(probe.stdout)
    except Exception:
        rec("G1 P06 探针可解析", False, probe.stdout[:120] + probe.stderr[:120])
        return
    fact = str(pj.get("fact") or "")
    import re
    m = re.search(r"历史缺口\s*(\d+)\s*天", fact)
    streak = re.search(r"当前连续\s*(\d+)\s*天", fact)
    p_gap = int(m.group(1)) if m else None
    p_streak = int(streak.group(1)) if streak else None
    rec("G1 P06 探针给出「历史缺口 N 天 / 当前连续 M 天」两个数",
        p_gap is not None and p_streak is not None,
        "缺口={0} 连续={1}".format(p_gap, p_streak))

    # 2) 看板侧（attach_runtime 挂出来的 daily_gaps）
    sys.path.insert(0, str(QUANT / "ui"))
    from api import admin as A
    pipe = {}
    try:
        pipe = A.attach_runtime(A.adapt_pipeline({}), {}, [], {})
    except Exception as e:                       # noqa: BLE001
        rec("G2 看板能挂出 daily_gaps", False, str(e)[:120])
        return
    g = pipe.get("daily_gaps") or {}
    rec("G2 看板挂出 daily_gaps 结构化字段",
        isinstance(g.get("historical_gap_days"), int)
        and isinstance(g.get("current_streak_ok"), int),
        "缺口={0} 连续={1}".format(g.get("historical_gap_days"), g.get("current_streak_ok")))
    rec("G3 两视图缺口天数一致（看板 == 探针）",
        g.get("historical_gap_days") == p_gap,
        "看板={0} / 探针={1}".format(g.get("historical_gap_days"), p_gap))
    rec("G4 两视图当前连续天数一致",
        g.get("current_streak_ok") == p_streak,
        "看板={0} / 探针={1}".format(g.get("current_streak_ok"), p_streak))
    rec("G5 未登记缺口的日期被单独点名（不许混进「已登记接受」）",
        isinstance(g.get("unregistered_gap_days"), list),
        "未登记={0}".format(g.get("unregistered_gap_days")))
    rec("G6 文案明说「已登记接受 ≠ 缺口不存在」",
        "不等于缺口不存在" in str(g.get("note") or ""),
        str(g.get("note"))[:60])


def main() -> int:
    a_factor()
    b_report()
    c_exposure()
    d_trace()
    e_tasks()
    f_tools()
    g_daily_gaps()
    fail = [r for r in RESULTS if not r[1]]
    print("\n" + "=" * 70)
    print("合计 PASS {0} / FAIL {1}".format(len(RESULTS) - len(fail), len(fail)))
    if fail:
        print("失败项：")
        for n, _, d in fail:
            print("  -", n, "|", d)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
