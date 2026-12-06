# -*- coding: utf-8 -*-
"""r59-seg3 收轮落账（第 3 批）：recheck F4 判定修正 + report_59.md 段3 小节 + 最终工时现取。"""
import json
from datetime import datetime, timedelta, timezone
from pathlib import Path

SD = Path(__file__).resolve().parents[1] / "state" / "loop"
TZ = timezone(timedelta(hours=8))
NOW = datetime.now(TZ).isoformat(timespec="seconds")


def load(p: Path):
    return json.load(open(p, encoding="utf-8-sig"))


def dump(p: Path, doc) -> None:
    json.dump(doc, open(p, "w", encoding="utf-8"), ensure_ascii=False, indent=1)


# ---- 1. recheck_59：把 F4 旧条目改判 closed（不许同 id 两判）----
RC = SD / "recheck_59.json"
rc = load(RC)
items = rc.get("items") or []
fixed = 0
for i in items:
    if isinstance(i, dict) and i.get("id") == "R59-F4-POSTCAP-RATIO" and i.get("verdict") != "closed":
        i["verdict"] = "closed"
        i["how"] = ("seg3 独立复跑：check_f_apply_mode.py 5 PASS exit=0（T4=0.8991）；"
                    "12-04 泛化 _r59_f4_diag.py 2026-12-04 → ratio=0.8997；"
                    "verify_r59_checklist 16/16 另行覆盖 r58 遗留项")
        fixed += 1
closed_n = sum(1 for i in items if isinstance(i, dict) and i.get("verdict") == "closed")
rc["items"] = items
rc["closed"] = closed_n
rc["still_open"] = len(items) - closed_n
rc["closed_ids"] = sorted({i["id"] for i in items
                           if isinstance(i, dict) and i.get("verdict") == "closed"})
rc["generated_at"] = NOW
rc["note"] = ("r59 复核快照 v5（段3）：closed 与 result_59.closed 一致；"
              "F4/8991 以「命令+exit+反例」闭环；verify_r59_checklist.py 16/16 PASS exit=0")
dump(RC, rc)
print(f"recheck_59 v5: F4 改判 {fixed} 条；closed={rc['closed']} still_open={rc['still_open']}")

# ---- 2. result_59：最终工时现取（所有落盘完成后、跑闸门前）----
R = SD / "result_59.json"
r = load(R)
segs = r["elapsed_segments"]
seg3 = segs[-1]
t0 = datetime(2026, 12, 6, 21, 24, 42, tzinfo=TZ)
seg3["to"] = NOW
seg3["min"] = round((datetime.now(TZ) - t0).total_seconds() / 60.0, 1)
total = round(sum(s["min"] for s in segs), 1)
r["round_elapsed_min"] = total
r["round_elapsed_src"] = f"date 现取 {NOW} − 段3 起点 2026-12-06T21:24:42+08:00（段1+2 沿用已落账值）"
r["min_per_close"] = round(total / max(len(r["closed"]), 1), 2)
r["updated_at"] = NOW
dump(R, r)
print(f"result_59: elapsed={total}min (seg3={seg3['min']}) min_per_close={r['min_per_close']}")

# ---- 3. report_59.md：追加段3 小节 ----
REP = SD / "report_59.md"
txt = REP.read_text(encoding="utf-8-sig")
seg = f"""

## 段3（2026-12-06 21:24:42 → {NOW[11:19]}）· 同号续跑

- 开跑：版本闸 v2.8.33 ✓；preflight exit=0（C5 指纹无漂移）；探针 38/38 GREEN；服务 8877/8990/8991 全在；backlog_claim 认领 TASK-6/TASK-8。
- **闭环 1：R59-F4-POSTCAP-RATIO（真退化 blocker）**。根因：post_cap 口径总敞口门记账累计了乘 F 后的权重，每票 ×0.9 后门放进下一只票把敞口重新填满（F=1.0 4 票/84839 → F=0.9 5 票/83867，ratio=0.9885）；现金预算=1.0 全程不约束，守卫旧注释「现金约束票会被补满」被实测证伪并已在守卫内勘误。修复：d/gate/__init__.py 门记账改用乘 F 前权重（w_pre_f），shadow_f_compare.py 同步修齐；备份 .bak_r59f4。验证：守卫 5 PASS exit=0（T4=0.8991）；accept/check.py --all 42/42 exit=0；test_exposure_trim 17/17；12-04 泛化 ratio=0.8997。
- **闭环 2：R59-8991-DUP-LISTEN**。8991 同时 4 个 python LISTENING（SO_REUSEADDR 静默共享）。修：board_proxy.py 防重入（allow_reuse_address=False + 幂等复用预检）+ p32 探针新增生产端口重复监听判据（RED 实抓 4 pid → 清理单例重启 → GREEN）+ 幂等路径实测。
- 失联检测 exit=1（失联 175 条）→ 按「二选一」立 LOST-ISSUES-SWEEP-175 进 issues+must_carry，专项清扫留待后续轮。
- verify_r59_checklist.py 16/16 PASS exit=0（recheck_r59_review.json 刷新）。
- 终值：closed=18 / equivalent_closed=18 / 累计工时 {total} 分钟（段3 {seg3['min']}）/ min_per_close={r['min_per_close']} / underload=False。
"""
REP.write_text(txt + seg, encoding="utf-8")
print("report_59.md 段3 小节已追加")
