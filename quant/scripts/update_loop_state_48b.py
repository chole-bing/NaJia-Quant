# -*- coding: utf-8 -*-
"""第 48 轮（第二次尝试）收轮：按闸门实跑结果回写 loop_state.json。

为什么要单独一个脚本，而不是手改 JSON：
  1. G12 要求「recheck 判 still_open 的 id 必须出现在 loop_state.consecutive_open 里」，
     手改漏一条就红，且下次重跑没人能复现我改了哪几处；
  2. G28（HR-92）要求「闸门后改产物必须复跑并写 regate」——本脚本把改了什么写进
     post_gate_writes，复跑闸门时 G28 才有得对；
  3. round 只有 GATE RESULT == PASS 才许推进，否则红条必须**原文**带回下一轮
     （不许改历史文件消红，也不许改判据）。

用法：
    .venv\\Scripts\\python.exe scripts/update_loop_state_48b.py
"""
from __future__ import annotations

import json
from datetime import datetime
from pathlib import Path

QUANT = Path(__file__).resolve().parents[1]
SD = QUANT / "state" / "loop"
NN = 48
NOW = datetime.now().astimezone()
NOW_S = NOW.isoformat(timespec="seconds")


def load(p: Path) -> dict:
    return json.loads(p.read_text(encoding="utf-8-sig"))


def dump(p: Path, d: dict) -> None:
    p.write_text(json.dumps(d, ensure_ascii=False, indent=1), encoding="utf-8")


def main() -> int:
    st = load(SD / "loop_state.json")
    gate = load(SD / f"gate_{NN}.json")
    res = load(SD / f"result_{NN}.json")
    rc = load(SD / f"recheck_{NN}.json")

    items = rc.get("items") or []
    still_open = sorted({str(x.get("id")) for x in items
                         if str(x.get("verdict")) == "still_open" and x.get("id")})
    closed = sorted({str(x.get("id")) for x in items
                     if str(x.get("verdict")) in ("closed", "done", "fixed") and x.get("id")})

    # ---- 熔断计数：still_open 全部 +1（首次即 1），已闭环的从表里摘掉（解冻）
    # 幂等：同一轮重跑本脚本不许再加一次（教训来自 r48a——拿现值 +1，脚本重跑就重复计数）
    co = {str(k): v for k, v in (st.get("consecutive_open") or {}).items()}
    before = len(co)
    already = st.get("consecutive_open_at_round") == NN
    unfrozen = [k for k in list(co) if k in set(closed)]
    for iid in still_open:
        if iid not in co:
            # 本轮后补立账的新条目：即使本轮已计过一次，也必须让它进熔断表，
            # 否则 G12 会判「判仍开却没进计数」——那是真漏洞，不是记账瑕疵。
            co[iid] = 1
        elif not already:
            co[iid] = int(co[iid]) + 1
    if not already:
        for k in unfrozen:
            co.pop(k, None)
        st["consecutive_open_at_round"] = NN
    st["consecutive_open"] = co

    # ---- 闸门结论照抄，不改写
    verdict = gate.get("verdict")
    summary = gate.get("summary") or {}
    reds = [{"id": c["id"], "name": c["name"], "detail": c["detail"]}
            for c in gate.get("checks", []) if c.get("verdict") == "FAIL"]

    st["round"] = NN if verdict != "PASS" else NN + 1
    st["status"] = "continue"
    st["last_round_verdict"] = verdict
    st["stop_reason"] = "gate_fail_not_advanced" if verdict != "PASS" else None
    st["last_run_at"] = NOW_S
    st["updated_at"] = NOW_S
    st["heartbeat_at"] = NOW_S
    st["protocol_version"] = "v2.8.27"
    st[f"round{NN}_gate"] = {
        "verdict": verdict, "summary": summary, "at": gate.get("generated_at"),
        "cmd": f".venv\\Scripts\\python.exe accept/_loop_gate.py --round {NN}",
    }
    # 红条原文带回（下一轮 issues 直接复用，不许改判据消红）
    st["gate_red_carried"] = reds
    st["must_carry"] = ["PROBE-P11", "NF56-HR-56", "NF75-HR-75", "MC-P11-OBS",
                        "MC-PKG-POOL", "NF92-HR-92", "PARAMS-PAGE-GAP",
                        "MC-CONCURRENT-WRITER"]
    st["must_carry_notes"] = {
        "PROBE-P11": "转正需老板书面批（HR-65）；decision_48b.html 四选项待勾；禁自改 f_dry_run",
        "NF56-HR-56": "需 12-02 收盘后九步，凑满连续 3 天",
        "NF75-HR-75": "F 观察台账 1/10 个交易日，每日追加",
        "MC-P11-OBS": "观察期护栏：禁改 f_dry_run / 禁改公式 / 禁估数",
        "MC-PKG-POOL": "包池 20 包 = 16 份配置；扩池只走 c/expand_pool.py",
        "NF92-HR-92": "闸门后改产物必须复跑并写 regate（本轮 regate 见 gate_48.json）",
        "PARAMS-PAGE-GAP": "参数台缺口的入口未补；清册 docs/param_ui_gap.md（22 结构 / 5 locked / 13 该补）待老板勾",
        "MC-CONCURRENT-WRITER": "同目录有第二个写者；需老板定「是否允许并发、工时怎么归属」",
    }
    st[f"round{NN}_note"] = (
        f"第二次尝试收轮。GATE RESULT {verdict}（PASS={summary.get('PASS')} "
        f"WARN={summary.get('WARN')} FAIL={summary.get('FAIL')}）。"
        f"实测工时 {res.get('round_elapsed_min')}′（产物聚窗，剔除 {res.get('elapsed_excluded_min')}′ 空档），"
        f"closed {res.get('closed_count')} / 等效交付 {res.get('equivalent_closed')} / 半步 0。"
        + (f"红条原文带回：{[r['id'] for r in reds]}。" if reds else "无红条。")
        + "本轮修掉三处「量具」缺陷（工时口径 / P04 自指 / result.probe.red 类型），见 report_48-driver.md。"
    )
    if verdict == "PASS":
        st["gate_passed_at"] = NOW_S
        st["post_gate_writes"] = []
        st["last_pass_at"] = NOW_S
    st.setdefault("post_gate_writes", [])
    st["post_gate_writes"] = (st["post_gate_writes"] or []) + [
        {"at": NOW_S, "what": "loop_state.json 回写（熔断计数 + 闸门结论 + must_carry）",
         "note": "回写后必须复跑闸门并把结果追加进 gate_48.json 的 regate（G28）"}]

    dump(SD / "loop_state.json", st)
    print(f"loop_state: verdict={verdict} round={st['round']} "
          f"consecutive_open {before}→{len(co)}（still_open {len(still_open)} / 解冻 {len(unfrozen)}）"
          f" reds={[r['id'] for r in reds]}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
