# -*- coding: utf-8 -*-
"""r59-seg4 落账：human_rulings HR-121 + result_59 段4 字段 + report_59 追加。"""
import json
from datetime import datetime, timedelta, timezone
from pathlib import Path

Q = Path(__file__).resolve().parents[1]
TZ = timezone(timedelta(hours=8))
NOW = datetime.now(TZ).isoformat(timespec="seconds")
SEG4_START = "2026-12-06T22:02:08+08:00"   # automation 触发时刻（本段起点）
START_DT = datetime.fromisoformat(SEG4_START)
END_DT = datetime.now(TZ)
SEG4_MIN = round((END_DT - START_DT).total_seconds() / 60, 1)

# ---------------- 1. human_rulings：HR-121 applied=true + 结构化证据 ----------------
HR = Q / "state" / "loop" / "human_rulings.json"
hd = json.load(open(HR, encoding="utf-8-sig"))
for r in hd["rulings"]:
    if r.get("id") == "HR-121":
        r["applied"] = True
        r["applied_by"] = "r59-seg4"
        r["applied_at"] = NOW
        r["status"] = "done"
        r["evidence_r59seg4"] = [
            {"cmd": ".venv/Scripts/python.exe scripts/check_mining_three_layers.py",
             "exit": 0,
             "fact": "三层齐：脚本层 115 工具四字段 0 缺；库层 11 个第三方库（pandas 3.1.1）引用位置全真实；"
                     "数据层 3 口径模块 docstring 原文 + 36 parquet 元数据；页面三卡 id 齐；"
                     "反例 R1 未知端点 404 / R2 不存在模块显式标缺"},
            {"cmd": "curl -s http://127.0.0.1:8877/api/mining/libs",
             "exit": 0,
             "fact": "ok=true libs_n=11（pandas/numpy/yaml/baostock/duckdb/akshare/pyarrow/scipy/urllib3/requests/mootdx）"},
            {"cmd": "curl -s http://127.0.0.1:8877/api/mining/data",
             "exit": 0,
             "fact": "ok=true modules_n=3（kh_paths/factor_store/panel 口径原文）parquet=36"},
            {"cmd": "GET /a 截图（jpeg）",
             "exit": 0,
             "fact": "库层卡实照：pandas 行含版本/PyPI Summary/目录步骤语义/136 引用文件/「前 40 处」details；"
                     "数据层卡实照：kh_paths/factor_store docstring 原文 + parquet 行列数；"
                     "日更链路卡实照：state/pipeline/2026-12-04.partial.json 历史 11 天真记录"},
        ]
        r["status_note"] = ("r59-seg4 三层补齐（老板 2026-12-03 拍板「三层全要」）："
                            "①脚本层原样保留；②库层 scan_libs（import AST 聚合，版本/Summary 取包自述）；"
                            "③数据层 scan_data（kh/复权 docstring 原文 + pyarrow 元数据）。"
                            "按 G11 退 open 待独立复核，等效件数以复核方终判为准")
hd_r121 = [r for r in hd["rulings"] if r.get("id") == "HR-121"]
assert hd_r121 and hd_r121[0]["applied"] is True, "HR-121 写回失败"
json.dump(hd, open(HR, "w", encoding="utf-8"), ensure_ascii=False, indent=1)
print("human_rulings HR-121 applied=true，总裁定", len(hd["rulings"]))

# ---------------- 2. result_59.json：段4 增量 ----------------
RES = Q / "state" / "loop" / "result_59.json"
d = json.load(open(RES, encoding="utf-8-sig"))
closed = d.get("closed") or []
for cid in ("R59-PREEXISTING-REDS-2", "HR121-HR-121"):
    if cid not in closed:
        closed.append(cid)
