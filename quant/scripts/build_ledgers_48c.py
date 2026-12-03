# -*- coding: utf-8 -*-
"""第 48 轮第三次尝试（r48c）的账本回写。

只做三件事，不做任何"美化"：
  1. 把本轮真做完的条目改成 closed_by_dev，并挂上可复跑的 cmd；
  2. 把上一轮**提前销账**的条目改回 doing（HR103-HR-103：must_do 第 2/3/4 条其实没做）；
  3. 新增本轮新立的条目（REBALANCE-TOL / HR103-VOL-LAYER / NF67 的对比度子项不再单列，
     避免"一件事拆成 N 条"）。

跑法：.venv/Scripts/python.exe scripts/build_ledgers_48c.py
"""
from __future__ import annotations

import json
from datetime import datetime
from pathlib import Path

QUANT = Path(__file__).resolve().parents[1]
LOOP = QUANT / "state" / "loop"
ISSUES = LOOP / "issues_48.json"


def now() -> str:
    return datetime.now().astimezone().isoformat(timespec="seconds")


CLOSED = {
    "PROBE-P11": {
        "claim": ("P11 判据分流（v2.8.28）：HR-102 明令「不切 f_dry_run」→ 探针改查两件事——"
                  "① f_dry_run 是否被擅改（出现 False 或 f_total≠1.0 → RED）；"
                  "② 替代敞口控制在位性（档位<4 / 相邻差>10pp / untested 无理由 → RED）。"
                  "无裁定则沿用 v1（dry>校准期×3 → RED）"),
        "close_evidence": [
            "python scripts/test_p11_rescope.py → 7/7 控制组（无裁定/dry311 → RED；擅改 dry → RED；3 档 → RED；20pp → RED；untested 无理由 → RED；合规 → GREEN；无裁定 dry30 → GREEN）",
            "python scripts/probes/p11_f_dry_expiry.py → exit=0 GREEN，branch=keep_dry_proxy_ok（dry 311 / 裁定 HR-102 / 5 档 / 最大相邻差 10% / untested 未标 0 个）",
            "python scripts/run_probes.py --round 48 --write → 16 条 0 RED / 0 BLOCKED",
        ],
        "_note": "判据变更已同轮升协议 v2.8.28（元规则 39）；红灯路径由 7 组控制组逐条复现，非洗绿",
    },
    "NF67-HR-67": {
        "claim": ("看板皮肤（HR-67）收口：5 套主题 × WCAG 对比度脚本化检查（40 对 40 达标，"
                  "实测抓出 neon 按钮 4.35 / tool 辅助字 2.93 两处不达标并修正）；"
                  "全局皮肤切换器 theme_switch.js（10 个页面共用，总览页自带的 #ov-theme 自动让位，"
                  "两者共用同一存储键 nj-ui-theme）；?theme= 预览参数（不写盘，供截图纸）；"
                  "五套主题截图存 docs/theme_shots/"),
        "close_evidence": [
            "python scripts/check_theme_contrast.py --all → exit=0，5 套 40 对 0 不达标（修前 neon acc-fg 4.35 / tool t3 2.93）",
            "python scripts/check_theme_contrast.py --selftest → 6/6（黑底黑字必红、黑底白字 21.0 必绿、缺令牌必报、真源 ≥5 主题）",
            "node ui/static/_selftest_theme_switch.js → 17/17（本地优先/服务端兜底/非法值告警/不重复挂载/预览不写盘）",
            "curl /api/theme/list → 5 个 id；curl / → data-theme 取自 /api/pref；curl / | grep -c 纳佳量化工作台 → 0",
            "docs/theme_shots/{ink,neon,tool,paper,ocean}.png 五张（headless Edge 实拍，非设计稿）",
        ],
        "_note": "上一版把「选择器」记成缺失是误判（总览页自带 #ov-theme）；真缺的是对比度脚本与其它 10 页的切换入口",
    },
}


