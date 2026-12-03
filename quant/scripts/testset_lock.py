"""
测试集锁 · 开锁与访问登记工具（P-Z C1/C4/C5 的实现载体）

契约要求（P0 §7 第 2 条 / P-Z §3.3）：
  - 测试集**全局只开一次**，读取需人工开锁，每次写日志并递减计数；
  - `_test/` 文件访问日志必须为空（C1）；开锁计数 ≤ 1（C5）；
  - 测试集文件在工作区之外**或**有读保护（C4）。

本工具提供三样东西：
  1. `_LOCK.json`   —— 锁状态 + 开锁历史（唯一真源，禁止手改）
  2. `_access_log.jsonl` —— 每次读取的登记（谁、何时、为什么、哪个 unlock_id）
  3. `log-access`   —— **读取前的强制登记入口**：锁着且无有效 unlock_id 时直接拒绝

⚠ 这是「登记制」读保护：它不能物理阻止 read_parquet，但能让 P-Z C1 的判定
   （日志为空）变成可执行的事实——只要你按契约在读取前调用 `log-access`。

用法（在 najaai quant/ 下）：
  python scripts/testset_lock.py status
  python scripts/testset_lock.py unlock --reason "终审 F2-F5 对拍" --by user
  python scripts/testset_lock.py log-access --unlock-id <id> --script scripts/xx.py --purpose "终审"
  python scripts/testset_lock.py lock
  python scripts/testset_lock.py verify          # 只跑本工具的 4 项自检
"""
from __future__ import annotations

import argparse
import json
import sys
from datetime import datetime, timezone, timedelta
from pathlib import Path

CST = timezone(timedelta(hours=8))
TEST_DIR = Path(__file__).resolve().parents[1] / "data" / "_test"
LOCK = TEST_DIR / "_LOCK.json"
LOG = TEST_DIR / "_access_log.jsonl"
MAX_UNLOCK = 1


def now() -> str:
    return datetime.now(CST).isoformat(timespec="seconds")


def load_lock() -> dict:
    if LOCK.exists():
        return json.loads(LOCK.read_text(encoding="utf-8"))
    return {"locked": True, "max_unlock": MAX_UNLOCK, "unlock_count": 0, "history": []}


def save_lock(d: dict) -> None:
    TEST_DIR.mkdir(parents=True, exist_ok=True)
    LOCK.write_text(json.dumps(d, ensure_ascii=False, indent=2), encoding="utf-8")


def read_log() -> list[dict]:
    if not LOG.exists():
        return []
    out = []
    for ln in LOG.read_text(encoding="utf-8").splitlines():
        ln = ln.strip()
        if ln:
            try:
                out.append(json.loads(ln))
            except json.JSONDecodeError:
                out.append({"_malformed": ln})
    return out


def cmd_init(_a) -> int:
    if LOCK.exists():
        print(f"已存在锁文件，未覆盖：{LOCK}（改状态请用 unlock/lock）")
        return 0
    save_lock({"locked": True, "max_unlock": MAX_UNLOCK, "unlock_count": 0,
               "history": [{"ts": now(), "action": "init", "by": "testset_lock.py",
                            "reason": "建立登记制读保护（P-Z C4）"}]})
    print(f"已初始化锁文件：{LOCK}（locked=true, unlock_count=0/{MAX_UNLOCK}）")
    return 0


def cmd_status(_a) -> int:
    d = load_lock()
    logs = read_log()
    print(f"锁文件：{'存在' if LOCK.exists() else '不存在（未初始化）'}  {LOCK}")
    print(f"状态：locked={d['locked']}  unlock_count={d['unlock_count']}/{d.get('max_unlock', MAX_UNLOCK)}")
    if d["history"]:
        print("开锁历史：")
        for h in d["history"][-5:]:
            print(f"  - {h.get('ts')} {h.get('action')} by={h.get('by')} reason={h.get('reason')}")
    else:
        print("开锁历史：空")
    print(f"访问日志：{len(logs)} 条  {LOG}")
    for r in logs[-3:]:
        print(f"  · {r}")
    return 0


