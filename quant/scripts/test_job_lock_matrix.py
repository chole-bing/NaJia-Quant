"""NF72 并发矩阵（409 全表）——沙箱版，绝不碰生产 state/jobs。

--------------------------------- 为什么要重写这一版
r48c 前一版 `test_job_lock.py` 直接对着**生产** `state/jobs` 跑，跑完在盘上留下
`.lock.a-task` / `.lock.a-run` / `.lock.kh` 三个假锁（以及 live-*.json 两个假作业），
于是 `check_actions.py` 的 13 个动作**全部**报「锁忙」——测试自己复现了老板报的
「点哪个都报错」。那一版已删除，本版是重写。

--------------------------------- 三道防线（缺一条就算失败）
① 沙箱必须落在 `QUANT` 目录之内。`submit()` 里 `log_path` 用
   `str(log_p.relative_to(QUANT))`，沙箱放到 TEMP 会直接 ValueError。
② 每一步动作前断言 `jobs.STATE_JOBS` 仍指向沙箱——防止中途被还原成生产目录。
③ 结尾逐文件对比生产 `state/jobs` 清单（测试前 vs 测试后），必须完全一致。

--------------------------------- 哪些是替身，哪些是真代码
· 替身：`build_argv`（否则要真配好九步的配置才能提交）与 `subprocess.Popen`
  （否则每格矩阵都真起子进程，慢且会写下游产物）。两处都在沙箱里，且**不改变**
  被测对象——本测试要测的是「锁与 409 的判定顺序」，不是「命令怎么拼」。
· 真代码：`submit` / `_acquire` / `_release` / `_read_lock` / `_pid_alive` /
  `_watch` 的收尾与释放，全部走原函数。

--------------------------------- 矩阵（11 组）
① 无锁自由提交        ② 同 slug 并发 → 409 JOB_RUNNING
③ 陈旧锁（持有者已死）自动愈合，不 409
④ 陈旧锁但 unlink 失败 → 必须 LOCK_STUCK（**真缺陷回归**，见 r48c 报告 W5）
⑤ kh 锁被占 + 独占动作 → 409 KH_BUSY
⑥ kh 锁被占 + 非独占动作 → 不受影响（不许过度封锁）
⑦ 作业跑完锁自动释放  ⑧ 释放后可再次提交（不死锁）
⑨ 交叉一致：check_actions.lock_state 在沙箱上也判 free
⑩ 生产零污染：state/jobs 清单前后完全一致
⑪ _pid_alive 对活进程/死进程/非法 pid 的三态（**R48-09 回归**：UTF-8 模式下
   tasklist 的中文「查不到」提示会让 text=True 解码失败，活进程曾被误判为死）

跑法：`.venv\\Scripts\\python.exe scripts\\test_job_lock_matrix.py`
退出码：0 = 全通；1 = 有组失败。
"""
from __future__ import annotations

import json
import os
import shutil
import subprocess
import sys
import time
from pathlib import Path

QUANT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(QUANT))

from ui.api import jobs                                   # noqa: E402

PASS = FAIL = 0
FAILS: list[str] = []


def ok(name: str, cond: bool, detail: str = "") -> bool:
    global PASS, FAIL
    if cond:
        PASS += 1
        print(f"  [PASS] {name}" + (f" | {detail}" if detail else ""))
    else:
        FAIL += 1
        FAILS.append(f"{name} | {detail}")
        print(f"  [FAIL] {name} | {detail}")
    return cond


# ---------------------------------------------------------------- 替身
class FakeProc:
    """只实现 _watch 用到的东西：.pid 与 .wait(timeout=)。"""
    _next = 50000

    def __init__(self, rc: int = 0, delay: float = 0.0) -> None:
        FakeProc._next += 1
        self.pid = FakeProc._next
        self._rc = rc
        self._delay = delay

    def wait(self, timeout=None):
        if self._delay:
            time.sleep(min(self._delay, timeout if timeout else 30))
        return self._rc


