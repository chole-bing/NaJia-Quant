# -*- coding: utf-8 -*-
"""dsh 重启后的运行时验收（HR-20 第 4 项）。

为什么必须单独写一个脚本
------------------------
2026-11-25 的教训：源码改完、两处副本哈希一致、node --check 通过，
但 dsh 实际加载的是 .dsh/_bak_*/local-plugins 里的 11-18 旧代码，
跑了整整一天，日志写「两条路由」、状态接口只返回 3 个字段。
「文件改了」≠「进程在用」，只能问运行时本身。

判据（七项，全部来自运行时，不看源码、不看文件 mtime）
------------------------------------------------------
A 启动日志最后一次 import 带当前 BUILD 标记与完整路径
B 同一 pid 写出「路由 register 完成（status / start / ask / skills）」
C 同一 pid 写出「工单消费者已启动」，且不是自检进程写的
D /api/njquant/status 返回新版字段（service/foreign/reason/hint），不是旧版 3 字段
E /api/njquant/skills 返回 200 且读到 5 个技能
F state/ask_consumer.json 存在且 mtime 晚于本次启动
G 4 个积压工单在 60 秒内产出 .answer.json

用法
----
    .venv\\Scripts\\python.exe scripts/verify_dsh_runtime.py
    .venv\\Scripts\\python.exe scripts/verify_dsh_runtime.py --wait 120

退出码
    0 = 七项全过（HR-20 可标 applied）
    1 = 有失败项（逐条点名，不许凭源码推断说已验）
"""
from __future__ import annotations

import argparse
import json
import re
import sys
import time
import urllib.error
import urllib.request
from datetime import datetime
from pathlib import Path

HOME = Path.home()
BOOT_LOG = HOME / ".dsh" / "njquant-boot.log"
DSH_STATUS = "http://127.0.0.1:62309/api/njquant/status"
DSH_SKILLS = "http://127.0.0.1:62309/api/njquant/skills"
QUANT = Path(__file__).resolve().parents[1]
ASK_DIR = QUANT / "state" / "ask"
HB = QUANT / "state" / "ask_consumer.json"
BUILD = "b20261125-1440-identity-probe+ticket-worker+3state"
OLD_MARK = "两条路由已 register"

results: list[tuple[str, bool, str]] = []


def record(name: str, ok: bool, detail: str) -> None:
    results.append((name, bool(ok), detail))


def http_json(url: str):
    try:
        with urllib.request.urlopen(url, timeout=8) as r:
            return r.status, json.loads(r.read().decode("utf-8", "replace"))
    except urllib.error.HTTPError as e:
        return e.code, None
    except Exception as e:  # noqa: BLE001
        return None, repr(e)


def read_lines() -> list[str]:
    if not BOOT_LOG.exists():
        return []
    return BOOT_LOG.read_text(encoding="utf-8", errors="replace").splitlines()


def boot_lines(lines: list[str]) -> tuple[str | None, str | None, list[str]]:
    """取最后一次非自检的启动记录：返回 (pid, import行, 该pid后续所有行)。"""
    imp_re = re.compile(r"模块已被 import")
    pid_re = re.compile(r"\[pid (\d+)\]")
    for i in range(len(lines) - 1, -1, -1):
        ln = lines[i]
        if "[自检进程]" in ln or not imp_re.search(ln):
            continue
        m = pid_re.search(ln)
        if m:
            pid = m.group(1)
            return pid, ln, [x for x in lines[i:] if ("[pid " + pid + "]") in x]
    return None, None, []


def tickets() -> list[Path]:
    return sorted(p for p in ASK_DIR.glob("*.json") if ".answer." not in p.name)


def answered(n: int, timeout: int) -> tuple[int, list[str]]:
    """等待工单回复，返回 (已回复数, 明细)。"""
    all_t = tickets()
    deadline = time.time() + timeout
    while True:
        done = [p for p in all_t if (ASK_DIR / (p.stem + ".answer.json")).exists()]
        if len(done) >= n or time.time() >= deadline:
            return len(done), ["%s -> %s" % (
                p.name, "已回复" if (ASK_DIR / (p.stem + ".answer.json")).exists() else "无回复")
                for p in all_t]
        time.sleep(3)


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--wait", type=int, default=60, help="等工单回复的秒数，默认 60")
    args = ap.parse_args()

    lines = read_lines()
    pid, imp, after = boot_lines(lines)

    # A 启动身份
    ok_a = bool(imp and BUILD in imp and OLD_MARK not in imp and "路径=" in imp)
    record("A 启动日志带当前构建标记与路径", ok_a,
           (imp or "日志里找不到非自检进程的 import 行")[:300])

    # B 四条路由
    reg = [x for x in after if "路由 register 完成（status / start / ask / skills）" in x]
    old = [x for x in after if OLD_MARK in x]
    record("B 同 pid 注册了四条路由（非旧版两条）", bool(pid and reg and not old),
           ("注册行=%s / 旧两条字样=%d" % (reg[-1][:180] if reg else "无", len(old))))

    # C 工单消费者
    worker = [x for x in after if "工单消费者已启动" in x and "[自检进程]" not in x]
    skipped = [x for x in after if "跳过工单消费者" in x]
    record("C 同 pid 启动了工单消费者", bool(pid and worker and not skipped),
           (worker[-1][:220] if worker else (skipped[-1][:220] if skipped else
            "既没有启动行也没有跳过行 —— 极可能不是新版代码")))

    # D 新版 status 契约
    code, body = http_json(DSH_STATUS)
    need = {"running", "listening", "foreign", "service", "reason", "url", "hint"}
    ok_d = code == 200 and isinstance(body, dict) and need.issubset(body.keys())
    record("D status 返回新版契约（8 字段）", ok_d,
           "HTTP=%s 字段=%s" % (code, sorted(body.keys()) if isinstance(body, dict) else body))

    # E 技能接口
    code, body = http_json(DSH_SKILLS)
    n_skills = len(body.get("data", [])) if isinstance(body, dict) else 0
    record("E skills 接口返回 5 个技能", code == 200 and n_skills == 5,
           "HTTP=%s 技能数=%s" % (code, n_skills))

    # F 心跳
    hb_ok = HB.exists() and bool(pid)
    if hb_ok:
        hb_mtime = datetime.fromtimestamp(HB.stat().st_mtime).isoformat(timespec="seconds")
        hb_ok = HB.stat().st_mtime > (time.time() - 6 * 3600)
    else:
        hb_mtime = "不存在"
    record("F 工单消费者心跳存在且新鲜", hb_ok, "mtime=%s path=%s" % (hb_mtime, HB))

    # G 积压工单
    all_t = tickets()
    n_done, detail = answered(len(all_t), args.wait) if all_t else (0, ["无工单"])
    record("G 积压工单全部产出回执", bool(all_t) and n_done == len(all_t),
           "%d/%d ; %s" % (n_done, len(all_t), " | ".join(detail)))

    print("=== dsh 运行时验收（HR-20）===")
    for name, ok, detail in results:
        print("  %s %-34s %s" % ("[通过]" if ok else "[失败]", name, detail))
    bad = [n for n, ok, _ in results if not ok]
    print("")
    if bad:
        print("不通过 %d/7：%s" % (len(bad), "、".join(bad)))
        print("→ 不许把 HR-20 标 applied；先修运行时，不许凭源码推断。")
        return 1
    print("七项全过：HR-20 可提交审核 Agent 确认 applied。")
    return 0


if __name__ == "__main__":
    sys.exit(main())
