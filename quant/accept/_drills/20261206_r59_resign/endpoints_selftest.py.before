# -*- coding: utf-8 -*-
"""端点接线的防回归自检（#37 自检固化的一部分）。

防的是什么失效
--------------
2026-11-20 之前，`ui/server.py` 的 46 个 API 路径里有 **20 个**走
`ui/api/stubs.py` 的内存状态机：点一下就返回 `P20261116-B-0001`、
`pass_rate=0.75`、`SN20261116-07` 这种编造的成功。最要命的是
`/api/overview` —— 首屏四指标直接读它，于是首屏长期在展示假数，
而 `accept` 全绿（它不检查页面数字真假）。

那批端点已经全部接线（真读 / 真调 / 如实报 NOT_WIRED），但**没有任何东西
阻止下一个人再加一个 stub 端点**。本自检就是那道闸：

| 断言 | 防的失效 |
|---|---|
| 每个 API 路径都有适配器或真实 handler | 新加端点默认走 stubs，假数悄悄回来 |
| 新增适配器可调用且不抛异常 | 改了产物路径没改适配器 → 页面 500 |
| `/api/overview` 的 cards 有可显示的 disp | 适配器算好了、presenter 又抹成 null → 显示「暂无」（本轮踩过） |
| presenter 不覆盖适配器给的 disp | 同上，回归 |
| NOT_WIRED 端点带 `real_entry` | 「未接线」变成一句空话，没人知道该跑什么命令 |
| `/api/runs` 给运行进度 + C 组逐条 + 访问日志条数 | 历史运行消失；C1 被触发时页面看不出变化 |
"""
from __future__ import annotations

import sys
from pathlib import Path
from typing import Any, Dict, List, Tuple

QUANT = Path(__file__).resolve().parents[1]
_UI = QUANT / "ui"
if str(_UI) not in sys.path:
    sys.path.insert(0, str(_UI))


def _server():
    import server
    return server


def _t_api_full_coverage() -> Tuple[bool, str]:
    S = _server()
    cov = set(S.ADAPTERS) | set(S.POST_ADAPTERS)
    miss = [p for p in S.ROUTES
            if p.startswith("/api/") and p[len("/api/"):] not in cov]
    total = sum(1 for p in S.ROUTES if p.startswith("/api/"))
    return (not miss,
            f"{total - len(miss)}/{total} 个 API 路径有适配器"
            + (f"；未接线：{miss}" if miss else "（0 个走 stubs）"))