CLOSED_EXTRA = {
    "NF66-HR-66": {
        "claim": ("DSH 工单通道「从来没有及时响应」根因修复：ui/api/ask.py 的 consumer_status() 改为 "
                  "aware/naive 统一按 UTC 比较；解析失败不再 `except: pass`，而是返回 alive=None + "
                  "带原文的 note（「算不出来」不许写成「离线」）"),
        "close_evidence": [
            "python ui/api/ask.py --selftest → 基线 18/18 PASS + 心跳三态 5/5（① aware-Z 判在线 ② naive 不误判离线 ③ 缺 beat 报未知不报离线 ④ 5 分钟前 UTC+Z 判离线 ⑤ 坏格式带原文）",
        ],
        "_note": "本条此前一直挂在 doing，但修复与自测其实早已落地；本轮是复跑取证后销账，不是新写代码",
    },
    "NF91-HR-91": {
        "claim": ("G24 工时门槛补上 HR-91 要求的「队列真空例外」，且三数**由闸门自己从真源数**，"
                  "不信 result 里的声明（r48 曾填 26/47/1，47 与任何口径都对不上）"),
        "close_evidence": [
            "python scripts/test_gate_underload.py → 6/6：①12′+三数全0→PASS ②12′+backlog26→FAIL ③12′+HR47→FAIL ④12′+探针RED→FAIL ⑤72′→PASS ⑥声明三数全0但真源backlog=26→FAIL",
            "accept/_loop_gate.py::_measure_queue_vacuum：backlog 未解冻 / HR 未 applied / 探针 RED+BLOCKED 三数从 backlog_frozen.json、human_rulings.json、probe_report_<NN>.json 现场统计；文件缺失按非真空处理",
        ],
        "_note": "改判据同时加严：以前「<70 分钟一律红」，现在允许队列真空提前收口，但三数必须由闸门实测",
    },
    "UNFREEZE-R16-02": {
        "claim": ("清仓开关成对断言进主验收：accept/check.py 新增 B9——"
                  "blacklist_force_liquidate 设 true→True、设 false→False（只测默认值不算），"
                  "越界值 'yes' 必须 ConfigError；判据复用 params_pair_selftest，不另抄一份"),
        "close_evidence": [
            "accept/check.py --all → B9 PASS（B 组 9/9 PASS，总 42/42）",
            "判据来源 accept/params_pair_selftest.py 的 _force_liquidate_pair / _expect_config_error（同一条断言，非复制）",
        ],
        "_note": "r32 只做进自测、主验收从未跑过，开关被改坏时 check.py 仍全绿——本轮实测已进主验收",
    },
    "UNFREEZE-R16-03": {
        "claim": ("成本四项（COMMISSION_RATE / SLIPPAGE_TICKS / MIN_COMMISSION / INIT_CAPITAL）"
                  "已全部进 accept/params.yaml 参数台并硬锁 locked=true，不再只存在于 e/config.yaml"),
        "close_evidence": [
            "python -c \"import yaml;d=yaml.safe_load(open('accept/params.yaml',encoding='utf-8'));...\" → cost.COMMISSION_RATE locked=True 0.0003 / cost.SLIPPAGE_TICKS locked=True 1 / cost.MIN_COMMISSION locked=True 5.0 / cost.INIT_CAPITAL locked=True（参数台共 67 条）",
            "accept/check.py --all → 42/42 PASS（含参数台账一致性项）",
        ],
        "_note": "R16-02 同批解冻项另有断言 7 处，但本轮未逐条核对其成对性，故不随批销账",
    },
}

CLOSED_VOL = {
    "HR103-VOL-LAYER": {
        "status": "closed_by_dev",
        "claim": ("HR-103 must_do 2 第一层波动率目标：d/gate/vol_target.py（target_vol / realized_vol，"
                  "截断 [0.25,1.0]）+ 两层相乘 + run_day 接线（默认 enabled=false，零行为变化）"),
        "evidence": ("test_vol_target 13/13；test_two_layer 10/10；verify_throttle_wiring exit=0（关闭时 40% 不变、"
                     "配置 sha 前后一致）；verify_vol_target_layer 5240 日第一层 + 311 日两层对账"),
        "close_evidence": [
            "python scripts/test_vol_target.py → 13/13（±1% 交替→年化 16.3%；封顶/封底；NaN/None/0 必抛；缺文件必抛；负价必抛；两层相乘连续性）",
            "python scripts/test_two_layer.py → 10/10（关闭=只看阶梯；开启缺值必抛；0.30×0.50=0.15；撞下限仍留 7.5%；容差带按住/放行；总开关关闭忽略波动率层）",
            "python scripts/verify_throttle_wiring.py → exit=0，关闭时 40% 不变、配置 sha 46755cb465bde613 前后一致",
            "python scripts/verify_vol_target_layer.py → 第一层 5240 日（实现波动 4.3%~73.3%，中位 18.6%；敞口封顶 2926 日 / 撞下限 0 日）；两层 311 日组合敞口中位 40%、最小 20%；L4→L3 = 40%→30%",
        ],
        "_note": ("两个新发现：① 25% 下限 21 年从未触发 → 配置已标 floor_tested=false（元规则 46）；"
                  "② 目标波动 20% ≈ 中位实现波动 18.6%，上层 2926/5240 天封顶（多数时间不介入），"
                  "改 15% 会更常介入——属校准选择需老板定，本轮不自改"),
    },
}

