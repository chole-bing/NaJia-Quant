"""P19 · 查询参数不许被静默忽略（区间/筛选参数必须真的改变结果）。

为什么有这条（2026-12-03 实测，人工发现的 bug）
------------------------------------------------
`/api/e/report?from=2026-11-01&to=2026-11-15` 返回的 nav 仍是全量 69 个点、
as_of 仍是全期最后一天 —— **参数被收下、被忽略、接口照样 200**。

这种缺陷比报错难查得多：
  · 页面看着正常，数字也「像是真的」，只是它不属于你选的那段；
  · 前端若只按返回值画图，用户会以为自己在看 11 月上半月，实际看的是全历史；
  · 没有任何一处日志会说不一致——它连异常都没抛。

判据（三条，全绿才 GREEN）
--------------------------
  1. 同一个接口，不带区间 vs 带区间，返回的 nav 长度必须不同（区间真的生效）；
  2. 带区间时，返回的每个 nav 日期必须落在 [from, to] 内（不是只截了个长度）；
  3. 非法日期必须被显式拒绝（interval_error 非空），不许静默退回全期。

口径：只读，直接调用适配器函数（不经 HTTP），避免端口未起时假 BLOCKED。
"""
from __future__ import annotations

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from _common import BLOCKED, GREEN, QUANT, RED, blocked, emit  # noqa: E402

REPRO = "python scripts/probes/p19_interval_params.py"


def _report(params):
    sys.path.insert(0, str(QUANT))
    sys.path.insert(0, str(QUANT / "ui"))
    from api import live_adapters as L
    return L.adapt_e_report(params)


def main() -> int:
    try:
        full = _report({})
    except Exception as exc:                                     # noqa: BLE001
        return blocked("P19", "绩效报告区间参数", why="适配器不可调用：{0}".format(exc),
                       source="quant/ui/api/live_adapters.py", repro=REPRO,
                       impact="无法验证区间参数是否生效")
    if not full or not full.get("nav"):
        return blocked("P19", "绩效报告区间参数", why="全期报告本身无 nav（无成交或适配器不可用）",
                       source="quant/e/e.db", repro=REPRO,
                       impact="无可比基线，无法判断区间是否生效")

    n_full = len(full["nav"])
    dates = [str(p.get("date")) for p in full["nav"] if p.get("date")]
    if not dates:
        return blocked("P19", "绩效报告区间参数", why="nav 里没有可用日期",
                       source="quant/e/e.db", repro=REPRO, impact="无法验证区间边界")

    # 取一个有真实成交的中段区间：从全期日期里切 1/3 ~ 2/3
    d_sorted = sorted(dates)
    lo, hi = d_sorted[len(d_sorted) // 3], d_sorted[max(1, len(d_sorted) * 2 // 3 - 1)]

    win = _report({"from": lo, "to": hi})
    n_win = len((win or {}).get("nav") or [])
    win_dates = [str(p.get("date")) for p in (win or {}).get("nav") or [] if p.get("date")]

    bad = _report({"from": "2026-13-99"})
    err = (bad or {}).get("interval_error")

    checks = []
    checks.append(("① 区间生效：nav 长度与全期不同", n_win != n_full,
                   "full={0} / window({1}~{2})={3}".format(n_full, lo, hi, n_win)))
    outside = [d for d in win_dates if not (lo <= d <= hi)]
    checks.append(("② 区间边界：窗口内日期全在 [from,to]",
                   bool(win_dates) and not outside,
                   "窗口 {0} 个点；越界 {1} 个 {2}".format(len(win_dates), len(outside), outside[:5])))
    checks.append(("③ 非法日期显式拒绝（interval_error 非空）", bool(err),
                   "interval_error={0!r}".format(err)))

    failed = [c for c in checks if not c[1]]
    fact = ("；".join("{0} → {1}（{2}）".format(c[0], "ok" if c[1] else "FAIL", c[2])
                      for c in checks))
    if failed:
        return emit("P19", RED, "查询参数被收下但没生效（接口仍返回全期数据）",
                    fact=fact,
                    expect="带 from/to 的接口必须真过滤；非法日期必须显式报错",
                    actual="失败项：" + "；".join(c[0] for c in failed),
                    source="GET /api/e/report?from=&to= → ui/api/live_adapters.adapt_e_report",
                    repro=REPRO,
                    impact="用户选了区间却看到全期数字，且没有任何提示；"
                           "这比报错更危险——它长得像真的")
    return emit("P19", GREEN, "区间参数真的生效且非法输入被拒绝",
                fact=fact,
                expect="窗口内日期全在区间内、长度与全期不同、非法日期被拒",
                actual="full={0} 点 / window={1} 点".format(n_full, n_win),
                source="GET /api/e/report?from=&to=",
                repro=REPRO,
                impact="无：区间可用时，绩效复盘才能按段看，而不是被全期平均掩盖")


if __name__ == "__main__":
    sys.exit(main())