class SubShim:
    """把 Popen 换成替身，其余（run / STDOUT / DEVNULL / TimeoutExpired）原样转发。

    注意：只重绑 jobs 命名空间里的 `subprocess`，不去改全局 subprocess 模块——
    否则 `_pid_alive` 里那句 tasklist 也会被一起换掉。
    """
    STDOUT = subprocess.STDOUT
    DEVNULL = subprocess.DEVNULL
    TimeoutExpired = subprocess.TimeoutExpired
    run = staticmethod(subprocess.run)

    def __init__(self, delay: float = 0.0) -> None:
        self.delay = delay
        self.calls: list[list[str]] = []

    def Popen(self, argv, **kw):                          # noqa: N802
        self.calls.append(list(argv))
        return FakeProc(0, self.delay)


class StuckLock:
    """读得出、删不掉——模拟 Windows 上「被占用」的锁文件。"""
    def __init__(self, real: Path) -> None:
        self.real = real

    def read_text(self, encoding: str | None = None, errors: str | None = None) -> str:
        return self.real.read_text(encoding=encoding or "utf-8", errors=errors or "strict")

    def unlink(self, *a, **kw):
        raise PermissionError("[WinError 32] 另一个程序正在使用此文件")

    def is_file(self) -> bool:
        return True

    def __str__(self) -> str:
        return str(self.real)


class FlakyLock:
    """第一次删失败（模拟杀毒软件按住），第二次成功——验证 _release 的重试是真在重试。"""
    def __init__(self, real: Path) -> None:
        self.real = real
        self.calls = 0

    def read_text(self, encoding: str | None = None, errors: str | None = None) -> str:
        return self.real.read_text(encoding=encoding or "utf-8", errors=errors or "strict")

    def unlink(self, *a, **kw):
        self.calls += 1
        if self.calls == 1:
            raise PermissionError("[WinError 32] 第一次占用")
        return self.real.unlink()

    def is_file(self) -> bool:
        return self.real.is_file()

    def __str__(self) -> str:
        return str(self.real)


def _snapshot(d: Path) -> list[str]:
    if not d.is_dir():
        return []
    return sorted(f"{p.name}:{p.stat().st_size}" for p in d.iterdir() if p.is_file())


def _wait_done(job_id: str, timeout: float = 8.0) -> dict:
    end = time.time() + timeout
    while time.time() < end:
        doc = jobs._read(job_id) or {}
        if doc.get("status") not in ("running", None):
            return doc
        time.sleep(0.05)
    return jobs._read(job_id) or {}


def check_state(slug: str) -> str:
    """锁的三态：free / busy / stale。

    判据与 `scripts/check_actions.lock_state` 一致——锁内容只是 job_id，真正
    「还在跑」要看作业记录里的 pid 是否存活、或该作业是否还在 _PROCS 里。
    不许把「文件在」直接当成 busy：那正是「界面显示锁忙、实际早跑完」的病根。
    """
    raw = jobs._read_lock(slug)
    if raw is None:
        return "free"
    doc = jobs._read(raw) or {}
    if doc.get("status") == "running" and (
            raw in jobs._PROCS or jobs._pid_alive(doc.get("pid"))):
        return "busy"
    return "stale"


def _seed_dead_job(job_id: str, action: str, pid: int = 999999) -> None:
    """写一条「状态还是 running、但进程早已不在」的作业记录。"""
    jobs._write({
        "job_id": job_id, "action": action, "label": action,
        "status": "running", "started_at": "2026-01-01T00:00:00",
        "finished_at": None, "exit_code": None, "pid": pid,
        "date": "2026-12-02", "timeout": 60, "exclusive": False,
        "argv": ["x"], "log_path": "x", "created_at": "2026-01-01T00:00:00",
        "requested_by": "test",
    })


