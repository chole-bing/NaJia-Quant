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


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--round", type=int, required=True, help="本轮编号 NN")
    ap.add_argument("--state-dir", default=None, help="默认 quant/state/loop")
    ap.add_argument("--json", dest="json_out", default=None, help="把结果写成 JSON")
    args = ap.parse_args()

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

    # ---------- G07 baseline 自洽 ----------
    st = (baseline_doc or {}).get("selftest") if isinstance(baseline_doc, dict) else None
    if not isinstance(st, dict) or "total" not in st:
        add("G07", "baseline 自洽 pass+len(failed)==total", WARN, "baseline.json 无 selftest 段")
    else:
        total = st.get("total")
        passed = st.get("pass")
        failed = st.get("failed") or []
        if isinstance(total, int) and isinstance(passed, int):
            ok = (passed + len(failed)) == total
            add("G07", "baseline 自洽 pass+len(failed)==total",
                PASS if ok else FAIL,
                f"{passed}+{len(failed)}={passed + len(failed)} vs total={total}")
        else:
            add("G07", "baseline 自洽 pass+len(failed)==total", WARN,
                f"字段类型异常 total={total!r} pass={passed!r}")

    # ---------- G08 复核轮覆盖（若有 recheck）----------
    if recheck_doc is None:
        add("G08", "recheck 覆盖 issues 的 open/doing", WARN,
            f"无 recheck_{NN}.json（快轮未跑复核轮，闭环结论未经独立验证）")
    else:
        rids = set(ids_of((recheck_doc or {}).get("items")))
        target = set(issue_open_doing) or set(issue_ids)
        lack = sorted(target - rids)
        add("G08", "recheck 覆盖 issues 的 open/doing",
            FAIL if lack else PASS,
            f"未被复核（按 still_open 计）：{lack}" if lack else f"{len(rids)} 条全覆盖")

    # ---------- G09 裁定已出是否已执行 ----------
    need_exec = False
    if ruling_doc and isinstance(ruling_doc, dict):
        for r in ruling_doc.get("rulings") or []:
            if isinstance(r, dict):
                ch = str(r.get("choose", "")).strip()
                if ch and ch not in ("defer_to_human", "kick_back"):
                    need_exec = True
                    break
    if need_exec and not (ruling_doc or {}).get("executed"):
        add("G09", "裁定已出 → executed 必须为 true", WARN,
            "有可执行裁定但 executed=false（可能断在 5.5→5.6 之间，或留给下一轮补执行）")
    else:
        add("G09", "裁定已出 → executed 必须为 true", PASS,
            "无需执行或已回写 executed=true")

    # ---------- G10 escalate 字段完整 ----------
    bad_esc = [i for i in issue_ids if issue_esc.get(i) not in ("L1", "L2", "L3")]
    add("G10", "每条 issue 必须有 escalate ∈ {L1,L2,L3}",
        FAIL if bad_esc else PASS,
        f"缺失/非法：{bad_esc}" if bad_esc else f"{len(issue_ids)} 条齐全")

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
        Path(args.json_out).write_text(json.dumps(out, ensure_ascii=False, indent=2),
                                       encoding="utf-8")
        print(f"JSON -> {args.json_out}")

    return 1 if n_fail else 0


if __name__ == "__main__":
    sys.exit(main())