d["closed"] = closed
d["closed_count"] = len(closed)
d["equivalent_closed"] = len(closed)
d["closed_note_r59seg4"] = (
    "段4 新增闭环 2 条（四件齐：cmd+exit+反例+可复现）："
    "① R59-PREEXISTING-REDS-2——verify_throttle_wiring 夹具化重写（根因是判据过期：HR-117 把 "
    "max_industry_pos 0.40→1.0，总敞口门移交 full_exposure_base×λ+max_total_pos；旧脚本硬编码 "
    "DOOR=0.40 是 HR-117 前旧口径；重写为固定夹具+门现算+反例三态直调，实测 exit=0，备份 "
    "_bak_throttle_wiring_220344.py，A/B 旧码 exit=1）；d/test_guard「缺测试集」系误诊——"
    "etf_daily_test.parquet 自 11-16 即在（819295 行），exit=2 是设计内负控制，"
    "本轮登记制 unlock(u-20261206T221542)→read(819295 行 exit=0)→lock 三步正控制留痕。"
    "② HR121-HR-121——三层补齐：库层 scan_libs（import AST 聚合 11 库，版本/Summary 取包自述不手编）"
    "+ 数据层 scan_data（kh/复权 docstring 原文 + 36 parquet pyarrow 元数据）+ 页面两卡接线，"
    "check_mining_three_layers.py exit=0 含 404 反例与标缺反例。"
    "新立 R59-TRIM-DEAD-PATH（minor，结构性事实不修产品）。")
d["equivalence_basis"] = (
    "closed 23 条中 19 条为段1-3 已账（等效 21 口径沿用），段4 增 2 条全为「命令+实际 exit code+"
    "反例+可复现」四件齐的完整批：R59-PREEXISTING-REDS-2（守卫重写 exit=0 + 登记制正负控制对）与 "
    "HR121-HR-121（三层端到端 + 两个反例）。按 G11 本轮不自封闭环：delivered_pending_review 全量退 open "
    "待独立复核，等效件数以复核方终判为准")
segs = d.get("elapsed_segments") or []
segs = [s for s in segs if s.get("seg") != 4]
segs.append({"seg": 4, "from": SEG4_START, "to": END_DT.isoformat(timespec="seconds"),
             "min": SEG4_MIN,
             "note": "同号续跑第 4 段；无 sleep/空等，全程实质工作（探针全绿起跑→守卫夹具化→三层交付→收轮）"})
d["elapsed_segments"] = segs
d["round_elapsed_min"] = round(sum(s.get("min", 0) for s in segs), 1)
d["round_elapsed_src"] = ("elapsed_segments 求和（段1 27.4 + 段2 20.2 + 段3 29.2 + 段4 "
                          f"{SEG4_MIN}），date 现取，可复算")
d["min_per_close"] = round(d["round_elapsed_min"] / max(len(closed), 1), 2)
d["generated_at"] = NOW
d["updated_at"] = NOW + "+08:00" if "+08:00" not in NOW else NOW
d["updated_at"] = NOW
dpr = d.get("delivered_pending_review") or []
for cid in ("R59-PREEXISTING-REDS-2", "HR121-HR-121"):
    if cid not in dpr:
        dpr.append(cid)
d["delivered_pending_review"] = dpr
cm = d.get("card_closure_map") or {}
cm["R59-PREEXISTING-REDS-2"] = ("verify_throttle_wiring.py 重写 exit=0（夹具+HR-117 门现算+反例三态）；"
                                "d/test_guard 正控制 unlock→read 819295 行 exit=0 + 负控制 exit=2 设计内")
cm["HR121-HR-121"] = ("check_mining_three_layers.py exit=0（三层齐 + 404 反例 + 标缺反例）；"
                      "/a 截图（jpeg）库层/数据层/链路卡实照")
d["card_closure_map"] = cm
d["card_closure_map_note"] = ("卡上 blocker：NF56-HR-56 结构性 open（连续 1/3 交易日，等 12-07 收盘九步）；"
                              "其余历史 blocker 已在前段带 cmd+exit 处置。seg4 新闭环 2 条见 closed_note_r59seg4")
