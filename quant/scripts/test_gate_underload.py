# -*- coding: utf-8 -*-
"""G24 提前收口例外的控制组（HR-91 acceptance ②）。

改判据必须证明它既能放行、也能挡住。本组造 5 个独立 state 目录跑真闸门：
  ① elapsed=12 + 三数全 0（队列真空）      → G24 PASS（例外成立）
  ② elapsed=12 + backlog 未解冻>0           → G24 FAIL
  ③ elapsed=12 + HR 未 applied>0            → G24 FAIL
  ④ elapsed=12 + 探针有 RED                 → G24 FAIL
  ⑤ elapsed=72（正常跑满）                  → G24 PASS（不看三数）
  ⑥ result 里声明三数全 0、但真源里 backlog 有 26 条 → 必须 FAIL
     （这条是本组的关键：证明「声明不算数，闸门自己数」）

跑法：.venv/Scripts/python.exe scripts/test_gate_underload.py
退出码：0 全过 / 1 有组不符
"""
from __future__ import annotations

import json
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

QUANT = Path(__file__).resolve().parents[1]
GATE = QUANT / "accept" / "_loop_gate.py"
PY = sys.executable
PASS = 0
FAIL = 0


def ok(name, cond, extra=""):
    global PASS, FAIL
    if cond:
        PASS += 1
        print(f"[PASS] {name}" + (f" — {extra}" if extra else ""))
    else:
        FAIL += 1
        print(f"[FAIL] {name}" + (f" — {extra}" if extra else ""))


def write(p: Path, obj) -> None:
    p.write_text(json.dumps(obj, ensure_ascii=False), encoding="utf-8")


def fixture(root: Path, *, elapsed: float | None, backlog_open: int, hr_unapplied: int,
            probes_red: int, declared_vacuum: bool = False) -> Path:
    sd = root / "state"
    sd.mkdir(parents=True, exist_ok=True)
    res = {"round": 48, "status": "pending_gate",
           "started_at": "2026-12-02T14:21:00+08:00",
           "generated_at": "2026-12-02T15:40:00+08:00",
           "round_elapsed_src": "控制组构造（产物落盘聚窗）",
           "closed": [], "closed_count": 0, "distinct_close_count": 0,
           "equivalent_closed": 0, "probe": {"total": 1, "red": [], "blocked": 0}}
    if elapsed is not None:
        res["round_elapsed_min"] = elapsed
        res["active_minutes"] = elapsed
    # HR-91 / NF91：闸门 G24 强制 result.underload 必须是 bool，缺字段会先于 elapsed
    # 判据报「缺 underload 字段」。控制组夹具必须带上它，否则「跑满 72 分钟应 PASS」
    # 这组会被缺字段恒打成 FAIL——判据升级后夹具没跟上（r51 实测抓出）。
    # 语义（与闸门 _measured_ul 完全一致）：underload = elapsed<70 且三数非全 0。
    # ①三数全0→false（真空例外）; ②③④→true; ⑤跑满→false; ⑥声明false但真源backlog=26
    #    → 闸门实测 true，声明 false 不一致 → FAIL（这正是⑥要验的「声明≠实测」）。
    res["underload"] = bool(elapsed is not None and elapsed < 70
                            and not (backlog_open == 0 and hr_unapplied == 0 and probes_red == 0))
    # G24（HR-91）无条件要求 underload_proof 是 dict 且三键与闸门实测一致——
    # 即便跑满 70 分钟（⑤）也必须带，否则「缺 proof」恒红。⑥故意把 proof 填 0/0/0
    # 而真源 backlog=26，用来验「声明≠实测」仍会红。
    if declared_vacuum:
        res["underload_proof"] = {"backlog_unfrozen": 0, "hr_unapplied": 0, "probes_red": 0}
    else:
        res["underload_proof"] = {"backlog_unfrozen": backlog_open,
                                  "hr_unapplied": hr_unapplied, "probes_red": probes_red}
    write(sd / "result_48.json", res)
    write(sd / "result_47.json", {"round": 47, "generated_at": "2026-12-02T12:00:00+08:00"})
    write(sd / "issues_48.json", {"round": 48, "issues": []})
    write(sd / "task_card_48.json", {"round": 48, "items": []})
    write(sd / "backlog_frozen.json",
          {"items": [{"id": f"BF-{i}", "severity": "major"} for i in range(backlog_open)]})
    write(sd / "human_rulings.json",
          {"rulings": [{"id": f"HR-{i}", "applied": i >= hr_unapplied}
                       for i in range(max(hr_unapplied, 3))]})
    results = [{"probe": "P01", "verdict": "GREEN"}]
    results += [{"probe": f"PX{i}", "verdict": "RED"} for i in range(probes_red)]
    write(sd / "probe_report_48.json", {"round": 48, "results": results})
    (sd / "report_48-audit.md").write_text("# 控制组\n", encoding="utf-8")
    write(sd / "_last_check.json", {"ts": "2026-12-02T15:40:00+08:00"})
    return sd