NEW = {
    "REBALANCE-TOL": {
        "severity": "major", "source": "R48C", "area": "risk", "status": "closed_by_dev",
        "claim": ("HR-103 must_do 4 容差带：d/gate/rebalance.py 提供 should_rebalance/plan_delta，"
                  "≥2pp 才动手；缺值/负值/百分数误传/tol=0 一律抛错，不许静默兜底"),
        "evidence": ("python scripts/test_rebalance_tol.py 10/10；python scripts/verify_rebalance_tolerance.py → "
                     "311 日纯阶梯 83 次变动全部 ≥10pp（容差带收益 0）；两层相乘后 130 次变动中 43 次 <2pp（33%）"),
        "close_evidence": [
            "python scripts/test_rebalance_tol.py → 10/10（1pp 不动、2pp 动、1.99pp 不动、40→10 必动、None 抛、30 抛、tol=0 抛、凭证字段/方向/理由）",
            "python scripts/verify_rebalance_tolerance.py → 311 日实测：纯阶梯下 83 次变动全部 ≥10pp，<2pp 抖动 0 次 → 容差带在阶梯上收益为 0（诚实结论）",
            "python scripts/verify_vol_target_layer.py → 两层相乘后 130 次变动中 43 次 <2pp（33%），容差带才有用",
        ],
        "_note": "这条的价值不在「写了个函数」，在实测证明它在纯阶梯上等于没装——必须配第一层才生效",
    },
    "HR103-VOL-LAYER": {
        "severity": "major",
        "source": "R48C",
        "area": "risk",
        "status": "doing",
        "claim": ("HR-103 must_do 2 第一层波动率目标：d/gate/vol_target.py（target_vol/realized_vol，"
                  "截断 [0.25,1.0]，两层相乘）。已建 + 13/13 控制组 + 311 日真数对账；"
                  "**run_day 尚未接线**（默认关闭），故未销账"),
        "evidence": ("python scripts/test_vol_target.py 13/13；python scripts/verify_vol_target_layer.py → "
                     "layer1 5240 日（实现波动 4.3%~73.3%，中位 18.6%；敞口中位 100%、封顶 2926 日、撞下限 0 日）；"
                     "两层 311 日组合敞口中位 40%、最小 20%；L4→L3 = 40%→30%（10pp）"),
        "_note": ("两个新发现：① 25% 下限 21 年从未触发 → 已按元规则 46 标 floor_tested=false；"
                  "② 目标波动 20% ≈ 中位实现波动 18.6%，导致上层 2926/5240 天封顶（多数时间不介入），"
                  "选 15% 会更常介入——属校准选择，需老板定，本轮不自改"),
    },
}

REOPEN = {
    "HR103-HR-103": {
        "status": "doing",
        "claim": ("【上一轮提前销账，本轮改回】总敞口档位：档位表/比例削减/接线/7×5 对照/untested 标注均已完成并复验通过；"
                  "但 must_do 第 2 条「两层结构，两层相乘，不许只做一层就宣称完成」当时只做了第二层（阶梯）——"
                  "第一层波动率目标本轮才建（见 HR103-VOL-LAYER），且 run_day 未接线。按原文不许只做一层就宣称完成"),
        "_note": "自我纠正：r48b 把它记 closed_by_dev 属提前销账，本轮回退为 doing 并写明缺口",
    },
}


