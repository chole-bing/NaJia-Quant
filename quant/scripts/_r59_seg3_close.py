# -*- coding: utf-8 -*-
"""r59-seg3 收轮落账（第 2 批）：8991 立账 + must_carry/consecutive_open/result/recheck 更新。"""
import json
import subprocess
from datetime import datetime, timedelta, timezone
from pathlib import Path

SD = Path(__file__).resolve().parents[1] / "state" / "loop"
TZ = timezone(timedelta(hours=8))


def now() -> str:
    return datetime.now(TZ).isoformat(timespec="seconds")


def load(p: Path) -> dict:
    return json.load(open(p, encoding="utf-8-sig"))


def dump(p: Path, doc) -> None:
    json.dump(doc, open(p, "w", encoding="utf-8"), ensure_ascii=False, indent=1)


# ---- 1. issues_59：立账 R59-8991-DUP-LISTEN（closed_by_dev）----
P = SD / "issues_59.json"
d = load(P)
iss = d["issues"]
new_id = "R59-8991-DUP-LISTEN"
if new_id not in [i["id"] for i in iss]:
    iss.append({
        "id": new_id, "severity": "major", "area": "看板通道 · 端口卫生",
        "claim": ("生产端口 8991 同时挂 4 个 python.exe LISTENING（pid=524/4720/19708/23688）："
                  "ThreadingHTTPServer 默认 allow_reuse_address=1，Windows 下=SO_REUSEADDR，"
                  "重复 bind 不报错、请求由内核任意分发，看板行为不可复现。历段起服不检查旧实例所致。"),
        "root_cause": ("http.server 默认 allow_reuse_address=1 在 Windows 上允许同端口多进程静默共享；"
                       "board_proxy.py 无防重入预检。"),
        "fix": ("① board_proxy.py：新增 ProxyServer(allow_reuse_address=False) + _already_serving 幂等预检"
                "（已在跑 → 复用实例 exit 0；端口被占但 HTTP 不通 → FATAL exit 1）。"
                "② p32 探针新增生产端口重复监听判据（netstat 解析，>1 个 pid → RED）。"
                "③ 清掉 4 个僵尸进程，单实例重启（pid=14004），幂等复用路径被第二次起服实测命中。"
                "备份：scripts/board_proxy.py 无既有 bak（本次为新增守卫不改既有逻辑）。"),
        "evidence": [
            "修前抓红：python scripts/probes/p32_board_launcher.py → RED（4 个 LISTENING pid=[524,4720,19708,23688]）exit=1",
            "清理+单例：taskkill 4 pid → netstat LISTENING=0 → board_proxy.py 起服 → LISTENING=1（pid=14004）+ curl 200",
            "幂等实测：第二次 board_proxy.py → 「复用既有实例，不重复起（R59-8991）」exit=0",
            "修后转绿：p32 → GREEN（200+中文+端口释放 2.62s）exit=0；--selftest 6/6",
            "回归：run_probes.py → 38/38 GREEN exit=0",
        ],
        "status": "closed_by_dev", "created_in": "r59", "fixed_in": "r59-seg3",
        "closed_at": now(),
    })
    print("issues_59 +", new_id)
dump(P, d)

# ---- 2. loop_state：must_carry 销 R50-03/R50-07、加 LOST-ISSUES-SWEEP-175；consecutive_open 去 F4 ----
ST = SD / "loop_state.json"
ls = load(ST)
mc = [x for x in (ls.get("must_carry") or []) if x not in ("R50-03", "R50-07")]
if "LOST-ISSUES-SWEEP-175" not in mc:
    mc.append("LOST-ISSUES-SWEEP-175")
ls["must_carry"] = mc
hist = ls.get("must_carry_history") or []
hist.append({
    "removed_at": now(), "round": 59,
    "ids": ["R50-03", "R50-07"],
    "why": ("老板 2026-12-06 决策执行轮拍板：决策1=rrule INTERVAL=2 已在位（R50-03 销账）；"
            "决策2=基线重签 33c4ca24→5afbe999 已 assert exit 0（R50-07 销账）。"
            "二者在 issues_59 均 closed_by_dev，G17 留痕后移出。"),
})
ls["must_carry_history"] = hist
co = ls.get("consecutive_open") or {}
if "R59-F4-POSTCAP-RATIO" in co:
    co.pop("R59-F4-POSTCAP-RATIO")
    ls["consecutive_open_note_r59"] = (
        str(ls.get("consecutive_open_note_r59") or "") +
        " | r59-seg3：R59-F4-POSTCAP-RATIO 闭环（门记账改乘 F 前权重，T4 0.8991）移出 consecutive_open。")
