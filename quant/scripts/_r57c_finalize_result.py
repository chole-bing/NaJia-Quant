# -*- coding: utf-8 -*-
"""r57c · 收口前最终校数：工时重算 + underload_proof 用闸门同口径实测 + 探针红集合对齐。"""
import io
import json
from datetime import datetime, timedelta, timezone
from pathlib import Path

Q = Path(__file__).resolve().parent.parent
SD = Q / "state/loop"
TZ = timezone(timedelta(hours=8))
NOW = datetime.now(TZ)
A0 = datetime.fromisoformat("2026-12-04T10:15:31+08:00")
A1 = datetime.fromisoformat("2026-12-04T10:31:32+08:00")
B0 = datetime.fromisoformat("2026-12-04T12:04:05+08:00")
B1 = datetime.fromisoformat("2026-12-04T12:42:06+08:00")  # 限流前最后落盘：scripts/check_applied_evidence.py
C0 = datetime.fromisoformat("2026-12-04T14:36:45+08:00")  # 限流解除恢复
SEG_A = round((A1 - A0).total_seconds() / 60, 1)
SEG_B = round((B1 - B0).total_seconds() / 60, 1)
SEG_C = round((NOW - C0).total_seconds() / 60, 1)
TOTAL = round(SEG_A + SEG_B + SEG_C, 1)
GAP2 = round((C0 - B1).total_seconds() / 60, 1)


def ld(p):
    return json.load(io.open(p, encoding="utf-8-sig"))


# 与 accept/_loop_gate.py::_measure_queue_vacuum 完全同口径
iss = ld(SD / "issues_57.json")
done = {str(x.get("id")) for x in iss["issues"]
        if str(x.get("status", "")).lower() in ("closed", "closed_by_dev", "done", "resolved", "verified")}
bf = ld(SD / "backlog_frozen.json")
backlog_open = sum(1 for x in bf.get("items") or [] if str(x.get("id")) not in done)
hr = ld(SD / "human_rulings.json")["rulings"]
hr_unapplied = sum(1 for r in hr if not r.get("applied"))
pr = ld(SD / "probe_report_57.json")
probe_bad = sum(1 for x in pr.get("results") or []
                if str(x.get("verdict", "")).upper() in ("RED", "BROKEN", "BLOCKED"))
red = [str(x.get("probe")) for x in pr.get("results") or []
       if str(x.get("verdict", "")).upper() in ("RED", "BROKEN", "BLOCKED")]

p = SD / "result_57.json"
d = ld(p)
d["generated_at"] = NOW.isoformat(timespec="seconds")
d["updated_at"] = d["generated_at"]
d["round_elapsed_min"] = TOTAL
d["elapsed_segments"] = {"seg_a_min": SEG_A, "seg_b_min": SEG_B, "seg_c_min": SEG_C,
                         "gap_min_not_counted": 91.0,
                         "gap2_min_not_counted": GAP2,
                         "note": "时间盒按实质工时算；两段空档（10:33→12:04 共 91 分钟、"
                                 "12:42:06→14:36:45 共 %.1f 分钟限流）均无落盘，不计工时" % GAP2}
d["round_elapsed_src"] = (
    "三段实测相加（非估算）：段A 10:15:31→10:31:32=%.1f 分钟；段B 12:04:05→12:42:06=%.1f 分钟"
    "（12:42:06 = 限流前最后落盘 scripts/check_applied_evidence.py 的 mtime，find -newermt 实测）；"
    "段C 14:36:45→%s=%.1f 分钟。两段空档均经 find -newermt 验证无任何落盘，不计工时。"
    % (SEG_A, SEG_B, NOW.strftime("%H:%M:%S"), SEG_C))
d["underload"] = bool(TOTAL < 70 and (backlog_open or hr_unapplied or probe_bad))
d["underload_proof"] = {
    "backlog_unfrozen": backlog_open,
    "hr_unapplied": hr_unapplied,
    "probes_red": probe_bad,
    "src": "与 accept/_loop_gate.py::_measure_queue_vacuum 同口径自算（issues_57 终态 + "
           "backlog_frozen.json + human_rulings.json + probe_report_57.json）",
    "note": "三数由闸门自己数，本文件只抄；不一致 G24 直接判红。工时 %.1f 分钟。" % TOTAL,
}
d["probe"] = {"red": red, "blocked": [], "total": pr.get("total"), "green": pr.get("green"),
              "src": "state/loop/probe_report_57.json",
              "red_note": "收口实测 %d 红 / %d 绿。P04/P24/P30 三条自指类探针在轮中反复翻转，"
                          "最终靠「先把账对平再让探针判」收敛，过程见 report_57-driver.md §2。"
                          % (len(red), pr.get("green") or 0)}
eq = d["equivalent_closed"]
d["min_per_close"] = round(TOTAL / eq, 2)
d["min_per_close_note"] = "%.1f 分钟 / %d 件等效 = %.2f 分钟一件（G22 门槛 ≤2.7）" % (TOTAL, eq, TOTAL / eq)
p.write_text(json.dumps(d, ensure_ascii=False, indent=1), encoding="utf-8")
print("segA=%.1f segB=%.1f segC=%.1f total=%.1f gap2=%.1f underload=%s"
      % (SEG_A, SEG_B, SEG_C, TOTAL, GAP2, d["underload"]))
print("backlog=%d hr=%d probes=%d red=%s" % (backlog_open, hr_unapplied, probe_bad, red))
print("eq=%d closed=%d min_per_close=%.2f" % (eq, d["closed_count"], d["min_per_close"]))