def cmd_unlock(a) -> int:
    d = load_lock()
    mx = int(d.get("max_unlock", MAX_UNLOCK))
    if int(d["unlock_count"]) >= mx:
        print(f"拒绝：开锁次数已达上限 {d['unlock_count']}/{mx}（P0 §7 第 2 条：测试集全局只开一次）")
        print("      后续验证只能靠影子期新数据，不得重复开锁。")
        return 2
    d["unlock_count"] = int(d["unlock_count"]) + 1
    d["locked"] = False
    uid = f"u-{datetime.now(CST).strftime('%Y%m%dT%H%M%S')}"
    d["history"].append({"ts": now(), "action": "unlock", "unlock_id": uid,
                         "by": a.by, "reason": a.reason})
    save_lock(d)
    print(f"已开锁 unlock_id={uid}（剩余可用次数 {mx - d['unlock_count']}）")
    print("⚠ 用完请执行 `lock` 复位；每次读取必须 `log-access` 登记，否则 P-Z C1 判 FAIL。")
    return 0


def cmd_lock(_a) -> int:
    d = load_lock()
    d["locked"] = True
    d["history"].append({"ts": now(), "action": "lock", "by": "tool"})
    save_lock(d)
    print("已复位为锁定状态。")
    return 0


def cmd_log_access(a) -> int:
    d = load_lock()
    valid = any(h.get("action") == "unlock" and h.get("unlock_id") == a.unlock_id for h in d["history"])
    if not LOCK.exists():
        print("拒绝：锁文件不存在，先执行 `status` 初始化（禁止无锁读取测试集）")
        return 2
    if d["locked"] or not valid:
        print(f"拒绝：当前 locked={d['locked']}，unlock_id={a.unlock_id!r} 不在开锁历史中。"
              "读取测试集前必须 `unlock` 并携带有效 unlock_id。")
        return 2
    rec = {"ts": now(), "unlock_id": a.unlock_id, "script": a.script,
           "purpose": a.purpose, "files": a.files or ["etf_daily_test.parquet"]}
    LOG.parent.mkdir(parents=True, exist_ok=True)
    with open(LOG, "a", encoding="utf-8") as f:
        f.write(json.dumps(rec, ensure_ascii=False) + "\n")
    print(f"已登记访问：{rec}")
    return 0


def cmd_verify(_a) -> int:
    """本工具 4 项自检（对应 P-Z C1/C4/C5 的机制层）。"""
    rows = []
    d = load_lock()
    exists = LOCK.exists()
    rows.append(("锁文件存在", exists, str(LOCK)))
    rows.append(("开锁计数 ≤ 上限", int(d.get("unlock_count", 0)) <= int(d.get("max_unlock", MAX_UNLOCK)),
                 f"{d.get('unlock_count')}/{d.get('max_unlock', MAX_UNLOCK)}"))
    logs = read_log()
    rows.append(("访问日志可解析", all("_malformed" not in r for r in logs),
                 f"{len(logs)} 条" + ("，存在损坏行" if any('_malformed' in r for r in logs) else "")))
    # 若处于锁定态却存在访问记录 → 说明有人绕过登记（或开锁后未复位）
    rows.append(("锁定态无未登记访问", not (d["locked"] and logs and
                 not any(h.get("action") == "unlock" for h in d["history"])),
                 "锁定且有历史访问" if (d["locked"] and logs) else "正常"))
    bad = [r for r in rows if not r[1]]
    for n, ok, det in rows:
        print(f"{'PASS' if ok else 'FAIL'} | {n} | {det}")
    print("PASS" if not bad else "FAIL")
    return 0 if not bad else 1


def main() -> int:
    ap = argparse.ArgumentParser()
    sub = ap.add_subparsers(dest="cmd", required=True)
    sub.add_parser("init").set_defaults(fn=cmd_init)
    sub.add_parser("status").set_defaults(fn=cmd_status)
    p = sub.add_parser("unlock")
    p.add_argument("--reason", required=True)
    p.add_argument("--by", default="user")
    p.set_defaults(fn=cmd_unlock)
    sub.add_parser("lock").set_defaults(fn=cmd_lock)
    p = sub.add_parser("log-access")
    p.add_argument("--unlock-id", required=True)
    p.add_argument("--script", required=True)
    p.add_argument("--purpose", required=True)
    p.add_argument("--files", nargs="*")
    p.set_defaults(fn=cmd_log_access)
    sub.add_parser("verify").set_defaults(fn=cmd_verify)
    a = ap.parse_args()
    return a.fn(a)


if __name__ == "__main__":
    sys.exit(main())
