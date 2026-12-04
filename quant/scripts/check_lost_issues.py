#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""失联条目检测（lost issues）· 2026-11-25

为什么要这个脚本
----------------
每轮的 `issues_<NN>.json` 是**审核方当轮写出的快照**。协议允许审核方把过时条目
不再带回，但没有任何机制检查"这条到底是被合法收口了，还是被悄悄丢了"。

实测代价（2026-11-25 查）：`R1-15`（T5 看板首屏是桩数据）
    第 1–4 轮  status=open
    第 5–9 轮  status=deferred   ← 被"挂起等技术方案"
    第 10 轮起 **从 issues_*.json 里彻底消失**
    而 queue_state 里 T5 一直显示 doing，consecutive_open 里也没有它（deferred 不计熔断）

也就是说：一条 major 缺陷可以走完「open → deferred → 消失」三步，全程没有任何
告警，台账上还显示"在做"。这不是单条事故，是**没有出口检查的结构性漏洞**。

判据（三分类）
--------------
对每个历史上出现过的 issue id：
  A. 已收口   —— 某轮 recheck 判 closed，或 result 的 closed/terminal 里有它
  B. 仍活跃   —— 出现在当前轮 issues、consecutive_open、或 human_rulings 里
  C. **失联** —— 既没收口、也不活跃，最后一次见到时状态是 open/deferred/doing

只有 C 类要报，退出码 1。

用法
----
    .venv\\Scripts\\python.exe scripts/check_lost_issues.py
    .venv\\Scripts\\python.exe scripts/check_lost_issues.py --json out.json
    .venv\\Scripts\\python.exe scripts/check_lost_issues.py --write-must-carry

退出码
    0 = 无失联
    1 = 有失联（必须处理：要么补进本轮 issues，要么写进 human_rulings 说明为什么不做）
    2 = 数据不全（读不了 loop_state 或没有任何 issues_*.json）
        或数据损坏/结构不符（HR-60③，2026-12-01：坏 JSON、list 型 issues 文件等
        结构性错误一律 exit=2 并带简短说明，与「有失联=1」严格区分——此前崩溃会
        以裸 traceback 退出、退出码也是 1，等于失联判据静默失效）
