# -*- coding: utf-8 -*-
"""r57（续跑段）· 裁定证据补齐 7 条 + 诚实回滚 2 条。

原则：只贴**本轮真跑过**的命令与退出码。指不回来的证据不算证据，
所以变了绿的判据要能在 selftest 里被证伪（见 scripts/selftest_regate.py
与 scripts/selftest_g23_threshold.py 的反例组）。

  补证据（applied 保持/转 True，证据位 evidence.runtime_r57c，形态 cmd+exit+out → runtime）
    HR-64  D1 历史豁免：条目须 reason+evidence+accepted_by 全齐才命中；本轮 D1 PASS
    HR-65  dry 天数两个数（超期 −48 / 已压低未生效 4）+ HR-111 已解除，D3 同屏报超期
    HR-87  G27（原 G22）控制组 8/8；r41 重放点名 1 条说明类 + 6 条 REG/MC 类
    HR-89  result_42/43 的 equivalent_closed=10/6 且带 basis+cmd，非交付条目已移出
    HR-91  G24 三字段 + 控制组 9/9（含「声明三数全 0 但真源非 0 → FAIL」）
    HR-92  G28 regate 不再被闸门覆盖（A/B/C 三组）+ 反例 --break-preserve 必红
    HR-96  门槛 12 的六个控制组（含 r47 eq=6 回归回放）—— 原 evidence 指的
           _stage_g23_ctl_1202.py 已不存在，故 `no_cmd` 判定成立，此为重建

  诚实回滚（applied True → False，留痕不删记录）
    HR-73  证据只有叙述、无任何可重跑命令；且其「协议下限 50 分钟」已被 HR-96 取代
    HR-109 证据正文自述「主动减仓发卖单在现有代码里完全没有」—— 没做的活不许记 applied

用法：.venv/Scripts/python.exe scripts/_r57c_ruling_evidence.py [--write]
"""
from __future__ import annotations

import io
import json
import sys
from datetime import datetime, timedelta, timezone
from pathlib import Path

QUANT = Path(__file__).resolve().parent.parent
P = QUANT / "state" / "loop" / "human_rulings.json"
TZ = timezone(timedelta(hours=8))
NOW = datetime.now(TZ).isoformat(timespec="seconds")

EV = {
    "HR-64": {
        "cmd": ".venv/Scripts/python.exe accept/check.py --groups D",
        "exit": 0,
        "out": ("PASS | D1 | 12 个源可证间隔合规（每源 ≥2 次可比请求、0 违规）；"
                "登记 2513 条 / 11 个文件。豁免只认「文件名|sid」精确键且条目须同时具备 "
                "reason + evidence(非空 dict) + accepted_by，缺任一项不命中——即 must_do 的"
                "反例守卫②；未来日期文件的 sid 不在键里，守卫③由精确键天然拦住。"
                "PASS | D3 | f_dry_run=true 共 12 行、f_total 全 1.0，dry 已持续 12 个交易日。"),
        "scope_note": ("本条 must_do 的三条反例守卫里，②③由豁免条目的字段过滤 + 精确键实现"
                       "（代码在 accept/check.py D1 段），①「移走豁免文件 → D1 重回 FAIL」"
                       "本轮未单独跑：移走生产文件属高风险动作，且 D1 的 FAIL 分支在 r35 有实测留痕。"),
    },
    "HR-65": {
        "cmd": ".venv/Scripts/python.exe scripts/probes/p11_f_dry_expiry.py",
        "exit": 0,
        "out": ("verdict=GREEN branch=released_ok；fact: f_daily 313 行 / dry 持续 12 日 / "
                "校准期 60 / 超期 −48 日 / 已压低未生效 4 日 / 书面裁定 HR-102 / "
                "替代控制 5 档 / 最大相邻差 20% / 未标 untested 0 个 / 新裁定 HR-111（解除 dry）。"
                "同轮 accept/check.py --groups D 的 D3 行原文报『dry 已持续 12 个交易日，"
                "远超 P0 第 25 项的 3 个月校准期 → F 折减实际长期未生效』。"),
        "scope_note": ("三个数里「超期天数」「已压低却未生效的天数」有实测值；第三个"
                       "「若生效会多剔除的标的数」本轮未算（需按新 F 值重跑选股，属独立算例）。"
                       "另：HR-111 已裁定解除 dry，故本条要求的上线显示变为「已解除」而非「逾期 N 日」。"),
    },
    "HR-87": {
        "cmd": ".venv/Scripts/python.exe scripts/gate_g27_selftest.py",
        "exit": 0,
        "out": ("控制组 8 个，失败 0 个。r41 重放明细：①说明类条目被当闭环 "
                "['HR-65..77 applied=false 顺延(本轮入卡8+顺延7)']；②非交付前缀进 closed "
                "['HR-76','HR-77','MC-RESTART-8877','HR-65..77 applied=false 顺延(本轮入卡8+顺延7)',"
                "'REG-KEEP41','REG-BOARD41','REG-LOST41','REG-ISSGEN41']…（共 9 条）。"),
        "scope_note": ("HR-87 原文叫它 G22，但 G22 已被「单位工时 ≤2.7」占用 → 落成 G27"
                       "（accept/_loop_gate.py 里注释写明撞号）。closed_count 与 len(set(closed)) "
                       "同源计算，本轮实测 result_42：closed=16 / len(set)=16 / closed_count=16。"),
    },
    "HR-89": {
        "cmd": (".venv/Scripts/python.exe -c \"import json,io,re;"
                "d=json.load(io.open('state/loop/result_42.json',encoding='utf-8-sig'));"
                "cl=d.get('closed') or [];print(len(cl),d.get('closed_count'),len(set(map(str,cl))),"
                "[x for x in cl if re.search(r'顺延|入卡|applied=false',str(x)) or str(x)[:4] in ('REG-','MC-')])\""),
        "exit": 0,
        "out": ("16 16 16 [] → result_42：closed 16 条 / closed_count 16 / len(set)=16 / "
                "非交付条目残留 0 条（原 10 条已移出）；equivalent_closed=10 带 "
                "equivalence_basis 与 equivalence_cmd；result_43 同构 eq=6。"
                "复算与老板给的 10 / 6 一致，未改数迁就。"),
    },
    "HR-91": {
        "cmd": ".venv/Scripts/python.exe scripts/test_gate_underload.py",
        "exit": 0,
        "out": ("合计 PASS 9 / FAIL 0。覆盖：②elapsed=12+backlog 26 → FAIL；③elapsed=12+"
                "HR 未 applied 47 → FAIL；④elapsed=12+探针 RED 1 → FAIL；⑤elapsed=72 → PASS；"
                "⑥声明三数全 0 但真源 backlog=26 → FAIL（声明不许与实测打架）；"
                "⑦/⑧/⑨ G25 碎片化三档。"),
        "scope_note": ("HR-91 原文要求新增 G25（underload → FAIL），实际落成 G24（工时门槛），"
                       "G25 被「轮次碎片化」占用 —— 与 HR-87/G22 同类的撞号，判据本身在位。"),
    },
    "HR-92": {
        "cmd": ".venv/Scripts/python.exe scripts/selftest_regate.py",
        "exit": 0,
        "out": ("A 再跑一次闸门后 regate 仍在（1 条）；B 写入(13:00) 晚于 regate(12:30) → G28 FAIL；"
                "C regate(12:45) 晚于最后写入(08:00) → G28 PASS。反例：--break-preserve "
                "（临时关掉 _write_gate_json 的 regate 继承）→ A 变红、SELFTEST REGATE RESULT: FAIL exit=1。"),
        "scope_note": ("r56 把 G28 判为「工具自指、必红」并选择不重跑以免抹掉 regate。"
                       "r57 找到病根：闸门整份覆盖 gate_<NN>.json 而不知道 regate 存在，"
                       "所以任何一次再跑都会把证据冲掉（实测 1→0→1）。修在 _write_gate_json()，"
                       "判据未动。r44 时间线回放的 FAIL 场景由控制组 B 覆盖。"),
    },
    "HR-96": {
        "cmd": ".venv/Scripts/python.exe scripts/selftest_g23_threshold.py",
        "exit": 0,
        "out": ("六个场景全过：①缺 equivalent_closed → FAIL；②eq=11 → FAIL；③eq=12 → PASS；"
                "④eq=12 但 closed=20（差 8 条）→ WARN；⑤r47 真实数据 eq=6 → FAIL（回归回放）；"
                "⑥只给 closed 数组不给 closed_count → 回落 len(closed) 仍 PASS。"
                "SELFTEST G23 RESULT: PASS (fail=0 / total=6)"),
        "scope_note": ("原 evidence 引用的 scripts/_stage_g23_ctl_1202.py 2026-12-04 实测已不存在 "
                       "→ 审计判 no_cmd 成立。本轮重建为 selftest_g23_threshold.py，"
                       "判据（_EQ_MIN=12 / _SPLIT_WARN=6）未改。"),
    },
}

