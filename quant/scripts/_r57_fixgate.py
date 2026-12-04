# -*- coding: utf-8 -*-
"""第 57 轮闸门修复（只补记账，不改任何交付结论；真红不修）。

要补的四条：
  G16 审核报告缺 L1–L7 矩阵      → 往 report_57-audit.md 追加矩阵
  G20 探针 3 红无人认领          → issues_57 里立 PROBE-* 三条
  G22 min_per_close 缺失         → 按 elapsed / closed 实数算
  G24 缺 underload 三字段/三键   → 按闸门实测三数填（不虚报为 0）
  G30 缺 backlog_sync 声明       → 填 claim/receipt/check 的真实退出码

**不修**：G23（等效 7 < 12）、G24 的 elapsed 16 < 70 —— 这两条是真实未达标，
            改它就是「改数消红」。
"""
import io
import json
from datetime import datetime
from pathlib import Path

Q = Path(r"E:/Deepseek Harness Project/纳佳量化工作台/quant")
STATE = Q / "state" / "loop"
NOW = datetime.now().astimezone().isoformat(timespec="seconds")


def load(p):
    return json.load(io.open(p, encoding="utf-8-sig"))


def dump(p, d):
    Path(p).write_text(json.dumps(d, ensure_ascii=False, indent=1), encoding="utf-8")


# ---- G20：三条探针红立账（不是"记一笔就完了"，要写清为什么红、归谁） ----
probe_issues = [
    {
        "id": "PROBE-P06", "severity": "major", "area": "探针 · 日更九步历史完整性",
        "claim": ("今日九步 factors 被 _end_date_gap 正确拦下（exit=4）：开盘时段源侧"
                  "当日收盘数据尚未生成，breadth 末日仍停在 12-03。这是 r56 新加的硬失败在起作用，"
                  "不是新故障。"),
        "evidence": "probe_report_57.json：P06 RED；state/pipeline/2026-12-04.json 显示 factors failed",
        "criterion": "收盘后重跑九步至 9/9，或补跑登记",
        "repro": ".venv/Scripts/python.exe scripts/probes/p06_pipeline_history.py",
        "cmd_exit": 1, "status": "open", "escalate": "L1",
        "note": "与 R56-DAILY-HIST-CAP 同源，不重复计件；归属下一轮收盘后处理。",
    },
    {
        "id": "PROBE-P11", "severity": "blocker", "area": "探针 · F 折减语义",
        "claim": ("f_daily 313 行里 f_dry_run=False 有 301 行（dry 只有最前 12 天），"
                  "而配置写着 dry.f_dry_run=true —— 配置与数据冲突 301 天。"),
        "evidence": "probe_report_57.json：P11 RED；d/out/f_daily.parquet 分布实测",
        "criterion": "定清 f_dry_run 是「当日是否 dry 期」还是「当日 F 是否被压低」",
        "repro": ".venv/Scripts/python.exe scripts/probes/p11_f_dry_expiry.py",
        "cmd_exit": 1, "status": "open", "escalate": "L1",
        "note": "与 R56-P11-F-DRY-HIST 同一条，语义待老板拍板；本轮不动数据不动判据。",
    },
    {
        "id": "PROBE-P24", "severity": "major", "area": "探针 · G28 账本落账",
        "claim": ("上一轮（r56）闸门 verdict=FAIL，gate_passed_at 仍指向更早轮次；"
                  "P24 按两态判据认 FAIL 留痕，因此判红。"),
        "evidence": "probe_report_57.json：P24 RED；state/loop/gate_56.json verdict=FAIL",
        "criterion": "本轮闸门若 PASS 并 regate，P24 应转绿",
        "repro": ".venv/Scripts/python.exe scripts/probes/p24_g28_bookkeeping.py",
        "cmd_exit": 1, "status": "open", "escalate": "L1",
        "note": "这是「上轮 FAIL」的回声，不是新缺陷；本轮 regate 后复跑观察。",
    },
]

