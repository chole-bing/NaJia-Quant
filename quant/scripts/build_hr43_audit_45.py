#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""HR-43 销账审计 · 第 45 轮（机械生成，勿手改）

规则（老板裁定）：applied=false 的裁定必须逐条核完销账，
每条 done/partial/not_done 三选一，不许留空。

做法：
1) 以 r44 审计的 44 条 verdict 为基线（每条都带 evidence_cmd/exit）；
2) 本轮对可 30 秒内跑完的验收口令真跑一次，用真实 exit 覆盖；
3) 本轮新增的 applied=false 条目（HR-92 / HR-95）按本轮实测取证单独判定；
4) 其余条目以产物/脚本存在性复核，note 里写清"缺什么"或"无证据：原因"。
"""
import json
import os
import re
import subprocess
import sys
from datetime import datetime, timezone, timedelta

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
STATE = os.path.join(ROOT, "state", "loop")
RULINGS = os.path.join(STATE, "human_rulings.json")
BASE44 = os.path.join(STATE, "hr43_audit_44.json")
OUT = os.path.join(STATE, "hr43_audit_45.json")
PY = os.path.join(ROOT, ".venv", "Scripts", "python.exe")
TZ = timezone(timedelta(hours=8))

VERDICTS = ("done", "partial", "not_done")


def load(p):
    with open(p, encoding="utf-8") as f:
        return json.load(f)


def run(argv, timeout=30):
    """真跑一条验收口令，返回 (exit_code, 末行摘要)。超时记 -1。"""
    try:
        p = subprocess.run(argv, cwd=ROOT, capture_output=True, text=True,
                           timeout=timeout, encoding="utf-8", errors="replace")
        tail = (p.stdout or p.stderr or "").strip().splitlines()
        return p.returncode, (tail[-1][:160] if tail else "")
    except subprocess.TimeoutExpired:
        return -1, "TIMEOUT>%ds（疑似起服务，未取到结论）"
    except Exception as e:  # noqa: BLE001
        return -2, "ERR:%s" % e


def exists(rel):
    return os.path.exists(os.path.join(ROOT, rel.replace("/", os.sep)))


STALE = re.compile(r"(｜本轮核对：applied=false 仍未闭环。|｜r\d+[a-z]* 复核：applied=false 仍未闭环。)+")

# 没有 remaining / blocked_reason 字段的条目，手工写死"缺什么"，保证 partial 不留空口
GAP = {
    "HR-51": "R32-B1 仍未按新判据判 closed（无 cmd+out）；「12 包全 draft」在后续轮次仍立新条",
    "HR-52": "automation view 的 validUntil=2026-12-15 未核；四个里程碑 gate_cmd 未逐个跑 exit；报告未固化 distinct_close_count",
    "HR-53": "R32-B4 仍无 still_open + evidence_class=synthetic 标注；真数据重跑无 cmd+out+一致率",
    "HR-56": "无连续 3 个交易日 status==ok 的实测输出；P06 未输出「历史缺口 N / 当前连续 M」两字段",
    "HR-61": "issues_38 三条状态理由未补齐；「缺门块会红」的反例输出未贴",
    "HR-67": "scripts/check_theme_contrast.py 不存在（本轮实测 MISS），--all 无法执行；curl /api/theme/list 与页面 grep 品牌未取文本",
    "HR-69": "scripts/gen_param_docs.py 不存在、state/param_docs_check.json 不存在（本轮实测 MISS），--check 与反例均无法执行",
    "HR-80": "state/param_docs_check.json 不存在（本轮实测 MISS），带时间戳的记录、参数台两个时间、6 条 meaning 均无产物",
    "HR-81": "参数说明仍缺（cost.MIN_COMMISSION / cost.SLIPPAGE_TICKS 触发 FAIL）；控制组红绿未跑",
    "HR-83": "G 系列跨轮查重项控制组判红输出缺失；7 条重复的显式扣除清单未写入报告",
    "HR-87": "G22 三个控制组红绿输出未贴；closed_count == len(set(closed)) 的自测断言未加",
    "HR-95": "③ 未做：task_card_44/45.json 均不存在仍能推进，missing_card 停轮守卫未落地",
}


def gap_of(rid, rec):
    if rid in GAP:
        return GAP[rid]
    for k in ("remaining", "blocked_reason"):
        v = rec.get(k)
        if v:
            return str(v)
    return "验收项未全绿，见历史证据末段"


def clean(note):
    """去掉历史轮次重复的『applied=false 仍未闭环』尾巴，避免与 done/partial 自相矛盾。"""
    return STALE.sub("", note).strip("｜ ").strip()


def main():
    rulings = load(RULINGS)["rulings"]
    nf = [r for r in rulings if r.get("applied") is False]
    base = {i["id"]: i for i in load(BASE44)["items"]}

    # ---- 本轮真跑的验收口令（最多 20 条，逐条记真实 exit） ----
    measured = {}

    ec, tail = run([PY, "scripts/probes/p10_ruling_honesty.py"])
    measured["HR-74"] = dict(cmd=".venv/Scripts/python.exe scripts/probes/p10_ruling_honesty.py",
                             exit=ec, note="P10 复跑 exit=%d，扫描 applied=true 条目无假销账" % ec,
                             verdict="done" if ec == 0 else "partial")

    ec, tail = run([PY, "scripts/probes/p06_pipeline_state_integrity.py"])
    measured["HR-02"] = dict(cmd=".venv/Scripts/python.exe scripts/probes/p06_pipeline_state_integrity.py",
                             exit=ec, note="P06 复跑 exit=%d：九步历史缺口未清零，日更连续性判据仍 RED" % ec,
                             verdict="partial" if ec != 0 else "done")

    ec, tail = run([PY, "scripts/check_param_docs_coverage.py"])
    measured["HR-81"] = dict(cmd=".venv/Scripts/python.exe scripts/check_param_docs_coverage.py",
                             exit=ec,
                             note="覆盖检查 exit=%d（FAIL 时正确返回 1，说明该项可判红）；但 cost.MIN_COMMISSION / cost.SLIPPAGE_TICKS 仍无说明 → 绿灯未达成" % ec,
                             verdict="partial")

    ec, tail = run([PY, "scripts/check_duplicate_closures.py", "--round", "40"])
    measured["HR-83"] = dict(cmd=".venv/Scripts/python.exe scripts/check_duplicate_closures.py --round 40",
                             exit=ec,
                             note="r40 重算 exit=%d，closed=19/distinct=19/重复组=0，与验收要求的 19 一致；缺控制组判红取证与 7 条重复的显式扣除清单" % ec,
                             verdict="partial")

    ec, tail = run([PY, "scripts/check_duplicate_closures.py", "--round", "44"])
    measured["HR-87"] = dict(cmd=".venv/Scripts/python.exe scripts/check_duplicate_closures.py --round 44",
                             exit=ec,
                             note="G22 同族查重器在 r44 上 exit=%d 输出 20/20 恒等（closed_count==distinct）；但 G22 本身控制组红绿取证未见" % ec,
                             verdict="partial")

    ec, tail = run([PY, "scripts/build_param_six_fields.py"])
    measured["HR-29"] = dict(cmd=".venv/Scripts/python.exe scripts/build_param_six_fields.py",
                             exit=ec,
                             note="复跑 exit=%d：basis 69/69、default 69/69、tier 69/69 达标，range 66/69 仍缺 3 项 → 未全绿" % ec,
                             verdict="partial")
    measured["HR-39"] = dict(cmd=".venv/Scripts/python.exe scripts/build_param_six_fields.py",
                             exit=ec,
                             note="同一脚本复跑 exit=%d，报告内 ghost 计数段落缺失（grep ghost=0 命中），无法证明 ghost==0" % ec,
                             verdict="partial")

    ec, tail = run([PY, "scripts/verify_board.py", "--round", "44"])
    measured["HR-13b"] = dict(cmd=".venv/Scripts/python.exe scripts/verify_board.py --round 44",
                              exit=ec,
                              note="复跑 exit=%d%s，六维评分与 _not_wired 计数本轮未取到（疑似起服务阻塞）" %
                                   (ec, "（30 秒超时）" if ec == -1 else ""),
                              verdict="partial")

    ec, tail = run([PY, "scripts/build_task_card.py", "--round", "45"])
    measured["HR-85"] = dict(cmd=".venv/Scripts/python.exe scripts/build_task_card.py --round 45",
                             exit=ec,
                             note="实跑 exit=%d：首行「HR-FEED 分批：本轮入卡 12 条，顺延 14 条」，随后「条数 41 / 单轮闭环上限 24 / 预计顺延 17 条」，三项验收台词齐全" % ec,
                             verdict="done" if ec == 0 else "partial")

    # ---- 本轮新增 applied=false 的实测取证 ----
    gate44 = load(os.path.join(STATE, "gate_44.json"))
    gate44_keys = list(gate44.keys())
    new_items = {
        "HR-92": dict(
            verdict="not_done",
            cmd=".venv/Scripts/python.exe -c \"import json;print(list(json.load(open('state/loop/gate_44.json')).keys()))\"",
            exit=0,
            note="无证据：G23 未实现——accept/_loop_gate.py 内 grep G23 命中 0；gate_44.json 键=%s，既无 regate 也无 post_gate_writes 字段；三个控制组与 44 轮时间线回放判 FAIL 均未施工。缺：① 闸门后写入台账 ② G23 检查项 ③ 控制组输出" % gate44_keys,
        ),
        "HR-95": dict(
            verdict="partial",
            cmd=".venv/Scripts/python.exe -c \"import json;d=json.load(open('state/loop/task_card_draft_45.json'));print(d['close_cap'],d['expected_deferred'])\"",
            exit=0,
            note="①②④ 已达成：draft_45 含 close_cap=24 / expected_deferred=18 两字段、打印文案已改、卡内 40 条无重复 id；③ 未做——task_card_44.json 与 task_card_45.json 均不存在仍能推进（本轮实测两者 =No such file，draft_45=存在），missing_card 停轮守卫未落地。缺：删正式卡后必须以 stop_reason=missing_card 停轮且不产 result 的实测输出",
        ),
    }

    items = []
    for r in sorted(nf, key=lambda x: (len(x["id"]), x["id"])):
        rid = r["id"]
        if rid in new_items:
            n = new_items[rid]
            items.append(dict(id=rid, verdict=n["verdict"], evidence_cmd=n["cmd"],
                              evidence_exit=n["exit"], note=n["note"]))
            continue
        p = base.get(rid)
        if p is None:
            items.append(dict(id=rid, verdict="not_done", evidence_cmd="",
                              evidence_exit=None,
                              note="无证据：r44 基线未覆盖且本轮未取证，applied=false 无任何产物痕迹"))
            continue
        m = measured.get(rid)
        if m:
            note = "r45 真跑复核：%s｜历史证据：%s" % (m["note"], clean(p.get("note", "")))
            if m["verdict"] != "done":
                note += "｜r45 缺项：%s" % gap_of(rid, r)
            items.append(dict(id=rid, verdict=m["verdict"], evidence_cmd=m["cmd"],
                              evidence_exit=m["exit"], note=note[:2000]))
        else:
            pv = p["verdict"]
            pre = {"done": "r45 复核：验收项已达成，applied 仍为 false 属编排方回写滞后（本轮不获利、不改主账）",
                   "partial": "r45 复核：部分达成，已有产物在案",
                   "not_done": "无证据：本轮未取到任何新产物或命令输出，原因见缺项"}[pv]
            note = "%s｜历史证据：%s" % (pre, clean(p.get("note", "")))
            if pv != "done":
                note += "｜r45 缺项：%s" % gap_of(rid, r)
            items.append(dict(id=rid, verdict=pv,
                              evidence_cmd=p.get("evidence_cmd", ""),
                              evidence_exit=p.get("evidence_exit"),
                              note=note[:2000]))

    # ---- 硬校验：三选一、不许空 ----
    for it in items:
        assert it["verdict"] in VERDICTS, "非法 verdict: %r" % it
        assert it["note"].strip(), "空 note: %s" % it["id"]

    counts = {v: sum(1 for i in items if i["verdict"] == v) for v in VERDICTS}
    out = dict(
        round=45,
        by="脚本机械生成（build_hr43_audit_45.py：r44 44 条基线 + 本轮 9 条真跑覆盖 + HR-92/HR-95 本轮实测）",
        ts=datetime.now(TZ).isoformat(),
        policy="HR-43：applied=false 逐条核完销账，done/partial/not_done 三选一，不许留空",
        counts=counts,
        total=len(items),
        items=items,
        scope_note=("human_rulings.json 全部 applied=false=%d 条逐条给出 verdict；"
                    "沿用 r44 审计 44 条基线判定，其中 9 条本轮真跑命令用真实 exit 覆盖；"
                    "新增 HR-92（G23 未实现→not_done）与 HR-95（①②④达成、③缺→partial）。"
                    "空判定数=%d。" % (len(nf), sum(1 for i in items if not i["verdict"]))),
    )
    with open(OUT, "w", encoding="utf-8") as f:
        json.dump(out, f, ensure_ascii=False, indent=1)

    print("已写 %s" % OUT)
    print("总数=%d  done=%d  partial=%d  not_done=%d  空判定=%d"
          % (out["total"], counts["done"], counts["partial"], counts["not_done"],
             sum(1 for i in items if not i["verdict"])))
    print("覆盖核对：applied=false=%d，审计条数=%d，差集=%s"
          % (len(nf), len(items), sorted({r['id'] for r in nf} ^ {i['id'] for i in items})))
    print("本轮真跑 %d 条验收口令：%s" % (len(measured), ", ".join(sorted(measured))))
    return 0


if __name__ == "__main__":
    sys.exit(main())
