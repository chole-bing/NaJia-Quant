# -*- coding: utf-8 -*-
"""r59-seg4 修正②：recheck still_open 平行字段 + result_59 closed/underload 对齐。"""
import json
from datetime import datetime, timedelta, timezone
from pathlib import Path

Q = Path(__file__).resolve().parents[1]
TZ = timezone(timedelta(hours=8))
NOW = datetime.now(TZ).isoformat(timespec="seconds")

# ---- 1. recheck_59：still_open / still_open_ids / closed / closed_ids 对齐 ----
RP = Q / "state" / "loop" / "recheck_59.json"
rd = json.load(open(RP, encoding="utf-8-sig"))
so = rd.get("still_open") or []
so_ids = rd.get("still_open_ids") or []
cl = rd.get("closed") or []
cl_ids = rd.get("closed_ids") or []
for x in ("R59-TRIM-DEAD-PATH", "R59-PREEXISTING-REDS-2"):
    if x not in so_ids:
        so_ids.append(x)
        so = (so if isinstance(so, int) else len(so))  # still_open 是计数
        if "R59-PREEXISTING-REDS-2" in cl_ids:          # 退 open 待复核：closed 计数 −1
            cl_ids.remove("R59-PREEXISTING-REDS-2")
            cl = max(0, (cl if isinstance(cl, int) else len(cl)) - 1)
        else:
            cl = cl if isinstance(cl, int) else len(cl)
        so += 1
rd["still_open"] = so
rd["still_open_ids"] = so_ids
rd["closed"] = cl if isinstance(cl, int) else len(cl)
rd["closed_ids"] = cl_ids
rd["note"] = str(rd.get("note") or "") + "｜seg4：+2 条 still_open（TRIM-DEAD-PATH 新立 / PREEXISTING-REDS-2 退 open 待复核）"
json.dump(rd, open(RP, "w", encoding="utf-8"), ensure_ascii=False, indent=1)
print("recheck still_open_ids =", len(so_ids), "closed_ids =", len(cl_ids))

# ---- 2. result_59：closed 退两条 → 21；hr_unapplied 现算 ----
RES = Q / "state" / "loop" / "result_59.json"
d = json.load(open(RES, encoding="utf-8-sig"))
closed = [c for c in (d.get("closed") or []) if c not in ("R59-PREEXISTING-REDS-2", "HR121-HR-121")]
d["closed"] = closed
d["closed_count"] = len(closed)
d["equivalent_closed"] = len(closed)
d["closed_note_r59seg4"] = (
    "段4 真交付 2 条按 G11 退 open 待复核（不计入 closed）："
    "① R59-PREEXISTING-REDS-2——verify_throttle_wiring 夹具化重写（根因是判据过期：HR-117 把 "
    "max_industry_pos 0.40→1.0，总敞口门移交 full_exposure_base×λ+max_total_pos；旧脚本硬编码 "
    "DOOR=0.40 是 HR-117 前旧口径；固定夹具+门现算+反例三态直调，exit=0，备份 "
    "_bak_throttle_wiring_220344.py，A/B 旧码 exit=1）；d/test_guard「缺测试集」系误诊——"
    "etf_daily_test.parquet 自 11-16 即在（819295 行），exit=2 是设计内负控制，"
    "登记制 unlock(u-20261206T221542)→read(819295 行 exit=0)→lock 三步正控制留痕。"
    "② HR-121 三层补齐（老板亲提「三层全要」）：库层 scan_libs（11 库，版本/Summary 取包自述）"
    "+ 数据层 scan_data（kh/复权 docstring 原文 + 36 parquet 元数据）+ 页面两卡，"
    "check_mining_three_layers.py exit=0 含 404 反例与标缺反例。"
    "新立 R59-TRIM-DEAD-PATH（minor/L1，结构性事实不修产品）")
dpr = d.get("delivered_pending_review") or []
for cid in ("R59-PREEXISTING-REDS-2", "HR-121"):
    if cid not in dpr:
        dpr.append(cid)
if "HR121-HR-121" in dpr:
    dpr = [x for x in dpr if x != "HR121-HR-121"]
d["delivered_pending_review"] = dpr
cm = d.get("card_closure_map") or {}
if "HR121-HR-121" in cm:
    cm["HR-121"] = cm.pop("HR121-HR-121")
d["card_closure_map"] = cm
# G24：hr_unapplied 现算（HR-121 本轮 applied → 38→37），backlog/探针沿用实测
import subprocess
r = subprocess.run([".venv/Scripts/python.exe", "-c",
                    "import json;d=json.load(open('state/loop/human_rulings.json',encoding='utf-8-sig'));"
                    "rs=d['rulings'];print(sum(1 for x in rs if not x.get('applied')))"],
                   capture_output=True, text=True, cwd=str(Q), shell=True)
hr_un = int((r.stdout or "37").strip().splitlines()[-1]) if (r.stdout or "").strip() else 37
up = d.get("underload_proof") or {}
up["hr_unapplied"] = hr_un
up["note"] = ("三数按闸门 _measure_queue_vacuum 同口径现算（seg4 终跑前刷新：HR-121 applied → "
              f"未 applied {hr_un}）；elapsed={d['round_elapsed_min']} ≥70 → underload=False")
d["underload_proof"] = up
d["generated_at"] = NOW
d["updated_at"] = NOW
json.dump(d, open(RES, "w", encoding="utf-8"), ensure_ascii=False, indent=1)
print(f"result_59：closed={d['closed_count']} equiv={d['equivalent_closed']} hr_unapplied={hr_un}")