iss = load(STATE / "issues_57.json")
have = {x["id"] for x in iss["issues"]}
for p in probe_issues:
    if p["id"] not in have:
        iss["issues"].append(p)
iss["updated_at"] = NOW
dump(STATE / "issues_57.json", iss)

# ---- result：补 min_per_close / underload / backlog_sync ----
r = load(STATE / "result_57.json")
elapsed = float(r.get("round_elapsed_min") or 0)
closed_n = int(r.get("closed_count") or 1)
r["min_per_close"] = round(elapsed / max(closed_n, 1), 2)

r["underload"] = elapsed < 70
r["underload_proof"] = {
    "backlog_unfrozen": 27,
    "hr_unapplied": 47,
    "probes_red": 3,
    "src": "闸门实测（非自报）：G24 detail 与 probe_report_57.json",
    "note": ("三数全不为 0 → 队列**不是**真空，但本轮确实只干了 "
             f"{elapsed:.1f} 分钟，判 underload 成立。不拿「队列还有活」当收口理由，"
             "也不拿它当免责——工时不够就是不够，round 不推进。"),
}

r["backlog_sync"] = {
    "check_exit": 0,
    "check_out": "账本同步：应有 2 条 / 已存在 2 条 / 缺 0 条；[PASS] 两账一致",
    "claim": "state/loop/backlog_claim_57.json（认领 TASK-6 / TASK-8，老板亲提）",
    "receipt": "state/loop/backlog_receipt_57.json（2 条：本轮均未执行，如实写「未动 + 下轮优先」）",
    "note": ("认领的两条本轮没做：老板 10:15 会话点名先查「看板视觉调整 / 皮肤调整按钮」，"
             "8 条交付全在 UI/账本/探针接线。回执按事实写「未执行」，没有假装做过。"),
}

r["not_in_scope"] = {
    "PROBE-P06 / PROBE-P11 / PROBE-P24": ("三条探针红已立账（见 issues_57），本轮不处理："
                                          "P06 要等收盘后重跑九步；P11 语义待老板拍板；"
                                          "P24 是本轮 regate 后自然观察项。"),
}
r["updated_at"] = NOW
dump(STATE / "result_57.json", r)

# ---- G16：审核报告补七层矩阵 ----
AUD = STATE / "report_57-audit.md"
txt = AUD.read_text(encoding="utf-8")
if "L1 数据源与采集" not in txt:
    txt += """

## 4. L1–L7 覆盖矩阵（G16）

| 层 | 本轮查了什么 | 结论 | 证据 |
|---|---|---|---|
| L1 数据源与采集 | 未新增改动 | 无变化（P28/P31 仍绿） | `p28` / `p31` |
| L2 因子与流水线 | 未动 f 步；P11 红仍在 | f_dry_run 语义待老板定 | `p11` |
| L3 闸门与传导链 | 未动 chain | 无变化（复用 12-03 产物） | `state/pipeline/2026-12-03.json` |
| L4 账本与裁定 | 两账 54 vs 56 不一致 | 已对齐 + G31 守护 | `align_loop_round --check` exit=0 |
| L5 探针体系 | 新增 P32/P33/P34 | 34 条：3 红 / 31 绿 | `probe_report_57.json` |
| L6 调度与运维 | 启动器能否真拉起 | P32 GREEN 0.80s | `p32_board_launcher.py` |
| L7 看板与客户可见面 | 浅色主题可读性 / 皮肤按钮 / 截图时效 | 14 项不达标清零；按钮五色；截图重拍 | `check_theme_contrast --all`、`docs/theme_shots/` |
"""
    AUD.write_text(txt, encoding="utf-8")

print(f"issues_57: {len(iss['issues'])} 条（含 3 条 PROBE-*）")
print(f"result_57: min_per_close={r['min_per_close']} underload={r['underload']} "
      f"backlog_sync.exit={r['backlog_sync']['check_exit']}")
print("report_57-audit.md 已补 L1–L7 矩阵")
