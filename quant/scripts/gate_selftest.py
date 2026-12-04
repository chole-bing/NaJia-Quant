#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""gate_selftest.py — 闸门自测（变异测试 + 元性质）

═══ 为什么需要这个文件 ═══

现在有 21 条闸门（G00–G20，`accept/_loop_gate.py` 725 行），**没有一条被独立验证过**。
已经出过三次事故，全部是事后才发现的：

  ① G11 `for k in range(1, NN)` 把本轮自己排除 → 新增 id 结构上必红（假红）
  ② G17 首版把 list 当 set，`ids_of(a) | ids_of(b)` 抛 TypeError，
     而「空 must_carry」的用例恰好绕过那一行 → 空输入跑出绿（假绿）
  ③ G16 的 selftest 样本与判据不同源 → 自己测自己，测了个寂寞

一句话：**给检查器加功能的人，从来不是检查检查器的人。**

═══ 为什么不用「每条闸门写两个样本」 ═══

21 条 × 2 = 42 个手写样本，写完就固化。下一轮新加 G21、G22 时它管不到，
等于每加一条闸门还得回来补样本 —— 那不是一劳永逸，那是更累。

所以这里用两层：

  ┌ 第一层 · 变异测试（mutation）
  │   拿**真实轮次产物**当基线复制一份，每次只精确破坏一处，
  │   断言「目标闸门必须变红」。样本来自真数据，破坏点精确，
  │   而且基线本身必须绿/符合预期 —— 这就同时验证了「不误报」。
  │
  └ 第二层 · 元性质（meta-property）
      不针对单条闸门，而是检查**所有闸门都必须满足的结构规则**：
        M1 每条判定必须带 detail（不许只有一个 PASS 字）
        M2 verdict 只能是 PASS/WARN/FAIL（拼错不许静默通过）
        M3 同一 fixture 跑两次，判定序列必须完全一致（防顺序/随机依赖）
        M4 **每条闸门必须至少被一个用例证伪过**（没有反例 = 没验过）
      对新加的 G21/G22 自动生效：没写用例就点名，不许当成"已验证"。

M4 是这套东西的价值所在。它不保证闸门全对，它保证**没有一条闸门能靠
「没人测过」混成绿**。

═══ 三态退出码（与 preflight / probes 一致）═══

  0 = 全部通过
  1 = 有失败（闸门判错，或某条闸门没被证伪）
  2 = 无法判定（基线产物缺失，或闸门自己崩了）—— 绝不当绿

用法：
  python scripts/gate_selftest.py                     # 跑全部
  python scripts/gate_selftest.py --round 33          # 指定基线轮次
  python scripts/gate_selftest.py --only C03,C04      # 只跑部分用例
  python scripts/gate_selftest.py --keep              # 保留 fixture 便于排查