def _judge_overview(r: Dict[str, Any]) -> Tuple[bool, str]:
    """判 `/api/overview` 的返回是否可信。**两分支，都不许编数**（R24-01，2026-11-26）。

    旧实现只认一条路：必须有今日四指标真值。但当日确实没有产物时，适配器按
    「读不到就说读不到」返回 `_source=empty` 的诚实空态（四卡「今日无数据」、
    `as_of=None`、不造快照号），这是**正确行为**，不是接线缺陷；把它判成红，
    红条就永远消不掉，反而教人「要不把空态填个 0 让它绿」。

    新判据把两种情况都判严：
      · `real`  ：四卡有值 + 六块齐全 + pipeline 非空（原口径，一字未松）；
      · `empty` ：必须是**诚实空态** —— 四卡全写「今日无数据」、`as_of`/`snapshot_id`
                  为 None、`missing_blocks` 逐块列清。任何一块填 0、或回填历史日期、
                  或造一个快照号，一律判红（控制组 `_t_overview_judge_control` 验它真能红）。
    """
    src = str(r.get("_source") or r.get("source") or "")
    cards = r.get("cards") or []
    if not cards:
        return False, "cards 为空（无论空态还是真态，四张卡都必须存在）"

    if src == "empty" or r.get("data_state") == "no_data":
        bad: List[str] = []
        fake = [c.get("key") for c in cards if str(c.get("disp")) not in ("今日无数据", "暂无", "无数据")]
        if fake:
            bad.append(f"空态却在填值：{fake}")
        if r.get("as_of") is not None:
            bad.append(f"空态却给了 as_of={r.get('as_of')}")
        if r.get("snapshot_id") is not None:
            bad.append(f"空态却造了快照号 {r.get('snapshot_id')}")
        if not r.get("missing_blocks"):
            bad.append("missing_blocks 为空（说不清缺哪几块）")
        if any(r.get(k) for k in ("market", "alerts", "pipeline")):
            bad.append("空态却回了 market/alerts/pipeline 明细")
        no_next = [c.get("key") for c in cards if "下一步" not in str(c.get("sub") or "")]
        if no_next:
            bad.append(f"这些卡没告诉人下一步跑什么：{no_next}")
        if bad:
            return False, "；".join(bad)
        return True, (f"今日无产物 → 诚实空态：四卡均为「今日无数据」、as_of=None、"
                      f"缺块 {len(r['missing_blocks'])} 个逐块列清（{r.get('missing_blocks')}）")

    if r.get("missing_blocks"):
        return False, f"缺块：{r['missing_blocks']}"
    if len(cards) < 4:
        return False, f"cards 只有 {len(cards)} 张（应 4）"
    blank = [c["key"] for c in cards if c.get("disp") in (None, "")]
    if blank:
        return False, f"这些卡片没有可显示值：{blank}"
    if not r.get("pipeline"):
        return False, r.get("pipeline_reason") or "pipeline 为空（九步状态没读到）"
    return True, (f"4 张卡片均有值；market {len(r.get('market') or [])} 行、"
                  f"alerts {len(r.get('alerts') or [])} 条、"
                  f"pipeline {len(r.get('pipeline') or [])} 步；as_of={r.get('as_of')}")


def _t_overview_real() -> Tuple[bool, str]:
    from api import adapt_overview as A
    return _judge_overview(A.adapt_overview())


def _t_overview_judge_control() -> Tuple[bool, str]:
    """空态判据的控制组：编数的空态必须被判红，诚实的空态必须被判绿。

    防的失效：为了让「今日无数据」那条红消掉，把判据改成“空态一律放行”。
    这里用两个手搓 payload 证明判据两边都咬得住。
    """
    cards = lambda disp, sub: [{"key": k, "disp": disp, "sub": sub}
                               for k in ("pnl", "breadth", "factors", "alerts")]
    honest = {
        "_source": "empty", "data_state": "no_data", "as_of": None, "snapshot_id": None,
        "cards": cards("今日无数据", "缺今日产物｜下一步：python b/daily.py"),
        "missing_blocks": ["pnl", "breadth", "factors", "alerts", "pipeline", "market(资金流)"],
        "market": [], "alerts": [], "pipeline": [],
    }
    lying_zero = dict(honest, cards=cards("0", "今日无数据｜下一步：python b/daily.py"))
    lying_date = dict(honest, as_of="2026-11-26")
    lying_snap = dict(honest, snapshot_id="SN20261126-01")
    lying_noblocks = dict(honest, missing_blocks=[])
    ok_honest, d1 = _judge_overview(honest)
    rej = []
    for name, payload in (("填 0", lying_zero), ("回填 as_of", lying_date),
                          ("造快照号", lying_snap), ("不说缺哪块", lying_noblocks)):
        good, _ = _judge_overview(payload)
        if good:
            rej.append(name)
    if not ok_honest:
        return False, f"诚实空态被误判红：{d1}"
    if rej:
        return False, f"这些编数空态没被拦住：{rej}"
    return True, "诚实空态放行 / 填 0·回填日期·造快照号·缺块不清 4 种编数均判红"