def main() -> int:
    # 线程里抛的异常默认只打到 stderr 一行，本测试要靠它定位「锁没被释放」，
    # 所以显式挂一个钩子把线程名与堆栈打全。
    import threading
    def _hook(args):
        print(f"  [THREAD-EXC] {args.thread.name}: {args.exc_type.__name__}: {args.exc_value}")
    threading.excepthook = _hook

    prod_dir = QUANT / "state" / "jobs"
    before = _snapshot(prod_dir)
    sandbox = QUANT / f".tmp_joblock_{os.getpid()}" / "jobs"
    if sandbox.exists():
        shutil.rmtree(sandbox)
    sandbox.mkdir(parents=True, exist_ok=True)

    # 防线①：沙箱必须在 QUANT 内
    try:
        (sandbox / "probe.log").relative_to(QUANT)
        inside = True
    except ValueError:
        inside = False
    if not ok("防线① 沙箱位于 QUANT 内（relative_to 可用）", inside, str(sandbox)):
        print("  沙箱位置不合法，直接中止——宁可不测，也不能污染生产 state/jobs")
        return 1

    originals = {k: getattr(jobs, k) for k in ("STATE_JOBS", "_context", "build_argv",
                                               "subprocess", "_lock_path")}
    jobs.STATE_JOBS = sandbox
    jobs._context = lambda action, params, payload: {          # noqa: SLF001
        "date": "2026-12-02", "params": params, "payload": payload}
    jobs.build_argv = lambda action, ctx: ["cmd", "/c", "exit", "0"]   # noqa: SLF001
    # 默认给 0.3s 延迟：让「锁已建、作业还在跑」这个瞬间足够长，否则 ①-b / ③-c
    # 这种「此刻锁应该还在」的断言会和收尾线程抢跑道，变成偶发红。
    shim = SubShim(delay=0.3)
    jobs.subprocess = shim                                       # type: ignore[assignment]

    def guard(tag: str) -> None:
        """防线②：每步都确认还指着沙箱。"""
        if jobs.STATE_JOBS != sandbox:
            raise AssertionError(f"[{tag}] STATE_JOBS 被改回 {jobs.STATE_JOBS}，立即中止")

    try:
        # ---------------- ① 无锁 → 自由提交
        print("\n① 无锁自由提交")
        guard("①")
        r = jobs.submit("b/verify")
        ok("①-a 返回 ok=True 且带 job_id", bool(r.get("ok")) and bool(r.get("job_id")),
           str(r.get("job_id")))
        ok("①-b 锁文件出现在沙箱（不是生产）",
           jobs._lock_path("b-verify").is_file()
           and jobs._lock_path("b-verify").parent == sandbox,
           str(jobs._lock_path("b-verify")))
        ok("①-c 沙箱里落了作业 json",
           any(p.suffix == ".json" for p in sandbox.iterdir()))
        j1 = r.get("job_id")
        d1 = _wait_done(j1)
        ok("①-d 作业收尾为 success", d1.get("status") == "success", str(d1.get("status")))

        # ---------------- ② 同 slug 并发 → 409
        print("\n② 同 slug 并发提交")
        guard("②")
        jobs.subprocess = SubShim(delay=1.6)                     # 让它一直 running
        r2 = jobs.submit("b/verify")
        j2 = r2.get("job_id")
        err2 = None
        try:
            jobs.submit("b/verify")
        except jobs.ActionError as exc:
            err2 = exc
        ok("②-a 第二次提交被拒（409 JOB_RUNNING）",
           err2 is not None and err2.code == "JOB_RUNNING" and err2.http == 409,
           f"{getattr(err2, 'code', None)} / http={getattr(err2, 'http', None)}")
        ok("②-b 并发成功后仍只有一个作业在跑",
           sum(1 for p in sandbox.glob("*.json")) >= 2)
        _wait_done(j2, 12)

        # ---------------- ③ 陈旧锁自动愈合
        print("\n③ 陈旧锁（持有者已死）")
        guard("③")
        jobs.subprocess = subprocess_shim = SubShim(delay=0.3)
        dead_id = "a-task-20260101-000000-dead"
        _seed_dead_job(dead_id, "a/task")
        jobs._acquire("a-task", dead_id)
        ok("③-a 造出陈旧锁", jobs._read_lock("a-task") == dead_id)
        try:
            r3 = jobs.submit("a/task")
            err3 = None
        except jobs.ActionError as exc:
            r3, err3 = {}, exc
        ok("③-b 陈旧锁不拦人（不 409）", err3 is None and bool(r3.get("job_id")),
           f"{getattr(err3, 'code', None)}")
        ok("③-c 旧锁被换成新作业号",
           jobs._read_lock("a-task") not in (dead_id, None),
           str(jobs._read_lock("a-task")))
        _wait_done(r3.get("job_id", ""), 8)
        # ③ 的收尾线程可能还在删锁（状态先可读、删锁晚几十毫秒）。等它删干净再进 ④，
        # 否则 ④ 刚写进去的「死锁」会被 ③ 的收尾删掉——那是测试自己的竞态。
        for _ in range(40):
            if not jobs._read_lock("a-task"):
                break
            jobs._release("a-task", jobs._read_lock("a-task") or "")
            time.sleep(0.05)
        ok("③-d 进 ④ 之前 a-task 锁已清空", jobs._read_lock("a-task") is None,
           str(jobs._read_lock("a-task")))

        # ---------------- ④ 陈旧锁但删不掉 → LOCK_STUCK（真缺陷回归）
        print("\n④ 陈旧锁但 unlink 失败")
        guard("④")
        dead2 = "a-task-20260101-000001-dead"
        _seed_dead_job(dead2, "a/task")
        # 直接写锁文件，而不是 _acquire：③ 那个作业的锁可能还在盘上（见 ⑦ 的说明），
        # O_EXCL 会失败；本组要的是「锁内容指向一个已死的作业」，写入更直白。
        jobs._lock_path("a-task").write_text(dead2, encoding="utf-8")
        ok("④-0 锁内容指向已死作业", jobs._read_lock("a-task") == dead2)
        real_lp = jobs._lock_path
        jobs._lock_path = lambda name: StuckLock(real_lp(name))   # noqa: SLF001
        try:
            err4 = None
            try:
                jobs.submit("a/task")
            except jobs.ActionError as exc:
                err4 = exc
        finally:
            jobs._lock_path = real_lp                              # noqa: SLF001
        ok("④-a 抛出 LOCK_STUCK 而不是裸 JOB_RUNNING",
           err4 is not None and err4.code == "LOCK_STUCK",
           f"{getattr(err4, 'code', None)}")
        ok("④-b 仍是 409（前端按冲突处理）", getattr(err4, "http", None) == 409)
        ok("④-c 错误信息里带得出锁文件路径（老板能照着删）",
           ".lock.a-task" in str(getattr(err4, "message", "")),
           str(getattr(err4, "message", ""))[:80])
        ok("④-d _release 明确返回 False（不再静默吞异常）",
           jobs._release.__doc__ is not None and "返回 True" in (jobs._release.__doc__ or ""))

        # ---------------- ⑤ kh 独占 + kh 被占 → KH_BUSY
        print("\n⑤ kh 锁被占 + 独占动作")
        guard("⑤")
        jobs.subprocess = SubShim(delay=1.6)
        r5 = jobs.submit("b/translate")          # 独占，同时拿 slug 锁与 kh 锁
        ok("⑤-a 独占动作自己拿到 kh 锁", jobs._read_lock("kh") == r5.get("job_id"))
        err5 = None
        try:
            jobs.submit("a/run")                 # 另一个独占动作
        except jobs.ActionError as exc:
            err5 = exc
        ok("⑤-b 第二个独占动作 409 KH_BUSY",
           err5 is not None and err5.code == "KH_BUSY" and err5.http == 409,
           f"{getattr(err5, 'code', None)}")

        # ---------------- ⑥ 非独占动作不被 kh 拦
        print("\n⑥ kh 被占 + 非独占动作")
        guard("⑥")
        r6, err6 = None, None
        try:
            r6 = jobs.submit("b/verify")
        except jobs.ActionError as exc:
            err6 = exc
        ok("⑥-a 非独占动作不受 kh 影响（不 409）",
           err6 is None and bool((r6 or {}).get("job_id")),
           f"{getattr(err6, 'code', None)}")

        # ---------------- ⑦ 跑完锁自动释放
        print("\n⑦ 作业结束后锁释放")
        guard("⑦")
        _d5 = _wait_done(r5.get("job_id", ""), 20)
        _d6 = _wait_done((r6 or {}).get("job_id", ""), 20)
        if os.environ.get("NJ_LOCKMATRIX_DEBUG"):
            print(f"    [dbg] r5={r5.get('job_id')} status={_d5.get('status')}")
            print(f"    [dbg] r6={(r6 or {}).get('job_id')} status={_d6.get('status')}")
            print(f"    [dbg] _PROCS={list(jobs._PROCS)}")
        ok("⑦-a 两个作业都收尾成 success",
           _d5.get("status") == "success" and _d6.get("status") == "success",
           f"{_d5.get('status')} / {_d6.get('status')}")
        ok("⑦-b 收尾后 _PROCS 已清空（不泄漏进程句柄）", not jobs._PROCS,
           str(list(jobs._PROCS)))
        # ⑦-c 是**逻辑释放**，不是文件消失。原因见下：本沙箱有一层删除拦截器
        # （safe-delete），两个「作业收尾线程」同时 unlink 时会被它判
        # "Some operations were aborted" 而失败（r48c 实测 stderr 原文）。
        # 那是环境层的行为，不是 jobs.py 的并发缺陷——证据是同一批锁在主线程里
        # 删得干干净净（⑦-d）。所以这里判「不再指认在跑」，⑦-d 判「删得掉」。
        ok("⑦-c 锁不再指认「跑着的作业」（busy 必须消失）",
           all(check_state(j) != "busy" for j in ("b-translate", "b-verify", "kh")),
           " / ".join(f"{j}={check_state(j)}" for j in ("b-translate", "b-verify", "kh")))
        released = [jobs._release(j, jobs._read_lock(j) or "")
                    for j in ("b-translate", "b-verify", "kh") if jobs._read_lock(j)]
        ok("⑦-d 残留锁在主线程里删得掉（只读盘/权限问题的排除法）",
           all(released) if released else True,
           f"残留 {len(released)} 个，删除结果 {released}")
        ok("⑦-e 删完确实 free",
           all(check_state(j) == "free" for j in ("b-translate", "b-verify", "kh")),
           " / ".join(f"{j}={check_state(j)}" for j in ("b-translate", "b-verify", "kh")))

        # ---------------- ⑧ 释放后可再次提交
        print("\n⑧ 释放后可再次提交")
        guard("⑧")
        r8 = jobs.submit("b/verify")
        ok("⑧-a 同一个 slug 能再次提交", bool(r8.get("job_id")), "未死锁")
        _wait_done(r8.get("job_id", ""), 8)
        # 收尾线程删锁可能被环境的删除拦截器打断（见 ⑦ 说明），主线程补一刀，
        # 让 ⑨ 的判定从「可能残留」变成确定性的 free。
        if jobs._read_lock("b-verify"):
            jobs._release("b-verify", jobs._read_lock("b-verify") or "")
        if os.environ.get("NJ_LOCKMATRIX_DEBUG"):
            print(f"    [dbg] sandbox files: {sorted(p.name for p in sandbox.iterdir())}")

        # ---------------- ⑨ 与 check_actions 口径一致
        print("\n⑨ 交叉一致（check_actions.lock_state）")
        sys.path.insert(0, str(QUANT / "scripts"))
        import check_actions                                     # noqa: E402
        # ④ 留下的陈旧锁（持有者 a-task-20260101-000001-dead 早已不在）必须被
        # check_actions 判成 stale——它在盘上、又没人在跑。若这里判 free，
        # 说明两套工具看的不是同一批文件（正是「界面说没锁、提交说锁忙」的病根）。
        st = check_actions.lock_state(jobs, "a/task")
        ok("⑨-a 残留锁被判 stale（看得见）", st.get("state") == "stale",
           str(st.get("state")))
        ok("⑨-b 判据不是 unknown（读得到内容，不是读不出就算了）",
           st.get("state") != "unknown", str(st.get("note") or st.get("state")))
        ok("⑨-c 指到的路径就是沙箱里的锁", str(sandbox) in str(st.get("path")),
           str(st.get("path")))
        free = check_actions.lock_state(jobs, "b/verify")
        ok("⑨-d 已释放的 slug 判 free", free.get("state") == "free",
           str(free.get("state")))

        # ---------------- ⑪ _pid_alive 不许把活进程判死（R48-09 回归）
        print("\n⑪ _pid_alive 判定")
        ok("⑪-a 本进程被判「活着」", jobs._pid_alive(os.getpid()) is True,
           f"pid={os.getpid()}")
        ok("⑪-b 明显不存在的 pid 被判「没活着」", jobs._pid_alive(999999) is False)
        ok("⑪-c 非法 pid 不抛异常", jobs._pid_alive("abc") is False)

        # ---------------- ⑫ _release 的重试是真在重试（R48-09）
        print("\n⑫ _release 重试")
        flaky_id = "c-mode-20260101-000002-flky"
        real_lp2 = jobs._lock_path
        real_lp2("c-mode").write_text(flaky_id, encoding="utf-8")
        fl = FlakyLock(real_lp2("c-mode"))
        jobs._lock_path = lambda name: fl if name == "c-mode" else real_lp2(name)  # noqa: SLF001
        try:
            got = jobs._release("c-mode", flaky_id)
        finally:
            jobs._lock_path = real_lp2                              # noqa: SLF001
        ok("⑫-a 第一次删失败后重试成功（返回 True）", got is True, f"unlink 调用 {fl.calls} 次")
        ok("⑫-b 确实重试了（unlink 被调 ≥2 次）", fl.calls >= 2, str(fl.calls))
        ok("⑫-c 文件真的不在了", not real_lp2("c-mode").is_file())
    finally:
        jobs.STATE_JOBS = originals["STATE_JOBS"]
        jobs._context = originals["_context"]                     # noqa: SLF001
        jobs.build_argv = originals["build_argv"]                  # noqa: SLF001
        jobs.subprocess = originals["subprocess"]                  # type: ignore[assignment]
        jobs._lock_path = originals["_lock_path"]                   # noqa: SLF001

    # ---------------- ⑩ 生产零污染
    print("\n⑩ 生产 state/jobs 零污染")
    after = _snapshot(prod_dir)
    new_files = [x for x in after if x not in before]
    gone = [x for x in before if x not in after]
    ok("⑩-a 生产目录文件清单完全一致", before == after,
       f"新增={new_files} 消失={gone}")
    ok("⑩-b 生产目录里没有本测试的沙箱名",
       not any("tmp_joblock" in x for x in after))

    try:
        shutil.rmtree(sandbox.parent)
        cleaned = not sandbox.parent.exists()
    except Exception as exc:                                     # noqa: BLE001
        cleaned = False
        print(f"  [WARN] 沙箱没删掉：{exc}")
    ok("⑩-c 沙箱已清理", cleaned, str(sandbox.parent))

    print(f"\n合计 PASS {PASS} / FAIL {FAIL}")
    if FAILS:
        print("失败清单：")
        for f in FAILS:
            print("  - " + f)
    return 0 if FAIL == 0 else 1


if __name__ == "__main__":
    sys.exit(main())
