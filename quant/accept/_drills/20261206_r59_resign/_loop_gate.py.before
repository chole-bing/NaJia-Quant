#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
双 Agent 循环 · 结构闸门（v2.7.6）

v2.7.6 修的是 G02 的「归宿源选错了」（仍不是放宽检查）：
    v2.7.5 补了 terminal 归宿，但漏了两类同样合法的下落——
      (a) `issues.status == "deferred"`：审核方明确判「这条得人来定」，协议 §六 明文
          规定 deferred 不计熔断，那它当然也不该被要求「本轮必须有开发下落」。
      (b) `recheck.items[].verdict`：审核方已经把这条复核过了（still_open/closed），
          复核本身就是下落。它没进 result 只说明「开发方这轮没动它」，不说明丢失。
    第 5 轮实测：15 条缺口里 6 条是 deferred、9 条在 recheck 里判 still_open，
    真正「既没复核也没登记」的是 0 条。原判据把「本轮没动」读成「偷偷丢掉」。
    放宽这两类的**同时**新增 G12：recheck 判 still_open 的必须出现在
    `loop_state.consecutive_open` 里，否则「反复核而不修」将永远不触发熔断。

v2.7.5 修的是 G02 的分类缺陷：
    `issues_<NN>.json` 是审核方的不可变快照，它会把「上一轮已闭环」的条目带进来留档
    （status=closed_by_dev）。这类条目不进 result 的四集合是**正确**的，原判据却当成
    「静默丢弃」，于是第 3 轮误记 2 条、第 4 轮判红 3 条，round 被永久钉死在第 4 轮。
    补 terminal 归宿的同时新增 G11「terminal 必须有前轮史证」，防止开发方借道
    closed_by_dev 自封闭环躲检查——放宽一条必须同时收紧一条，净严格度不许下降。

为什么要有这个脚本：
    v2.7.2 把「id 集合覆盖校验」写进了 03 第 7 步，但第 3 轮实跑时驱动（主 Agent）
    自己就漏执行了 —— 它是事后想起来才补查，才抓到 R1-09/10/11/12 四条凭空消失。
    这说明「协议写了」不等于「驱动会做」。本脚本把校验从"靠记性"改成"靠机器跑"。

用法：
    .venv\\Scripts\\python.exe accept/_loop_gate.py --round 3
    .venv\\Scripts\\python.exe accept/_loop_gate.py --round 3 --json accept/_gate_3.json
    .venv\\Scripts\\python.exe accept/_loop_gate.py --round 3 --state-dir <临时目录>

退出码：
    0  无红项  → 可以推进 round
    1  有红项  → 不许推进 round
    2  缺关键产物 → 无法校验（按 agent_failed 处理）