def _t_presenter_keeps_disp() -> Tuple[bool, str]:
    """适配器算好的 disp 不许被 presenter 抹掉（本轮踩过的坑）。"""
    import presenter as P
    data = {"cards": [{"key": "x", "label": "X", "disp": "1318 / 4136", "unit": "",
                       "sub": "s", "value": None}],
            "market": [{"name": "N", "code": "C", "disp_last": "自定义串",
                        "disp_chg": "", "tone": "num-flat"}],
            "pipeline": [], "alerts": []}
    out = P.present_overview(data, {})
    c = (out.get("cards") or [{}])[0]
    m = (out.get("market") or [{}])[0]
    ok = c.get("disp") == "1318 / 4136" and m.get("disp_last") == "自定义串"
    return ok, ("保留适配器给的 disp" if ok
                else f"被覆盖：card.disp={c.get('disp')!r} market.disp_last={m.get('disp_last')!r}")


def _t_actions_wired() -> Tuple[bool, str]:
    """M4（R1-15）：13 个动作必须各有一条真实命令白名单 + 作业路由，不许再报未接线。

    防的失效：把 `return _not_wired(` 换个名字继续留着；动作表 13 项但其中
    几条没有 argv（点下去必失败）；命令模板里混进 shell 拼接（注入面）。
    """
    from api import adapt_actions as A
    from api import jobs as J

    bad: List[str] = []
    fns = dict(A._NOT_WIRED_FNS)
    if len(J.ACTIONS) != 13:
        bad.append(f"动作表 {len(J.ACTIONS)} 项（应 13）")
    if set(fns) != set(J.ACTIONS):
        bad.append(f"端点函数集合与动作表不一致：缺 {sorted(set(J.ACTIONS) - set(fns))}")
    # R31-17：plan() 在「业务前置未满足」时抛 ActionError（如 b/package 当前
    # 0 个包 → NO_PKG/409）。这是业务预期失败，不等于命令没接线——白名单仍在，
    # 前置一旦满足即可起作业。仅豁免已登记的业务前置 code；真红条件一律不放宽。
    # R45：新增 ALL_OFFICIAL（b/packages 里的包全部已是 official → 409）。
    # 它与 NO_PKG 是同一类「业务前置未满足」：命令白名单仍在，只是当前没有可升级
    # 对象；而且它是**带具体原因 + 具体下一步**的 409，不是泛指任何异常。
    # 这里仍逐 code 登记，不许改成「任何 ActionError 都放过」——那才会让真断线蒙混过关。
    _PRECOND_CODES = frozenset({"NO_PKG", "NO_PACKAGES", "NO_CFG", "ALL_OFFICIAL"})
    for a in J.ACTIONS:
        try:
            p = J.plan(a, {}, {})
        except J.ActionError as exc:
            if exc.code in _PRECOND_CODES:
                continue                      # 命令白名单已在，业务前置未满足，不算未接线
            bad.append(f"{a}: {exc.code} {exc.message}")
            continue
        if not p.get("argv"):
            bad.append(f"{a}: argv 为空")
        if p.get("timeout", 0) <= 0:
            bad.append(f"{a}: timeout 非正")
        joined = " ".join(p["argv"])
        if any(x in joined for x in (";", "&&", "|", "$(", "`")):
            bad.append(f"{a}: argv 含 shell 元字符")
    src = (QUANT / "ui" / "api" / "adapt_actions.py").read_text(encoding="utf-8")
    if "return _not_wired(" in src:
        bad.append("adapt_actions.py 仍有 return _not_wired(")
    S = _server()
    if not hasattr(S.Handler, "_handle_job"):
        bad.append("ui/server.py 缺 /api/job 处理器")
    if not (QUANT / "state" / "jobs" / "actions.txt").is_file():
        bad.append("state/jobs/actions.txt 不存在")
    # R31-17：n_excl 取静态独占元数据，不再调 plan()——否则 b/package 的
    # NO_PKG 会在求和处变成未捕获异常，把业务预期失败误判成接线失败。
    n_excl = sum(1 for a in J.ACTIONS if a in getattr(J, "_KH_EXCLUSIVE", ()))
    return (not bad, "；".join(bad) if bad
            else f"13/13 动作有命令白名单（跑批独占 kh {n_excl} 条；"
                 f"业务前置未满足 {sorted(_PRECOND_CODES)} 不算未接线）；"
                 f"state/jobs/actions.txt 在位；/api/job 路由已挂")