"""
import argparse
import io
import json
import re
import sys
from pathlib import Path

QROOT = Path(__file__).resolve().parent.parent
SD = QROOT / "state" / "loop"

CLOSED_HINTS = {"closed", "closed_by_dev", "rejected_by_dev", "wontfix", "done"}
OPEN_HINTS = {"open", "doing", "deferred", "needs_human", "partial", "blocked"}


class DataError(Exception):
    """台账文件损坏/结构不符（HR-60③：必须 exit=2，不许与失联 exit=1 混淆）"""


def load(p, default=None):
    p = Path(p)
    if not p.exists():
        return default
    try:
        return json.load(io.open(p, encoding="utf-8-sig"))
    except Exception as e:
        raise DataError(f"{p.name} 损坏（JSON 解析失败: {type(e).__name__}: {e}）")


def ids_of(items, where=""):
    """从 id 数组提取集合。

    HR-60③：结构不符必须报错并**定位到具体字段**，不许静默回退。

    2026-12-04（r57 实测事故）：`recheck_*.json` 的 `closed` 字段写的是**计数整数**
    （recheck_56=17 / recheck_57=8），真 id 在姊妹字段 `closed_ids` 里。
    此前 `ids_of` 直接 `for it in 17` 抛 TypeError，裸 traceback 的退出码**也是 1**，
    与「真有失联条目」不可区分 —— 等于整支失联检测静默失效，而报告里「失联 0」
    照旧被采信。这与 2026-12-01 修的「recheck 扁平 list 崩掉」是同一类病（崩=绿）。
    """
    if items is None:
        return set()
    if not isinstance(items, (list, tuple)):
        raise DataError(
            f"{where or 'ids_of'}: 期望 id 数组或 null，实得 "
            f"{type(items).__name__}({items!r:.40})")
    out = set()
    for it in items:
        if isinstance(it, str):
            out.add(it.strip())
        elif isinstance(it, dict):
            v = it.get("id") or it.get("issue_id")
            if v:
                out.add(str(v).strip())
    return out


def main() -> int:
    try:
        return _main()
    except DataError as e:
        # HR-60③：数据损坏/结构不符 → exit=2，带简短说明，不许裸 traceback
        print(f"[FATAL] {e}")
        return 2


def _main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--json", dest="json_out", default=None)
    ap.add_argument("--write-must-carry", action="store_true",
                    help="把失联项写进 loop_state.must_carry（不改其它字段）")
    ap.add_argument("--state-dir", default=None,
                    help="覆盖 state/loop 目录（控制组测试用，默认按脚本位置推）")
    args = ap.parse_args()
    sd = Path(args.state_dir) if args.state_dir else SD

    state = load(sd / "loop_state.json")
    if not state:
        print("[FATAL] 读不到 loop_state.json")
        return 2

    cur_round = int(state.get("round") or 0)
    files = []
    for p in sd.glob("issues_*.json"):
        m = re.fullmatch(r"issues_(\d+)\.json", p.name)
        if m:
            files.append((int(m.group(1)), p))
    if not files:
        print("[FATAL] 没有任何 issues_<NN>.json")
        return 2
    files.sort()

    # HR-124（2026-12-04 · r57 实测）：`loop_state.round` 是「已过闸门」的轮次，可能**滞后**
    # 于已落盘的快照（r57 实例：state.round=56，而 issues_57 / result_57 已存在）。
    # 拿滞后值当「当前轮」，会让最新一轮 issues 里的活跃条目**全部**被算成失联
    # —— r57 实测报 175 条，其中绝大多数是这个假象，噪声足以淹没真失联。
    # 口径：以已落盘快照的最大编号为准，只在它比 state.round 更大时上调。
    for p in sd.glob("result_*.json"):
        m = re.fullmatch(r"result_(\d+)\.json", p.name)
        if m:
            cur_round = max(cur_round, int(m.group(1)))
    cur_round = max(cur_round, files[-1][0])

    # 1) 建立每个 id 的轨迹
    trail = {}   # id -> [(round, status)]
    for n, p in files:
        d = load(p, {}) or {}
        # HR-60③：issues 快照结构不符（list 型/无 issues 键）→ 由 main 捕获转 exit=2
        if not isinstance(d, dict) or not isinstance(d.get("issues"), list):
            raise DataError(
                f"{p.name} 结构不符（期望 dict 且含 issues 列表，实得 {type(d).__name__}）")
        for it in d.get("issues") or []:
            i = it.get("id")
            if not i:
                continue
            trail.setdefault(str(i).strip(), []).append((n, str(it.get("status") or "")))

    # 2) 已收口集合：来自所有 result / recheck
    closed = set()
    for p in list(sd.glob("result_*.json")) + list(sd.glob("recheck_*.json")):
        d = load(p, {}) or {}
        if not isinstance(d, (dict, list)):
            raise DataError(f"{p.name} 结构不符（期望 dict 或 list，实得 {type(d).__name__}）")
        # 2026-12-01 修：recheck 从 r37 起允许「扁平 list」格式（G08 与
        # make_result_mechanical 当时都跟着改了，本脚本漏改），结果整支失联检测
        # 在 d.get() 处 AttributeError 崩掉。危险点不只是崩：崩掉的退出码也是 1，
        # 与「真有失联」不可区分，等于这条判据静默失效而 M-A「失联 0」照旧被采信。
        # 这里只做格式兼容，语义不变：list 里只认 verdict ∈ CLOSED_HINTS 的条目。
        if isinstance(d, list):
            for it in d:
                if isinstance(it, dict) and str(it.get("verdict") or it.get("status") or "").lower() in CLOSED_HINTS:
                    v = it.get("id") or it.get("issue_id")
                    if v:
                        closed.add(str(v).strip())
            continue
        for key in ("closed", "terminal", "closed_by_dev"):
            val = d.get(key)
            if isinstance(val, int) and not isinstance(val, bool):
                # 兼容 recheck 的「计数 + <key>_ids」双栏位格式（r56/r57 实际写法）。
                # 只认姊妹字段；没有就报错，**不许**把计数当 0 条悄悄放过。
                alt_key = f"{key}_ids"
                alt = d.get(alt_key)
                if isinstance(alt, (list, tuple)):
                    closed |= ids_of(alt, f"{p.name}:{alt_key}")
                else:
                    raise DataError(
                        f"{p.name}: 字段 {key} 是整数 {val}（计数而非 id 数组），"
                        f"且缺少 {alt_key} 列表 → 无法确定闭环 id")
            else:
                closed |= ids_of(val, f"{p.name}:{key}")
        for key in ("items", "verdicts"):
            val = d.get(key)
            if val is None:
                continue
            if not isinstance(val, (list, tuple)):
                raise DataError(
                    f"{p.name}: 字段 {key} 期望数组，实得 "
                    f"{type(val).__name__}({val!r:.40})")
            for it in val:
                if isinstance(it, dict) and str(it.get("verdict") or "").lower() == "closed":
                    v = it.get("id") or it.get("issue_id")
                    if v:
                        closed.add(str(v).strip())

    # 3) 仍活跃集合
    active = set()
    cur_issues = load(sd / f"issues_{cur_round}.json", {}) or {}
    active |= ids_of(cur_issues.get("issues"))
    active |= set((state.get("consecutive_open") or {}).keys())
    hr = load(sd / "human_rulings.json", {}) or {}
    for r in hr.get("rulings") or []:
        for k in ("issue_ref", "q_ref"):
            v = r.get(k)
            if isinstance(v, str):
                active.add(v.strip())
            elif isinstance(v, list):
                active |= {str(x).strip() for x in v}
    for it in state.get("must_carry") or []:
        if isinstance(it, dict) and it.get("id"):
            active.add(str(it["id"]).strip())
        elif isinstance(it, str) and it.strip():
            # r43 修复（D43 发现 + 元规则35 固化 P12）：must_carry 支持 dict 与 str 两种形态。
            # 此前只认 dict，result_NN.must_carry_next 带回的字符串 id（如 MC-*）被静默
            # 忽略——账面上"失联 0"是假绿。判据语义不变，只补形态兼容。
            active.add(it.strip())

    # 4) 分类
    # v2.8.12：`supersede_map.json` 里登记过的旧号算「已收口（被接管）」，不算失联。
    # 这是「新集合上线必须登记到所有消费者」那条教训的落实——G18 认它、这里也必须认，
    # 否则账本一改，失联检测立刻报「丢了 N 条」。
    # 注意：这里**不做 try/except 兜底**。读不到就让它报错，不许悄悄当成「没有登记」。
    _sm = load(sd / "supersede_map.json", {}) or {}
    if not isinstance(_sm, dict):
        print("[FATAL] supersede_map.json 不是 dict")
        return 2
    _superseded = {k for k in _sm if not str(k).startswith("_")}

    # HR-60②（2026-12-01）：supersede_map 登记的是「同缺陷组」。组内任一成员已收口
    # （在 closed 集合、轨迹末态已收口、或 superseded_by=closed_in_*），即视为全组
    # 收口——组内其他成员不再计入失联。此前只有旧号单边被认「已收口」，接管者本尊
    # 若仍在 deferred 漂着，组内收口状态自相矛盾。
    _parent = {}

    def _find(x):
        _parent.setdefault(x, x)
        while _parent[x] != x:
            _parent[x] = _parent[_parent[x]]
            x = _parent[x]
        return x

    for _k, _v in _sm.items():
        if str(_k).startswith("_") or not isinstance(_v, dict):
            continue
        _new = str(_v.get("superseded_by") or "")
        if _new and not _new.startswith("closed_in"):
            _parent.setdefault(_k, _k)
            _parent.setdefault(_new, _new)
            _parent[_find(_k)] = _find(_new)

    def _trail_closed(i):
        seq = trail.get(i)
        return bool(seq) and seq[-1][1] in CLOSED_HINTS

    _groups = {}
    for _k in list(_parent):
        _groups.setdefault(_find(_k), set()).add(_k)
    _group_closed = set()
    for _root, _members in _groups.items():
        if any(m in closed or _trail_closed(m)
               or str((_sm.get(m) or {}).get("superseded_by") or "").startswith("closed_in")
               for m in _members):
            _group_closed |= _members

    lost, still_open, ok_closed = [], [], []
    for i, seq in sorted(trail.items()):
        last_n, last_status = seq[-1]
        if i in closed or i in _superseded or i in _group_closed:
            ok_closed.append((i, last_n, last_status))
        elif i in active:
            still_open.append((i, last_n, last_status))
        elif last_status in OPEN_HINTS:
            lost.append({
                "id": i,
                "last_seen_round": last_n,
                "last_status": last_status,
                "gap_rounds": cur_round - last_n,
                "trail": [f"r{n}:{s}" for n, s in seq],
            })
        else:
            ok_closed.append((i, last_n, last_status))

    print(f"当前轮 round={cur_round} | issues 快照 {len(files)} 份 | 历史 id {len(trail)} 个")
    print(f"  已收口 {len(ok_closed)} / 仍活跃 {len(still_open)} / **失联 {len(lost)}**")
    print("")

    if lost:
        print("失联条目（既不收口、也不在当轮 issues / consecutive_open / human_rulings 里）：")
        print(f"  {'id':8s} {'最后出现':>8s} {'当时状态':10s} {'间隔轮数':>8s}  轨迹")
        for x in sorted(lost, key=lambda z: -z["gap_rounds"]):
            print(f"  {x['id']:8s} r{x['last_seen_round']:<7d} {x['last_status']:10s} "
                  f"{x['gap_rounds']:>8d}  {' → '.join(x['trail'])}")
        print("")
        print("处理方式（二选一，不许无视）：")
        print("  ① 真有活要干 → 写进 loop_state.must_carry，下一轮 issues 必带（G17 会查）")
        print("  ② 不做了     → 写进 human_rulings.json 说明为什么不做，别让它在台账里装活着")
    else:
        print("没有失联条目。")

    out = {
        "round": cur_round,
        "generated_at": __import__("datetime").datetime.now().astimezone().isoformat(timespec="seconds"),
        "counts": {"closed": len(ok_closed), "active": len(still_open), "lost": len(lost)},
        "lost": lost,
        "active": [{"id": i, "last_seen_round": n, "last_status": s} for i, n, s in still_open],
    }
    if args.json_out:
        Path(args.json_out).write_text(json.dumps(out, ensure_ascii=False, indent=2), encoding="utf-8")
        print(f"\nJSON -> {args.json_out}")

    if args.write_must_carry and lost:
        mc = state.get("must_carry") or []
        have = {str(x.get("id")) for x in mc if isinstance(x, dict)}
        added = []
        for x in lost:
            if x["id"] in have:
                continue
            mc.append({
                "id": x["id"],
                "since_round": x["last_seen_round"],
                "last_status": x["last_status"],
                "why": f"第 {x['last_seen_round']} 轮后从 issues 消失，{x['gap_rounds']} 轮无人处理",
                "added_by": "scripts/check_lost_issues.py --write-must-carry",
            })
            added.append(x["id"])
        state["must_carry"] = mc
        (SD / "loop_state.json").write_text(
            json.dumps(state, ensure_ascii=False, indent=2), encoding="utf-8")
        print(f"\n已写入 loop_state.must_carry：新增 {len(added)} 条 {added}")

    return 1 if lost else 0


if __name__ == "__main__":
    sys.exit(main())