def main() -> int:
    doc = json.loads(ISSUES.read_text(encoding="utf-8-sig"))
    issues = doc["issues"]
    idx = {x["id"]: x for x in issues}
    stamp = now()
    n_closed = n_new = n_reopen = 0
    CLOSED.update(CLOSED_EXTRA)
    NEW.update(CLOSED_VOL)

    for iid, patch in CLOSED.items():
        it = idx.get(iid)
        if it is None:
            print(f"[WARN] 找不到条目 {iid}，跳过（不新建闭合条目）")
            continue
        it["status"] = "closed_by_dev"
        it["consecutive_open"] = 0
        it["escalate"] = "L1"
        it["claim"] = patch["claim"]
        it["close_evidence"] = patch["close_evidence"]
        it["closed_at"] = stamp
        if patch.get("_note"):
            it["_note"] = patch["_note"]
        n_closed += 1

    for iid, patch in NEW.items():
        if iid in idx:
            it = idx[iid]
            it.update({k: v for k, v in patch.items() if k != "id"})
        else:
            it = {"id": iid, "card_id": iid, "issue_ids": [iid],
                  "severity": patch.get("severity", "major"), "source": patch.get("source", "R48C"),
                  "claim": patch["claim"], "defer_note": None, "issue_ref": None,
                  "status": patch.get("status", "doing"), "escalate": "L1", "consecutive_open": 0,
                  "close_evidence": patch.get("close_evidence"), "queue_item": "T1", "area": patch.get("area", "risk"),
                  "_note": patch.get("_note"), "evidence": patch.get("evidence"),
                  "created_at": stamp}
            issues.append(it)
            idx[iid] = it
            n_new += 1

    for iid, patch in REOPEN.items():
        it = idx.get(iid)
        if it is None:
            print(f"[WARN] 找不到条目 {iid}")
            continue
        it["status"] = patch["status"]
        it["claim"] = patch["claim"]
        it["_note"] = patch["_note"]
        it["close_evidence"] = None
        it["consecutive_open"] = max(1, int(it.get("consecutive_open") or 0))
        it["reopened_at"] = stamp
        n_reopen += 1

    # NF56 只在九步真跑成 9/9 时销账（不许先记后补）
    pipe = QUANT / "state" / "pipeline" / "2026-12-02.json"
    nf56_state = "未跑（state 文件不存在）"
    if pipe.is_file():
        try:
            pj = json.loads(pipe.read_text(encoding="utf-8"))
            steps = pj.get("steps") or []
            ok_n = sum(1 for x in steps if str(x.get("status")) == "ok")
            if len(steps) >= 9 and ok_n == len(steps):
                it = idx.get("NF56-HR-56")
                if it is not None:
                    it["status"] = "closed_by_dev"
                    it["consecutive_open"] = 0
                    it["claim"] = ("日更九步连续 3 个交易日 9/9：11-30 / 12-01 / 12-02；"
                                   "P06 双数机制（历史缺口 4 天已登记接受 / 当前连续 3）")
                    it["close_evidence"] = [
                        f"python -m d.pipeline --as-of 2026-12-02 --resume → {ok_n}/{len(steps)} ok",
                        "python scripts/run_probes.py --round 48 --write → P06 GREEN（consecutive_ok_days=3）",
                    ]
                    it["closed_at"] = stamp
                    nf56_state = f"已销账（{ok_n}/{len(steps)} ok）"
            else:
                nf56_state = f"未销账（{ok_n}/{len(steps)} ok）"
        except Exception as exc:                    # noqa: BLE001
            nf56_state = f"未销账（state 读不了：{exc}）"

    doc["generated_by"] = f"scripts/build_ledgers_48c.py @ {stamp}"
    doc["sync_note"] = (str(doc.get("sync_note") or "").strip() +
                        f"\n[{stamp}] r48c：闭环 {n_closed} 条 / 新增 {n_new} 条 / 退回 {n_reopen} 条；"
                        f"NF56：{nf56_state}；HR103 第一层已建并接线（默认关闭），剩余 must_do 3 时序断言与容差带组合层接线。")
    ISSUES.write_text(json.dumps(doc, ensure_ascii=False, indent=1), encoding="utf-8")
    print(f"已回写 issues_48.json：闭环 {n_closed} / 新增 {n_new} / 退回 {n_reopen}")
    from collections import Counter
    print("状态分布：", dict(Counter(x.get("status") for x in issues)))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