def _t_a_form_real() -> Tuple[bool, str]:
    from api import adapt_actions as A
    r = A.adapt_a_form({})
    groups = r.get("groups") or []
    if len(groups) < 2:
        return False, f"groups 只有 {len(groups)} 组"
    params = groups[1].get("fields") or []
    if len(params) < 10:
        return False, f"参数项只有 {len(params)} 个（d/config.yaml 应有 40+）"
    cut = (groups[0].get("fields") or [{}])[0].get("value")
    return True, f"切分点={cut}；参数 {len(params)} 项；source={r.get('_source')}"


def _t_e_lock_readable() -> Tuple[bool, str]:
    from api import adapt_actions as A
    r = A.post_e_lock({}, {})          # 不带 locked 字段 = 只读查询
    if not r.get("ok"):
        return False, f"锁状态读不到：{r.get('message')}"
    return True, f"全局锁={r.get('locked')}（signals_running={r.get('signals_running')}）"


def _t_runs_real() -> Tuple[bool, str]:
    """运行记录三件套必须都在：逐步骤状态 / C 组逐条 / 访问日志条数。

    防的失效：
      · `state/pipeline` 只留最新一份被 overview 读走 → 历史运行消失（用户要"每次运行"）
      · C 组只给分组计数 → C1 被触发时页面上看不出任何变化
      · 守卫退化成"锁文件存不存在"，不再读 `_access_log.jsonl` 条数
    """
    from api import adapt_runs as A
    r = A.adapt_runs({})
    runs = r.get("runs") or []
    if not runs:
        return False, f"运行记录为空：{(r.get('missing_reason') or {}).get('runs')}"
    if not all(x.get("steps") for x in runs):
        return False, "有运行记录但没有逐步骤状态（看不到跑到哪一步）"
    acc = r.get("accept")
    if not acc:
        return False, f"验收结果读不到：{(r.get('missing_reason') or {}).get('accept')}"
    ids = [x.get("id") for x in (acc.get("c_group") or [])]
    if ids != ["C1", "C2", "C3", "C4", "C5"]:
        return False, f"C 组逐条不全或乱序：{ids}"
    g = r.get("guard") or {}
    if "access_log_lines" not in g or not g.get("verdict"):
        return False, "测试集守卫没给访问日志条数与结论"
    return True, (f"运行 {len(runs)} 份（最近 {runs[0].get('as_of')}："
                  f"{runs[0].get('progress')}）；C 组 {len(ids)} 条；"
                  f"访问日志 {g.get('access_log_lines')}")


def _selftest() -> List[Tuple[str, bool, str]]:
    out: List[Tuple[str, bool, str]] = []
    for name, fn in (("API 端点零 stub（全覆盖）", _t_api_full_coverage),
                     ("总览四指标为真数据（不填空值）", _t_overview_real),
                     ("空态判据能识别编数（控制组）", _t_overview_judge_control),
                     ("presenter 不覆盖适配器给的 disp", _t_presenter_keeps_disp),
                     ("动作 13/13 真接线（作业模型 + 命令白名单）", _t_actions_wired),
                     ("a/form 读真参数表 + 真切分点", _t_a_form_real),
                     ("e/lock 能读真实锁状态", _t_e_lock_readable),
                     ("/api/runs 给运行进度 + C 组逐条 + 访问日志", _t_runs_real)):
        try:
            ok, detail = fn()
        except Exception as exc:                              # noqa: BLE001
            ok, detail = False, f"{type(exc).__name__}: {exc}"
        out.append((name, ok, detail))
    return out


if __name__ == "__main__":
    rows = _selftest()
    n = sum(1 for r in rows if r[1])
    for name, ok, detail in rows:
        print(f"{'PASS' if ok else 'FAIL'} | {name} | {detail}")
    print(f"\n{n}/{len(rows)} PASS")
    sys.exit(0 if n == len(rows) else 1)