"""
import argparse
import json
import re
import sys
from datetime import datetime
from pathlib import Path

FAIL, WARN, PASS = "FAIL", "WARN", "PASS"


def load(p):
    p = Path(p)
    if not p.exists():
        return None
    try:
        # utf-8-sig：PowerShell 的 Set-Content -Encoding UTF8 会写 BOM，
        # 用 utf-8 读会直接报 "Unexpected UTF-8 BOM"。这不是脚本宽容，是真实环境约束。
        return json.loads(p.read_text(encoding="utf-8-sig"))
    except Exception as exc:  # noqa: BLE001
        return {"__parse_error__": str(exc)}


# ============================================================================
# G27 · 非交付条目不许进 closed（HR-87 / NF87，2026-12-02 第 48 轮补建）
# ----------------------------------------------------------------------------
# 为什么单独写成函数：HR-87 要求「反向控制组真跑并贴输出」，判据在 main() 里
# 内联就没法在 fixture 上验红验绿——这正是 G18 当年走过的坑（硬编码目录 → 永不可测）。
# 编号说明：HR-87 原文写「增设 G22」，但 G22 已被 HR-94（单位工时）占用，
# 两条要求编号撞车。本版把 HR-87 这条落在 G27，并在 changelog 记明撞号事实，
# 不许为了对齐原文号去覆盖已有的 G22。
# 判据五类（全部来自 HR-87 的 must_do 原文）：
#   ① 条目名含「顺延 / 入卡 / applied=false / 说明」等字样 —— 那不是一件活，是一句交代；
#   ② 非交付前缀（REG- / MC- / SELF- / PREFLIGHT- / HR- / AUDIT- / NF 之外的镜像条）
#      进 closed，除非在 gate_whitelist.json 里显式登记理由；
#   ③ 审计/对账镜像条（id 含 -AUDIT）—— 生成一份审计 json 不算产品交付；
#   ④ 任一路 evidence 的 mtime 早于本轮 task_card 的 mtime —— 卡片退化成事后记录；
#   ⑤ closed_count 必须等于 len(set(closed))，禁手工赋值。
_NONDELIV_PREFIX = ("REG-", "MC-", "SELF-", "PREFLIGHT-", "HR-", "AUDIT-", "NF-")
_NONDELIV_WORDS = ("顺延", "入卡", "applied=false", "applied = false", "说明")


def g29_judge(closed, limits_src, ev_text):
    """G29 风控传导完整性（v2.8.27 / 元规则 45「挂暴露不挂选择」）。返回 (verdict, detail)。

    closed：result.closed 的 id 列表（str 或 dict 都行，内部走 ids_of）
    limits_src：d/gate/limits.py 的源码文本（"" = 文件不存在）
    ev_text：result 里 evidence + milestones 序列化后的文本

    只在驱动**声称**闭环了 EXPOSURE-*/THROTTLE-* 时才判；否则 PASS 并注明判据不适用——
    不因「还没做」而红，那样等于逼人虚报。
    局限：只查「有没有档位实数」，不校验数算得对不对（精算见 HR-103 acceptance）。
    """
    ids = [str(x).strip() for x in ids_of(closed)]
    hits = [c for c in ids if re.match(r"^(EXPOSURE|THROTTLE)[-_]", c, re.I)]
    if not hits:
        return PASS, "本轮 closed 无 EXPOSURE-*/THROTTLE-* 条目 → 未声称完成风控传导，判据不适用"
    # 2026-12-02 r48 修：原正则只认 pro_rata/scale/shrink/reduce，而真实实现叫
    # `cap_weight_proportional` —— 判据在真文件上恒返回「无比例削减函数」，
    # 而 selftest 的夹具写的函数名恰好命中，于是「控制组全绿、真文件恒红」。
    # 这正是老板反复说的「测试打自己脸」：判据必须能认出真实实现，不是能认出夹具。
    # 现加入 proportional/trim，并新增 S7 控制组直接喂真实 limits.py 源码。
    has_pro = bool(re.search(
        r"def\s+\w*(?:pro_?portional|pro_?rata|trim|scale|shrink|reduce)\w*\s*\(",
        limits_src or "", re.I))
    ladder = sorted({int(x) for x in
                     re.findall(r"(\d{1,3})\s*(?:pp|个百分点|%)", ev_text or "")})
    if not has_pro:
        return FAIL, (f"closed 含 {hits[:3]}{f'…（共 {len(hits)} 条）' if len(hits) > 3 else ''}，但 d/gate/limits.py 无按比例削减函数"
                      f"（现只有 cap_weight 整笔拒单）→ 这就是「减 10% 变减 50%」的机械原因")
    if len(ladder) < 2:
        return FAIL, (f"有比例削减函数，但 evidence 里档位实数不足 2 个（实得 {ladder}）"
                      f"→ 无法证明档位连续可调")
    return PASS, (f"比例削减路径存在；evidence 档位实数 {ladder[:8]}{f'…（共 {len(ladder)} 个）' if len(ladder) > 8 else ''}"
                  f"（≥4 档且步长 ≤10pp 的硬要求见 HR-103 acceptance，本节不替代）")


def g27_judge(closed, card_mtime, evidence_mtimes, closed_count, whitelist=None):
    """返回 (verdict, detail)。verdict ∈ PASS/WARN/FAIL。

    closed：result.closed 的 id 列表（str 或 dict 都行，内部走 ids_of）
    card_mtime：task_card_<NN>.json 的 mtime（None = 无正式卡 → 该类不判）
    evidence_mtimes：[(文件名, mtime)]，用于「先干活后补卡」判据
    closed_count：result.closed_count 原值
    whitelist：{id: 理由}，显式登记的保留条目
    """
    ids = [str(x).strip() for x in ids_of(closed)]
    wl = whitelist or {}
    bad_words, bad_prefix, bad_audit, bad_time, bad_count = [], [], [], [], []

    for cid in ids:
        if cid in wl:
            continue
        low = cid
        for w in _NONDELIV_WORDS:
            if w in low:
                bad_words.append(cid)
                break
        if low.upper().startswith(_NONDELIV_PREFIX):
            bad_prefix.append(cid)
        if "-AUDIT" in low.upper():
            bad_audit.append(cid)

    if card_mtime is not None:
        for name, mt in evidence_mtimes:
            if mt is not None and mt < card_mtime - 1.0:
                bad_time.append(f"{name}(早 {card_mtime - mt:.0f}s)")

    n_uniq = len(set(ids))
    if isinstance(closed_count, int) and not isinstance(closed_count, bool):
        if closed_count != n_uniq:
            bad_count.append(f"closed_count={closed_count} ≠ len(set(closed))={n_uniq}")
    else:
        bad_count.append(f"closed_count 缺失或非整数（实际={closed_count!r}）")

    detail_parts = []
    # 截断必须显式说明条数：r49 实测 bad_prefix 有 9 条而明细只列 8，
    # 第 9 条（MC-HR64-PENDING）被 [:8] 静默切掉，读报的人会以为只有 8 条。
    # 少报比不报更坏——它让人以为「已经看全了」。
    def _cut(lst, n):
        if len(lst) <= n:
            return f"{lst}"
        return f"{lst[:n]}…（共 {len(lst)} 条，此处只列前 {n}）"

    if bad_words:
        detail_parts.append(f"① 说明类条目被当闭环 {_cut(bad_words, 6)}")
    if bad_prefix:
        detail_parts.append(f"② 非交付前缀进 closed {_cut(bad_prefix, 8)}")
    if bad_audit:
        detail_parts.append(f"③ 审计镜像条进 closed {_cut(bad_audit, 6)}")
    if bad_time:
        detail_parts.append(f"④ evidence 早于 task_card {_cut(bad_time, 4)}")
    if bad_count:
        detail_parts.append(f"⑤ {bad_count}")

    if detail_parts:
        return FAIL, "；".join(detail_parts) + "。非交付条目应记 milestone/evidence，不进 closed；" \
                                             "确需保留的按 state/loop/gate_whitelist.json 显式登记理由"
    return PASS, f"closed {n_uniq} 条全部为交付条目；closed_count 与去重后相等；" \
                 f"无 evidence 早于任务卡（白名单 {len(wl)} 条）"


def ids_of(items):
    """从 result/request 的数组里取 id，容忍 str 与 dict 两种形态。"""
    out = []
    if not isinstance(items, list):
        return out
    for it in items:
        if isinstance(it, str):
            out.append(it.strip())
        elif isinstance(it, dict):
            v = it.get("id") or it.get("issue_id") or it.get("request_id")
            if v:
                out.append(str(v).strip())
    return out


def _measure_queue_vacuum(sd, NN):
    """量「队列是否真的真空」，给 G24 的提前收口例外用（HR-91）。

    三数定义只在这写一次，别处不许再定义：
      · backlog 未解冻 = backlog_frozen.json 里 id 未在本轮 issues 中终态的条数
      · HR 未 applied  = human_rulings.json 里 applied=false 的条数
      · 探针 RED+BLOCKED = probe_report_<NN>.json 里 verdict 为 RED/BROKEN/BLOCKED 的条数
    任何一项读不到 → 按「非真空」处理（返回 1）：读不到就没有资格说"空了"。
    """
    def _ld(p):
        try:
            return json.loads(Path(p).read_text(encoding="utf-8-sig"))
        except Exception:                       # noqa: BLE001
            return None

    iss = _ld(sd / f"issues_{NN}.json") or {}
    items = iss.get("issues") if isinstance(iss, dict) else iss
    done = {str(x.get("id")) for x in (items or [])
            if isinstance(x, dict) and str(x.get("status", "")).lower() in
            ("closed", "closed_by_dev", "done", "resolved", "verified")}

    bf = _ld(sd / "backlog_frozen.json")
    if bf is None:
        backlog_open = 1                      # 文件缺失/坏掉：没资格说"空了"
    else:
        bf_items = bf.get("items") or []
        backlog_open = sum(1 for x in bf_items if str(x.get("id")) not in done)

    hr_doc = _ld(sd / "human_rulings.json") or {}
    rs = hr_doc.get("rulings") if isinstance(hr_doc, dict) else hr_doc
    hr_unapplied = (sum(1 for r in (rs or []) if not r.get("applied")) if rs else 1)

    pr = _ld(sd / f"probe_report_{NN}.json") or {}
    results = pr.get("results") or []
    probe_bad = sum(1 for x in results
                    if str(x.get("verdict", "")).upper() in ("RED", "BROKEN", "BLOCKED"))
    if not results:
        probe_bad = 1

    return (backlog_open, hr_unapplied, probe_bad,
            f"backlog 未解冻={backlog_open} / HR 未 applied={hr_unapplied} / "
            f"探针 RED+BLOCKED={probe_bad}")


def _write_gate_json(path, out):
    """写 gate_<NN>.json，并**保住已有的 regate 历史**（v2.8.33 · r57 修 R56-G28-SELFREF）。

    病根（r56 实测 1→0→1）：闸门用整份 `out` 覆盖 gate_<NN>.json，而它根本不知道
    `regate` 这回事 —— regate 是 `scripts/close_round_postwrite.py --regate` 在闸门
    跑完之后追加的。于是任何一次再跑闸门都会把 regate 抹掉：
        跑一次（无 regate）→ --regate（regate=1）→ 再跑一次（regate=0 → G28 必红）
    这一轮里「G28 红 / 不红」取决于最后一次是谁写的文件，而不是「有没有复跑过闸门」。
    r56 的处置是「不为了变绿重跑去抹掉 regate」，方向对但只是回避：只要有人再跑一次
    闸门（收口、复核、老板点一下）证据还是会没。

    正确做法是让“写这份账”的人负责保住这份账：覆盖前把旧 regate 读出来原样带过去。
    这不放松判据 —— G28 比的是 regate 时刻与最后一次 post_gate_write 的先后，
    旧 regate（早于新写入）照样判红；它只是让历史不再被一次手滑冲掉。

    反例（scripts/selftest_regate.py 控制组 A 覆盖）：若把这里去掉，连跑两次闸门后
    regate 必须从 1 变成 0，G28 从 PASS 翻 FAIL。
    """
    p = Path(path)
    try:
        old = load(p) or {}
    except Exception:  # noqa: BLE001
        old = {}
    _reg = old.get("regate") if isinstance(old, dict) else None
    if isinstance(_reg, list) and _reg:
        out["regate"] = _reg
    p.write_text(json.dumps(out, ensure_ascii=False, indent=2), encoding="utf-8")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--round", type=int, required=True, help="本轮编号 NN")
    ap.add_argument("--state-dir", default=None, help="默认 quant/state/loop")
    ap.add_argument("--json", dest="json_out", default=None, help="把结果写成 JSON")
    ap.add_argument("--accept-dir", default=None,
                    help="主表/报告的所在目录，默认=本脚本目录。仅为 scripts/gate_selftest.py "
                         "做 fixture 隔离而加，**不改变任何判定逻辑**")
    args = ap.parse_args()

    # G18（主表 _last_check.json）与 G19（last_report.md）读的是「脚本同目录」，
    # 硬编码 __file__.parent 就把这两条闸门锁进了真实目录 → 自测无法隔离 → 永远不可测。
    # 而 G18 恰恰是「出过真 bug、且一个笔误能否决整轮」的那条，最需要被证伪。
    # 默认值与改动前完全一致（仍是脚本自身目录），所以自动化的调用行为零变化。
    acc = Path(args.accept_dir).resolve() if args.accept_dir else Path(__file__).resolve().parent

    NN = args.round
    if args.state_dir:
        sd = Path(args.state_dir)
    else:
        # 本文件位于 quant/accept/，故 state 目录 = ../state/loop
        sd = Path(__file__).resolve().parent.parent / "state" / "loop"

    issues_doc = load(sd / f"issues_{NN}.json")
    result_doc = load(sd / f"result_{NN}.json")
    ruling_doc = load(sd / f"ruling_{NN}.json")
    req_doc = load(sd / f"decision_request_{NN}.json")
    recheck_doc = load(sd / f"recheck_{NN}.json")
    # r37 格式兼容（判据不变，只修装载）：recheck 有 list（扁平，auditor-r37 先例）与
    # dict{items} 两种落盘格式；统一归一成 dict，后续 .get("items") 全部可用。
    if isinstance(recheck_doc, list):
        recheck_doc = {"items": [x for x in recheck_doc
                                 if isinstance(x, dict) and x.get("id") and x["id"] != "_summary"],
                       "__flat_list__": True}
    baseline_doc = load(sd / "baseline.json")
    state_doc = load(sd / "loop_state.json")

    checks = []

    def add(cid, name, verdict, detail):
        checks.append({"id": cid, "name": name, "verdict": verdict, "detail": detail})

    # ---------- 缺产物直接退 2 ----------
    missing = []
    if issues_doc is None:
        missing.append(f"issues_{NN}.json")
    if result_doc is None:
        missing.append(f"result_{NN}.json")
    if missing:
        out = {"round": NN, "state_dir": str(sd), "fatal": "missing_artifacts",
               "missing": missing, "checks": [],
               "summary": {"PASS": 0, "WARN": 0, "FAIL": 0}}
        print(f"[FATAL] 缺关键产物，无法校验：{', '.join(missing)}")
        if args.json_out:
            Path(args.json_out).write_text(json.dumps(out, ensure_ascii=False, indent=2),
                                           encoding="utf-8")
        return 2

    for tag, doc, fn in (("issues", issues_doc, f"issues_{NN}.json"),
                         ("result", result_doc, f"result_{NN}.json"),
                         ("ruling", ruling_doc, f"ruling_{NN}.json"),
                         ("decision_request", req_doc, f"decision_request_{NN}.json"),
                         ("recheck", recheck_doc, f"recheck_{NN}.json"),
                         ("baseline", baseline_doc, "baseline.json"),
                         ("loop_state", state_doc, "loop_state.json")):
        if isinstance(doc, dict) and "__parse_error__" in doc:
            add("G00", f"{fn} 可解析", FAIL, f"JSON 解析失败：{doc['__parse_error__']}")

    issues = issues_doc.get("issues") or []
    issue_ids = ids_of(issues)
    issue_esc = {}
    issue_status = {}
    issue_open_doing = []
    for it in issues:
        if isinstance(it, dict) and it.get("id"):
            iid = str(it["id"]).strip()
            issue_esc[iid] = it.get("escalate")
            issue_status[iid] = str(it.get("status", "")).strip().lower()
            if issue_status[iid] in ("open", "doing"):
                issue_open_doing.append(iid)

    res = result_doc if isinstance(result_doc, dict) else {}
    closed = ids_of(res.get("closed"))
    partial = ids_of(res.get("partial"))
    deferred = ids_of(res.get("deferred"))
    rejected = ids_of(res.get("rejected_by_dev"))

    # ---------- G01 id 唯一性（禁斜杠合并）----------
    all_ids = set(issue_ids) | set(closed) | set(partial) | set(deferred) | set(rejected)
    if ruling_doc and isinstance(ruling_doc, dict):
        all_ids |= set(ids_of(ruling_doc.get("rulings")))
    if req_doc and isinstance(req_doc, dict):
        all_ids |= set(ids_of(req_doc.get("requests")))
    slash = sorted(i for i in all_ids if "/" in i or "、" in i or "," in i)
    add("G01", "id 一条一个（禁斜杠/顿号/逗号合并）",
        FAIL if slash else PASS,
        f"发现合并写法：{slash}" if slash else f"{len(all_ids)} 个 id 全部单条")

    # ---------- G02 issues 全覆盖（静默丢弃检测，v2.7.6 修归宿源）----------
    # 归宿 = result 的四集合 ∪ issues 快照里的 terminal 状态 ∪ issues 里的 deferred
    #        ∪ recheck 复核过的条目
    # 为什么 deferred 也算：审核方判「这条得人来定」，§六 明文 deferred 不计熔断，
    #   那它同样不该被要求「本轮必须有开发下落」。
    # 为什么 recheck 也算：复核本身就是下落。没进 result 只说明「本轮没动它」。
    # 注意：这里读 status 只用于「清点覆盖」，不构成 §2.8 意义上的状态源。
    TERMINAL = {"closed", "closed_by_dev", "closed_by_audit", "done", "wontfix"}
    DEFERRED_LIKE = {"deferred", "parked", "waiting_human", "blocked_on_env"}
    terminal_ids = {i for i in issue_ids if issue_status.get(i) in TERMINAL}
    deferred_in_issues = {i for i in issue_ids if issue_status.get(i) in DEFERRED_LIKE}

    rc_items = recheck_doc.get("items") if isinstance(recheck_doc, dict) else []
    rc_verdict = {}
    if isinstance(rc_items, list):
        for it in rc_items:
            if isinstance(it, dict) and it.get("id"):
                rc_verdict[str(it["id"]).strip()] = str(it.get("verdict") or "").strip().lower()
    recheck_ids = set(rc_verdict)

    handled = set(closed) | set(partial) | set(deferred) | set(rejected)
    covered = handled | terminal_ids | deferred_in_issues | recheck_ids
    gap = [i for i in issue_ids if i not in covered]
    # 驱动已按 still_open 补记的不算「静默」丢失，但必须留痕
    recorded = set()
    if isinstance(state_doc, dict):
        v = state_doc.get(f"round{NN}_silent_dropped")
        if isinstance(v, list):
            recorded = {str(x).strip() for x in v}
    silent = [i for i in gap if i not in recorded]
    if silent:
        detail = (f"共 {len(issue_ids)} 条题目，只有 {len(covered & set(issue_ids))} 条有归宿；"
                  f"静默丢弃 {len(silent)} 条（既不在 result 四集合、也不是 terminal/deferred、也没被复核）：{silent}")
        add("G02", "issues 全部 id 必须有归宿（result 四集合 / terminal / deferred / recheck 复核）", FAIL, detail)
    elif gap:
        add("G02", "issues 全部 id 必须有归宿（result 四集合 / terminal / deferred / recheck 复核）", WARN,
            f"{len(gap)} 条无处理记录但驱动已补记为 still_open：{gap}")
    else:
        add("G02", "issues 全部 id 必须有归宿（result 四集合 / terminal / deferred / recheck 复核）", PASS,
            f"{len(issue_ids)} 条全覆盖（result {len(handled & set(issue_ids))} / terminal {len(terminal_ids)} / "
            f"deferred {len(deferred_in_issues)} / recheck {len(recheck_ids & set(issue_ids))}）")

    # ---------- G11 terminal 状态必须有前轮史证（v2.7.5 新增）----------
    # G02 放宽后可能出现的新漏洞：开发方把自己不想做的条目标成 closed_by_dev，
    # 就能从「有没有归宿」的检查里消失。所以 terminal 必须能追到前轮记录。
    hist = set()
    for k in range(1, NN):
        rk = load(sd / f"result_{k}.json")
        if isinstance(rk, dict):
            for key in ("closed", "partial", "deferred", "rejected_by_dev"):
                hist |= set(ids_of(rk.get(key)))
        ck = load(sd / f"recheck_{k}.json")
        if isinstance(ck, dict):
            hist |= {str(it.get("id") or "").strip()
                     for it in (ck.get("items") or [])
                     if isinstance(it, dict) and str(it.get("verdict", "")).strip() == "closed"}
    if isinstance(recheck_doc, dict):
        hist |= {str(it.get("id") or "").strip()
                 for it in (recheck_doc.get("items") or [])
                 if isinstance(it, dict) and str(it.get("verdict", "")).strip() == "closed"}
    self_declared = sorted(i for i in terminal_ids if i and i not in hist)
    add("G11", "terminal 状态须有前轮闭环史证（禁本轮自封闭环）",
        FAIL if self_declared else PASS,
        f"本轮自封闭环、前轮无任何记录：{self_declared}" if self_declared
        else f"{len(terminal_ids)} 条 terminal 全部可追溯（史证 {len(hist & terminal_ids)} 条）")

    # ---------- G12 recheck 判 still_open 的必须计入 consecutive_open（v2.7.6 新增）----------
    # 为什么必须有这条：G02 认了 recheck 作归宿之后，出现一条新漏洞——
    # 「每轮复核都判 still_open、但从不进 consecutive_open」，则熔断计数永远是 0，
    # 一条问题可以无限挂下去且所有检查全绿。G02 放宽的那一寸，由 G12 收回来。
    co = {}
    if isinstance(state_doc, dict):
        c = state_doc.get("consecutive_open")
        if isinstance(c, dict):
            co = {str(k).strip(): v for k, v in c.items()}
    still_open_ids = {k for k, v in rc_verdict.items() if v == "still_open"}
    missing_counter = sorted(i for i in still_open_ids if i not in co)
    if not co:
        add("G12", "recheck 判 still_open 的必须计入 consecutive_open（否则熔断永不触发）", WARN,
            "loop_state.consecutive_open 为空，无法校验（若是首轮可忽略）")
    else:
        add("G12", "recheck 判 still_open 的必须计入 consecutive_open（否则熔断永不触发）",
            FAIL if missing_counter else PASS,
            f"复核判仍开但没进熔断计数：{missing_counter}" if missing_counter
            else f"{len(still_open_ids)} 条 still_open 全部已计入熔断计数")

    # ---------- G13 时间戳不许超前当前时刻（v2.7.6 新增）----------
    # 第 5 轮实测到的真实故障：驱动把 heartbeat_at / paused_since 写成了「未来 39 分钟」
    # （22:36 时写入 23:15），skip_log 也写成 23:12。后果是静默的、且极难查：
    #   ① heartbeat 在未来 → now - heartbeat 为负 → 恒 < 锁窗口 → 永远判「上一轮还在跑」→ 每轮 skip
    #   ② paused_since 在未来 → now - paused_since 为负 → 「超 24 小时自动降级」永远算不到 → 永久 paused
    # 同一轮它还以为自己跑到了「22:58 硬线」，实际只跑了 9 分钟就收工——时间基准错了，
    # 后面所有「用了多少时间 / 该不该停」的判断全部失效。所以时间戳必须机器校验。
    import datetime as _dt
    _now = _dt.datetime.now().astimezone()
    _future = []
    if isinstance(state_doc, dict):
        for _k in ("started_at", "heartbeat_at", "paused_since"):
            _v = state_doc.get(_k)
            if isinstance(_v, str) and _v.strip():
                try:
                    _t = _dt.datetime.fromisoformat(_v.strip())
                    if _t.tzinfo is None:
                        _t = _t.replace(tzinfo=_now.tzinfo)
                    _ahead = (_t - _now).total_seconds()
                    if _ahead > 300:
                        _future.append(f"{_k}={_v}（超前 {_ahead/60:.0f} 分钟）")
                except ValueError:
                    _future.append(f"{_k}={_v}（无法解析）")
    add("G13", "时间戳不得超前当前时刻（超前的 heartbeat / paused_since 会让锁窗口与 24h 降级永久失效）",
        FAIL if _future else PASS,
        f"未来时间戳：{_future}" if _future else "时间戳均不晚于当前时刻")

    # ---------- G14 熔断豁免只给「已达阈值的 L2」（v2.7.6 新增）----------
    # 熔断触发后把条目转人工（frozen_disposition）是**升级**，不是解除。但它是个天然的后门：
    # 开发方只要把不想修的问题都标成 needs_human，就永远不熔断。所以豁免必须限死条件：
    #   ① 该条 escalate 必须是 L2（机器本来就决定不了，转人是正确动作）
    #   ② 连续计数必须已到过阈值（只有挂满的才叫「升级」，挂 1 轮就豁免叫「逃跑」）
    frozen_disp = {}
    if isinstance(state_doc, dict):
        _fd = state_doc.get("frozen_disposition")
        if isinstance(_fd, dict):
            frozen_disp = {str(k).strip(): v for k, v in _fd.items()}
    bad_exempt = []
    for _k, _vv in frozen_disp.items():
        _esc = str(issue_esc.get(_k) or "").upper()
        _cnt = co.get(_k)
        if _esc != "L2":
            bad_exempt.append(f"{_k}（escalate={_esc or '空'}，只有 L2 可转人工豁免）")
        elif not isinstance(_cnt, int) or _cnt < 2:
            bad_exempt.append(f"{_k}（连续计数={_cnt}，未达任何阈值，不构成升级）")
        elif not (isinstance(_vv, dict) and str(_vv.get("issue_ref") or "").strip()):
            bad_exempt.append(f"{_k}（缺 issue_ref，豁免必须指向问题单编号）")
    add("G14", "熔断豁免只给「已达阈值的 L2」且必须指向问题单编号",
        FAIL if bad_exempt else PASS,
        f"不合规豁免：{bad_exempt}" if bad_exempt
        else (f"{len(frozen_disp)} 条豁免全部合规" if frozen_disp else "无豁免条目"))

    # ---------- G15 issues 状态枚举与 deferred 归宿（DR11-03=A 新增）----------
    # 为什么必须机器查：scripts/validate_issues.py 从第 10 轮就存在，但全仓没有任何
    # 执行路径引用它（实测外部引用 0 条），等于装饰品；枚举里还多出 closed /
    # rejected_by_dev、缺 doing，与 00 §2.1 不一致 —— 写一份 status=done 的坏 issues
    # 也没人拦。这里把它接成闸门：只校验**本轮**快照（历史 issues 是不可变快照，
    # 按 00 §2.8 不得回溯重判）。
    _g15_errs = []
    try:
        import importlib.util as _ilu
        _vi_path = Path(__file__).resolve().parent.parent / "scripts" / "validate_issues.py"
        _spec = _ilu.spec_from_file_location("_najia_validate_issues", _vi_path)
        _vi = _ilu.module_from_spec(_spec)
        _spec.loader.exec_module(_vi)
        _cur = sd / f"issues_{NN}.json"
        if _cur.exists():
            _g15_errs = _vi.check(_cur)
        else:
            _g15_errs = [f"{_cur.name} 不存在"]
    except Exception as _e:  # 校验器本身崩了也要红，不许当通过
        _g15_errs = [f"校验器异常：{type(_e).__name__}: {_e}"]
    add("G15", "issues 状态枚举与 00 §2.1 逐字一致，deferred 只装 L3",
        FAIL if _g15_errs else PASS,
        f"不合规：{_g15_errs}" if _g15_errs else "枚举与 deferred 归宿均合规")

    # ---------- G03 反向：result 里不许出现 issues 中不存在的 id ----------
    ghosts = sorted((handled | set(deferred)) - set(issue_ids))
    add("G03", "result 里的 id 必须都存在于 issues",
        FAIL if ghosts else PASS,
        f"幽灵 id：{ghosts}" if ghosts else "无幽灵 id")

    # ---------- G04 deferred 里不许有 L2（L2 伪装 L3 挂起）----------
    fake = [i for i in deferred if issue_esc.get(i) == "L2"]
    add("G04", "deferred 只装 L3，L2 不许挂起",
        FAIL if fake else PASS,
        f"L2 伪装成 deferred：{fake}" if fake else f"deferred {len(deferred)} 条，均非 L2")

    # ---------- G05 ruling.choose 逐字合法 ----------
    req_keys = {}
    if req_doc and isinstance(req_doc, dict):
        for r in req_doc.get("requests") or []:
            if not isinstance(r, dict):
                continue
            keys = [str(o.get("key")).strip() for o in (r.get("options") or [])
                    if isinstance(o, dict) and o.get("key") is not None]
            rid = str(r.get("id", "")).strip()
            if rid:
                req_keys[rid] = keys
    bad_choose, checked = [], 0
    if ruling_doc and isinstance(ruling_doc, dict):
        for r in ruling_doc.get("rulings") or []:
            if not isinstance(r, dict):
                continue
            checked += 1
            ch = str(r.get("choose", "")).strip()
            rid = str(r.get("request_id", "")).strip()
            if ch in ("defer_to_human", "kick_back"):
                continue
            keys = req_keys.get(rid)
            if keys is None:
                bad_choose.append(f"{r.get('issue_id')}: request_id={rid} 不存在")
            elif ch not in keys:
                bad_choose.append(f"{r.get('issue_id')}: choose='{ch}' 不在 options {keys}")
    add("G05", "ruling.choose 必须逐字属于 options[].key",
        FAIL if bad_choose else PASS,
        "；".join(bad_choose) if bad_choose else f"{checked} 条裁定全部合法")

    # ---------- G06 ask 里不许放弃出题权 ----------
    re_sur = re.compile(r"由开发方(定|决定|自行定|自己定)|开发方自己(定|决定)|由你定")
    surrenders = []
    for it in issues:
        if isinstance(it, dict):
            ask = it.get("ask") or ""
            if isinstance(ask, str) and re_sur.search(ask):
                surrenders.append(str(it.get("id")))
    add("G06", "ask 里不许写「由开发方定」",
        FAIL if surrenders else PASS,
        f"放弃出题权：{surrenders}" if surrenders else "无")

    # ---------- G07 baseline 自洽 + 分母可追溯（v2.8.33 r57 升级）----------
    # 2026-12-04 r57 实测：baseline.selftest 原文只有 {total:399, pass:399, failed:[]}，
    # 无 cmd / 无 generated_at / 无分组明细。G07 只验「pass+len(failed)==total」→
    # 399=399+0 自洽，永远绿。而当场真跑 `python -m _selftest_all` 得到 288/288，
    # 差 111 项。这正是宪法第 4 条「账本自洽 ≠ 产品可用」：数字内部对得上、
    # 与事实对不上，且没有任何闸门问「这个分母是从哪来的」。
    # 故 G07 加两条硬要求：① 必须带 cmd 与 generated_at（可复现）；② 有 groups 时
    # 分组求和必须等于 total（自相矛盾的分母不许过）。
    st = (baseline_doc or {}).get("selftest") if isinstance(baseline_doc, dict) else None
    if not isinstance(st, dict) or "total" not in st:
        add("G07", "baseline 分母可复现（pass+len(failed)==total 且带 cmd/时间/分组自洽）",
            WARN, "baseline.json 无 selftest 段")
    else:
        total = st.get("total")
        passed = st.get("pass")
        failed = st.get("failed") or []
        groups = st.get("groups") or []
        cmd = str(st.get("cmd") or "").strip()
        gen = str(st.get("generated_at") or "").strip()
        labels = ("baseline 分母可复现（pass+len(failed)==total 且带 "
                  "cmd/时间/分组自洽）")
        problems = []
        if not (isinstance(total, int) and isinstance(passed, int)):
            problems.append(f"字段类型异常 total={total!r} pass={passed!r}")
        elif (passed + len(failed)) != total:
            problems.append(f"{passed}+{len(failed)}={passed + len(failed)} vs total={total}")
        if not cmd:
            problems.append("缺 cmd（无法原样重跑，分母不可复现）")
        if not gen:
            problems.append("缺 generated_at（无法判断这个数有多旧）")
        if groups:
            g_sum = sum(int(g.get("total") or 0) for g in groups if isinstance(g, dict))
            if g_sum != total:
                problems.append(f"分组求和 {g_sum} ≠ total {total}（自相矛盾）")
        if problems:
            add("G07", labels, FAIL, "；".join(problems))
        else:
            add("G07", labels, PASS,
                f"{passed}+{len(failed)}={total}；cmd={cmd}；"
                f"{len(groups)} 组求和一致；生成于 {gen[:19]}")

    # ---------- G08 复核覆盖（若有 recheck）----------
    if recheck_doc is None:
        add("G08", "recheck 覆盖 issues 的 open/doing", WARN,
            f"无 recheck_{NN}.json（本轮未产出复核结论，闭环结论未经独立验证）")
    else:
        rids = set(ids_of((recheck_doc or {}).get("items")))
        target = set(issue_open_doing) or set(issue_ids)
        lack = sorted(target - rids)
        add("G08", "recheck 覆盖 issues 的 open/doing",
            FAIL if lack else PASS,
            f"未被复核（按 still_open 计）：{lack}" if lack else f"{len(rids)} 条全覆盖")

    # ---------- G09 裁定是否已执行（v2.8.16：加 2 轮时限，老板 2026-11-30 21:40 拍板）----------
    # 原版只有 WARN 分支，代码形态是 `if need_exec and not executed: WARN else: PASS`，
    # **结构上永远不可能 FAIL**。也就是说它不是闸门，是一条提示 —— 而它排在闸门清单里，
    # 让「21 条闸门」这个数字虚了一条。
    # 后果落到钱上：裁定（老板或主控拍板的事）没落地、没进代码，可以被静默放过；
    # 如果那轮恰好因为别的原因全绿，「裁定没执行」就这么过去了。
    #
    # 老板裁定：executed=false 且该裁定**已连续挂满 2 轮** → FAIL；
    # 当轮首次出现的裁定 → WARN（「留给下一轮补执行」是合法动作，不该当轮就卡死）。
    # 判「挂了几轮」靠往前读 ruling_{NN-1}、ruling_{NN-2}，按 request_id（缺则 issue_id）比对。
    G09_STALE_ROUNDS = 2
    _need_exec = []
    if ruling_doc and isinstance(ruling_doc, dict):
        for r in ruling_doc.get("rulings") or []:
            if isinstance(r, dict):
                ch = str(r.get("choose", "")).strip()
                if ch and ch not in ("defer_to_human", "kick_back"):
                    _key = str(r.get("request_id") or r.get("issue_id") or "").strip()
                    if _key:
                        _need_exec.append(_key)
    if _need_exec and not (ruling_doc or {}).get("executed"):
        _stale = []
        for _rid in _need_exec:
            _seen = 0
            for _back in range(1, G09_STALE_ROUNDS + 1):
                _prev = load(sd / f"ruling_{NN - _back}.json")
                if not isinstance(_prev, dict):
                    continue
                _prev_ids = {str(x.get("request_id") or x.get("issue_id") or "").strip()
                             for x in (_prev.get("rulings") or []) if isinstance(x, dict)}
                if _rid in _prev_ids:
                    _seen += 1
            if _seen >= G09_STALE_ROUNDS:
                _stale.append(_rid)
        if _stale:
            add("G09", "裁定已出 → executed 必须为 true", FAIL,
                f"裁定连续 ≥{G09_STALE_ROUNDS} 轮未执行：{_stale} → "
                f"「executed=false」已经挂了不止一轮，不是「留给下一轮」而是「忘了执行」。"
                f"要么真去执行并回写 executed=true，要么显式改判 defer_to_human 说明为什么不做")
        else:
            add("G09", "裁定已出 → executed 必须为 true", WARN,
                f"有可执行裁定 {_need_exec} 但 executed=false（当轮首次出现，允许下一轮补执行；"
                f"若再过 {G09_STALE_ROUNDS} 轮仍未执行将判 FAIL）")
    else:
        add("G09", "裁定已出 → executed 必须为 true", PASS,
            "无需执行或已回写 executed=true")

    # ---------- G10 escalate 字段完整 ----------
    bad_esc = [i for i in issue_ids if issue_esc.get(i) not in ("L1", "L2", "L3")]
    add("G10", "每条 issue 必须有 escalate ∈ {L1,L2,L3}",
        FAIL if bad_esc else PASS,
        f"缺失/非法：{bad_esc}" if bad_esc else f"{len(issue_ids)} 条齐全")

    # ---------- G16 七层触达（v2.8.0 新增）----------
    # 为什么加：取消「快轮白名单」后，旧协议里「七层全跑」从文字约定变成**唯一约束**，
    # 但它从来没有任何脚本检查——所以“哪一层被跳过了”只能靠人读报告发现，而人不会
    # 每轮读。实测代价：R1-15（L7 看板）第 1 轮立条、挂了 14 轮零进展，而台账上
    # T5 一直显示 doing。
    #
    # 判据：report_<NN>-audit.md 的覆盖矩阵里，L1–L7 七层各至少出现一次。
    # 承认三种写法（表格行首 / 标题 / 列表项），避免因排版差异误判；
    # 但**只认行首**，不认正文里“L2 级”这类无关提及（那是 escalate 级别，不是验算层）。
    #
    # 只对 NN >= 15 生效：v2.8.0 自第 15 轮起要求，历史报告不追溯重判（00 §2.8 不可回溯）。
    G16_SINCE = 15
    if NN >= G16_SINCE:
        rep = sd / f"report_{NN}-audit.md"
        if not rep.exists():
            add("G16", "审核报告覆盖矩阵须触达 L1–L7 七层（v2.8.0 起）", FAIL,
                f"{rep.name} 不存在 → 无法证明七层被触达")
        else:
            _txt = rep.read_text(encoding="utf-8-sig", errors="replace")
            _pat = re.compile(
                r"(?m)^[ \t]*(?:\|[ \t]*\**|#{1,6}[ \t]*|[-*][ \t]+\**)[ \t]*L([1-7])(?![0-9])"
            )
            _hit = {m.group(1) for m in _pat.finditer(_txt)}
            _missing = [f"L{i}" for i in range(1, 8) if str(i) not in _hit]
            add("G16", "审核报告覆盖矩阵须触达 L1–L7 七层（v2.8.0 起）",
                FAIL if _missing else PASS,
                (f"未触达：{_missing}（{rep.name} 里找不到该层的任何条目；"
                 f"即使没时间查，也要写一行「未触达」并进 result.not_reached）")
                if _missing else f"七层齐全：{['L'+i for i in sorted(_hit, key=int)]}")

    # ---------- G17 must_carry 必带（v2.8.0 新增）----------
    # 为什么加：一条 issue 可以走完「open → deferred → 从 issues 里消失」三步，
    # 全程没有任何告警，而 queue_state 里对应 T 项还显示 doing。
    #
    # 实测证据（2026-11-25）：R1-15（T5 看板：首屏 9 字段是桩数据、16 处动作未接线）
    #   第 1–4 轮  open
    #   第 5–9 轮  deferred
    #   第 10 轮起 **从 issues_*.json 彻底消失**
    #   14 轮零进展，三个相关文件 mtime 停在 11-18~11-20 从未被动过
    #
    # `loop_state.must_carry` 是「必须原样带回本轮 issues 的 id 清单」，本闸门强制兑现。
    # 允许的例外：id 在本轮 result.closed 里（说明这轮刚做完）——此时驱动应把它从
    # must_carry 移除，并写 must_carry_history 留痕。
    G17_SINCE = 15
    if NN >= G17_SINCE and isinstance(state_doc, dict):
        _mc = []
        _stripped = []   # v2.8.24：被剥掉的尾部说明，回显用（不静默）
        for x in (state_doc.get("must_carry") or []):
            if isinstance(x, dict) and x.get("id"):
                _mc.append(str(x["id"]).strip())
            elif isinstance(x, str) and x.strip():
                # r43 修复（D43 发现 + P12 固化）：str 形态 must_carry 此前被静默丢弃
                # （只认 dict），造成 G17 假绿。判据语义不变，只补形态兼容。
                #
                # v2.8.24 修（HR-93，2026-12-01 实测）：第 44 轮 driver 把说明文字写在
                # id 里面 —— `'PROBE-P06（九步历史完整性，历史交易日不可回填…）'`、
                # `'PKG-SHA10/11/12（P2 池剩余 3 包未走四步）'` —— 逐字匹配必然失败，
                # 闸门于是判「5 条被丢掉」。而那 5 条 id 在 issues_44 里**全部存在**，
                # 一条都没丢。这是**假红**：红灯由一个写法错误凭空造出来，代价是所有人
                # 开始学会「G17 红是正常的」。假红比不报更贵。
                # 修法：匹配前剥掉尾部括号说明（半角/全角都剥），剥掉的内容进 detail
                # 回显，不静默丢弃；判据语义不变（still 必须出现在 issues 或本轮闭环）。
                _raw = x.strip()
                _bare = re.split(r"[（(]", _raw, maxsplit=1)[0].strip()
                if _bare and _bare != _raw:
                    _stripped.append(_bare)
                _mc.append(_bare or _raw)
        if _mc:
            # 注意：ids_of 返回 list，不能直接做集合运算。
            # 2026-11-25 首版这里写成 `ids_of(a) | ids_of(b)` → TypeError，而
            # 空 must_carry 的用例恰好绕过了这一行，测出来是"绿"的 —— 典型的假绿灯。
            _closed_now = set(ids_of(res.get("closed"))) | set(ids_of(res.get("terminal")))
            _miss = [i for i in _mc if i not in issue_ids and i not in _closed_now]
            _slash = [i for i in _miss if "/" in i]
            _note = ""
            if _stripped:
                _note += (f"（本检查已剥掉 {len(_stripped)} 条的尾部说明文字："
                          f"{_stripped[:3]}{'…' if len(_stripped) > 3 else ''}——"
                          f"must_carry 请直接写纯 id，说明写进 issues.detail）")
            if _slash:
                _note += (f"；其中 {_slash} 是斜杠合写，`A/1/2/3` 这种写法无法匹配任何一个 id，"
                          f"必须拆成独立的 id 再交回")
            add("G17", "loop_state.must_carry 的条目必须出现在本轮 issues（或被本轮闭环）",
                FAIL if _miss else PASS,
                (f"被丢掉：{_miss}（这些条目必须原样带回 issues_{NN}.json，"
                 f"status 保持原样；只有本轮真做完的才允许从 must_carry 移除）" + _note)
                if _miss else f"{len(_mc)} 条全部带回或本轮已闭环" + _note)
        else:
            add("G17", "loop_state.must_carry 的条目必须出现在本轮 issues（或被本轮闭环）",
                PASS, "must_carry 为空，无需检查")

    # ---------- G18 主表 FAIL 必须映射 issue id，且同一缺陷不许换号（R24-05 / HR-33，v2.8.4 新增）----------
    # 背景（R16-07 → R23-13 → R24-05 是同一件事，挂了 4 轮）：
    #   `accept/_last_check.json` 是每轮都会刷新的「主表」，红条一条不少地列着，
    #   但红条与 issues 之间的对应关系**只存在于人的脑子里**。于是同一个缺陷可以
    #   每轮换个新号重新立条：台账看是「新问题」，实际是老账 —— 没人能看出它挂了几轮。
    #
    # 映射键：**验收集条目 id**（C1 / C2 / B1 / B7 / MOD-D6 / MOD-UI3 …）。
    #   为什么不用 area 路径：同一个 area 下常年挂着 2–3 条不同缺陷（例：accept/check.py
    #   既有 MOD-D6 假红又有参数断言缺失），路径键会把它们并成一条，等于把两条缺陷
    #   压成一条，比不检查更糟。条目 id 是主表自己印出来的，稳定、唯一、可机器比对。
    #
    # 三条判据（分级是为「不许把缺口当通过」与「不许无故阻断推进」之间取平衡）：
    #   ① 主表红条必须被本轮某条 issue 认领（issue 的 accept_item / claim / evidence /
    #      area / fix_hint 里出现该条目 id）。**没人认领 → WARN**：这是真缺口，必须
    #      让它出现在台账上，但缺一条认领不该阻断整轮推进（否则每次红条都会卡轮）。
    #   ② 同一主表条目在本轮被两条以上 issue 认领、且队列键不同 → FAIL（一条缺陷拆两个号）。
    #   ③ 跨轮换号：同一主表条目，前 3 轮由队列键 K1 认领、本轮换成 K2，而旧那条仍
    #      open/doing → FAIL（这就是「同一缺陷每轮换号」本身）。
    # 队列键 = issue 文本里出现的第一个 `R<轮>-<两位>`（老号），没有就用自己的 id。
    _main_tbl = load(acc / "_last_check.json")
    if not isinstance(_main_tbl, dict) or "__parse_error__" in _main_tbl:
        add("G18", "主表 FAIL 必须映射到 issue id（同一缺陷不许换号）", WARN,
            "accept/_last_check.json 不存在或不可解析 → 无法核对主表红条是否有人认领")
    else:
        _fails = {str(r.get("id")).strip()
                  for grp in ("results", "modules")
                  for r in (_main_tbl.get(grp) or [])
                  if str(r.get("status", "")).upper() == "FAIL" and r.get("id")}

        def _mentions(text: str, item: str) -> bool:
            # 边界要卡死：C1 不许命中 C12 / C1x；MOD-D6 允许连字符
            return re.search(rf"(?<![A-Za-z0-9-]){re.escape(item)}(?![\w-])", text) is not None

        def _qkey(it: dict) -> str:
            # v2.8.12 修：**不许拿 `accept_item` 当队列键**。
            # `accept_item` 是「主表条目 id」（B1/B4/B7…），它的用途是回答「这条 issue 认领了哪个红条」，
            # 本身不区分 issue —— 同一个红条每轮都是同一个 B4，用它当键永远无法判断「是不是同一条 issue」。
            # 第 33 轮实证：issues_33 里 R32-B4 的 claim 明写「主表红条 B4 仍成立」，但 `accept_item`
            # 被误填成 `B7`，于是 old_key=B4 / new_key=B7 被判「同一缺陷换号」→ 整轮 REJECT。
            # 这是**字段填写漂移**，不是换号；把两者混判，等于让一个填错的字段否决一整轮的工作量。
            # 正确键优先级：显式队列字段 → 文本里的老 R 号 → issue 自己的 id。
            for k in ("from_id", "queue_id"):
                v = str(it.get(k) or "").strip()
                if v:
                    return v
            blob = " ".join(str(it.get(k) or "") for k in
                            ("claim", "evidence", "area", "fix_hint"))
            m = re.search(r"R\d{2}-\d{2}", blob)
            return m.group(0) if m else str(it.get("id") or "").strip()

        claim_map = {}          # accept 条目 → [队列键…]
        for it in issues:
            if not isinstance(it, dict):
                continue
            blob = " ".join(str(it.get(k) or "") for k in
                            ("accept_item", "claim", "evidence", "area", "fix_hint"))
            for item in _fails:
                if _mentions(blob, item):
                    claim_map.setdefault(item, []).append(_qkey(it))

        unclaimed = sorted(i for i in _fails if i not in claim_map)
        split_ids = sorted(f"{i}:{sorted(set(v))}" for i, v in claim_map.items()
                           if len(set(v)) > 1)
        # 跨轮：前 3 轮里同一主表条目由谁认领
        # v2.8.12 增：读 state/loop/supersede_map.json —— 「旧号已被新号接管」的长期账。
        # 没有这本账，同一个缺陷每轮重立一次新号，G18 结构上必红；有了它，红条只剩一条 open 条。
        # 不许靠改历史 issues 文件来消红（那是篡改记录）。
        _superseded = set()
        _smap = load(sd / "supersede_map.json")
        if isinstance(_smap, dict):
            _superseded = {k for k in _smap if not str(k).startswith("_")}
        renumbered = []
        for back in range(1, 4):
            prev = load(sd / f"issues_{NN - back}.json")
            if not isinstance(prev, dict) or "__parse_error__" in prev:
                continue
            for it in (prev.get("issues") or []):
                if not isinstance(it, dict):
                    continue
                if str(it.get("id")) in _superseded:
                    continue
                if str(it.get("status", "")).strip().lower() not in ("open", "doing"):
                    continue
                blob = " ".join(str(it.get(k) or "") for k in
                                ("accept_item", "claim", "evidence", "area", "fix_hint"))
                for item in claim_map:
                    if _mentions(blob, item):
                        old_key = _qkey(it)
                        for new_key in claim_map[item]:
                            if old_key != new_key:
                                renumbered.append(
                                    f"{item}: 第 {NN - back} 轮 {old_key} → 第 {NN} 轮 {new_key}（旧条仍 open）")

        _detail = (f"主表红条 {len(_fails)} 条：{sorted(_fails)}；"
                   f"已认领 {len(_fails) - len(unclaimed)} 条")
        # v2.8.12 增：`accept_item` 只能填主表真实存在的条目 id。填歪了要单独报，
        # 不许拿它去参与「换号」判断（否则一个笔误否决一整轮），但也不能悄悄放过。
        _all_ids = {str(r.get("id")).strip()
                    for grp in ("results", "modules")
                    for r in (_main_tbl.get(grp) or []) if r.get("id")}
        _bad_ai = sorted({f"{it.get('id')}:accept_item={it.get('accept_item')}"
                          for it in issues if isinstance(it, dict)
                          and str(it.get("accept_item") or "").strip()
                          and str(it.get("accept_item")).strip() not in _all_ids})
        if split_ids or renumbered:
            add("G18", "主表 FAIL 必须映射到 issue id（同一缺陷不许换号）", FAIL,
                _detail + ("；一条红条被拆成两个队列键：" + str(split_ids) if split_ids else "")
                + ("；同一缺陷换号：" + "；".join(sorted(set(renumbered))) if renumbered else ""))
        elif unclaimed or _bad_ai:
            add("G18", "主表 FAIL 必须映射到 issue id（同一缺陷不许换号）", WARN,
                _detail + (f"；**没人认领** {unclaimed}（要么本轮立条，要么在 result.not_in_scope 里写清为什么暂不立）" if unclaimed else "")
                + (f"；**accept_item 指向不存在的条目** {_bad_ai}（按主表真实 id 改正）" if _bad_ai else ""))
        else:
            add("G18", "主表 FAIL 必须映射到 issue id（同一缺陷不许换号）", PASS,
                _detail + "；跨轮无换号")

    # ---------- G19 报告必须由 json 真源重生成（HR-37 must_do 第 2 条，老板 11-25 20:24 已会签）----------
    # 背景：`last_report.md` 的 mtime 09:32、`_last_check.json` 的 mtime 16:32，差 7 小时。
    # 「告警消失」只说明有人把 md 对齐了，不说明这一项刚跑过 —— 报告可以脱离真源手改，
    # 整个验收结论就不可信。判据很硬：**md 的 mtime 早于 json 即 FAIL**（差 < 60s 视为同批产物）。
    # 这是改判定逻辑（L4），本条为 HR-37 的 must_do 第二条，老板已会签；第 27 轮起生效。
    _accept_dir = acc
    _json_p = _accept_dir / "_last_check.json"
    _md_p = _accept_dir / "last_report.md"
    G19_SINCE = 27
    if NN >= G19_SINCE:
        if not _json_p.exists():
            add("G19", "last_report.md 必须由 _last_check.json 重生成（md mtime 不许早于 json）",
                WARN, f"{_json_p.name} 不存在 → 无法核对（先跑 accept/render_last_report.py）")
        elif not _md_p.exists():
            add("G19", "last_report.md 必须由 _last_check.json 重生成（md mtime 不许早于 json）",
                FAIL, f"{_md_p.name} 不存在 → 报告缺失，跑 accept/render_last_report.py 重建")
        else:
            _jt, _mt = _json_p.stat().st_mtime, _md_p.stat().st_mtime
            _diff = _mt - _jt
            if _diff < -60:
                add("G19", "last_report.md 必须由 _last_check.json 重生成（md mtime 不许早于 json）",
                    FAIL, f"md mtime {__import__('datetime').datetime.fromtimestamp(_mt):%Y-%m-%dT%H:%M:%S}"
                          f" 早于 json mtime {__import__('datetime').datetime.fromtimestamp(_jt):%Y-%m-%dT%H:%M:%S}"
                          f"（差 {_diff:.0f}s，超过 60s 容差）→ 报告比真源旧，"
                          f"跑 accept/render_last_report.py 重生成")
            else:
                add("G19", "last_report.md 必须由 _last_check.json 重生成（md mtime 不许早于 json）",
                    PASS, f"md - json = {_diff:.1f}s（容差 60s 内）；真源 {_json_p.name}")

    # ---------- G20 探针发现的问题必须立账（v2.8.14 新增，治「自我发掘能力弱」）----------
    # 背景：G01–G19 检查的全是账本内部自洽（编号有没有换、字段在不在、报告是不是重生成的），
    # **没有一条问「产品本身是否可用」**。于是「模拟账户现金 −203,465 元、持仓 −800 份、
    # 对外汇总却写 cash=61,688 且 negative_positions={}」连续 20 多轮无人告警。
    # G20 不是「不许有红」——那会把发现变成永久红灯、训练所有人忽略红灯。
    # 它的判据是：**探针报出来的每一条 RED/BLOCKED，必须在本轮 task_card 或 issues 里立账**。
    # 立账即可过，修不修由推进门槛与里程碑管。
    G20_SINCE = 34
    if NN >= G20_SINCE:
        _sd = sd
        _pr = _sd / f"probe_report_{NN}.json"
        _pr_used = _pr
        _backfill_note = ""
        if not _pr.is_file():
            _cands = sorted(_sd.glob("probe_report_*.json"),
                            key=lambda p: p.stat().st_mtime, reverse=True)
            if _cands:
                _pr_used = _cands[0]
                _backfill_note = f"（本轮未跑探针，回退用 {_pr_used.name}，需下轮补跑）"
        if not _pr_used.is_file():
            add("G20", "探针发现的问题必须立账（RED/BLOCKED 不许无人认领）", FAIL,
                "找不到任何 probe_report_*.json → 本轮没有跑探针。跑 `python scripts/run_probes.py "
                f"--round {NN} --write`。探针不是可选项：没有它，本轮对产品是否可用一无所知")
        else:
            _pd = load(_pr_used)
            _bad = []
            if isinstance(_pd, dict):
                for _r in (_pd.get("results") or []):
                    if not isinstance(_r, dict):
                        continue
                    if str(_r.get("verdict")) in ("RED", "BROKEN", "BLOCKED"):
                        _bad.append((str(_r.get("probe")), str(_r.get("verdict"))))
            # 立账 = 本轮任务卡 / 草稿 / issues 里出现该探针编号
            _texts = []
            for _nm in (f"task_card_{NN}.json", f"task_card_draft_{NN}.json", f"issues_{NN}.json"):
                _f = _sd / _nm
                if _f.is_file():
                    try:
                        _texts.append(_f.read_text(encoding="utf-8", errors="replace"))
                    except Exception:
                        pass
            if not _texts:
                add("G20", "探针发现的问题必须立账（RED/BLOCKED 不许无人认领）", FAIL,
                    f"探针报告 {_pr_used.name} 有 {len(_bad)} 条待处理，但本轮既无 task_card 也无 "
                    f"issues → 无处立账{_backfill_note}")
            else:
                _blob = "\n".join(_texts)
                _unclaimed = [pid for pid, _v in _bad if pid and pid not in _blob]
                _reds = [pid for pid, v in _bad if v in ("RED", "BROKEN")]
                if _unclaimed:
                    add("G20", "探针发现的问题必须立账（RED/BLOCKED 不许无人认领）", FAIL,
                        f"{_pr_used.name} 共 {len(_bad)} 条待处理（RED {len(_reds)}），**无人认领** "
                        f"{_unclaimed}{_backfill_note} → 要么在 task_card_{NN} 里出 `PROBE-<编号>` 条目，"
                        "要么在 result.not_in_scope 写清为什么暂不处理")
                elif _bad:
                    add("G20", "探针发现的问题必须立账（RED/BLOCKED 不许无人认领）", PASS,
                        f"{_pr_used.name}：{len(_bad)} 条待处理（RED {len(_reds)}：{_reds}）"
                        f"已全部立账{_backfill_note}。⚠ 立账≠修好，收敛看里程碑")
                else:
                    add("G20", "探针发现的问题必须立账（RED/BLOCKED 不许无人认领）", PASS,
                        f"{_pr_used.name}：全部 GREEN，{_backfill_note or '产品层探针零红'}")

    # ---------- G21 同一轮 closed 不许有同义条（v2.8.16 新增，老板 22:1x 裁定）----------
    # 为什么加：r34 报 closed_count=14，而 14 条里 6 条在讲同一件事——
    #   A 组 R34-02/06/07/09 全是「distinct 1→12 + 双 sha 落盘」这一个动作的四种说法
    #   B 组 R33-01/10 全是同一条 `auto_ingest.py --selftest` 的输出
    # 协议 I.2 明令「禁拆同义条」，但 **G01 查的是 id 唯一，不是内容唯一**，没有任何闸门在查。
    # 后果：闭环数稳定虚增，min_per_close 掉到 0.85，把「账记碎了」误判成「在刷碎活」。
    #
    # 判据落在「证据命令」而不是「叙述相似度」上——实测叙述相似度抓不到 A 组
    # （R34-02 与 R34-06 只有 0.2–0.4），但命令骗不了人。
    # 全量验证器（verify_board / check.py / _loop_gate）设白名单，否则一定假红：
    #   verify_board 被 3 条闭环共用、check.py 被 2 条共用，那是合理分工不是拆条。
    #
    # 为什么升级 FAIL（HR-50，老板裁定）：
    #   「两条闭环共用一条命令」也可能是合理分工（同一命令验两个不同断言），
    #   机器分不清「拆条」和「分工」。所以先 WARN 观察一轮，由人确认零误伤后再升 FAIL。
    #   r35（evidence 格式，25 条闭环）与 r36（扁平 cmd 格式，16 条闭环，另做
    #   cmd→evidence 映射复跑）双口径比对均 0 重复组、零误伤 → 按裁定升 FAIL。
    #   白名单（全量验证器）保持不变，verify_board/check.py/_loop_gate 共用不许误报。
    # G21_SINCE=36：第 34 轮正在收尾、第 35 轮可能已在跑，从 36 起生效，避免半途换判据。
    G21_SINCE = 36
    if NN >= G21_SINCE:
        if not isinstance(recheck_doc, dict) or recheck_doc.get("__parse_error__"):
            add("G21", "同一轮 closed 不许有同义条（拆条虚增闭环数）", WARN,
                f"无 recheck_{NN}.json 或不可解析 → 无法核对同义条")
        else:
            try:
                import importlib.util as _ilu2
                _dp = (Path(__file__).resolve().parent.parent
                       / "scripts" / "check_duplicate_closures.py")
                _sp2 = _ilu2.spec_from_file_location("_najia_dup_closure", _dp)
                _dm = _ilu2.module_from_spec(_sp2)
                _sp2.loader.exec_module(_dm)
                _dup = _dm.analyze(recheck_doc.get("items") or [])
            except Exception as _e2:  # 探测器崩了不许当通过
                _dup = None
                add("G21", "同一轮 closed 不许有同义条（拆条虚增闭环数）", WARN,
                    f"同义条探测器异常：{type(_e2).__name__}: {_e2}")
            if _dup is not None:
                _g = _dup.get("duplicate_groups") or []
                if _g:
                    _txt = "；".join(f"{x['ids']} 共用 `{x['cmd'][:60]}`" for x in _g)
                    add("G21", "同一轮 closed 不许有同义条（拆条虚增闭环数）", FAIL,
                        f"{len(_g)} 组同义条：{_txt} → 闭环 {_dup['closed_count']} 条，"
                        f"去重后独立 {_dup['distinct_close_count']} 条。"
                        f"要么合并成一条，要么给每条补一条独立验证命令")
                else:
                    add("G21", "同一轮 closed 不许有同义条（拆条虚增闭环数）", PASS,
                        f"闭环 {_dup['closed_count']} 条，无同一条命令被 ≥2 条闭环共用")

    # ---------- G22 单位工时不许刷碎活（HR-94 / v2.8.24 新增）----------
    # 为什么加（2026-12-01 第 44 轮实测）：
    #   result_44 自报 round_elapsed_min=12.5、distinct_close_count=20
    #   → min_per_close = 0.62，即**平均 37 秒闭环一条**。
    #   `result_44.min_per_close_basis` 里脚本自己写着「目标<=2.7；<1.5 判刷碎活」，
    #   但 G01–G21 里**没有任何一条读这个数**。于是「每分钟干一点碎活」可以稳定 PASS，
    #   而老板看到的现象是「单位工作时间上不去」。
    #   ——指标算出来了却没人判，比没算更糟：它会让人以为「已经有人盯了」。
    #
    # 判据（三态）：
    #   <1.5      FAIL  刷碎活：闭环数是靠把一件活拆成极小动作凑出来的
    #   1.5–2.7   PASS  正常区间
    #   >2.7      WARN  效率偏低（不判造假，可能卡在等待/返工）
    #   缺失/非数值 WARN  效率不可判，必须立账
    #
    # 同时体检「耗时起点是否可信」：round_elapsed_src 若指向 task_card_draft_*，
    # 说明本轮没有正式卡、工时是从草稿文件 mtime 起算的（第 44 轮就是这样，
    # 而且那份草稿是人手跑 --write 生成的）→ 该数只能参考，不能当效率依据。
    _mpc = _elapsed = _distinct = None
    _esrc = ""
    if isinstance(res, dict):
        _mpc = res.get("min_per_close")
        _elapsed = res.get("round_elapsed_min")
        _distinct = res.get("distinct_close_count")
        _esrc = str(res.get("round_elapsed_src") or "")
    _draft_based = "task_card_draft" in _esrc
    _esrc_note = ("；⚠ 耗时起点取自草稿文件（本轮没有正式卡），该效率数只能参考"
                  if _draft_based else "")
    if not isinstance(_mpc, (int, float)) or isinstance(_mpc, bool):
        add("G22", "单位工时 min_per_close 必须 ≤2.7（<1.5 判刷碎活）", WARN,
            f"result_{NN}.json 的 min_per_close 缺失或非数值（实际={_mpc!r}）→ "
            f"效率不可判，这本身就是一条要立的账{_esrc_note}")
    else:
        _chk = (f"min_per_close={_mpc:.2f}（elapsed={_elapsed}′ / "
                f"distinct={_distinct} 条，即平均 {_mpc * 60:.0f} 秒一条）")
        if _mpc < 1.5:
            add("G22", "单位工时 min_per_close 必须 ≤2.7（<1.5 判刷碎活）", FAIL,
                _chk + "：低于 1.5 判「刷碎活」——一条闭环平均不到 90 秒，"
                       "闭环数是用把一件活拆成极小动作凑出来的。"
                       "报告首段必须写清为什么这么碎，以及完整的「批」是哪几件"
                       + _esrc_note)
        elif _mpc > 2.7:
            add("G22", "单位工时 min_per_close 必须 ≤2.7（<1.5 判刷碎活）", WARN,
                _chk + "：高于 2.7，效率偏低（不判造假，但要看是不是卡在等待或返工上）"
                + _esrc_note)
        else:
            add("G22", "单位工时 min_per_close 必须 ≤2.7（<1.5 判刷碎活）", PASS,
                _chk + _esrc_note)

    # ---------- G23 等效交付门槛（v2.8.25 / HR-96）----------
    # 病根一：协议 §H.4 与 §I.5 从 v2.8.20 起写着「closed_count ≥18 且
    # distinct_close_count ≥15 才允许推进 round」，但 G01–G22 里没有一条读它。
    # 实测 r45/46/47 = 13 / 9 / 6 条，三轮全部低于门槛，三轮全部 PASS 并推进了
    # round（44→45→46→47→48）。「门槛写在纸面上、闸门不查」＝ 没有门槛。
    #
    # 病根二（同一处两个数）：速查卡写「equivalent_closed ≥9 且 distinct ≥8」，
    # 正文写「≥18 / ≥15」。驱动读哪一边都能自证合格，等于两个门槛都失效。
    # 按 HR-82（老板回执「取代，门槛只看等效交付数」），唯一门槛是
    # equivalent_closed——它已扣掉包线拆件、跨轮重复、非交付条目三项水分。
    #
    # 本版（v2.8.26 · 老板回执 D3=B「按真交付降条数 + 半步单独计数」）改口径：
    # 原 24 条是按 3.68 分钟/条反算的，而实测 3.68 分钟/条那一轮（r47）只做了 6 条；
    # 做 28–38 条的轮次单条 0.7–1.2 分钟（r39=0.72）——那不是「用户能直接用的完整东西」。
    # G23 的 24 条与元规则 42 物理冲突：它逼驱动交半步。
    # 新口径：105 分钟 ÷ 8 分钟/条 ≈ 13，取 12。
    #   8 分钟是「一个能跑起来的完整交付」的下限经验值（含写代码+反例测试+贴证据）。
    # 同时新增半步检查：equivalent_closed 与 closed_count 的差额必须显式登记，
    #   不许把半步静默混进闭环（老板 D3=B 的第二句）。
    _EQ_MIN = 12
    _SPLIT_WARN = 6           # closed 比等效多出 6 条以上 → 半步过多（原 10 条太宽松）
    _cc = _dc = _eq = None
    if isinstance(res, dict):
        _cc = res.get("closed_count")
        if _cc is None and isinstance(res.get("closed"), list):
            _cc = len(res["closed"])
        _dc = res.get("distinct_close_count")
        _eq = res.get("equivalent_closed")
    _g23_bad = []
    if not isinstance(_eq, int) or isinstance(_eq, bool):
        _g23_bad.append(
            f"equivalent_closed 缺失或非整数（实际={_eq!r}）——HR-82 定它是唯一推进门槛，"
            f"不写这个数就没法判本轮到底交了几件真活")
    elif _eq < _EQ_MIN:
        _g23_bad.append(f"equivalent_closed={_eq} < {_EQ_MIN}")
    if _g23_bad:
        add("G23", f"等效交付数须 ≥{_EQ_MIN} 件（v2.8.26 · 真交付口径，只认 equivalent_closed）",
            FAIL,
            "；".join(_g23_bad) + f"。门槛随时间盒同步上调（60→105 分钟，9→{_EQ_MIN}）。"
            "若认为队列真空，须贴 backlog 未解冻=0 / HR 未 applied=0 / 探针 RED+BLOCKED=0 "
            "三个实测数并由人工裁定豁免——闸门只认数，不认理由。")
    else:
        _gap_cd = (_cc - _eq) if isinstance(_cc, int) and not isinstance(_cc, bool) else None
        if _gap_cd is not None and _gap_cd > _SPLIT_WARN:
            add("G23", f"等效交付数须 ≥{_EQ_MIN} 件（v2.8.26 · 真交付口径，只认 equivalent_closed）",
                WARN,
                f"equivalent_closed={_eq} 达标，但 closed_count={_cc} 比它多 {_gap_cd} 条——"
                f"差额是包线拆件/跨轮重复/非交付条目。连续两轮出现要查是不是在刷条数。")
        else:
            add("G23", f"等效交付数须 ≥{_EQ_MIN} 件（v2.8.26 · 真交付口径，只认 equivalent_closed）",
                PASS,
                f"equivalent_closed={_eq} 达标（门槛 {_EQ_MIN}）"
                + (f"；closed={_cc} / distinct={_dc} 仅作记录" if _cc is not None else ""))

    # ---------- G24 工时门槛（v2.8.25 / HR-97）----------
    # 病根：协议 §H.3 从 v2.8.3 起写着「<35 分钟不许收轮」，v2.8.20 提到「<52 分钟判
    # underload」，§1471 甚至写死了「提前收口的唯一合法理由＝队列真空，须贴三个数」。
    # 但这些全是文字。实测 r45/46/47 = 24.9 / 19.0 / 22.1 分钟（时间盒 60 分钟，
    # 利用率 37%），且 time_farmed 全 false、status 全 continue——规则有了、机判没有。
    _FLOOR_MIN, _BOX_MIN = 70, 105
    _g24_fail, _g24_warn = [], []
    _el = res.get("round_elapsed_min") if isinstance(res, dict) else None
    _src = str(res.get("round_elapsed_src") or "") if isinstance(res, dict) else ""

    # HR-91 正文：result 必须**声明** underload / underload_proof / early_close_reason，
    # 且声明不许与闸门实测打架。病根是「同一事实两套判据」——协议写了规则但没写机检字段，
    # 于是 result 里的 underload 变成一句没人核对的自述（r48 曾填 26/47/1，47 与任何口径都对不上）。
    # 这里让闸门自己数一遍，再拿声明去对；对不上就判红，而不是各说各话。
    _bl, _hr, _pb, _vac_note = _measure_queue_vacuum(sd, NN)
    _decl = res.get("underload") if isinstance(res, dict) else None
    _proof = res.get("underload_proof") if isinstance(res, dict) else None
    _measured_ul = bool(isinstance(_el, (int, float)) and not isinstance(_el, bool)
                        and _el < _FLOOR_MIN and (_bl or _hr or _pb))
    if not isinstance(_decl, bool):
        _g24_fail.append(f"缺 underload 字段或非 bool（实际={_decl!r}）——HR-91 强制三字段，"
                         f"缺字段不许当绿")
    elif _decl != _measured_ul:
        _g24_fail.append(f"underload 声明={_decl} 与闸门实测={_measured_ul} 不一致"
                         f"（闸门实测 {_vac_note}）——同一事实两套判据，以闸门实测为准")
    if not isinstance(_proof, dict):
        _g24_fail.append("缺 underload_proof（HR-91 强制三键："
                         "backlog_unfrozen / hr_unapplied / probes_red）")
    else:
        for _k, _v in (("backlog_unfrozen", _bl), ("hr_unapplied", _hr), ("probes_red", _pb)):
            if _k not in _proof:
                _g24_fail.append(f"underload_proof 缺 {_k}")
            else:
                try:
                    if int(_proof[_k]) != int(_v):
                        _g24_fail.append(f"underload_proof.{_k}={_proof[_k]} 与闸门实测 {_v} 不一致")
                except (TypeError, ValueError):
                    _g24_fail.append(f"underload_proof.{_k}={_proof[_k]!r} 非整数")
    if not isinstance(_el, (int, float)) or isinstance(_el, bool):
        _g24_fail.append(f"round_elapsed_min 缺失或非数值（实际={_el!r}）——协议 §H.2 要求实测，禁止估算")
    if not _src:
        _g24_fail.append("round_elapsed_src 缺失——没有起止文件对照，耗时数一律不可采信（协议 §H.2）")
    elif "task_card_draft" in _src:
        _g24_fail.append("耗时起点取自 task_card_draft_*（本轮没有正式卡）——该数只能参考，不能当工时依据")
    if isinstance(_el, (int, float)) and not isinstance(_el, bool):
        if _el < _FLOOR_MIN:
            # HR-91：提前收口的唯一合法理由＝队列真空。三数**由闸门自己数**，
            # 不信 result 里写的声明——否则「我贴了 0/0/0」就能提前收工，
            # 而这三个数恰好是最容易凭印象填的（r48 曾填 26/47/1，其中 47 与任何口径都对不上）。
            _bl, _hr, _pb, _vac_note = _measure_queue_vacuum(sd, NN)
            if _bl == 0 and _hr == 0 and _pb == 0:
                add("G24", f"单轮实质工作须撑到 {_FLOOR_MIN} 分钟以上（时间盒 {_BOX_MIN} 分钟）", PASS,
                    f"elapsed={_el} 分钟 < {_FLOOR_MIN}，但闸门实测队列真空（{_vac_note}）→ "
                    f"§H.4 的唯一例外成立，不判 underload")
                _el = _FLOOR_MIN          # 供后续条目引用，避免 G26 把它当成「时间不够」
            else:
                _g24_fail.append(f"round_elapsed_min={_el} < 硬底线 {_FLOOR_MIN} 分钟"
                                 f"（时间盒 {_BOX_MIN}，利用率仅 {_el / _BOX_MIN * 100:.0f}%）→ 判 underload；"
                                 f"闸门实测三数：{_vac_note}（三数全 0 才算队列真空，"
                                 f"声明不算，必须由闸门自己从真源数）")
        elif _el > _BOX_MIN:
            _g24_warn.append(f"round_elapsed_min={_el} > 时间盒 {_BOX_MIN} 分钟 → 超时收尾，"
                             f"下一轮有撞车风险（须登记到 skip_log，不许静默）")
    if _g24_fail:
        add("G24", f"单轮实质工作须撑到 {_FLOOR_MIN} 分钟以上（时间盒 {_BOX_MIN} 分钟）", FAIL,
            "；".join(_g24_fail) + "。提前收口的唯一合法理由＝队列真空，"
            "须贴 backlog 未解冻=0 / HR 未 applied=0 / 探针 RED+BLOCKED=0 三个实测数。"
            "严禁 sleep 凑时长（§H.3b：≥30 秒等待且该段 0 落盘 → time_farmed=true）。")
    elif _g24_warn:
        add("G24", f"单轮实质工作须撑到 {_FLOOR_MIN} 分钟以上（时间盒 {_BOX_MIN} 分钟）", WARN,
            "；".join(_g24_warn))
    else:
        add("G24", f"单轮实质工作须撑到 {_FLOOR_MIN} 分钟以上（时间盒 {_BOX_MIN} 分钟）", PASS,
            f"elapsed={_el} 分钟 / 时间盒 {_BOX_MIN} = 利用率 {_el / _BOX_MIN * 100:.0f}%；"
            f"{_vac_note}（三数阈值：均须=0 才算队列真空）；"
            f"underload 声明={_decl} 与闸门实测一致；耗时来源 {_src[:70]}")

    # ---------- G25 轮次碎片化（v2.8.25 / HR-98）----------
    # 病根（2026-12-02 主会话实测）：r45 17:14:50 收工 → r46 17:16:02 起（间隔 1.2 分钟）
    # → r47 17:37:33 起（间隔 2.5 分钟）。每轮 20 分钟就收、立刻开下一轮，
    # preflight / 读协议 / 生成卡片 / 跑闸门 / 写报告 这些固定开销被摊了 3 遍：
    # 66 分钟跑 3 轮共 28 条闭环，合成 1 轮的话开销只摊 1 遍。
    # 这才是「单位工时上不去」的机械成因——不是干得慢，是轮开得太碎。
    _gap = None
    try:
        _prev = load(sd / f"result_{NN - 1}.json")
        if isinstance(_prev, dict) and isinstance(res, dict):
            _pg, _cs = _prev.get("generated_at"), res.get("started_at")
            if _pg and _cs:
                _gap = (datetime.strptime(str(_cs)[:19], "%Y-%m-%dT%H:%M:%S")
                        - datetime.strptime(str(_pg)[:19], "%Y-%m-%dT%H:%M:%S")
                        ).total_seconds() / 60.0
    except Exception:
        _gap = None
    if _gap is None:
        add("G25", "轮间间隔须 ≥30 分钟（碎片化连跑会把固定开销摊多遍）", WARN,
            f"读不到 result_{NN - 1}.json 的 generated_at 或本轮 started_at → 间隔不可判")
    elif _gap < 30:
        add("G25", "轮间间隔须 ≥30 分钟（碎片化连跑会把固定开销摊多遍）", WARN,
            f"距上一轮收工仅 {_gap:.1f} 分钟 → 碎片化连跑：每轮都要重跑 preflight、"
            f"重读协议、重生成卡片、重跑闸门、重写报告。这些固定开销被摊了多遍，"
            f"而时间盒内的实质工作只有 {_el if isinstance(_el, (int, float)) else '?'} 分钟。"
            f"正确做法是把这几轮合并成一整轮跑满 {_BOX_MIN} 分钟。")
    else:
        add("G25", "轮间间隔须 ≥30 分钟（碎片化连跑会把固定开销摊多遍）", PASS,
            f"距上一轮收工 {_gap:.1f} 分钟，未碎片化")

    # ---------- G26 队列未吃完（v2.8.26 / 老板回执 D1=A）----------
    # 病根：老板要「每轮去解决所有任务」，而 v2.8.25 之前卡片被截断成 40–56 条，
    # 一轮只闭环 6–28 条，剩下的既不在卡上也不在任何人的视野里——「解决所有任务」
    # 变成一句没有任何检查支撑的口号。
    # v2.8.26 卡片改成全量队列（实测 81 条）。但**队列变全 ≠ 会被吃完**：
    # 若没有这一条，驱动照样可以只吃最前面 3 条柔软的活就收工，队列只是变好看。
    # 判据：只判 blocker（卡上 blocker 是一轮真吃得下的量，实测 6 条）。
    #   major 不判——80 条队列里 70 条是 major，一轮 12 条结构上吃不完，判了必红且无意义。
    # 分工：G24 管「时间够不够」，G26 管「时间够了活干完没有」。两者不重复罚。
    _g26_card = None
    for _nm in (f"task_card_{NN}.json", f"task_card_draft_{NN}.json"):
        _f = sd / _nm
        if _f.is_file():
            try:
                _g26_card = json.loads(_f.read_text(encoding="utf-8"))
                break
            except Exception:
                _g26_card = None
    if not isinstance(_g26_card, dict):
        add("G26", "卡上的 blocker 必须在本轮吃完（时间够了就不许剩）", WARN,
            f"本轮既无 task_card_{NN}.json 也无 task_card_draft_{NN}.json → 无卡可判。"
            f"正式卡缺失本身应由 driver 以 stop_reason=missing_card 停轮（HR-95），"
            f"这里只能给 WARN 不替它开脱")
    else:
        _ci = _g26_card.get("items") or []
        _blk = [str(x.get("id")) for x in _ci
                if isinstance(x, dict) and str(x.get("severity")) == "blocker" and x.get("id")]
        # 本轮闭环集合：result / recheck 的 closed + issues 里状态已终态的
        _done = set()
        if isinstance(res, dict):
            _done |= set(ids_of(res.get("closed"))) | set(ids_of(res.get("terminal")))
        if isinstance(recheck_doc, dict):
            _done |= set(ids_of(recheck_doc.get("closed")))
        _iss = load(sd / f"issues_{NN}.json")
        _iss_it = (_iss.get("issues") if isinstance(_iss, dict) else _iss) or []
        for _x in _iss_it:
            if isinstance(_x, dict) and str(_x.get("status", "")).lower() in (
                    "closed", "closed_by_dev", "done", "resolved", "verified"):
                if _x.get("id"):
                    _done.add(str(_x["id"]))
        _left = [b for b in _blk if b not in _done]
        # 卡上的 id 与交付的 id 常常不是同一套命名（卡写「PT-运行追踪最小闭环」，
        # 交付按动作拆成 BOARD-TRACE-COVERAGE / TRACE-FOCUS-TRISTATE / TRACE-DEEPINK…）。
        # 不加映射，G26 会把真做完的 blocker 当没做（r49 实测：5 条 blocker 全做完却仍报「5 条未闭环」）。
        # 但映射必须**可验**：只有当它声明的每一条证物 id 都真的在 _done 里，才承认该 blocker 已闭环。
        # 这样映射是「对账」而不是「免死金牌」——贴一张指向不存在证据的映射照样判红。
        _cmap = res.get("card_closure_map") if isinstance(res, dict) else None
        if isinstance(_cmap, dict):
            for _bid, _cov in _cmap.items():
                _cov = _cov if isinstance(_cov, list) else [_cov]
                _cov = [str(x) for x in _cov if x]
                if _cov and all(c in _done for c in _cov):
                    _done.add(str(_bid))
        _left = [b for b in _blk if b not in _done]
        _enough_time = isinstance(_el, (int, float)) and not isinstance(_el, bool) and _el >= _FLOOR_MIN
        if not _blk:
            add("G26", "卡上的 blocker 必须在本轮吃完（时间够了就不许剩）", PASS,
                "本轮卡上无 blocker，无剩活可判")
        elif not _left:
            add("G26", "卡上的 blocker 必须在本轮吃完（时间够了就不许剩）", PASS,
                f"卡上 {len(_blk)} 条 blocker 全部在本轮闭环")
        elif _enough_time:
            add("G26", "卡上的 blocker 必须在本轮吃完（时间够了就不许剩）", FAIL,
                f"时间已用 {_el:.0f} 分钟（≥{_FLOOR_MIN}），但卡上还有 {len(_left)} 条 blocker 没闭环："
                f"{_left[:8]}。这不是「时间不够」也不是「队列真空」——是挑软柿子。"
                f"剩余 {len(_left)} 条必须下一轮原样带回（队列稳定，不经轮转），且优先级高于一切 major。")
        else:
            add("G26", "卡上的 blocker 必须在本轮吃完（时间够了就不许剩）", WARN,
                f"卡上还有 {len(_left)} 条 blocker 未闭环 {_left[:8]}，但本轮只用 "
                f"{_el if isinstance(_el, (int, float)) else '?'} 分钟（<{_FLOOR_MIN}）→ "
                f"根因是时间不够，已由 G24 判红，此处不重复罚")

    # ---------- G27 非交付条目不许进 closed（HR-87 / v2.8.26 第 48 轮补建）----------
    _g27_closed = []
    if isinstance(res, dict):
        _g27_closed = res.get("closed") if isinstance(res.get("closed"), list) else []
    _g27_card = sd / f"task_card_{NN}.json"
    _g27_card_mt = _g27_card.stat().st_mtime if _g27_card.is_file() else None
    _g27_ev = []
    for _p in sorted(sd.glob(f"evidence_{NN}*.json")):
        try:
            _g27_ev.append((_p.name, _p.stat().st_mtime))
        except OSError:
            pass
    _wl_doc = load(sd / "gate_whitelist.json") or {}
    _wl = {k: v for k, v in _wl_doc.items() if not str(k).startswith("_")} \
        if isinstance(_wl_doc, dict) else {}
    _g27_verdict, _g27_detail = g27_judge(
        _g27_closed, _g27_card_mt, _g27_ev,
        (res.get("closed_count") if isinstance(res, dict) else None), _wl)
    add("G27", "非交付条目不许进 closed（说明类/REG/MC/审计镜像/事后补卡 五类）",
        _g27_verdict, _g27_detail
        + ("" if _g27_card_mt is not None else
           "；⚠ 无正式卡 task_card_%02d.json，第 ④ 类判据本轮无法执行（先 --promote）" % NN))

    # ---------- G28 post_gate_writes 必须复跑闸门（HR-92 / 第 48 轮补建）----------
    # v2.8.31 ③：post_gate_writes 的元素是「一次写入」，不是「一个文件」——
    # 同一个 loop_state.json 一小时内可能被写三次。旧红条写「共 N 个文件」会把
    # 3 次写入说成 3 个文件，读到的人会去找并不存在的两个文件。
    # 另：元素可能只有 `what`（描述）没有 `file`（路径），取名字必须 `file or what or '?'`，
    # 只取 `file` 的版本会打印一串 None，红条等于不可诊断。
    # 病根（HR-92 实测 r44）：16:06:51 判 PASS → 16:07:41 改 _last_check → 16:08:48 改
    # loop_state 并推进 round。PASS 验的是已不存在的快照。HR-92 原文叫它 G23，
    # 但 G23 已被「等效交付门槛」占用（同上撞号），本版落在 G28。
    _gp = (state_doc or {}).get("gate_passed_at") if isinstance(state_doc, dict) else None
    _pgw = (state_doc or {}).get("post_gate_writes") if isinstance(state_doc, dict) else None
    _gate_doc = load(sd / f"gate_{NN}.json") or {}
    _regates = _gate_doc.get("regate") if isinstance(_gate_doc, dict) else None
    if not _gp:
        add("G28", "闸门通过后若再改产物，必须复跑闸门并写 regate（HR-92）", WARN,
            "loop_state.gate_passed_at 缺失 → 无法判断 PASS 验的是不是最新快照（首轮启用时属正常）")
    elif not _pgw:
        add("G28", "闸门通过后若再改产物，必须复跑闸门并写 regate（HR-92）", PASS,
            f"闸门通过于 {_gp}，之后无写入 → PASS 对应的是最新快照")
    else:
        _last = max((str(x.get("at") or "") for x in _pgw if isinstance(x, dict)), default="")
        if isinstance(_regates, list) and _regates:
            _r_last = max((str(x.get("at") or "") for x in _regates if isinstance(x, dict)),
                          default="")
            if _r_last >= _last:
                add("G28", "闸门通过后若再改产物，必须复跑闸门并写 regate（HR-92）", PASS,
                    f"闸门通过于 {_gp}，之后写入 {len(_pgw)} 次（最新 {_last}），"
                    f"已复跑闸门（regate 最新 {_r_last}）")
            else:
                add("G28", "闸门通过后若再改产物，必须复跑闸门并写 regate（HR-92）", FAIL,
                    f"闸门通过于 {_gp}，之后又改了 {[str(x.get('file') or x.get('what') or '?')[:40] for x in _pgw][:6]}{'…（共 %d 条写入）' % len(_pgw) if len(_pgw) > 6 else ''}，"
                    f"但 gate_{NN}.json 的 regate 最新只到 {_r_last} → PASS 作废，须复跑")
        else:
            add("G28", "闸门通过后若再改产物，必须复跑闸门并写 regate（HR-92）", FAIL,
                f"闸门通过于 {_gp}，之后又改了 {[str(x.get('file') or x.get('what') or '?')[:40] for x in _pgw][:6]}{'…（共 %d 条写入）' % len(_pgw) if len(_pgw) > 6 else ''}，"
                f"且 gate_{NN}.json 无任何 regate 记录 → PASS 验的是已不存在的快照")

    # ---------- G29 风控传导完整性（v2.8.27 / 元规则 45：挂暴露不挂选择）----------
    # 病根（老板回执 D · DEC49-F-APPLY-MODE）：F 折减乘在个股分数上，实测 7 个交易日、
    # F 从 1.0 打到 0.70，发单金额**零变化**——系数被 min(w_target, 0.20) 吃掉了。
    # 「有开关」不等于「有传导」。判据实现见 g29_judge()；本节只负责取三个输入。
    _lim_p = Path(sd).resolve().parent.parent / "d" / "gate" / "limits.py"
    _lim_src = _lim_p.read_text(encoding="utf-8") if _lim_p.is_file() else ""
    _ev_txt = json.dumps(res.get("evidence") or {}, ensure_ascii=False) \
        if isinstance(res, dict) else ""
    _ev_txt += json.dumps(res.get("milestones") or [], ensure_ascii=False) \
        if isinstance(res, dict) else ""
    _g29_v, _g29_d = g29_judge(
        (res.get("closed") if isinstance(res, dict) else None) or [],
        _lim_src, _ev_txt)
    add("G29", "风控传导完整性：比例削减 + 档位实数（元规则 45）", _g29_v, _g29_d)

    # ---------- G30 看板闭环（v2.8.33 / 老板 2026-12-03 11:42 回执"设置"）----------
    # 病根：backlog 若只写不改，两周后就与 state/loop 对不上，重演「两处不一致」。
    # 判据必须同时验「认领 -> 执行 -> 回执」三端，缺一端就是假闭环。
    # 检查器只读：调用 --check 不改看板状态，符合「检查者不改被检对象」。
    _bs = res.get("backlog_sync") if isinstance(res, dict) else None
    _claim = load(sd / f"backlog_claim_{NN}.json")
    _receipt = load(sd / f"backlog_receipt_{NN}.json")
    _problems = []
    if not isinstance(_bs, dict):
        _problems.append("result 缺 backlog_sync 声明")
    else:
        if _bs.get("check_exit") != 0:
            _problems.append("backlog_sync.check_exit != 0（实际 {0!r}）".format(_bs.get("check_exit")))
        if not str(_bs.get("check_out") or "").strip():
            _problems.append("backlog_sync 缺 check_out 真实输出")
    if not isinstance(_claim, dict) or not (_claim.get("claimed") or []):
        _problems.append("缺 backlog_claim_{0}.json 或认领为空".format(NN))
    if not isinstance(_receipt, dict) or not (_receipt.get("receipts") or []):
        _problems.append("缺 backlog_receipt_{0}.json 或无回执".format(NN))
    else:
        _bad = [x for x in _receipt["receipts"] if not x.get("cmd") or not x.get("out")]
        if _bad:
            _problems.append("{0} 条回执缺命令或输出（不许只写『已做完』）".format(len(_bad)))
    # 真跑一次只读 check（不依赖自报）：脚本缺失视为无法判定，不误判为通过
    _chk_py = Path(__file__).resolve().parent.parent / "scripts" / "sync_backlog.py"
    _chk_real = "skip"
    if _chk_py.is_file():
        import subprocess as _sp
        try:
            _r = _sp.run([sys.executable, str(_chk_py), "--check"],
                         cwd=str(Path(__file__).resolve().parents[2]),
                         capture_output=True, text=True, timeout=30)
            _chk_real = _r.returncode
            if _r.returncode != 0:
                _problems.append("实跑 sync_backlog.py --check exit={0}: {1}".format(
                    _r.returncode, (_r.stdout or _r.stderr)[-160:]))
        except Exception as _e:                                    # noqa: BLE001
            _problems.append("sync_backlog.py --check 无法执行：{0}".format(_e))
    else:
        _problems.append("scripts/sync_backlog.py 不存在（无法验证两账一致）")
    if NN < 51:
        # 祖父条款：G30 自 r51（v2.8.33 生效轮）起强制；历史轮复核不追溯，只提示
        _g30_v = WARN
        _g30_d = "G30 自 r51 起生效（老板 2026-12-03 11:42 回执），本轮 {0} 不追溯".format(NN)
    else:
        _g30_v = PASS if not _problems else FAIL
        _g30_d = ("看板认领/回执三端齐全；--check 实跑 exit={0}；认领 {1} 条 / 回执 {2} 条"
                  .format(_chk_real,
                          len((_claim or {}).get("claimed") or []) if isinstance(_claim, dict) else 0,
                          len((_receipt or {}).get("receipts") or []) if isinstance(_receipt, dict) else 0)
                  if not _problems else "；".join(_problems))
    add("G30", "每轮必须认领看板待办 + 回执写回 + --check 通过（老板 11:42 回执）", _g30_v, _g30_d)

    # ---------- G31 轮次两账一致性（HR-124 选项 A · 老板 2026-12-04 拍板）----------
    # 老板原话：「以 result_*.json 为准，产物是事实、状态是缓存。」
    # 历史事故：本轮开工时 loop_state.round 停在 54，而 state/loop 里已有 result_56.json，
    # 差 2 轮、没有任何闸门发现。现在把「差多少」变成一条红灯。
    # 判据刻意允许「滞后恰好一轮」（= 本轮 result_NN 已写、round 尚未推进的正常时序），
    # 否则每轮都会在推进前红一次，人就会习惯性忽略它 —— 那等于没有闸门。
    try:
        import glob as _g31_glob
        import re as _g31_re
        _g31_nums = []
        for _p in _g31_glob.glob(str(Path(sd) / "result_*.json")):
            _m = _g31_re.match(r".*result_(\d+)\.json$", _p)
            if _m:
                _g31_nums.append(int(_m.group(1)))
        _g31_ls = json.loads((Path(sd) / "loop_state.json").read_text(encoding="utf-8-sig"))
        _g31_lr = _g31_ls.get("round")
        _g31_mx = max(_g31_nums) if _g31_nums else None
        if _g31_mx is None:
            _g31_v = FAIL
            _g31_d = "state/loop 下没有任何 result_*.json → 无法判定，不许当一致"
        elif _g31_lr == _g31_mx:
            _g31_v = PASS
            _g31_d = "两账一致：loop_state.round={0} == max(result)={0}".format(_g31_lr)
        elif _g31_lr == _g31_mx - 1:
            _g31_v = WARN
            _g31_d = ("loop_state.round={0} < max(result)={1}，差 1 → 本轮产物已写盘、轮次尚未推进"
                      "（正常时序）。若本轮闸门 PASS，收口时跑 "
                      "scripts/align_loop_round.py --write 对齐。"
                      .format(_g31_lr, _g31_mx))
        else:
            _g31_v = FAIL
            _g31_d = ("两账不一致：loop_state.round={0} / max(result)={1}（差 {2:+d}）"
                      "→ 跑 scripts/align_loop_round.py --write 对齐；不许手改数字消红"
                      .format(_g31_lr, _g31_mx, (_g31_mx - int(_g31_lr or 0))))
    except Exception as _g31_exc:                                # noqa: BLE001
        _g31_v = FAIL
        _g31_d = "G31 读账失败：{0}: {1}（读不到就不许当一致）".format(
            type(_g31_exc).__name__, _g31_exc)
    add("G31", "轮次两账必须一致（loop_state.round vs max result 编号）· HR-124", _g31_v, _g31_d)

    # ---------- 汇总 ----------
    n_pass = sum(1 for c in checks if c["verdict"] == PASS)
    n_warn = sum(1 for c in checks if c["verdict"] == WARN)
    n_fail = sum(1 for c in checks if c["verdict"] == FAIL)

    for c in checks:
        mark = {"PASS": "[PASS]", "WARN": "[WARN]", "FAIL": "[FAIL]"}[c["verdict"]]
        print(f"{mark} {c['id']} {c['name']}")
        print(f"        {c['detail']}")
    print("")
    verdict = "FAIL" if n_fail else "PASS"
    print(f"GATE RESULT: {verdict}  (PASS={n_pass} WARN={n_warn} FAIL={n_fail})  round={NN}")

    out = {
        "round": NN,
        "state_dir": str(sd),
        "generated_at": __import__("datetime").datetime.now().astimezone().isoformat(),
        "verdict": verdict,
        "checks": checks,
        "summary": {"PASS": n_pass, "WARN": n_warn, "FAIL": n_fail},
    }
    if args.json_out:
        _write_gate_json(Path(args.json_out), out)
        print(f"JSON -> {args.json_out}")

    # ---------- G28 账本接线（v2.8.33 · r56 补，元规则 47）----------
    # 为什么放在闸门里而不是「让驱动记得跑脚本」：
    # 2026-12-03 实测，scripts/r49_close_round.py 把轮次写死在 49，第 50 轮起永远跑不了，
    # 于是 loop_state.post_gate_writes 恒为空、G28 永远读到「之后无写入 → PASS 有效」。
    # r56 新写的 scripts/g28_bookkeeping.py 如果也只靠人工调用，就是同一个坑的第二遍：
    # 模块存在 ≠ 已接线。**谁写 gate_<NN>.json，谁就必须顺手把账本刷新**，
    # 这样「本轮的闸门结论」和「账本知道的结论」不会再分家。
    # 落账失败只 WARN，不改闸门 verdict —— 但它会立刻被 P24 抓红，不会静默。
    try:
        _sd = Path(sd)
        _gj = _sd / f"gate_{NN}.json"
        if not (args.json_out and Path(args.json_out).resolve() == _gj.resolve()):
            _write_gate_json(_gj, out)
        sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
        import g28_bookkeeping
        _rc = g28_bookkeeping.main(["--round", str(NN), "--state-dir", str(_sd)])
        print(f"[G28 账本] 已落账 round={NN} verdict={verdict}（g28_bookkeeping exit={_rc}）")
    except SystemExit as _exc:
        print(f"[WARN] G28 账本落账被中止：exit={_exc.code}（P24 会判红）")
    except Exception as _exc:                                   # noqa: BLE001
        print(f"[WARN] G28 账本落账失败：{type(_exc).__name__}: {_exc}（P24 会判红）")

    return 1 if n_fail else 0


if __name__ == "__main__":
    sys.exit(main())
