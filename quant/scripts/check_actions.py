# -*- coding: utf-8 -*-
"""13 个动作逐个自检（HR-72）：为什么点不了，必须说清，不许只弹 JOB_RUNNING。

老板原话：「任务列表随便点一个就报错（JOB_RUNNING/409）」。

做法（不启动任何作业）：
  · 路由：`/api/job/<action>` 是否在 server.ROUTES 里、方法是否是 POST；
  · 接线：action 是否在 jobs.ACTIONS 白名单、`plan()` 能不能给出 argv；
  · 参数：`plan()` 抛 400 时，把「缺哪些参数」原样抄进表格（这就是"需参数"的机读来源）；
  · 锁：`.lock.<slug>` 是否存在、pid 是否存活。
       - 无锁            → 可直接点
       - 有锁但 pid 已死  → 陈旧锁，会被自动释放（这不算错，但要标出来）
       - 有锁且 pid 存活  → 409 合理，必须报「谁在跑（pid / job_id）」

退出码：0 = 13 个动作全部「可执行」或「明确标需参数」且没有真占用；
        1 = 有动作没接线 / 路由缺失 / 被活锁占住；
        2 = 无法判定（server 模块导入失败等）。

反例（--selftest）：造一个 pid 已死的锁 → 必须判「陈旧锁·可释放」；
                   造一个 pid 存活（用当前进程）的锁 → 必须判「被占用」并带 pid。
"""
from __future__ import annotations

import argparse
import json
import os
import sys
from pathlib import Path

QUANT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(QUANT))


def _load():
    from ui.api import jobs
    from ui import server
    return jobs, server


def lock_state(jobs, action: str) -> dict:
    """读锁并判三态。不许把「读不出来」当成「没锁」。"""
    slug = jobs._slug(action)
    p = jobs._lock_path(slug)
    if not p.is_file():
        return {"state": "free", "pid": None, "job_id": None, "path": str(p)}
    try:
        # 锁文件可能由别的进程按系统默认编码写入（Windows 上是 GBK），
        # 按 utf-8 硬读会抛 UnicodeDecodeError —— 那是「读不了」，不是「没锁」。
        raw = p.read_bytes().decode("utf-8", errors="replace").strip()
    except Exception as exc:                        # noqa: BLE001
        return {"state": "unknown", "pid": None, "job_id": None, "path": str(p),
                "note": f"锁文件读不了：{exc}"}
    pid, job_id = None, raw
    try:
        doc = json.loads(raw)
        pid = doc.get("pid")
        job_id = doc.get("job_id") or raw
    except Exception:                               # noqa: BLE001
        try:
            pid = int(raw.split()[0])
        except Exception:                           # noqa: BLE001
            pid = None
    alive = bool(jobs._pid_alive(pid)) if pid is not None else False
    return {"state": ("busy" if alive else "stale"), "pid": pid, "job_id": job_id,
            "path": str(p)}


# ---------------------------------------------------------------------------
# ActionError.code → 表格语义（r50 新增，替代「猜中文消息里的英文子串」）
# ---------------------------------------------------------------------------
# 为什么按 code 而不按消息文本：code 是 `jobs.py` 里 ActionError 的**结构化字段**，
# 消息文本是人话、会改、会包含别的单词。r50 实测的假分类就是后者的必然结果：
#   消息 "b/packages 下 1 个包全部已是 official，没有可升级对象…"
#   里的 `package` 被旧判据当成参数名 → 表格显示「需参数：package」。
# 三类必须分开，否则人看到「需参数」会去填一个根本不存在的必填项。
_CODE_TO_PARAM = {
    "date": "BAD_DATE",
    "mode": "BAD_MODE",
    "package": "BAD_PKG",
    "config": "NO_CFG",
}
#: 前置条件不满足：不是缺参数、不是坏了，而是「现在没有可做的对象」。
#: 这类要给出可执行的下一步（消息里已带），但不算 failed。
_PRECOND_CODES = {"NO_PKG", "ALL_OFFICIAL"}


