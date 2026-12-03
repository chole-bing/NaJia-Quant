"""P04 · 四本账对账：task_card / recheck / result / issues 的闭环数必须互相对得上。

背景（这是「编排能力弱」的另一半）
--------------------------------
第 33 轮：recheck 记 8 条闭环，result_33.json 的 `closed` 却是空数组、`closed_count`
字段根本不存在（4 条 done 被写成顶层键）。四本账各说各话，且**没有任何一条闸门问
「两处是否一致」** —— G02 只问「有没有归宿」、G08 只问「覆盖没覆盖」。

后果：读 issues 会重复出题、读 result 会以为已修好，两边都能跑通、两边都不对。
这是典型的「自欺型账本」：每一本单独看都合规，合起来是假的。

判据
  recheck_<NN>.json 里 verdict=closed 的**可交付**条数  ==  result_<NN>.json 的 closed_count
  且 issues_<NN>.json 里这些 id 的状态必须是 closed/fixed（不能还是 open）

v2.8.31 / r50 修（P02/P04 两条 RED 之一）：原判据直接拿 recheck 的 closed 条数去比
result.closed_count，**没有扣除非交付条目**。r49 实测：recheck 判 closed 17 条，其中
`AUDIT-MIRROR-OUT` 是审计/对账镜像条——按 03 红线 2 与闸门 G27（`_NONDELIV_PREFIX`
含 `AUDIT-`、且 id 含 `-AUDIT` 一律算镜像条）它**本来就不许进 closed**，开发方把它
留在 milestones 是**正确**的。于是本探针把「开发方做对了」判成了「两本账打架」。
修法是**复用闸门的同一份判据**（import `accept/_loop_gate.py` 的 `_NONDELIV_PREFIX`），
不是在这里再抄一套——「同一事实两套判据」正是 v2.8.31 开头点名要治的病。
被剔除的 id 必须逐条打印进 fact（少报比不报更坏：读报的人会以为已经看全了）。
判据失败（闸门模块导不进来）一律 BLOCKED，不许静默回退到内置常量。
  且 result_<NN>.probe.red 集合 == probe_report_<NN>.json 的 red 集合（HR-59/NF59，
  v2.8.18：R34 实际发生 3 红只报 2 红——result.probe.red 手填漏 P07，闸门没拦；
  本判据把两侧集合都打进输出，不等即 RED，反例见 scripts/probes/_selftest_p04.py）
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from _common import BLOCKED, GREEN, QUANT, RED, blocked, emit  # noqa: E402

REPRO = "python scripts/probes/p04_ledger_reconcile.py"


def _nondeliv_predicate():
    """从闸门模块取「非交付条目」判据。取不到 → 抛错（由 main 转 BLOCKED）。

    为什么不在这里写一份常量：r49 的假红就是两边各有一套口径造成的。
    唯一真源在 accept/_loop_gate.py 的 `_NONDELIV_PREFIX` + g27_judge 的 `-AUDIT` 规则。
    """
    import importlib
    accept_dir = str(QUANT / "accept")
    if accept_dir not in sys.path:
        sys.path.insert(0, accept_dir)
    mod = importlib.import_module("_loop_gate")
    prefix = getattr(mod, "_NONDELIV_PREFIX", None)
    if not isinstance(prefix, tuple) or not prefix:
        raise AttributeError("accept/_loop_gate.py 里 _NONDELIV_PREFIX 缺失或不是非空 tuple")
    return prefix


def _load(p: Path):
    if not p.is_file():
        return None
    try:
        return json.loads(p.read_text(encoding="utf-8-sig"))
    except Exception:
        return None


def main() -> int:
    sd = QUANT / "state" / "loop"
    rounds = []
    for f in sd.glob("recheck_*.json"):
        try:
            rounds.append(int(f.stem.split("_")[1]))
        except (IndexError, ValueError):
            continue
    if not rounds:
        return blocked("P04", "四本账对账", why="state/loop 下没有 recheck_*.json",
                       source=str(sd), repro=REPRO, impact="闭环数是否可信无法判定")

    NN = max(rounds)
    rc = _load(sd / f"recheck_{NN}.json")
    rs = _load(sd / f"result_{NN}.json")
    iss = _load(sd / f"issues_{NN}.json")
    if rc is None or rs is None:
        return blocked("P04", "四本账对账", why=f"第 {NN} 轮 recheck 或 result 缺失/不可解析",
                       source=str(sd), repro=REPRO, impact="闭环数是否可信无法判定")

    # recheck 里判 closed 的条目
    def _items(d):
        if isinstance(d, list):
            return d
        for k in ("checks", "items", "results", "recheck"):
            if isinstance(d.get(k), list):
                return d[k]
        return []

    closed_ids_all = sorted({
        str(it.get("id") or it.get("issue_id") or "").strip()
        for it in _items(rc)
        if str(it.get("verdict") or it.get("status") or "").strip().lower()
        in ("closed", "done", "fixed", "pass") and str(it.get("id") or it.get("issue_id") or "").strip()
    })

    # 非交付条目剔除（与闸门 G27 同一判据，见文件头 v2.8.31 说明）
    try:
        _prefix = _nondeliv_predicate()
    except Exception as e:  # noqa: BLE001
        return blocked("P04", "四本账对账",
                       why=f"取闸门非交付判据失败：{type(e).__name__}: {e}",
                       source="quant/accept/_loop_gate.py", repro=REPRO,
                       impact="无法区分「开发方做对了」与「两本账打架」，本探针结论不可信")

    def _is_nondeliv(cid: str) -> bool:
        up = cid.upper()
        if up.startswith(_prefix):
            return True
        if "-AUDIT" in up:  # g27_judge 判据③ 同款
            return True
        return False

    dropped = sorted([c for c in closed_ids_all if _is_nondeliv(c)])
    closed_ids = [c for c in closed_ids_all if c not in set(dropped)]
    rc_n = len(closed_ids)
    drop_note = (f"；其中 {len(dropped)} 条按 G27 同一判据剔除（非交付/审计镜像条）：{dropped}"
                 if dropped else "；无非交付条目需剔除")

    rs_n = rs.get("closed_count")
    rs_closed = rs.get("closed")
    rs_list_n = len(rs_closed) if isinstance(rs_closed, list) else None

    fact = (f"第 {NN} 轮：recheck 判 closed {len(closed_ids_all)} 条{drop_note}，"
            f"可交付闭环 {rc_n} 条；"
            f"result.closed_count = {rs_n!r}；result.closed 数组长度 = {rs_list_n!r}")

    if rs_n is None:
        return emit("P04", RED, "result 缺 closed_count（闭环数不可机械核对）",
                    fact=fact, expect="result_<NN>.json 必须有 closed_count 且 == recheck 的 closed 条数",
                    actual=f"closed_count 缺失；closed 数组长度 {rs_list_n}",
                    source=f"quant/state/loop/result_{NN}.json",
                    repro=REPRO,
                    impact="推进门槛靠这个数判定，字段缺失＝门槛可被任意解释，"
                           "「本轮做了多少」变成谁写谁算")

    if int(rs_n) != rc_n:
        return emit("P04", RED, "result 与 recheck 的闭环数不一致",
                    fact=fact, expect=f"closed_count == {rc_n}",
                    actual=f"closed_count={rs_n}",
                    source=f"quant/state/loop/result_{NN}.json vs recheck_{NN}.json",
                    repro=REPRO,
                    impact="两本账各说各话：读 result 以为做了 N 条，读 recheck 是另一批；"
                           "复核时必然重复出题或漏修")

    # issues 状态一致性
    if isinstance(iss, dict):
        st = {str(it.get("id")): str(it.get("status") or "").lower()
              for it in (iss.get("issues") or []) if isinstance(it, dict)}
        still_open = [i for i in closed_ids if st.get(i) in ("open", "doing")]
        if still_open:
            return emit("P04", RED, "recheck 说已闭环，issues 里仍是 open",
                        fact=fact + f"；issues 仍 open 的：{still_open}",
                        expect="recheck 判 closed 的 id 在 issues 里状态须为 closed/fixed",
                        actual=f"{still_open} 仍为 open/doing",
                        source=f"quant/state/loop/issues_{NN}.json",
                        repro=REPRO,
                        impact="同一缺陷在 issues 里继续挂着，下一轮会被重新出题白做一遍")

    # HR-59/NF59：result.probe.red 集合必须等于 probe_report_<NN>.json 的 red 集合
    pr = _load(sd / f"probe_report_{NN}.json")
    if pr is None:
        return blocked("P04", "四本账对账",
                       why=f"probe_report_{NN}.json 缺失/不可解析，无法核对 probe.red 集合",
                       source=str(sd / f"probe_report_{NN}.json"), repro=REPRO,
                       impact="探针红条可被 result 手改隐去（R34 实际发生：3 红只报 2 红）")
    pr_red = sorted({str(r.get("probe")) for r in (pr.get("results") or [])
                     if r.get("verdict") == "RED" and r.get("probe")})
    rs_probe = rs.get("probe") if isinstance(rs.get("probe"), dict) else {}
    rs_red_raw = rs_probe.get("red")
    rs_red = sorted({str(x) for x in rs_red_raw}) if isinstance(rs_red_raw, list) else None

    # 自指扣除（2026-12-02 第 48 轮实测的判据缺陷）：
    #   本探针自己红不红，取决于「result.probe.red 与报告红名单是否相等」。
    #   而 P04 一旦红，它就出现在报告红名单里，result 里写不写它都是错的：
    #     写了 → 报告下一跑因它转绿而不含它 → 不等 → P04 再红；
    #     不写 → 本跑就不等 → P04 红。
    #   实测因此来回抖动 3 次（['P04','P11'] vs ['P11'] vs ['P04','P11']），永远不收敛。
    #   结论：任何探针都不得要求 result 预判它自己的判定结果 → 比对时两侧同时剔除 SELF。
    SELF = "P04"
    pr_eff = [p for p in pr_red if p != SELF]
    rs_eff = [p for p in rs_red if p != SELF] if rs_red is not None else None
    fact += (f"；probe_report.red 集合 = {pr_red}；result.probe.red 集合 = {rs_red}"
             f"（比对时两侧剔除自指 {SELF}）")

    if rs_red is None:
        return emit("P04", RED, "result.probe.red 缺失或不是数组（HR-59 集合比对不可判）",
                    fact=fact, expect=f"result.probe.red 为数组且集合 == {pr_red}",
                    actual=f"result.probe.red = {rs_red_raw!r}",
                    source=f"quant/state/loop/result_{NN}.json",
                    repro=REPRO,
                    impact="探针红条未机械登记进 result，红条可被静默丢弃")
    if rs_eff != pr_eff:
        return emit("P04", RED, "result.probe.red 与 probe_report red 集合不一致（HR-59）",
                    fact=fact, expect=f"result.probe.red 集合 == probe_report red 集合 {pr_eff}（不含自指）",
                    actual=f"result.probe.red = {rs_eff}（差集：result 多 {sorted(set(rs_eff) - set(pr_eff))}，result 少 {sorted(set(pr_eff) - set(rs_eff))}）",
                    source=f"quant/state/loop/result_{NN}.json vs probe_report_{NN}.json",
                    repro=REPRO,
                    impact="探针红条可被 result 手改隐去（R34 实际发生：3 红只报 2 红，漏 P07）")

    return emit("P04", GREEN, "四本账闭环数一致且 probe.red 集合一致",
                fact=fact, expect=f"closed_count == {rc_n} 且 issues 状态一致 且 probe.red 集合（不含自指）== {pr_eff}",
                actual=f"closed_count={rs_n}；probe.red 两侧集合相等（剔除自指后）",
                source=f"quant/state/loop/*_{NN}.json",
                repro=REPRO, impact="无")


if __name__ == "__main__":
    sys.exit(main())