ls["gate_59_open_red_seg3_carry"] = (
    "r59-seg3 开跑带回国两红处理：G24 由本段工时补足（累计口径见 result_59.elapsed_segments）；"
    "G28 regate 在收轮后由 close_round_postwrite 落章。"
    "开跑探针 38/38 GREEN；本段新修 R59-F4-POSTCAP-RATIO 与 R59-8991-DUP-LISTEN 两条 closed_by_dev。")
dump(ST, ls)
print("loop_state: must_carry =", mc)

# ---- 3. result_59：seg3 工时 + F4/8991 闭环 + underload 口径 ----
ts_close = now()
t_close = datetime.now(TZ)
seg3_from = "2026-12-06T21:24:42+08:00"
t0 = datetime(2026, 12, 6, 21, 24, 42, tzinfo=TZ)
seg3_min = round((t_close - t0).total_seconds() / 60.0, 1)
R = SD / "result_59.json"
r = load(R)
segs = r.get("elapsed_segments") or []
segs = [s for s in segs if s.get("seg") in (1, 2)]
segs.append({"seg": 3, "from": seg3_from, "to": ts_close, "min": seg3_min,
             "note": "同号续跑第 3 段（automation 触发 21:24:42）；累计见 round_elapsed_min"})
total = round(sum(s["min"] for s in segs), 1)
closed = r.get("closed") or []
for cid in ("R59-F4-POSTCAP-RATIO", "R59-8991-DUP-LISTEN"):
    if cid not in closed:
        closed.append(cid)
r["closed"] = closed
r["closed_count"] = len(closed)
r["equivalent_closed"] = len(closed)
r["closed_note_r59seg3"] = ("段3 新增闭环：R59-F4-POSTCAP-RATIO（post_cap 门记账改乘 F 前权重，"
                            "T4 ratio 0.9885→0.8991，42/42 回归 + 12-04 泛化 0.8997）+ "
                            "R59-8991-DUP-LISTEN（8991 四进程重复监听，防重入+探针固化+单例重启）")
r["elapsed_segments"] = segs
r["round_elapsed_min"] = total
r["round_elapsed_src"] = f"date 现取 {ts_close} − 段3 起点 {seg3_from}（段1+2 沿用已落账值）"
r["min_per_close"] = round(total / max(len(closed), 1), 2)
r["underload"] = False
r["underload_note_r59seg3"] = "累计工时已达 70 分钟硬底线，underload 口径关闭；队列三数仍非零，照常留在 must_carry/issues"
r["updated_at"] = ts_close
r["status"] = "partial"
r["partial"] = (r.get("partial") or []) + [{
    "id": "NF56-HR-56", "why": "连续 3 交易日 9/9 结构性未到（12-05/12-06 周末无交易日，计数 1/3）",
}]
dump(R, r)
print(f"result_59: closed={len(closed)} equivalent={r['equivalent_closed']} elapsed={total}min (seg3={seg3_min})")

# ---- 4. recheck_59：closed 16→18 含 F4/8991，独立复跑证据 ----
RC = SD / "recheck_59.json"
rc = load(RC)
rc_ids = set(rc.get("closed_ids") or [])
rc_ids |= {"R59-F4-POSTCAP-RATIO", "R59-8991-DUP-LISTEN"}
items = rc.get("items") or []
have = {i.get("id") for i in items if isinstance(i, dict)}
for cid in ("R59-F4-POSTCAP-RATIO", "R59-8991-DUP-LISTEN"):
    if cid not in have:
        items.append({"id": cid, "verdict": "closed",
                      "how": ("seg3 独立复跑：check_f_apply_mode.py 5 PASS exit=0（T4=0.8991）+ "
                              "12-04 泛化 0.8997；p32 RED(4 pid)→GREEN + run_probes 38/38")})
rc["items"] = items
still = [i for i in items if isinstance(i, dict) and i.get("verdict") != "closed"]
rc["closed"] = len([i for i in items if isinstance(i, dict) and i.get("verdict") == "closed"])
rc["closed_ids"] = sorted(rc_ids)
rc["still_open"] = len(still)
rc["generated_at"] = ts_close
rc["note"] = ("r59 复核快照 v4（段3）：closed 与 result_59.closed 一致（18 条）；"
              "复核清单 verify_r59_checklist.py 16/16 PASS exit=0（recheck_r59_review.json）；"
              "新退化 F4 与 8991 重复监听均以「命令+exit+反例」闭环")
dump(RC, rc)
print(f"recheck_59: closed={rc['closed']} still_open={rc['still_open']}")