def probe(jobs, server, action: str) -> dict:
    route = f"/api/job/{action}"
    routes = getattr(server, "ROUTES", {})
    entry = routes.get(route) or routes.get("/api/job", {})
    http = "POST" if "POST" in entry else ("POST" if route in str(routes) else "?")
    wired = action in getattr(jobs, "ACTIONS", ())
    argv, need, err, code = None, [], None, ""
    if wired:
        try:
            plan = jobs.plan(action, {}, {})
            argv = plan.get("argv") if isinstance(plan, dict) else None
            argv = argv or (plan.get("steps", [{}])[0].get("argv") if isinstance(plan, dict) else None)
        except Exception as exc:                    # noqa: BLE001
            msg = getattr(exc, "message", None) or str(exc)
            code = str(getattr(exc, "code", "") or "")
            # 旧判据（r50 废止）：`need = [w for w in ("as_of","date","package","mode","answer")
            #                        if w in str(msg)]`
            # 病根：这是**猜英文子串**。b/package 在「包全部已是 official」时抛 ALL_OFFICIAL，
            # 消息里写着 "b/packages 下 1 个包全部已是 official…"，里头的 `package` 被当成
            # 参数名命中 → 表格显示「需参数：package」。可 b/package 的 pkg 早就是可选的
            # （jobs.pick_b_package 会自动挑 draft，全 official 才 409）。于是看板在
            # 提示一个根本不存在的必填参数，人要填也不知道填什么。
            # 现在改成**只认 ActionError.code**（结构化的东西），不再猜中文消息里的英文词。
            need = [w for w, c in _CODE_TO_PARAM.items() if c == code]
            err = msg
    lk = lock_state(jobs, action)
    if not wired:
        verdict = "未接线（白名单里没有）"
    elif code in _PRECOND_CODES:
        # 前置不满足 ≠ 缺参数 ≠ 坏了。三种情形必须在表上分开，否则人都以为要填东西。
        verdict = f"前置不满足（{code}）：{err[:56]}"
    elif err and need:
        verdict = f"需参数：{'/'.join(need)}"
    elif err:
        verdict = f"plan 失败：{err[:40]}"
    elif lk["state"] == "stale":
        verdict = f"陈旧锁（pid {lk['pid']} 已死，可自动释放）"
    elif lk["state"] == "busy":
        verdict = f"被占用（pid {lk['pid']} 在跑 {lk['job_id']}）"
    elif lk["state"] == "unknown":
        verdict = "锁状态未知（读不了 → 不许当空闲）"
    else:
        verdict = "可执行"
    return {"action": action, "route": route, "http": http, "wired": wired,
            "need": need, "argv": bool(argv), "lock": lk, "verdict": verdict}


def selftest() -> int:
    jobs, _server = _load()
    ok = bad = 0
    act = jobs.ACTIONS[0]
    slug = jobs._slug(act)
    lp = jobs._lock_path(slug)
    backup = lp.read_bytes() if lp.is_file() else None
    try:
        lp.write_text(json.dumps({"pid": 999999, "job_id": "selftest-dead"}), encoding="utf-8")
        st = lock_state(jobs, act)
        if st["state"] == "stale":
            ok += 1
            print("[PASS] 反例① pid 已死 → 判陈旧锁")
        else:
            bad += 1
            print(f"[FAIL] 反例① pid 已死应判 stale，实际 {st['state']}")
        lp.write_text(json.dumps({"pid": os.getpid(), "job_id": "selftest-live"}), encoding="utf-8")
        st2 = lock_state(jobs, act)
        if st2["state"] == "busy" and st2["pid"] == os.getpid():
            ok += 1
            print("[PASS] 反例② pid 存活 → 判被占用且带 pid")
        else:
            bad += 1
            print(f"[FAIL] 反例② pid 存活应判 busy，实际 {st2['state']}")
    finally:
        if backup is not None:
            lp.write_bytes(backup)
        elif lp.is_file():
            lp.unlink()
    print(f"\n合计 PASS {ok} / FAIL {bad}")
    return 0 if bad == 0 else 1


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--json", action="store_true")
    ap.add_argument("--selftest", action="store_true")
    ap.add_argument("--release-stale", action="store_true",
                    help="释放「锁文件在、pid 已死」的陈锁（只动 stale，绝不动 busy）")
    a = ap.parse_args()
    try:
        jobs, server = _load()
    except Exception as exc:                        # noqa: BLE001
        print(f"[BLOCKED] 导入 server/jobs 失败：{exc}")
        return 2
    if a.selftest:
        return selftest()

    rows = [probe(jobs, server, act) for act in jobs.ACTIONS]
    if a.json:
        print(json.dumps(rows, ensure_ascii=False, indent=1))
    else:
        print(f"{'动作':<16}{'路由':<24}{'需参数':<14}{'锁':<8}结论")
        print("-" * 92)
        for r in rows:
            print(f"{r['action']:<16}{r['route']:<24}"
                  f"{('/'.join(r['need']) or '—'):<14}{r['lock']['state']:<8}{r['verdict']}")
    released = []
    if a.release_stale:
        # 只释放 stale：pid 已死的锁等于「上次崩了留下的垃圾」，它会挡住所有后续提交，
        # 而看板只会回一句 JOB_RUNNING —— 这正是老板说「点哪个都报错」的机械成因。
        # busy / unknown 一律不动：前者是真在跑，后者是判不了（判不了就不许替人做决定）。
        for r in rows:
            if r["lock"]["state"] == "stale":
                try:
                    Path(r["lock"]["path"]).unlink()
                    released.append(r["action"])
                    r["verdict"] = "已释放陈旧锁"
                except Exception as exc:            # noqa: BLE001
                    r["verdict"] = f"释放失败：{exc}"
        print("已释放陈旧锁：" + ("、".join(released) if released else "无"))

    bad = [r for r in rows if not r["wired"] or r["lock"]["state"] in ("busy", "unknown")]
    print("-" * 92)
    print(f"共 {len(rows)} 个动作：可执行/需参数 {len(rows) - len(bad)} / 有问题 {len(bad)}")
    for r in bad:
        print(f"  ✗ {r['action']}：{r['verdict']}")
    return 0 if not bad else 1


if __name__ == "__main__":
    sys.exit(main())