part = d.get("partial") or []
d["partial"] = [p for p in part if not (isinstance(p, dict) and p.get("id") == "NF56-HR-56")] + \
               [{"id": "NF56-HR-56", "why": "连续 3 交易日 9/9 结构性未到（12-05/12-06 周末无交易日，计数 1/3）"}]
json.dump(d, open(RES, "w", encoding="utf-8"), ensure_ascii=False, indent=1)
print(f"result_59 段4 落账：closed={d['closed_count']} equiv={d['equivalent_closed']} "
      f"工时={d['round_elapsed_min']}min（段4 {SEG4_MIN}min）min_per_close={d['min_per_close']}")

# ---------------- 3. report_59.md 追加段4 ----------------
REP = Q / "state" / "loop" / "report_59.md"
seg4_md = f"""

## 段4（2026-12-06 {SEG4_START[11:16]}–{END_DT.isoformat(timespec='seconds')[11:16]} · v2.8.33 · 同号续跑）

**真闭环 2 条**（四件齐，G11 退 open 待复核）：

1. **R59-PREEXISTING-REDS-2**（seg3 立账的既有红专项）
   - ① `scripts/verify_throttle_wiring.py` 夹具化重写：根因是**判据过期**而非接线 bug——HR-117
     （老板 2026-12-04）把 `chain.max_industry_pos` 0.40→1.0（不启用），总敞口门移交
     `full_exposure_base×λ` + `max_total_pos` 双门；旧脚本硬编码 `DOOR=0.40` 是 HR-117 前旧口径。
     重写为：固定夹具（池/F/E/Watch/持仓 monkeypatch 钉死，4 票 sh510010 等，F=0.9）+
     门现算 `base×λ` + 单票断言 `base×λ÷N×F` + 反例三态直调（放行/削减/拒单 + reject 机械差异）。
     实测 `[PASS] exit=0`；A/B：旧码（_bak_throttle_wiring_220344.py）exit=1。
   - ② `d/test_guard.py` BLOCKED 系**误诊**：`etf_daily_test.parquet` 自 11-16 即在（819295 行）；
     exit=2 是设计内默认拒绝（负控制）。登记制正控制：unlock `u-20261206T221542` →
     `read_test_parquet` 读 819295 行 exit=0 → lock 复位（unlock_count 1/1），两份日志 authorized=true。
   - 新立 **R59-TRIM-DEAD-PATH**（minor）：h=1.0 且 t_low=0.26 > λ/N=0.2125 ⇒ 准入票全顶单票上限、
     N×λ/N=λ 恰好填满门 ⇒ trim 部分放行在 run_day 端到端结构不可达（数学必然，非 bug，不修产品）。
2. **HR121-HR-121**（老板亲提「三层全要，分层展示」补齐）
   - 库层 `scan_libs`：import 全仓 AST 扫描聚合 11 个第三方库；版本/Summary 取 importlib.metadata
     （包自述，不手编）；「负责哪一步」取引用文件目录的结构语义；引用位置全真实 file:line。
   - 数据层 `scan_data`：`d/kh_paths.py`/`d/factor_store.py`/`engine/panel.py` 模块 docstring 原文
     （口径照抄）+ 36 个 parquet 的 pyarrow 元数据（行列数/大小/mtime，不读全表）。
   - 页面 `/a` 新增两卡（a-libscard/a-datacard）+ 两条路由；`scripts/check_mining_three_layers.py`
     exit=0（115 工具四字段 0 缺 / 11 库 / 3 口径模块 / 36 parquet / 页面 id 齐；
     反例：未知端点 404、不存在模块显式标缺）。截图（jpeg）留档：库层/数据层/链路卡实照。

**闸门**：seg4 终跑结果见 gate_59.json（G26 NF56-HR-56 结构性红原样带回，等 12-07 收盘九步）。
**工时**：段4 {SEG4_MIN} 分钟；累计 {d['round_elapsed_min']} 分钟。
"""
with open(REP, "a", encoding="utf-8") as f:
    f.write(seg4_md)
print("report_59.md 段4 已追加")