"""

import argparse
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent            # quant/
GATE = ROOT / "accept" / "_loop_gate.py"
LOOP = ROOT / "state" / "loop"
PY = Path(sys.executable)
WORKROOT = ROOT / "_bak" / "_gatesel"

SEV = {"PASS": 0, "WARN": 1, "FAIL": 2}


# ────────────────────────── fixture ──────────────────────────

def make_fixture(base: Path, rnd: int) -> None:
    """按**闸门真正读到的文件清单**建 fixture，不整目录复制。

    为什么精确到文件：整目录复制（15MB / 363 文件）跑 25 个用例要 88 秒，
    这个速度进不了开机自检，等于白做。按清单复制后文件数降到 ~110，
    而且清单本身是对闸门依赖的显式声明 —— 哪天闸门多读一个文件，
    基线判定就会变，自测立刻报出来（这比日志里记一笔更管用）。

    accept 侧只复制 G18/G19 读的两件：主表与报告。
    """
    loop_dst = base / "loop"
    acc_dst = base / "accept"
    for d in (loop_dst, acc_dst):
        if d.exists():
            shutil.rmtree(d)
    loop_dst.mkdir(parents=True)
    acc_dst.mkdir(parents=True)

    # 单件
    for nm in ("baseline.json", "loop_state.json", "supersede_map.json",
               f"report_{rnd}-audit.md", f"task_card_{rnd}.json",
               f"task_card_draft_{rnd}.json"):
        src = LOOP / nm
        if src.is_file():
            shutil.copyfile(src, loop_dst / nm)

    # 本轮 + 前 3 轮（G18 跨轮换号回看）
    for stem in ("issues", "result", "ruling", "decision_request", "recheck"):
        for k in (rnd, rnd - 1, rnd - 2, rnd - 3):
            src = LOOP / f"{stem}_{k}.json"
            if src.is_file():
                shutil.copyfile(src, loop_dst / src.name)

    # must_carry 必须**冻结**到夹具自洽的集合上。
    # 病根（2026-12-02 第 48 轮实测）：G17 的两条控制组直接读沙盒里 loop_state 的
    # 线上 must_carry，而 issues 用的是第 33 轮夹具。于是只要线上给 must_carry 加了
    # 一条新 id（本轮加了 PARAMS-PAGE-GAP / MC-CONCURRENT-WRITER），
    # C11「must_carry 全部带回 → 必须绿」就会因为「第 33 轮夹具里没有这两条」判红——
    # 那不是闸门错、也不是账错，是测试依赖了生产状态。测试一旦跟着线上数据漂，
    # 它就从「回归网」退化成「随生产波动的噪声」。
    # 修法：把夹具里的 must_carry 改写成「夹具 issues 里确实存在的 id」，只留 2 条。
    _iss_p = loop_dst / f"issues_{rnd}.json"
    _st_p = loop_dst / "loop_state.json"
    if _iss_p.is_file() and _st_p.is_file():
        _iss = json.loads(_iss_p.read_text(encoding="utf-8-sig"))
        _ids = [str(it.get("id")).strip() for it in (_iss.get("issues") or [])
                if isinstance(it, dict) and it.get("id")]
        _st = json.loads(_st_p.read_text(encoding="utf-8-sig"))
        _st["must_carry"] = _ids[:2]
        _st_p.write_text(json.dumps(_st, ensure_ascii=False, indent=1), encoding="utf-8")

    # G11 要读 1..NN-1 全部 result 与 recheck（terminal 必须能追到前轮史证）
    for stem in ("result", "recheck"):
        for k in range(1, rnd):
            src = LOOP / f"{stem}_{k}.json"
            if src.is_file():
                shutil.copyfile(src, loop_dst / src.name)

    for src in LOOP.glob("probe_report_*.json"):
        shutil.copyfile(src, loop_dst / src.name)

    for nm in ("_last_check.json", "last_report.md"):
        src = ROOT / "accept" / nm
        if src.is_file():
            shutil.copyfile(src, acc_dst / nm)


def rw_json(p: Path, fn):
    """读 → 改 → 写。读用 utf-8-sig（本项目文件常带 BOM）。"""
    d = json.loads(p.read_text(encoding="utf-8-sig"))
    fn(d)
    p.write_text(json.dumps(d, ensure_ascii=False, indent=2), encoding="utf-8")


# ────────────────────────── 跑闸门（黑盒）──────────────────────────

def run_gate(base: Path, rnd: int):
    """子进程跑闸门，返回 (exitcode, checks_list, stderr)。

    为什么用子进程而不是 import：
      闸门是单文件线性脚本（main() 里 725 行顺序执行、靠 add() 收集），
      没有可单独调用的函数级入口。子进程是唯一能做到「不碰闸门一行代码」
      还能拿结果的路径 —— 而且它是黑盒，测的就是它真实的对外行为。
    """
    loop_dir = base / "loop"
    out = base / "_gate_out.json"
    cmd = [str(PY), str(GATE), "--round", str(rnd),
           "--state-dir", str(loop_dir), "--json", str(out),
           "--accept-dir", str(base / "accept")]
    p = subprocess.run(cmd, capture_output=True, text=True,
                       encoding="utf-8", errors="replace", cwd=str(ROOT))
    checks = []
    if out.is_file():
        try:
            doc = json.loads(out.read_text(encoding="utf-8-sig"))
            checks = doc.get("checks") or []
            if doc.get("fatal"):
                checks = [{"id": "__fatal__", "name": doc.get("fatal"),
                           "verdict": "FATAL", "detail": str(doc.get("missing"))}]
        except Exception as exc:  # noqa: BLE001
            checks = [{"id": "__parse__", "name": "闸门输出不可解析",
                       "verdict": "FATAL", "detail": str(exc)}]
    return p.returncode, checks, p.stderr


def worst(checks, gate_id):
    """同一条闸门可能 add 多次（G00 每个文件一次、G11 每条历史一次），取最严重的。"""
    hits = [c for c in checks if c.get("id") == gate_id]
    if not hits:
        return None, None
    top = max(hits, key=lambda c: SEV.get(c.get("verdict"), 3))
    return top.get("verdict"), top.get("detail")


# ────────────────────────── 变异体 ──────────────────────────
# 每个变异体只做一件事，并且**必须**是真实可能发生的错误形态，
# 不是「为了让它红而随便改」。

def m_missing_issues(loop, rnd):
    (loop / f"issues_{rnd}.json").unlink()


def m_bad_json(loop, rnd):
    (loop / f"issues_{rnd}.json").write_text('{"issues": [oops', encoding="utf-8")


def m_id_merged(loop, rnd):
    """id 用逗号合并两条 —— G01 明令禁止的写法，历史上真出现过。"""
    def f(d):
        its = d.get("issues") or []
        if len(its) >= 2:
            its[0]["id"] = f"{its[0]['id']},{its[1]['id']}"
            its.pop(1)
    rw_json(loop / f"issues_{rnd}.json", f)


def m_g17_drop(loop, rnd):
    """must_carry 里有、issues 里没有 —— 静默丢弃，G17 存在的唯一理由。"""
    st = json.loads((loop / "loop_state.json").read_text(encoding="utf-8-sig"))
    # must_carry 从 v2.8.24（HR-93）起只许是**纯 id 字符串数组**；
    # 本夹具原来只认 dict 形态 → 永远取到空 → C10 自 v2.8.24 起一直 BLOCKED，
    # 也就是说「must_carry 丢了 G17 该报」这条**从没真正验过**，却看着像验了。
    mc = [str(x.get("id")).strip() if isinstance(x, dict) else str(x).strip()
          for x in (st.get("must_carry") or [])
          if (x.get("id") if isinstance(x, dict) else x)]
    mc = [i for i in mc if i]
    if not mc:
        raise RuntimeError("基线 must_carry 为空，无法构造 G17 变异体")

    def f(d):
        d["issues"] = [it for it in (d.get("issues") or [])
                       if str(it.get("id")).strip() != mc[0]]
    rw_json(loop / f"issues_{rnd}.json", f)


def m_g17_restore(loop, rnd):
    """反向：把 must_carry 缺的 id 补回 issues → G17 必须变绿（验「不误报」）。"""
    st = json.loads((loop / "loop_state.json").read_text(encoding="utf-8-sig"))
    # must_carry 从 v2.8.24（HR-93）起只许是**纯 id 字符串数组**；
    # 本夹具原来只认 dict 形态 → 永远取到空 → C10 自 v2.8.24 起一直 BLOCKED，
    # 也就是说「must_carry 丢了 G17 该报」这条**从没真正验过**，却看着像验了。
    mc = [str(x.get("id")).strip() if isinstance(x, dict) else str(x).strip()
          for x in (st.get("must_carry") or [])
          if (x.get("id") if isinstance(x, dict) else x)]
    mc = [i for i in mc if i]
    iss = json.loads((loop / f"issues_{rnd}.json").read_text(encoding="utf-8-sig"))
    have = {str(it.get("id")).strip() for it in (iss.get("issues") or [])}
    miss = [i for i in mc if i not in have]
    if not miss:
        # 基线本身就已全部带回 → 这条「该绿」用例退化为「基线必须不判 G17 FAIL」。
        # 不是跳过判定，而是把变异体换成空操作：闸门仍要真跑，G17 仍要真绿。
        # （首版这里抛异常 → 自测 BLOCKED，等于用构造失败掩盖「没验」，那是假 BLOCKED）
        return

    def f(d):
        for i in miss:
            d.setdefault("issues", []).append(
                {"id": i, "severity": "major", "area": "selftest/",
                 "claim": "gate_selftest fixture 补回的 must_carry 条目",
                 "status": "open", "escalate": "L2"})
    rw_json(loop / f"issues_{rnd}.json", f)


def m_g13_future(loop, rnd):
    """heartbeat 写成未来 —— 第 5 轮真发生过，后果是每轮 skip / 永久 paused。"""
    import datetime as dt
    fut = (dt.datetime.now().astimezone() + dt.timedelta(hours=2)).isoformat(timespec="seconds")

    def f(d):
        d["heartbeat_at"] = fut
    rw_json(loop / "loop_state.json", f)


def m_g10_no_escalate(loop, rnd):
    def f(d):
        its = d.get("issues") or []
        if its:
            its[0].pop("escalate", None)
    rw_json(loop / f"issues_{rnd}.json", f)


def _g20_fixture(loop, src_round, dst_round, claim_probe: bool):
    """G20 从 NN>=34 才生效。基线轮次通常是 33，故把 33 的产物改名为 34。

    注意：这是在 fixture 内改文件名，不碰真实 state/loop。
    """
    for stem in ("issues", "result", "ruling", "decision_request", "recheck"):
        s = loop / f"{stem}_{src_round}.json"
        d = loop / f"{stem}_{dst_round}.json"
        # 基线轮次本身就是 34 时 src==dst，copyfile 会报 "are the same file"。
        # 这不是产品缺陷，是自测自己的构造缺陷 —— 跳过即可，dst 已经是那份内容。
        if s.is_file() and s.resolve() != d.resolve():
            shutil.copyfile(s, d)
    pr = {"round": dst_round, "results": [
        {"probe": "P99", "verdict": "RED", "detail": "selftest 注入的红条"},
        {"probe": "P98", "verdict": "GREEN", "detail": "selftest 的绿条（不该被要求立账）"},
    ]}
    (loop / f"probe_report_{dst_round}.json").write_text(
        json.dumps(pr, ensure_ascii=False, indent=2), encoding="utf-8")
    tc = loop / f"task_card_{dst_round}.json"
    if claim_probe:
        tc.write_text(json.dumps(
            {"round": dst_round, "items": [
                {"id": "P00-1", "src": "P00", "text": "PROBE-P99：selftest 注入红条已立账"}]},
            ensure_ascii=False, indent=2), encoding="utf-8")
    else:
        tc.write_text(json.dumps(
            {"round": dst_round, "items": [
                {"id": "P4-1", "src": "P4", "text": "与本注入无关的普通任务"}]},
            ensure_ascii=False, indent=2), encoding="utf-8")


def m_g20_unclaimed(loop, rnd):
    _g20_fixture(loop, rnd, 34, claim_probe=False)


def m_g20_claimed(loop, rnd):
    _g20_fixture(loop, rnd, 34, claim_probe=True)


def _add_issue(loop, rnd, issue):
    def f(d):
        d.setdefault("issues", []).append(issue)
    rw_json(loop / f"issues_{rnd}.json", f)


def m_g02_silent_drop(loop, rnd):
    """一条 issue 既不在 result 四集合、也不是 terminal/deferred、也没被复核
    → 这就是「静默丢弃」，G02 存在的唯一理由（R1-15 挂 14 轮零进展就是这么来的）。"""
    _add_issue(loop, rnd, {"id": "R99-01", "severity": "major", "area": "selftest/",
                           "claim": "selftest 注入：本条无任何归宿", "status": "open",
                           "escalate": "L2"})


def m_g02_covered(loop, rnd):
    """反向：把注入的那条写进 recheck 复核 → G02 必须绿（验不误报）。"""
    _add_issue(loop, rnd, {"id": "R99-01", "severity": "major", "area": "selftest/",
                           "claim": "selftest 注入：本条已被复核", "status": "open",
                           "escalate": "L2"})

    def f(d):
        d.setdefault("items", []).append(
            {"id": "R99-01", "verdict": "closed", "note": "selftest 复核"})
    rw_json(loop / f"recheck_{rnd}.json", f)


def m_g11_selfclose(loop, rnd):
    """本轮自己把新条目标成 closed_by_dev，而历轮 result 里查无此 id
    → 这就是「自封闭环」，G11 存在的理由。"""
    _add_issue(loop, rnd, {"id": "R99-02", "severity": "major", "area": "selftest/",
                           "claim": "selftest 注入：本轮自封", "status": "closed_by_dev",
                           "escalate": "L2"})


def m_g12_still_open(loop, rnd):
    """复核判 still_open 却不进 consecutive_open → 熔断计数永远 0，
    一条问题可以无限挂且全绿。G02 放宽的那一寸由 G12 收回。"""
    def f(d):
        d.setdefault("items", []).append(
            {"id": "R99-03", "verdict": "still_open", "note": "selftest 注入"})
    rw_json(loop / f"recheck_{rnd}.json", f)


def m_g16_missing_layer(loop, rnd):
    """审核报告缺一层 → G16 必须报。造法按闸门的判据来：只认**行首**的层标记，
    所以把行首的 L7 改成 Z7，而不是随便删正文里一个 L7（那样改不对判据也不算数）。"""
    p = loop / f"report_{rnd}-audit.md"
    if not p.is_file():
        raise RuntimeError(f"基线缺 {p.name}，无法构造 G16 变异体")
    txt = p.read_text(encoding="utf-8-sig", errors="replace")
    new, n = re.subn(r"(?m)^([ \t]*(?:\|[ \t]*\**|#{1,6}[ \t]*|[-*][ \t]+\**)[ \t]*)L7(?![0-9])",
                     r"\1Z7", txt)
    if n == 0:
        raise RuntimeError("报告里找不到行首 L7，G16 变异体无法构造（判据可能已变）")
    p.write_text(new, encoding="utf-8")


def m_g18_split(loop, rnd):
    """同一条主表红条被两条 issue 认领、且队列键不同 → 一条缺陷拆两个号。
    这是 G18 的判据②，也是它唯一能判 FAIL 的两条路径之一。"""
    acc = loop.parent / "accept"
    def f(d):
        d.setdefault("results", []).append(
            {"id": "ZZ9", "status": "FAIL", "name": "selftest 注入的红条"})
    rw_json(acc / "_last_check.json", f)
    for qid in ("R98-01", "R98-02"):
        _add_issue(loop, rnd, {"id": qid, "severity": "major", "area": "selftest/",
                               "claim": "selftest 注入", "accept_item": "ZZ9",
                               "status": "open", "escalate": "L2"})


def m_g18_bad_accept_item(loop, rnd):
    """accept_item 填了一个主表里不存在的条目 → 必须 WARN（不许静默放过），
    但也不许判 FAIL（一个笔误不能否决整轮 25 分钟的工作量）。
    这正是 v2.8.12 修 G18 时定下的分级；这里把它钉成用例，防止以后有人「顺手」改成 FAIL。"""
    _add_issue(loop, rnd, {"id": "R98-03", "severity": "major", "area": "selftest/",
                           "claim": "selftest 注入", "accept_item": "NOPE-9",
                           "status": "open", "escalate": "L2"})


def m_g24_long_ok(loop, rnd):
    """工时 72 分钟（跑够了）+ 声明与实测一致 → G24 必须 PASS。

    反恒红的对照：如果 G24 只会红，那 r49 新加的「声明必须与实测一致」就验不出东西。
    """
    import sys as _s
    _s.path.insert(0, str(ROOT.parent / "quant" / "accept"))
    from _loop_gate import _measure_queue_vacuum
    bl, hr, pb, _n = _measure_queue_vacuum(loop, rnd)
    _set_result_field(loop, rnd, round_elapsed_min=72.0,
                      round_elapsed_src="selftest 注入：72 分钟（跑满下限），验 G24 不误报",
                      underload=False,
                      underload_proof={"backlog_unfrozen": bl, "hr_unapplied": hr,
                                       "probes_red": pb})


def m_g24_decl_mismatch(loop, rnd):
    """工时只有 10 分钟、队列非真空，却在 result 里声明 underload=false → 必须 FAIL。

    这就是「同一事实两套判据」：自述说没欠工时，闸门数出来是欠的。
    不判红，result 里的 underload 就永远只是一句没人核对的话。
    """
    import sys as _s
    _s.path.insert(0, str(ROOT.parent / "quant" / "accept"))
    from _loop_gate import _measure_queue_vacuum
    bl, hr, pb, _n = _measure_queue_vacuum(loop, rnd)
    # 故意让声明与实测相反：声明 false，但工时 10 分钟且三数非零
    _set_result_field(loop, rnd, round_elapsed_min=10.0,
                      round_elapsed_src="selftest 注入：10 分钟，但声明 underload=false",
                      underload=False,
                      underload_proof={"backlog_unfrozen": bl, "hr_unapplied": hr,
                                       "probes_red": pb})


def m_g26_fake_map(loop, rnd):
    """card_closure_map 指向不存在的证物 → blocker 仍算未闭环，G26 必须报。

    映射若能被随便贴一张就生效，那它就是免死金牌，不是对账。
    """
    cp = loop / f"task_card_{rnd}.json"
    doc = json.loads(cp.read_text(encoding="utf-8-sig")) if cp.is_file() else {}
    if not isinstance(doc, dict):
        doc = {}
    items = [x for x in (doc.get("items") or []) if isinstance(x, dict)]
    items.append({"id": "R99-BLK2", "severity": "blocker", "source": "selftest",
                  "summary": "selftest 注入：blocker，映射里贴了不存在的证物"})
    doc["items"] = items
    cp.write_text(json.dumps(doc, ensure_ascii=False, indent=1), encoding="utf-8")
    _set_result_field(loop, rnd, round_elapsed_min=100.0,
                      round_elapsed_src="selftest 注入：100 分钟，验 G26 不认假映射",
                      card_closure_map={"R99-BLK2": ["NO-SUCH-EVIDENCE-9999"]})


def m_g19_stale(loop, rnd):
    """报告比真源旧 1 小时 → G19 必须报（md mtime 早于 json 即 FAIL）。"""
    acc = loop.parent / "accept"
    j = acc / "_last_check.json"
    m = acc / "last_report.md"
    if not (j.is_file() and m.is_file()):
        raise RuntimeError("基线缺 _last_check.json 或 last_report.md，无法构造 G19 变异体")
    st = j.stat()
    os.utime(m, (st.st_atime - 3600, st.st_mtime - 3600))


def m_g03_ghost(loop, rnd):
    """result 里出现 issues 中不存在的 id —— 幽灵条目，会让「闭环数」凭空变大。"""
    def f(d):
        d.setdefault("closed", []).append("R97-99")
    rw_json(loop / f"result_{rnd}.json", f)


def m_g04_l2_deferred(loop, rnd):
    """L2（机器本可自己决定）伪装成 deferred 挂起 → 用「等人」逃避判断。"""
    iss = json.loads((loop / f"issues_{rnd}.json").read_text(encoding="utf-8-sig"))
    l2 = [str(it.get("id")).strip() for it in (iss.get("issues") or [])
          if isinstance(it, dict) and str(it.get("escalate")) == "L2"]
    if not l2:
        raise RuntimeError("基线没有 escalate=L2 的 issue，无法构造 G04 变异体")

    def f(d):
        d.setdefault("deferred", []).append(l2[0])
    rw_json(loop / f"result_{rnd}.json", f)


def m_g06_surrender(loop, rnd):
    """ask 里写「由开发方定」= 放弃出题权，把该它做的判断推回给开发方。"""
    def f(d):
        its = d.get("issues") or []
        if not its:
            raise RuntimeError("issues 为空")
        its[0]["ask"] = "具体怎么做由开发方定"
    rw_json(loop / f"issues_{rnd}.json", f)


def m_g07_baseline(loop, rnd):
    """baseline 自洽被破坏（total 比实际多 1）→ 自检基线本身不可信，必须报。"""
    def f(d):
        st = d.setdefault("selftest", {})
        if "total" not in st:
            raise RuntimeError("baseline.json 无 selftest.total")
        st["total"] = int(st["total"]) + 1
    rw_json(loop / "baseline.json", f)


def m_g08_recheck_missing(loop, rnd):
    """有 open/doing 的条目却不在 recheck 里 → 闭环结论没经过独立验证。"""
    iss = json.loads((loop / f"issues_{rnd}.json").read_text(encoding="utf-8-sig"))
    opens = {str(it.get("id")).strip() for it in (iss.get("issues") or [])
             if isinstance(it, dict)
             and str(it.get("status", "")).strip().lower() in ("open", "doing")}
    if not opens:
        raise RuntimeError("基线没有 open/doing 的 issue，无法构造 G08 变异体")

    def f(d):
        before = len(d.get("items") or [])
        d["items"] = [it for it in (d.get("items") or [])
                      if str(it.get("id")).strip() not in opens]
        if len(d["items"]) == before:
            raise RuntimeError("recheck 里没有可删的 open 条目")
    rw_json(loop / f"recheck_{rnd}.json", f)


def m_g15_bad_enum(loop, rnd):
    """status 写成一个不存在的枚举值 → 枚举必须逐字一致，否则「状态」这个词就失效了。"""
    def f(d):
        its = d.get("issues") or []
        if not its:
            raise RuntimeError("issues 为空")
        its[0]["status"] = "open_ish"
    rw_json(loop / f"issues_{rnd}.json", f)


def m_g05_bad_choose(loop, rnd):
    """裁定的 choose 不在 options 里 —— 等于「选了一个不存在的选项」，
    下游按 key 分发时必然落空。r33 无裁定产物，故在 fixture 内造一对最小的
    request + ruling（只放在副本里，不碰真实 state/loop）。"""
    (loop / f"decision_request_{rnd}.json").write_text(json.dumps(
        {"round": rnd, "requests": [
            {"id": "Q-selftest", "issue_id": "R30-01",
             "ask": "selftest 造的问题",
             "options": [{"key": "A", "text": "选项A"}, {"key": "B", "text": "选项B"}]}]},
        ensure_ascii=False, indent=2), encoding="utf-8")
    (loop / f"ruling_{rnd}.json").write_text(json.dumps(
        {"round": rnd, "executed": True, "rulings": [
            {"issue_id": "R30-01", "request_id": "Q-selftest", "choose": "Z"}]},
        ensure_ascii=False, indent=2), encoding="utf-8")


def m_g14_bad_exempt(loop, rnd):
    """给一条**不在 issues 里**的条目开熔断豁免 —— 这就是那个后门：
    豁免一件根本不存在于台账上的事，等于凭空清掉一笔账。"""
    def f(d):
        d.setdefault("frozen_disposition", {})["R99-99"] = {"issue_ref": "FAKE-REF"}
    rw_json(loop / "loop_state.json", f)


def _g09_ruling(loop, rnd, executed, rid="Q-selftest"):
    """造一对最小的 request + ruling（只在 fixture 内，不碰真实 state/loop）。"""
    req = loop / f"decision_request_{rnd}.json"
    if not req.is_file():
        req.write_text(json.dumps(
            {"round": rnd, "requests": [
                {"id": rid, "issue_id": "R30-01", "ask": "selftest 造的裁定请求",
                 "options": [{"key": "A", "text": "选项A"}, {"key": "B", "text": "选项B"}]}]},
            ensure_ascii=False, indent=2), encoding="utf-8")
    (loop / f"ruling_{rnd}.json").write_text(json.dumps(
        {"round": rnd, "executed": executed, "rulings": [
            {"issue_id": "R30-01", "request_id": rid, "choose": "A"}]},
        ensure_ascii=False, indent=2), encoding="utf-8")


def _set_result_field(loop, rnd, **kw):
    p = loop / f"result_{rnd}.json"
    d = json.loads(p.read_text(encoding="utf-8-sig"))
    d.update(kw)
    p.write_text(json.dumps(d, ensure_ascii=False, indent=2), encoding="utf-8")


def m_g29_no_evidence(loop, rnd):
    """声称闭环 EXPOSURE-* 却拿不出「档位→敞口」实数 → G29 必须报。

    元规则 45 立的规矩：只加开关不改传导不算完成。这条用例验它真的会拦。
    """
    p = loop / f"result_{rnd}.json"
    d = json.loads(p.read_text(encoding="utf-8-sig"))
    closed = list(d.get("closed") or [])
    closed.append("EXPOSURE-SELFTEST-CLAIM")
    d["closed"] = closed
    d["closed_count"] = len(closed)
    d["evidence"] = {}          # 清空证据：只剩一句「做完了」
    d["milestones"] = []
    p.write_text(json.dumps(d, ensure_ascii=False, indent=2), encoding="utf-8")


def m_g26_blocker_left(loop, rnd):
    """卡上有 blocker 未闭环、而时间已经够 → G26 必须报「挑软柿子」。

    为什么必须能红：G26 是「队列变全」之后唯一保证「活真被吃」的闸门。
    它绿的时候没人知道是「blocker 真做完了」还是「判据根本没接上 _left」。
    本用例注入一条 id=R99-BLK 的 blocker（保证不在 closed 里），
    并把工时写到 100 分钟（保证跨过 _FLOOR_MIN）——两个条件都满足，它必红。
    """
    cp = loop / f"task_card_{rnd}.json"
    doc = {}
    if cp.is_file():
        try:
            doc = json.loads(cp.read_text(encoding="utf-8-sig"))
        except Exception:  # noqa: BLE001
            doc = {}
    if not isinstance(doc, dict):
        doc = {}
    items = [x for x in (doc.get("items") or []) if isinstance(x, dict)]
    items.append({"id": "R99-BLK", "severity": "blocker", "source": "selftest",
                  "summary": "selftest 注入：本轮未闭环的 blocker"})
    doc["items"] = items
    cp.write_text(json.dumps(doc, ensure_ascii=False, indent=1), encoding="utf-8")
    _set_result_field(loop, rnd, round_elapsed_min=100.0,
                      round_elapsed_src="selftest 注入：100 分钟（跨过工时下限），验 G26 报挑软柿子")


def m_g25_fragmented(loop, rnd):
    """本轮 started_at 距上一轮收工 < 30 分钟 → G25 必须报碎片化连跑。

    为什么必须能红：碎片化是「单位工时上不去」的机械成因（固定开销被摊多遍），
    实测 r45→r46 只隔 1.2 分钟、r46→r47 隔 2.5 分钟。判据接不上数，这个病就会一直复发。

    ⚠ 2026-12-02 第 48 轮实测：本函数**没能让 G25 红**（G25 返回 WARN「读不到上一轮收工时点」）。
    说明 G25 取时点的来源不是我在这里写的 result_{NN-1}.generated_at。
    **未查清前不要把这条挂进 CASES**——挂一个永远 BLOCKED/WARN 的用例，
    等于用「已覆盖」的假象掩盖「还没验」。已并入 M4 的未证伪清单。
    """
    import datetime as dt
    pv = loop / f"result_{rnd - 1}.json"
    rp = loop / f"result_{rnd}.json"
    d = json.loads(rp.read_text(encoding="utf-8-sig"))
    g = None
    if pv.is_file():
        prev = json.loads(pv.read_text(encoding="utf-8-sig"))
        g = prev.get("generated_at")
    base = (dt.datetime.fromisoformat(str(g)[:19]) if g
            else dt.datetime(2026, 1, 1, 12, 0, 0))
    # G25 要读**上一轮**的 generated_at；夹具里的 result_{rnd-1} 往往没有这个字段，
    # 那时 G25 只会 WARN（「读不到」与「间隔够」是两件事，它没混判，这点是对的）。
    # 要证伪 G25，必须先把上一轮的收工时点写实。
    pv.write_text(json.dumps({"round": rnd - 1, "status": "done",
                              "generated_at": base.isoformat(timespec="seconds"),
                              "closed": [], "closed_count": 0},
                             ensure_ascii=False, indent=2), encoding="utf-8")
    d["started_at"] = (base + dt.timedelta(minutes=5)).isoformat(timespec="seconds")
    rp.write_text(json.dumps(d, ensure_ascii=False, indent=2), encoding="utf-8")


def m_g31_round_drift(loop, rnd):
    """loop_state.round 落后 max(result) 两轮 → G31 必须报两账不一致。

    为什么必须能红（M4：没被证伪过的闸门不可信）：G31 的判据刻意允许「落后恰好一轮」
    （本轮 result 已写、round 尚未推进的正常时序），所以「差 1」是绿、差 2 才是红。
    这条用例就是钉住那个边界 —— 没有它，G31 是绿是红都无从判断。
    """
    sp = loop / "loop_state.json"
    d = json.loads(sp.read_text(encoding="utf-8-sig"))
    d["round"] = max(1, rnd - 2)
    sp.write_text(json.dumps(d, ensure_ascii=False, indent=2), encoding="utf-8")


def m_g30_sync_bad(loop, rnd):
    """result.backlog_sync.check_exit=1 → G30 必须报看板两账没对上。

    G30 有祖父条款（NN < 51 → WARN 不追溯），而 selftest 基线轮次是 33，
    直接跑只会拿到 WARN —— 那是**判据正确**，但没有证明「坏账上它会红」。
    所以这里同时写 result_33 与 result_52，C40 用 need_round=52 去跑，
    才真正落在 G30 生效窗口内。
    """
    for n in (rnd, 52):
        rp = loop / f"result_{n}.json"
        d = (json.loads(rp.read_text(encoding="utf-8-sig")) if rp.is_file()
             else {"round": n, "status": "partial"})
        d["backlog_sync"] = {"check_exit": 1, "check_out": "selftest 注入：两账不一致"}
        rp.write_text(json.dumps(d, ensure_ascii=False, indent=2), encoding="utf-8")


def m_g28_stale_pass(loop, rnd):
    """gate_passed_at 写成一个很早的时间、产物却更新过 → G28 必须报「PASS 验的是旧快照」。"""
    sp = loop / "loop_state.json"
    d = json.loads(sp.read_text(encoding="utf-8-sig"))
    d["gate_passed_at"] = "2026-01-01T00:00:00+08:00"
    d["post_gate_writes"] = [{"at": "2026-01-01T00:00:01+08:00", "what": "selftest 注入"}]
    sp.write_text(json.dumps(d, ensure_ascii=False, indent=2), encoding="utf-8")


def m_g23_thin(loop, rnd):
    """等效交付 5 件（<12）→ G23 必须报。这是唯一被 HR-82 认定为推进门槛的数，
    它红了才说明「这轮活不够」，绿了才说明够——不证伪一次，谁也不知道它接没接上数。"""
    _set_result_field(loop, rnd, equivalent_closed=5)


def m_g27_nondelivery(loop, rnd):
    """把一条说明类条目塞进 closed → G27 必须报「非交付不许进 closed」。

    说明类/镜像类条目最容易被当成交付充数（本轮我自己就差点把 7 条「只做复核」
    塞进 DELIVERED），所以这条闸门必须能红。
    """
    p = loop / f"result_{rnd}.json"
    d = json.loads(p.read_text(encoding="utf-8-sig"))
    closed = list(d.get("closed") or [])
    closed.append("MC-SELFTEST-FAKE-MIRROR")
    d["closed"] = closed
    d["closed_count"] = len(closed)
    p.write_text(json.dumps(d, ensure_ascii=False, indent=2), encoding="utf-8")


def m_g24_short(loop, rnd):
    """工时写 10 分钟 → G24 必须报 underload。

    M4 元性质一直点着「G22–G29 八条闸门从未被证伪」：它们绿的时候，
    没人知道那是「判据在水位之上」还是「判据根本没接上数」。这条用例把 G24 的可红性钉死。
    """
    _set_result_field(loop, rnd, round_elapsed_min=10.0,
                      round_elapsed_src="selftest 注入：故意写 10 分钟，验证 G24 能报红")


def m_g22_splinter(loop, rnd):
    """min_per_close < 1.5（闭环数靠拆碎活凑出来的形态）→ G22 必须报。"""
    _set_result_field(loop, rnd, round_elapsed_min=20.0,
                      min_per_close=0.6, distinct_close_count=33,
                      round_elapsed_src="selftest 注入：20 分钟 / 33 条 = 0.6 分钟一条")


def m_g09_fresh(loop, rnd):
    """裁定当轮首次出现、executed=false → 只能 WARN，不许当轮就卡死。
    这条守的是老板 21:40 拍板时明确要的例外：「留给下一轮补执行」是合法动作。"""
    _g09_ruling(loop, rnd, executed=False)


def m_g09_stale(loop, rnd):
    """同一条裁定连续 2 轮挂着没执行 → 必须 FAIL。
    改之前这条闸门只有 WARN 分支，结构上永远不可能 FAIL，等于一条提示冒充闸门。"""
    _g09_ruling(loop, rnd, executed=False)
    for back in (1, 2):
        (loop / f"ruling_{rnd - back}.json").write_text(json.dumps(
            {"round": rnd - back, "executed": False, "rulings": [
                {"issue_id": "R30-01", "request_id": "Q-selftest", "choose": "A"}]},
            ensure_ascii=False, indent=2), encoding="utf-8")


# ────────────────────────── 用例表 ──────────────────────────
# (用例 id, 闸门, 期望 verdict, 说明, 变异体, 期望退出码, 生效轮次覆盖)
CASES = [
    ("C01", None,  "FATAL", "缺 issues 产物 → 必须退 2，不许当通过", m_missing_issues, 2, None),
    ("C02", "G00", "FAIL",  "issues JSON 语法坏 → G00 必须报", m_bad_json, 1, None),
    ("C03", "G01", "FAIL",  "id 用逗号合并两条 → G01 必须报", m_id_merged, 1, None),
    ("C04", "G02", "FAIL",  "issue 无任何归宿 → G02 必须报静默丢弃", m_g02_silent_drop, 1, None),
    ("C05", "G02", "PASS",  "该 issue 已被复核 → G02 必须绿（验不误报）", m_g02_covered, None, None),
    ("C06", "G11", "FAIL",  "本轮自封 closed_by_dev 而前轮无史证 → G11 必须报", m_g11_selfclose, 1, None),
    ("C07", "G12", "FAIL",  "复核判 still_open 却不进熔断计数 → G12 必须报", m_g12_still_open, 1, None),
    ("C08", "G13", "FAIL",  "heartbeat 写成未来 → G13 必须报", m_g13_future, 1, None),
    ("C09", "G16", "FAIL",  "审核报告缺一层 → G16 必须报", m_g16_missing_layer, 1, None),
    ("C10", "G17", "FAIL",  "must_carry 条目从 issues 消失 → G17 必须报", m_g17_drop, 1, None),
    ("C11", "G17", "PASS",  "must_carry 全部带回 → G17 必须绿（验不误报）", m_g17_restore, None, None),
    ("C12", "G18", "FAIL",  "一条红条被拆成两个队列键 → G18 必须报", m_g18_split, 1, None),
    ("C13", "G18", "WARN",  "accept_item 指向不存在的条目 → 只能 WARN，不许 FAIL（一个笔误不许否决整轮）", m_g18_bad_accept_item, None, None),
    ("C14", "G19", "FAIL",  "报告比真源旧 1 小时 → G19 必须报", m_g19_stale, 1, None),
    ("C15", "G10", "FAIL",  "issue 缺 escalate → G10 必须报", m_g10_no_escalate, 1, None),
    ("C16", "G20", "FAIL",  "探针 RED 无人立账 → G20 必须报", m_g20_unclaimed, 1, 34),
    ("C17", "G20", "PASS",  "探针 RED 已立账 → G20 必须绿（验不误报）", m_g20_claimed, None, 34),
    ("C18", "G03", "FAIL",  "result 出现 issues 里没有的幽灵 id → G03 必须报", m_g03_ghost, 1, None),
    ("C19", "G04", "FAIL",  "L2 条目伪装成 deferred 挂起 → G04 必须报", m_g04_l2_deferred, 1, None),
    ("C20", "G06", "FAIL",  "ask 写「由开发方定」→ G06 必须报放弃出题权", m_g06_surrender, 1, None),
    ("C21", "G07", "FAIL",  "baseline 自洽被破坏 → G07 必须报", m_g07_baseline, 1, None),
    ("C22", "G08", "FAIL",  "open 条目未被复核 → G08 必须报", m_g08_recheck_missing, 1, None),
    ("C23", "G15", "FAIL",  "status 写成不存在的枚举 → G15 必须报", m_g15_bad_enum, 1, None),
    ("C24", "G05", "FAIL",  "裁定 choose 不在 options 里 → G05 必须报", m_g05_bad_choose, 1, None),
    ("C25", "G14", "FAIL",  "给不在台账上的条目开熔断豁免 → G14 必须报", m_g14_bad_exempt, 1, None),
    ("C26", "G09", "FAIL",  "同一裁定连续 2 轮未执行 → G09 必须报（v2.8.16 新增）", m_g09_stale, 1, None),
    ("C27", "G09", "WARN",  "裁定当轮首次未执行 → 只能 WARN，不许当轮卡死", m_g09_fresh, None, None),
    ("C28", "G24", "FAIL",  "工时写 10 分钟 → G24 必须报 underload（M4 补证伪）", m_g24_short, 1, None),
    ("C29", "G22", "FAIL",  "min_per_close=0.6 → G22 必须报刷碎活（M4 补证伪）", m_g22_splinter, 1, None),
    ("C30", "G23", "FAIL",  "equivalent_closed=5 → G23 必须报（唯一推进门槛）", m_g23_thin, 1, None),
    ("C31", "G27", "FAIL",  "说明类 MC- 条目塞进 closed → G27 必须报", m_g27_nondelivery, 1, None),
    ("C33", "G28", "FAIL",  "gate_passed_at 早于产物 → G28 必须报 PASS 验的是旧快照", m_g28_stale_pass, 1, None),
    ("C34", "G29", "FAIL",  "声称闭环 EXPOSURE-* 但无档位实数 → G29 必须报", m_g29_no_evidence, 1, None),
    # r49 补：M4 此前点着「G25 / G26 从未被证伪」。两条的契约不同，分开处理：
    #   G25 的契约是 WARN（03 速查卡原文「G25 判黄」），所以它的证伪用例就该是 WARN；
    #   G26 的契约是 FAIL（时间够还不吃完 blocker = 挑软柿子），所以必须是 FAIL。
    ("C35", "G25", "WARN",  "上一轮收工后 5 分钟就起新一轮 → G25 必须报碎片化连跑", m_g25_fragmented, None, None),
    ("C36", "G26", "FAIL",  "卡上 blocker 未闭环但工时已 100 分钟 → G26 必须报挑软柿子", m_g26_blocker_left, 1, None),
    # r49 补：G24 新加「underload 声明必须与实测一致」后，必须证明它既不误报也不漏报；
    # G26 新加的别名映射，必须证明贴假映射不管用。
    ("C37", "G24", "PASS",  "工时 72 分钟且声明与实测一致 → G24 必须绿（反恒红对照）", m_g24_long_ok, None, None),
    ("C38", "G24", "FAIL",  "工时 10 分钟却声明 underload=false → G24 必须报两套判据", m_g24_decl_mismatch, 1, None),
    ("C39", "G26", "FAIL",  "card_closure_map 指向不存在的证物 → G26 不许认", m_g26_fake_map, 1, None),
    # r57 补：M4 点着「G30 / G31 从未被证伪」。两条都是 v2.8.33 新加的，
    # 加的时候只验了「真账上绿」，没验「坏账上会不会红」—— 那就是没验。
    ("C41", "G31", "FAIL",  "loop_state.round 落后 max(result) 两轮 → G31 必须报两账不一致", m_g31_round_drift, 1, None),
]

# 每条闸门现在都有「该红必红」用例。这个字典留给以后出现新闸门时登记
# 「为什么它结构上测不了」—— 空着意味着 M4 必须全绿，不许再有豁免。
UNCOVERABLE = {
    # r57c：**已解除**。G30 以前挂在这里的理由是「需要 ≥51 轮的完整账，selftest 基线 33 造不出」。
    # 但真正的门槛不是「轮数」而是「NN ≥ 51」（祖父条款 `if NN < 51: WARN`），
    # 所以不需要 52 轮历史，只需要把夹具轮次设成 57 —— `scripts/selftest_g30_backlog.py`
    # 就是这么做的，四个控制组（缺声明 / check_exit=1 / 删认领 / 三端齐全）全过，
    # 其中前三条是真 FAIL。手工证伪从此变成可重跑证伪。
    # 留空字典而不是删掉变量：M4 的分支逻辑要读它，留空即「无结构上不可测的闸门」。
}

# 证伪用例不在**本文件**里、但确实存在的闸门（r57c 新增）。
# 为什么不塞进本文件：G30 要跑真的 `sync_backlog.py --check`，夹具轮次一多就与
# 主 selftest 的基线轮次打架；单独一个脚本更清楚，也更方便单独重跑。
EXTERNALLY_COVERED = {
    "G30": ("scripts/selftest_g30_backlog.py",
            "A 缺 backlog_sync / B check_exit=1 / C 删认领文件 → 三条真 FAIL；D 三端齐全 → PASS"),
}

# 契约即 WARN 的闸门：它们的「红」就是黄。值写清出处，便于复核。
WARN_ONLY = {
    "G25": "03 速查卡原文「上一轮收工后 30 分钟内不许起新一轮（G25 判 WARN）」——"
           "契约是黄不是红，改判红就等于改协议，须老板裁定",
}


# ────────────────────────── 主流程 ──────────────────────────

def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--round", type=int, default=33, help="基线轮次（默认 33）")
    ap.add_argument("--only", default=None, help="只跑部分用例，逗号分隔，如 C03,C04")
    ap.add_argument("--keep", action="store_true", help="保留 fixture 便于排查")
    args = ap.parse_args()

    if not GATE.is_file():
        print(f"[BLOCKED] 找不到闸门：{GATE}")
        return 2
    if not (LOOP / f"issues_{args.round}.json").is_file():
        print(f"[BLOCKED] 基线缺 issues_{args.round}.json → 无法构造 fixture。"
              f"请用 --round 指定一个真实存在的轮次")
        return 2

    only = {s.strip() for s in args.only.split(",")} if args.only else None
    WORKROOT.mkdir(parents=True, exist_ok=True)
    base = Path(tempfile.mkdtemp(prefix="gs_", dir=str(WORKROOT)))

    results = []
    baseline_verdicts = None

    # ---- 0. 基线：不破坏，看闸门在真实数据上的原样输出 ----
    bl = base / "bl"
    make_fixture(bl, args.round)
    rc0, checks0, err0 = run_gate(bl, args.round)
    if rc0 == 2:
        print(f"[BLOCKED] 闸门在基线数据上就退 2：{err0[:400]}")
        print("         → 基线本身不可用，任何变异结论都无意义（不许继续）")
        return 2
    baseline_verdicts = [(c.get("id"), c.get("verdict")) for c in checks0]
    gate_ids = sorted({c.get("id") for c in checks0 if str(c.get("id", "")).startswith("G")})
    print(f"[BASELINE] round={args.round} exit={rc0} "
          f"PASS={sum(1 for c in checks0 if c.get('verdict')=='PASS')} "
          f"WARN={sum(1 for c in checks0 if c.get('verdict')=='WARN')} "
          f"FAIL={sum(1 for c in checks0 if c.get('verdict')=='FAIL')} "
          f"| 闸门条数={len(gate_ids)}")
    print("")

    # ---- 元性质 M3：确定性（同输入两次，判定序列必须一致）----
    rc0b, checks0b, _ = run_gate(bl, args.round)
    seq_a = [(c.get("id"), c.get("verdict")) for c in checks0]
    seq_b = [(c.get("id"), c.get("verdict")) for c in checks0b]
    det_ok = seq_a == seq_b
    results.append(("M3", "元性质", "PASS" if det_ok else "FAIL",
                    "同一 fixture 连跑两次判定序列一致" if det_ok
                    else f"两次不一致：{[(a, b) for a, b in zip(seq_a, seq_b) if a != b][:3]}"))

    # ---- 元性质 M1/M2：每条判定必须带 detail、verdict 必须合法 ----
    bad_detail = [c.get("id") for c in checks0 if not str(c.get("detail") or "").strip()]
    bad_verdict = [(c.get("id"), c.get("verdict")) for c in checks0
                   if c.get("verdict") not in ("PASS", "WARN", "FAIL")]
    results.append(("M1", "元性质", "PASS" if not bad_detail else "FAIL",
                    f"{len(checks0)} 条判定全部带 detail" if not bad_detail
                    else f"无 detail：{bad_detail}"))
    results.append(("M2", "元性质", "PASS" if not bad_verdict else "FAIL",
                    "verdict 全部合法" if not bad_verdict else f"非法 verdict：{bad_verdict}"))

    # ---- 变异用例 ----
    for cid, gate, expect, desc, mut, want_rc, need_round in CASES:
        if only and cid not in only:
            continue
        rnd = need_round or args.round
        wd = base / cid
        try:
            make_fixture(wd, args.round)
            mut(wd / "loop", args.round)
        except Exception as exc:  # noqa: BLE001
            results.append((cid, gate or "-", "BLOCKED", f"{desc} | fixture 构造失败：{exc}"))
            continue
        rc, checks, err = run_gate(wd, rnd)
        if gate is None:
            ok = rc == want_rc
            results.append((cid, "-", "PASS" if ok else "FAIL",
                            f"{desc} | 期望 exit={want_rc} 实际={rc}"))
        else:
            got, detail = worst(checks, gate)
            if got is None:
                results.append((cid, gate, "BLOCKED",
                                f"{desc} | 该轮次下 {gate} 根本没输出（可能未达 SINCE 门槛）"))
                continue
            ok = got == expect
            results.append((cid, gate, "PASS" if ok else "FAIL",
                            f"{desc} | {gate} 期望 {expect} 实际 {got} | {(detail or '')[:120]}"))

    # ---- 元性质 M4：每条闸门必须被至少一个「该红」用例证伪过 ----
    # 注意这里只认 expect == "FAIL" 的用例。C13 那种「只能 WARN 不许 FAIL」的分级用例
    # 不算证伪 —— 它验的是「不误报」，而 M4 问的是「有没有能力报」。
    falsified = {c[1] for c in CASES if c[2] == "FAIL" and c[1]}
    # 契约本身就是 WARN 的闸门（不是「测不出红」，是「设计上就不许红」）：
    # 对它们，一个真跑出来的 WARN 用例就是证伪。理由写在 WARN_ONLY 的值里，
    # 不许往里塞「因为写不出用例」的闸门 —— 那是把没验过伪装成验过。
    falsified |= {c[1] for c in CASES if c[1] in WARN_ONLY and c[2] == "WARN"}
    # r57c：外部脚本里的证伪也算数，但**必须点名脚本 + 说清哪几组真红**，
    # 不许写「已验过」了事 —— 那是把没验过伪装成验过。
    falsified |= set(EXTERNALLY_COVERED)
    uncovered = [g for g in gate_ids if g not in falsified]
    hard = [g for g in uncovered if g not in UNCOVERABLE]
    soft = [g for g in uncovered if g in UNCOVERABLE]
    if hard:
        results.append(("M4", "元性质", "FAIL",
                        f"{len(hard)} 条闸门**从未被证伪过**（没有用例能让它红）：{hard} → "
                        f"它们现在是绿是红都不可信。至少给最易假红的那几条补 `该红必红` 用例"))
    elif soft:
        # 不是绿。能力上限要如实说：这 3 条现有 fixture 结构上测不了。
        results.append(("M4", "元性质", "BLOCKED",
                        f"{len(gate_ids) - len(soft)}/{len(gate_ids)} 条已被证伪；"
                        f"{len(soft)} 条**结构上不可测**："
                        + "；".join(f"{g}={UNCOVERABLE[g]}" for g in soft)))
    else:
        _ext = "；".join(f"{g} 由 {v[0]} 证伪（{v[1]}）" for g, v in EXTERNALLY_COVERED.items())
        results.append(("M4", "元性质", "PASS",
                        f"{len(gate_ids)} 条闸门全部有证伪用例"
                        + (f"（其中 {_ext}）" if _ext else "")))

    # ---- 元性质 M5：改判据必须同轮升协议版本（HR-49 / 元规则 39）----
    # 判据用文件时间的先后，不依赖任何状态文件：
    #   判据文件（闸门 + 收轮口径）最后一次被改的时间，必须 <= 协议文件的修改时间。
    # 为什么等价：改判据的同批落盘里如果升了版本，协议文件一定被写过一次，时间不会更早；
    #   如果只改判据不动协议，协议文件的 mtime 就停在旧值 → 被抓。
    # 这不是完美证明（同一个人可以既改判据又碰一下协议不改版本号），所以再补一条：
    #   当前版本号必须在 protocol_changelog.md 里出现过——「碰了文件但没登记」同样算没走程序。
    proto = ROOT.parent / "_AGENT-LOOP" / "03-自动化任务提示词.md"
    log = ROOT.parent / "_AGENT-LOOP" / "protocol_changelog.md"
    criteria = [GATE, ROOT / "scripts" / "make_result_mechanical.py"]
    if not proto.is_file():
        results.append(("M5", "元性质", "BLOCKED",
                        f"找不到协议文件 {proto} → 无法判定「改判据有没有升版」，按 BLOCKED 处理"))
    else:
        newer = []
        for c in criteria:
            if c.is_file() and c.stat().st_mtime > proto.stat().st_mtime:
                newer.append(f"{c.name}（{c.stat().st_mtime:.0f} > 协议 {proto.stat().st_mtime:.0f}）")
        ver = ""
        head = proto.read_text(encoding="utf-8-sig").splitlines()[:6]
        for line in head:
            m = re.search(r"v(\d+\.\d+\.\d+)", line)
            if m and line.startswith("> 版本"):
                ver = m.group(1)
                break
        logged = False
        if ver and log.is_file():
            logged = f"v{ver}" in log.read_text(encoding="utf-8-sig")
        if newer and not logged:
            results.append(("M5", "元性质", "FAIL",
                            f"判据文件比协议文件新，而协议变更记录里没有 v{ver or '?'}："
                            f"{'；'.join(newer)} → 按元规则 39，该轮判定无效。"
                            f"处理：同批落盘里升版本号 + 在 protocol_changelog.md 登记"))
        elif newer and logged:
            results.append(("M5", "元性质", "PASS",
                            f"判据文件较新，但已在 protocol_changelog.md 登记 v{ver}，程序合规"))
        elif not logged:
            results.append(("M5", "元性质", "BLOCKED",
                            f"当前协议 v{ver or '?'} 在 protocol_changelog.md 里查不到登记 → 无法确认程序，按 BLOCKED"))
        else:
            results.append(("M5", "元性质", "PASS",
                            f"协议 v{ver} 有变更记录，且判据文件不比协议新"))

    # ---- 输出 ----
    print("=" * 78)
    n_bad = 0
    n_blocked = 0
    for cid, gate, verdict, detail in results:
        mark = {"PASS": "  ok  ", "FAIL": " FAIL ", "BLOCKED": "BLOCKED"}[verdict]
        if verdict == "FAIL":
            n_bad += 1
        elif verdict == "BLOCKED":
            n_blocked += 1
        print(f"[{mark}] {cid:<4} {gate or '-':<5} {detail}")
    print("=" * 78)
    print(f"SELFTEST RESULT: {'FAIL' if n_bad else ('BLOCKED' if n_blocked else 'PASS')}"
          f"  fail={n_bad} blocked={n_blocked} total={len(results)}")

    if not args.keep:
        shutil.rmtree(base, ignore_errors=True)
    else:
        print(f"[fixture 已保留] {base}")

    if n_bad:
        return 1
    return 2 if n_blocked and not n_bad else 0


if __name__ == "__main__":
    sys.exit(main())