def run(sd: Path) -> tuple[str, str]:
    out = sd.parent / "gate_out.json"
    subprocess.run([PY, str(GATE), "--round", "48", "--state-dir", str(sd),
                    "--json", str(out)], capture_output=True, text=True)
    if not out.is_file():
        return "MISSING", "闸门没写出 json"
    doc = json.loads(out.read_text(encoding="utf-8"))
    checks = doc.get("checks") or doc.get("items") or []
    for c in checks:
        if str(c.get("id")) == "G24":
            return str(c.get("verdict") or c.get("status")), str(c.get("detail") or c.get("msg") or "")[:120]
    return "NOG24", "未找到 G24 条目"


def run_id(sd: Path, gid: str) -> tuple[str, str]:
    """同 run()，但取任意判据的 verdict（G25 用）。"""
    out = sd.parent / f"gate_out_{gid}.json"
    subprocess.run([PY, str(GATE), "--round", "48", "--state-dir", str(sd),
                    "--json", str(out)], capture_output=True, text=True)
    if not out.is_file():
        return "MISSING", "闸门没写出 json"
    doc = json.loads(out.read_text(encoding="utf-8"))
    for c in (doc.get("checks") or doc.get("items") or []):
        if str(c.get("id")) == gid:
            return str(c.get("verdict") or c.get("status")), str(c.get("detail") or c.get("msg") or "")[:140]
    return "NO" + gid, "未找到该条目"


def main() -> int:
    with tempfile.TemporaryDirectory() as td:
        root = Path(td)
        cases = [
            ("① elapsed=12 + 三数全 0 → PASS", dict(elapsed=12, backlog_open=0, hr_unapplied=0,
                                              probes_red=0), "PASS"),
            ("② elapsed=12 + backlog 26 条 → FAIL", dict(elapsed=12, backlog_open=26,
                                                   hr_unapplied=0, probes_red=0), "FAIL"),
            ("③ elapsed=12 + HR 未 applied 47 → FAIL", dict(elapsed=12, backlog_open=0,
                                                      hr_unapplied=47, probes_red=0), "FAIL"),
            ("④ elapsed=12 + 探针 RED 1 条 → FAIL", dict(elapsed=12, backlog_open=0,
                                                   hr_unapplied=0, probes_red=1), "FAIL"),
            ("⑤ elapsed=72 → PASS（不看三数）", dict(elapsed=72, backlog_open=26,
                                              hr_unapplied=47, probes_red=1), "PASS"),
            ("⑥ 声明三数全 0 但真源 backlog=26 → FAIL", dict(elapsed=12, backlog_open=26,
                                                      hr_unapplied=0, probes_red=0,
                                                      declared_vacuum=True), "FAIL"),
        ]
        for i, (name, kw, want) in enumerate(cases):
            sub = root / f"c{i}"
            sub.mkdir()
            sd = fixture(sub, **kw)
            got, detail = run(sd)
            ok(name, got == want, f"got={got} · {detail}")

        # ---- G25 轮间间隔（HR-98）：上一轮收工到本轮开工 <30 分钟必须 WARN ----
        # 原来这份控制组只有 G24，G25 的判据从上线起没被验过一次（连「会不会挡」都不知道）。
        for i, (name, prev_gen, want) in enumerate([
            ("⑦ 上一轮 141 分钟前收工 → G25 PASS", "2026-12-02T12:00:00+08:00", "PASS"),
            ("⑧ 上一轮 21 分钟前收工 → G25 WARN（禁碎片化连跑）", "2026-12-02T14:00:00+08:00", "WARN"),
            ("⑨ 上一轮只差 5 分钟 → G25 WARN", "2026-12-02T14:16:00+08:00", "WARN"),
        ]):
            sub = root / f"g25_{i}"
            sub.mkdir()
            sd = fixture(sub, elapsed=72, backlog_open=0, hr_unapplied=0, probes_red=0)
            write(sd / "result_47.json", {"round": 47, "generated_at": prev_gen})
            got, detail = run_id(sd, "G25")
            ok(name, got == want, f"got={got} · {detail}")

    print(f"\n合计 PASS {PASS} / FAIL {FAIL}")
    return 0 if FAIL == 0 else 1


if __name__ == "__main__":
    sys.exit(main())