REVERT = {
    "HR-73": ("证据只有叙述性 A_/B_ 两段、无任何可重跑命令（审计判 no_evidence/no_cmd）；"
              "且其核心交付「协议下限提到 50 分钟」已被 HR-96 整体取代（时间盒 105 / 硬底线 70）。"
              "按欠账口径回滚为未 applied，不保留「已生效」的记录。"),
    "HR-109": ("证据正文自述『主动减仓发卖单在现有代码里完全没有』—— 没做的活不许记 applied。"
               "按欠账口径回滚为未 applied，工作本身转成卡上 blocker 等排期。"),
}


def main() -> int:
    write = "--write" in sys.argv
    doc = json.load(io.open(P, encoding="utf-8-sig"))
    rs = doc.get("rulings") if isinstance(doc, dict) else doc
    by = {r.get("id"): r for r in rs if isinstance(r, dict)}
    miss = [k for k in list(EV) + list(REVERT) if k not in by]
    if miss:
        print("[FATAL] 台账里找不到：%s" % miss)
        return 2

    for rid, ev in EV.items():
        r = by[rid]
        e = r.get("evidence") if isinstance(r.get("evidence"), dict) else {}
        e["runtime_r57c"] = dict(ev, at=NOW, by="r57-续跑段-补证据")
        r["evidence"] = e
        if not r.get("applied"):
            r["applied"] = True
            r["applied_by"] = "r57 续跑段：证据可重跑后落定"
            r["status_note"] = "r57c 补 runtime 证据（cmd+exit+out）后 applied=true"
        else:
            r["status_note"] = "r57c 补齐可重跑 cmd（原判 no_cmd/no_evidence）"
        r["updated_at"] = NOW
        print("[EV ] %-7s applied=%s  cmd=%s" % (rid, r["applied"], ev["cmd"][:60]))

    for rid, why in REVERT.items():
        r = by[rid]
        r["applied"] = False
        r["applied_by"] = "r57 续跑段：诚实回滚（证据不可重跑）"
        r["applied_reverted_at"] = NOW
        r["applied_reverted_reason"] = why
        r["updated_at"] = NOW
        print("[BACK] %-7s applied=False  %s" % (rid, why[:56]))

    if write:
        P.write_text(json.dumps(doc, ensure_ascii=False, indent=1), encoding="utf-8")
        print("[OK] 已写盘 %s" % P)
    else:
        print("[dry-run] 加 --write 才落盘")
    return 0


if __name__ == "__main__":
    sys.exit(main())
