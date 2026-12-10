# -*- coding: utf-8 -*-
"""看板 13 个动作的作业模型（M4 / R1-15）。

设计
----
每个动作绑一条**固定命令模板**（白名单），提交时生成 job_id，用
`subprocess.Popen` 起真实子进程，状态落盘到 `state/jobs/`：

    state/jobs/<job_id>.json   作业元数据（status / started_at / finished_at / exit_code）
    state/jobs/<job_id>.log    子进程 stdout+stderr 全量日志
    state/jobs/actions.txt     13 个 action 清单（与 scripts/verify_board.ACTIONS 同集合）

三条硬约束（来自主干攻坚清单 M4 与任务单 R1-15）：

1. **单飞锁**：同一 action 已有 running → 409 + 现有 job_id；跑批类动作额外
   独占 kh 锁（`.lock.kh`），第二个跑批动作同样 409。锁在进程退出时必须释放。
2. **命令白名单**：13 个 action 各一条固定 argv，禁止 shell=True，禁止拼接
   用户输入进命令；日期只接受 YYYY-MM-DD 且 ≤ 今天。
3. **超时**：跑批类 900s，其余 120s；超时杀进程树并记 status=timeout。

`d/liquidate` 是红线：只生成 `d/out/orders_<YYYYMMDD>_liquidate.csv` 提示人工执行，
不代替下单，界面不得显示「已清仓」。
"""
from __future__ import annotations

import json
import os
import re
import secrets
import shutil
import subprocess
import sys
import threading
import time
from datetime import date, datetime
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

QUANT = Path(__file__).resolve().parents[2]
STATE_JOBS = QUANT / "state" / "jobs"
PIPELINE_DIR = QUANT / "state" / "pipeline"
PY = (QUANT / ".venv" / "Scripts" / "python.exe")
if not PY.exists():                                            # 兜底：用当前解释器
    PY = Path(sys.executable)

ACTIONS: Tuple[str, ...] = (
    "a/task", "a/run", "a/stop", "a/finalize",
    "b/parse", "b/translate", "b/verify", "b/package",
    "c/mode", "c/answer", "c/draft", "c/finalize",
    "d/liquidate",
)

ACTION_LABELS = {
    "a/task": "生成九步执行计划（dry-run）",
    "a/run": "跑 A 线九步（真实执行）",
    "a/stop": "停止正在跑的 a/run",
    "a/finalize": "A 侧定稿 = 出 official 包（c.build）",
    "b/parse": "源码入库（b.batch ingest）",
    "b/translate": "公式翻译跑批（b.batch run）",
    "b/verify": "对拍状态（b.batch status）",
    "b/package": "升级正式包（b.batch promote-official）",
    "c/mode": "切换 C 屏问答模式（写 c/work/ui_mode.json）",
    "c/answer": "保存问答答案（写 c/work/ui_answers.json）",
    "c/draft": "出草稿包（c.build --rank draft）",
    "c/finalize": "出正式包（c.build --package --rank official）",
    "d/liquidate": "生成清仓指令清单（不代替下单）",
}

_BATCH = {"a/run", "b/translate", "a/finalize", "b/package", "c/draft", "c/finalize"}
_KH_EXCLUSIVE = {"a/run", "b/translate", "b/package"}   # 内部编号 01：b/package 无包时会先 translate，同样独占 kh
TIMEOUT_BATCH = 900
TIMEOUT_FAST = 120

_PROCS: Dict[str, subprocess.Popen] = {}
_IOLOCK = threading.Lock()
_PIPESTATE_LOCK = threading.Lock()
_JOB_RE = re.compile(r"^[A-Za-z0-9][A-Za-z0-9._-]{0,80}$")
_DATE_RE = re.compile(r"^\d{4}-\d{2}-\d{2}$")


class ActionError(Exception):
    def __init__(self, code: str, message: str, http: int = 400):
        super().__init__(message)
        self.code = code
        self.message = message
        self.http = http


# ---------------------------------------------------------------- 目录与清单
def ensure_dirs() -> Path:
    STATE_JOBS.mkdir(parents=True, exist_ok=True)
    p = STATE_JOBS / "actions.txt"
    body = "\n".join(ACTIONS) + "\n"
    try:
        old = p.read_text(encoding="utf-8") if p.exists() else ""
    except Exception:                                          # noqa: BLE001
        old = ""
    if old != body:
        p.write_text(body, encoding="utf-8")
    return STATE_JOBS


def write_actions_file() -> Path:
    return ensure_dirs() / "actions.txt"


# ---------------------------------------------------------------- 参数校验
def normalize_date(raw: Any) -> str:
    s = str(raw or "").strip()
    if not s:
        return date.today().isoformat()
    if re.fullmatch(r"\d{8}", s):
        s = f"{s[:4]}-{s[4:6]}-{s[6:]}"
    if not _DATE_RE.match(s):
        raise ActionError("BAD_DATE", f"日期必须是 YYYY-MM-DD：{raw!r}")
    try:
        d = date.fromisoformat(s)
    except ValueError:
        raise ActionError("BAD_DATE", f"日期不存在：{s}")
    if d > date.today():
        raise ActionError("BAD_DATE", f"日期不能晚于今天（{date.today().isoformat()}）：{s}")
    return s


def latest_c_cfg() -> Optional[Path]:
    pkgs = QUANT / "c" / "packages"
    if not pkgs.is_dir():
        return None
    cands = [p / "config.json" for p in pkgs.iterdir()
             if p.is_dir() and (p / "config.json").is_file()]
    if not cands:
        return None
    return max(cands, key=lambda p: p.stat().st_mtime)


def _slug(action: str) -> str:
    return action.replace("/", "-")


def _context(action: str, params: Dict[str, Any], payload: Dict[str, Any]) -> Dict[str, Any]:
    merged = dict(payload or {})
    merged.update({k: v for k, v in (params or {}).items() if v not in (None, "")})
    return {
        "date": normalize_date(merged.get("date") or merged.get("as_of")),
        "params": params or {},
        "payload": payload or {},
        "merged": merged,
    }


# ---------------------------------------------------------------- 命令白名单
def pick_b_package(root: Path, explicit: str = "") -> str:
    """选出包动作要升级的包目录。显式给了 pkg 就只校验路径，不替用户改主意。

    为什么要有这一层（内部编号 真 bug）
    ------------------------------
    旧逻辑 `pkg = cands[-1]` 无条件取包号最大的目录。只要「最新的包已经是
    official」，这个选择就**必然**被 `b.batch promote-official` 以退出码 3 拒掉
    （`已是 official，不许二次升级`）—— 看板上「出包」按钮于是每次都红，
    而人只会以为是环境坏了。实测 2026-12-01：b/packages 只剩
    `P20261201-B-0002`（rank=official），每次点都 exit 3。

    现在的选择顺序：
      1. 显式 `pkg` → 原样返回（对错由 b.batch 判，看板不替它放行）
      2. 默认 → 取「包号最大且 rank != official」的那个（真正能升级的）
      3. 只剩 official / 一个包都没有 → 409 + 可执行的下一步，不起作业

    反例（scripts/selftest_b_package_pick.py）：全是 official 时必须 409；
    混装时必须选 draft 而不是最大号；显式指定 official 时必须原样传下去。
    """
    cands = sorted(str(p.parent) for p in root.glob("*/package.json")) if root.is_dir() else []
    if explicit:
        return explicit
    if not cands:
        # 内部编号 01/B（2026-11-29 裁定）：0 个包的事实必须前置可见地拒绝，
        # 不许起作业再等 exit_code=3，也不许静默当通过。409 + 原因当场回。
        raise ActionError(
            "NO_PKG",
            "当前 0 个包可升级：b/packages 不存在或无 package.json；"
            "升级链路（方案 A）待 内部编号 05 证据链出来后另排一轮", http=409)
    upgradable = []
    for c in cands:
        try:
            pj = json.loads((Path(c) / "package.json").read_text(encoding="utf-8-sig"))
        except Exception:
            continue                      # 读不动的包不猜，交给 b.batch 判
        if str(pj.get("rank") or "").lower() != "official":
            upgradable.append(c)
    if not upgradable:
        raise ActionError(
            "ALL_OFFICIAL",
            f"b/packages 下 {len(cands)} 个包全部已是 official，没有可升级对象："
            f"{[Path(c).name for c in cands]}；"
            "下一步先跑「源码入库(b/parse) → 公式翻译(b/translate)」产出 draft 包，再出包",
            http=409)
    return upgradable[-1]


def build_argv(action: str, ctx: Dict[str, Any]) -> List[str]:
    """13 条固定模板。任何用户输入只以**独立 argv 元素**出现，不经 shell。"""
    py = str(PY)
    d = ctx["date"]
    if action == "a/task":
        return [py, "-m", "d.pipeline", "--as-of", d, "--dry-run"]
    if action == "a/run":
        return [py, "-m", "d.pipeline", "--as-of", d]
    if action == "a/stop":
        return ["builtin:a/stop"]
    if action == "a/finalize":
        cfg = latest_c_cfg()
        if not cfg:
            raise ActionError("NO_CFG", "c/packages 下没有可复用的 config.json")
        return [py, "-m", "c.build", "--cfg", str(cfg), "--package", "--rank", "official"]
    if action == "b/parse":
        return [py, "-m", "b.batch", "ingest"]
    if action == "b/translate":
        # b.batch 只接受两种阶段区间（见 b/batch.py 头注）：S0→S2 或 S3→S7。
        # 翻译/对拍属于后者；写 `run` 不带区间会被真实 CLI 拒（上一版实测 exit=1）。
        return [py, "-m", "b.batch", "run", "--from", "S3", "--to", "S7"]
    if action == "b/verify":
        return [py, "-m", "b.batch", "status", "--brief"]
    if action == "b/package":
        # 内部编号 01（2026-11-27）：原来缺省把 `b/packages` **父目录**传给 --pkg，
        # promote-official 要的是含 package.json 的单包目录 → 连 3 次 exit=3。
        # 现在必须先枚举 b/packages/*/package.json，把**选中包目录**传下去；
        # 一个包都没有就当场报可执行的错，不把父目录塞进命令行。
        root = QUANT / "b" / "packages"
        pkg = pick_b_package(root, str(ctx["merged"].get("pkg") or "").strip())
        if not (Path(pkg) / "package.json").is_file():
            raise ActionError("BAD_PKG", f"pkg 必须是含 package.json 的包目录，实际 {pkg}"
                                         f"（候选 {[p.parent.name for p in root.glob('*/package.json')]}）")
        if not str(Path(pkg).resolve()).startswith(str(root.resolve())):
            raise ActionError("BAD_PKG", "pkg 必须位于 b/packages 下")
        run_id = str(ctx["merged"].get("run_id") or f"ui-{ctx['date']}")
        return [py, "-m", "b.batch", "promote-official", "--pkg", pkg,
                "--run-id", run_id, "--operator", "ui/job"]
    if action == "c/mode":
        mode = str(ctx["merged"].get("mode") or "guided")
        if mode not in ("guided", "freeform"):
            raise ActionError("BAD_MODE", "mode 只能是 guided / freeform")
        return [py, str(QUANT / "scripts" / "ui_job_actions.py"), "c-mode",
                "--mode", mode, "--operator", str(ctx["merged"].get("operator") or "ui")]
    if action == "c/answer":
        answers = json.dumps(ctx["merged"].get("answers") or ctx["payload"] or {},
                             ensure_ascii=False)
        if len(answers.encode("utf-8")) > 8192:
            raise ActionError("PAYLOAD_TOO_LARGE", "answers 超过 8KB")
        return [py, str(QUANT / "scripts" / "ui_job_actions.py"), "c-answer",
                "--answers", answers, "--operator", str(ctx["merged"].get("operator") or "ui")]
    if action == "c/draft":
        cfg = latest_c_cfg()
        if not cfg:
            raise ActionError("NO_CFG", "c/packages 下没有可复用的 config.json")
        return [py, "-m", "c.build", "--cfg", str(cfg), "--package", "--rank", "draft"]
    if action == "c/finalize":
        cfg = latest_c_cfg()
        if not cfg:
            raise ActionError("NO_CFG", "c/packages 下没有可复用的 config.json")
        return [py, "-m", "c.build", "--cfg", str(cfg), "--package", "--rank", "official"]
    if action == "d/liquidate":
        return [py, str(QUANT / "scripts" / "ui_job_actions.py"), "liquidate",
                "--date", d, "--operator", str(ctx["merged"].get("operator") or "ui")]
    raise ActionError("UNKNOWN_ACTION", f"不在 13 个动作注册表内：{action!r}")


def plan(action: str, params: Optional[Dict[str, Any]] = None,
         payload: Optional[Dict[str, Any]] = None) -> Dict[str, Any]:
    """只算计划不起进程：给自检与前端预检用。"""
    if action not in ACTIONS:
        raise ActionError("UNKNOWN_ACTION", f"不在 13 个动作注册表内：{action!r}")
    ctx = _context(action, params or {}, payload or {})
    return {"action": action, "date": ctx["date"], "argv": build_argv(action, ctx),
            "timeout": TIMEOUT_BATCH if action in _BATCH else TIMEOUT_FAST,
            "exclusive": action in _KH_EXCLUSIVE}


# ---------------------------------------------------------------- 锁
def _lock_path(name: str) -> Path:
    return STATE_JOBS / f".lock.{name}"


def _read_lock(name: str) -> Optional[str]:
    p = _lock_path(name)
    try:
        return p.read_text(encoding="utf-8").strip() or None
    except Exception:                                          # noqa: BLE001
        return None


def _acquire(name: str, job_id: str) -> bool:
    p = _lock_path(name)
    try:
        fd = os.open(str(p), os.O_CREAT | os.O_EXCL | os.O_WRONLY)
    except FileExistsError:
        return False
    try:
        os.write(fd, job_id.encode("utf-8"))
    finally:
        os.close(fd)
    return True


def _release(name: str, job_id: str, tries: int = 3, backoff: float = 0.06) -> bool:
    """释放锁。返回 True=已释放或本就不属于该 job；False=锁还在（删不掉）。

    为什么要有返回值（2026-12-02 实测）：原来这里是 `except Exception: pass`，
    于是「unlink 失败」被吞成「什么都没发生」——锁文件留在盘上，下一次提交照样 409，
    而界面上只有一句 JOB_RUNNING，查不到任何原因。老板说的「点哪个都报错」，很可能就是这形态。
    现在把「删不掉」显式传出去，由 submit() 变成一条能照做的错误信息。

    为什么要重试（内部编号 09，同日实测）：Windows 上删一个刚写完的文件，被杀毒软件/
    索引服务按住几百毫秒是常事，报错是 WinError 32「另一个程序正在使用此文件」。
    一次失败就判死，会让锁一直挂着。这里重试 3 次、间隔 60ms——总耗时 120ms，
    对提交接口无感，但能吃掉这类瞬时占用。真删不掉（权限/只读盘）仍然返回 False。
    """
    p = _lock_path(name)
    try:
        if p.read_text(encoding="utf-8").strip() != job_id:
            return True                                        # 不是我的锁，不动
    except Exception:                                          # noqa: BLE001
        return not p.is_file()
    for i in range(max(1, tries)):
        try:
            p.unlink()
            return True
        except FileNotFoundError:
            return True
        except Exception:                                      # noqa: BLE001
            if i == max(1, tries) - 1:
                return False
            time.sleep(backoff)
    return False


def _pid_alive(pid: Any) -> bool:
    try:
        pid = int(pid)
    except (TypeError, ValueError):
        return False
    if pid <= 0:
        return False
    if os.name == "nt":
        # 内部编号 09（2026-12-02 实测）：原来这里用 text=True，等于让 Python 按
        # locale 猜编码。tasklist 在「查不到该 PID」时会输出**中文**提示
        # （「信息: 没有运行的任务匹配指定标准。」= GBK 0xD0 0xC5 开头），
        # 在 UTF-8 模式下这条路会在读管道线程里抛 UnicodeDecodeError——
        # stdout 变成空串，结论恰好仍是 False（蒙对的），但服务端日志每次都
        # 多一段线程堆栈；若该异常从 run() 里冒出来，submit() 会直接 500。
        # 改成按字节比对：PID 是纯 ASCII，怎么编码都在，不猜编码。
        out = subprocess.run(["tasklist", "/FI", f"PID eq {pid}", "/NH"],
                             capture_output=True, text=False, timeout=8)
        blob = (out.stdout or b"") + (out.stderr or b"")
        return str(pid).encode("ascii") in blob
    try:
        os.kill(pid, 0)
        return True
    except OSError:
        return False


def _kill_tree(pid: Any) -> None:
    try:
        pid = int(pid)
    except (TypeError, ValueError):
        return
    if os.name == "nt":
        subprocess.run(["taskkill", "/T", "/F", "/PID", str(pid)],
                       capture_output=True, timeout=15)
    else:
        try:
            os.kill(pid, 9)
        except OSError:
            pass


# ---------------------------------------------------------------- 落盘
def _job_path(job_id: str) -> Path:
    return STATE_JOBS / f"{job_id}.json"


def _log_path(job_id: str) -> Path:
    return STATE_JOBS / f"{job_id}.log"


def _write(doc: Dict[str, Any]) -> None:
    p = _job_path(doc["job_id"])
    tmp = p.with_suffix(".json.tmp")
    tmp.write_text(json.dumps(doc, ensure_ascii=False, indent=2), encoding="utf-8")
    tmp.replace(p)


def _read(job_id: str) -> Optional[Dict[str, Any]]:
    if not _JOB_RE.match(job_id or ""):
        return None
    p = _job_path(job_id)
    if not p.is_file():
        return None
    try:
        return json.loads(p.read_text(encoding="utf-8"))
    except Exception:                                          # noqa: BLE001
        return None


def _tail(job_id: str, max_lines: int = 40, max_bytes: int = 6000) -> str:
    p = _log_path(job_id)
    if not p.is_file():
        return ""
    try:
        data = p.read_bytes()
    except Exception:                                          # noqa: BLE001
        return ""
    if len(data) > max_bytes:
        data = data[-max_bytes:]
    text = data.decode("utf-8", errors="replace")
    lines = text.splitlines()[-max_lines:]
    return "\n".join(lines)


def _now() -> str:
    return datetime.now().isoformat(timespec="seconds")


# ---------------------------------------------------------------- 提交 / 查询
def submit(action: str, params: Optional[Dict[str, Any]] = None,
           payload: Optional[Dict[str, Any]] = None) -> Dict[str, Any]:
    ensure_dirs()
    if action not in ACTIONS:
        raise ActionError("UNKNOWN_ACTION", f"不在 13 个动作注册表内：{action!r}")
    ctx = _context(action, params or {}, payload or {})

    if action == "a/stop":
        return _run_stop(ctx)

    argv = build_argv(action, ctx)
    timeout = TIMEOUT_BATCH if action in _BATCH else TIMEOUT_FAST
    exclusive = action in _KH_EXCLUSIVE

    slug = _slug(action)
    held = _read_lock(slug)
    if held:
        prev = _read(held)
        if prev and prev.get("status") == "running" and (
                held in _PROCS or _pid_alive(prev.get("pid"))):
            # 内部编号：原来只说「已有作业在跑：id」，老板不知道是谁起的、跑了多久、
            # 该等还是该清锁，于是每个按钮都像「点了就报错」。把这三件事一次说清。
            started = prev.get("started_at") or prev.get("created_at") or "未知时刻"
            try:
                import datetime as _dt
                _st = _dt.datetime.fromisoformat(str(started).replace("Z", "+00:00"))
                _age = int((_dt.datetime.now(_dt.timezone.utc) - _st).total_seconds())
                age_s = ("{0} 分 {1} 秒".format(_age // 60, _age % 60)
                         if _age >= 0 else "时钟异常（作业时间晚于当前）")
            except Exception:                                  # noqa: BLE001
                age_s = "时长未知"
            raise ActionError(
                "JOB_RUNNING",
                "{0} 已有作业在跑：{1}（{2} 启动，已跑 {3}）。"
                "这是正常互斥，重复点不会加速；等它结束再提交。"
                "可用 /api/meta/health 查当前 job_id。".format(action, held, started, age_s),
                http=409)
        if not _release(slug, held):                           # 陈旧锁
            raise ActionError(
                "LOCK_STUCK",
                f"{action} 的锁文件删不掉：{_lock_path(slug)}（陈旧作业 {held} 已不在跑，"
                f"但 unlink 失败——多半是权限或杀毒软件占用）。请手工删除该文件后重试；"
                f"在此之前这个动作会一直回 409。", http=409)

    if exclusive:
        kh = _read_lock("kh")
        if kh:
            other = _read(kh)
            if other and other.get("status") == "running" and (
                    kh in _PROCS or _pid_alive(other.get("pid"))):
                raise ActionError("KH_BUSY",
                                  f"跑批独占 kh 锁，{other.get('action')} 正在跑：{kh}",
                                  http=409)
            _release("kh", kh)

    job_id = f"{slug}-{datetime.now():%Y%m%d-%H%M%S}-{secrets.token_hex(2)}"
    if not _acquire(slug, job_id):
        raise ActionError("JOB_RUNNING", f"{action} 锁被占用（并发提交）", http=409)
    if exclusive and not _acquire("kh", job_id):
        _release(slug, job_id)
        raise ActionError("KH_BUSY", "跑批独占 kh 锁被占用", http=409)

    log_p = _log_path(job_id)
    started = _now()
    doc: Dict[str, Any] = {
        "job_id": job_id, "action": action, "label": ACTION_LABELS.get(action, action),
        "status": "running", "started_at": started, "finished_at": None,
        "exit_code": None, "pid": None, "date": ctx["date"],
        "timeout": timeout, "exclusive": exclusive,
        "argv": argv, "log_path": str(log_p.relative_to(QUANT)),
        "created_at": started, "requested_by": "ui/api/job",
    }
    _write(doc)

    env = dict(os.environ)
    env.update({"PYTHONIOENCODING": "utf-8", "PYTHONUTF8": "1", "PYTHONUNBUFFERED": "1"})
    tmpdir = r"E:\_NAJIA_TMP"
    if Path(tmpdir).is_dir():
        env.update({"TEMP": tmpdir, "TMP": tmpdir, "TMPDIR": tmpdir})

    flags = 0
    if os.name == "nt":
        flags = 0x08000000 | 0x00000200                          # NO_WINDOW | NEW_PROCESS_GROUP
    try:
        fh = open(log_p, "wb")
        fh.write((f"[job] {job_id}\n[job] action={action} date={ctx['date']}\n"
                  f"[job] argv={' '.join(argv)}\n[job] started_at={started}\n\n").encode("utf-8"))
        fh.flush()
        proc = subprocess.Popen(argv, cwd=str(QUANT), stdout=fh, stderr=subprocess.STDOUT,
                                stdin=subprocess.DEVNULL, env=env,
                                creationflags=flags)
    except Exception as exc:                                    # noqa: BLE001
        _release(slug, job_id)
        if exclusive:
            _release("kh", job_id)
        doc.update({"status": "failed", "finished_at": _now(),
                    "exit_code": -1, "error": f"{type(exc).__name__}: {exc}"})
        _write(doc)
        raise ActionError("SPAWN_FAILED", f"子进程启动失败：{exc}", http=500)

    doc["pid"] = proc.pid
    _write(doc)
    with _IOLOCK:
        _PROCS[job_id] = proc
    t = threading.Thread(target=_watch, args=(job_id, action, proc, fh, timeout, exclusive),
                         name=f"job-{job_id}", daemon=True)
    t.start()
    return {"ok": True, "job_id": job_id, "action": action, "status": "running",
            "started_at": started, "timeout": timeout, "out_log": doc["log_path"]}


def _watch(job_id: str, action: str, proc: subprocess.Popen, fh: Any,
           timeout: int, exclusive: bool) -> None:
    status = "success"
    exit_code: Optional[int] = None
    reason = ""
    try:
        exit_code = proc.wait(timeout=timeout)
        if exit_code != 0:
            status = "failed"
    except subprocess.TimeoutExpired:
        status = "timeout"
        reason = f"超过 {timeout}s，已杀进程树"
        _kill_tree(proc.pid)
        try:
            exit_code = proc.wait(timeout=10)
        except Exception:                                      # noqa: BLE001
            exit_code = -9
    except Exception as exc:                                    # noqa: BLE001
        status = "failed"
        reason = f"{type(exc).__name__}: {exc}"
    finally:
        try:
            fh.write((f"\n[job] status={status} exit_code={exit_code} "
                      f"finished_at={_now()}\n").encode("utf-8"))
            fh.close()
        except Exception:                                      # noqa: BLE001
            pass
        with _IOLOCK:
            _PROCS.pop(job_id, None)
        # 先放锁、再写状态（内部编号 10，2026-12-02 实测）。原来顺序相反：
        # 状态先落成 success，锁隔几毫秒才删——这段时间里前端看到「已完成」，
        # 再点同一个动作却仍然回 409，像是点了没反应。倒过来以后，
        # 「能看到 success」⇒「锁已经放开」，与人的直觉一致。
        # 放不掉（权限/占用）时锁会留着，下一次提交走陈旧锁自愈路径，不会死锁。
        _release(_slug(action), job_id)
        if exclusive:
            _release("kh", job_id)
        doc = _read(job_id) or {}
        if doc:
            doc.update({"status": status, "exit_code": exit_code,
                        "finished_at": _now()})
            if reason:
                doc["finished_reason"] = reason
            # 内部编号 01：失败时必须把 stderr 摘要回填到作业记录，否则界面上只有
            # exit_code=3 一个数字，看不出「缺 package.json」这类真原因。
            if exit_code not in (0, None):
                try:
                    tail = _tail(job_id)
                    lines = [x for x in str(tail).splitlines() if x.strip()]
                    doc["error_summary"] = "\n".join(lines[-8:])[-1200:]
                except Exception:                          # noqa: BLE001
                    doc["error_summary"] = ""
            _write(doc)


def _pipeline_half_open(doc: Any) -> bool:
    """内部编号 01：半开 = steps 未满 9 步，或存在 status=running 的步。"""
    if not isinstance(doc, dict):
        return True
    steps = doc.get("steps")
    if not isinstance(steps, list) or len(steps) < 9:
        return True
    return any(isinstance(s, dict) and s.get("status") == "running" for s in steps)


def _finalize_pipeline_state(job_id: str, target_date: str) -> Optional[str]:
    """内部编号 01：a-stop 终止 a/run 后收尾 d/pipeline 写的当日 state。

    若 state/pipeline/<date>.json 处于半开状态（steps 未满 9 或存在
    status=running 的步），将其移档到 state/pipeline/archive/
    <date>.json.aborted_<HHMMSS>，并写 sidecar .note.txt（说明被 a-stop
    中断、job_id、时间），不删数据。文件不在位或已是完整九步则不动。
    幂等：移档后原位无文件，重复调用直接 no-op；进程内再用锁防并发。
    P06 判据不放宽——半开文件不允许留在原位污染当日达标计数。
    """
    with _PIPESTATE_LOCK:
        src = PIPELINE_DIR / f"{target_date}.json"
        if not src.is_file():
            return None
        try:
            doc = json.loads(src.read_text(encoding="utf-8-sig"))
        except Exception:                                      # noqa: BLE001
            doc = None                                         # 解析失败也按半开保底移档
        if doc is not None and not _pipeline_half_open(doc):
            return None
        arch = PIPELINE_DIR / "archive"
        arch.mkdir(parents=True, exist_ok=True)
        ts = datetime.now().strftime("%H%M%S")
        dst = arch / f"{target_date}.json.aborted_{ts}"
        n = 0
        while dst.exists():                                    # 同秒重名则追加序号，绝不覆盖
            n += 1
            dst = arch / f"{target_date}.json.aborted_{ts}_{n}"
        try:
            src.replace(dst)
        except Exception:                                      # noqa: BLE001
            return None
        note = (f"{target_date} 九步 state 被 a-stop 中断移档（R36-01）："
                f"job_id={job_id}，time={_now()}；半开状态（steps 未满 9 或存在 "
                f"status=running 的步），按裁决移档保底，数据不删。")
        try:
            (arch / (dst.name + ".note.txt")).write_text(note, encoding="utf-8")
        except Exception:                                      # noqa: BLE001
            pass
        return str(dst.relative_to(QUANT))


def _run_stop(ctx: Dict[str, Any]) -> Dict[str, Any]:
    """a/stop：真的去杀 a/run 的进程树；没有在跑的就如实说没有。"""
    now = _now()
    job_id = f"a-stop-{datetime.now():%Y%m%d-%H%M%S}-{secrets.token_hex(2)}"
    target = None
    for jid, proc in list(_PROCS.items()):
        doc = _read(jid) or {}
        if doc.get("action") == "a/run":
            target = (jid, doc, proc)
            break
    if target is None:
        held = _read_lock("a-run")
        doc = _read(held) if held else None
        if doc and doc.get("status") == "running" and _pid_alive(doc.get("pid")):
            target = (doc["job_id"], doc, None)

    lines: List[str] = []
    if target is None:
        status, code = "success", 0
        lines.append("没有正在运行的 a/run；无需停止（这不是失败）。")
    else:
        jid, doc, proc = target
        pid = doc.get("pid")
        _kill_tree(pid)
        if proc is not None:
            try:
                proc.wait(timeout=10)
            except Exception:                                  # noqa: BLE001
                pass
        else:
            # 进程不在 _PROCS（服务重启后凭锁找到的）：轮询等它真正退出，再收尾。
            for _ in range(50):
                if not _pid_alive(pid):
                    break
                time.sleep(0.2)
        doc.update({"status": "stopped", "finished_at": _now(),
                    "exit_code": -15, "finished_reason": f"人工停止（{job_id}）"})
        # 与 _watch 尾段同一个不变式（内部编号 10）：先放锁、再让「已停止」可见，
        # 免得界面上已经显示停了、再点 a/run 还回 409。
        _release("a-run", jid)
        _release("kh", jid)
        _write(doc)
        # 内部编号 01：停止链必须收尾——a/run 被杀后 d/pipeline 可能留下当日
        # 半开 state（steps 未满 9 或有 status=running 的步），P06 会判 RED
        # 污染当日达标计数。半开则移档到 archive，不删数据。
        pipeline_note = _finalize_pipeline_state(jid, str(doc.get("date") or date.today().isoformat()))
        status, code = "success", 0
        lines.append(f"已停止 {jid}（pid={pid}），status=stopped exit_code=-15")
        if pipeline_note:
            lines.append(f"管线 state 半开，已移档：{pipeline_note}")

    log_p = _log_path(job_id)
    log_p.write_text("\n".join(lines) + "\n", encoding="utf-8")
    doc = {
        "job_id": job_id, "action": "a/stop", "label": ACTION_LABELS["a/stop"],
        "status": status, "started_at": now, "finished_at": _now(),
        "exit_code": code, "pid": None, "date": ctx["date"],
        "timeout": TIMEOUT_FAST, "exclusive": False, "argv": ["builtin:a/stop"],
        "log_path": str(log_p.relative_to(QUANT)), "created_at": now,
        "requested_by": "ui/api/job",
    }
    _write(doc)
    return {"ok": True, "job_id": job_id, "action": "a/stop", "status": status,
            "started_at": now, "timeout": TIMEOUT_FAST, "out_log": doc["log_path"],
            "message": lines[0]}


def get(job_id: str) -> Optional[Dict[str, Any]]:
    doc = _read(job_id)
    if not doc:
        return None
    if doc.get("status") == "running" and job_id not in _PROCS:
        pid = doc.get("pid")
        if not _pid_alive(pid):
            doc.update({"status": "failed", "finished_at": _now(),
                        "exit_code": doc.get("exit_code") if doc.get("exit_code") is not None else -1,
                        "finished_reason": "进程已消失（服务重启或崩溃），状态按落盘文件判定"})
            _write(doc)
            _release(_slug(doc.get("action", "")), job_id)
            _release("kh", job_id)
    return {
        "ok": True,
        "job_id": doc.get("job_id"),
        "action": doc.get("action"),
        "status": doc.get("status"),
        "started_at": doc.get("started_at"),
        "finished_at": doc.get("finished_at"),
        "exit_code": doc.get("exit_code"),
        "log_tail": _tail(job_id),
        "pid": doc.get("pid"),
        "timeout": doc.get("timeout"),
        "date": doc.get("date"),
        "log_path": doc.get("log_path"),
        "finished_reason": doc.get("finished_reason", ""),
    }


def recent(limit: int = 20) -> List[Dict[str, Any]]:
    ensure_dirs()
    files = sorted(STATE_JOBS.glob("*.json"), key=lambda p: p.stat().st_mtime, reverse=True)
    out = []
    for f in files[:limit]:
        try:
            out.append(json.loads(f.read_text(encoding="utf-8")))
        except Exception:                                      # noqa: BLE001
            continue
    return out


def last_by_action() -> Dict[str, Dict[str, Any]]:
    """每个动作的「最近一次」与「最近一次成功」（内部编号 · BOARD-STALE-FAILREG）。

    为什么要有这条：看板原来只显示 `recent(20)` 里每个动作的最后一条，于是
      · 一个动作 3 天前因 404 失败一次、之后再没跑过 → 界面永远红着，
        但没人知道那是 3 天前的事、也不知道它上次成功是什么时候；
      · `rejected`（跑批独占被拒 / 前置未满足）跟 `failed`（真挂）同一个红，
        把「系统在正常拒绝并发」显示成「系统坏了」。
    这两件事都不许靠前端猜，所以在后端把时效算清楚，前端只负责展示。

    返回：{action: {..., "last": {...}, "last_success_at": str|None,
                    "last_success_age_hours": float|None,
                    "last_fail_at": str|None, "fail_count": int,
                    "status_effective": str}}
    口径：
      · 扫**全部** state/jobs/*.json（不按最近 20 条截断，否则冷门动作的最后一次会被挤掉）
      · `last` = started_at 最大的那条
      · `last_success_at` = status == "success" 里 started_at 最大的
      · `fail_count` = status in (failed, timeout) 的条数（不设时间窗，界面自己显示）
    读不到/坏文件跳过，不编数。
    """
    ensure_dirs()
    last: Dict[str, Dict[str, Any]] = {}
    last_ok: Dict[str, str] = {}
    fails: Dict[str, int] = {}
    for f in STATE_JOBS.glob("*.json"):
        try:
            d = json.loads(f.read_text(encoding="utf-8"))
        except Exception:                                      # noqa: BLE001
            continue
        a = d.get("action")
        if not a:
            continue
        st = d.get("started_at") or ""
        cur = last.get(a)
        if cur is None or st > (cur.get("started_at") or ""):
            d = dict(d)
            d["_file"] = f.name          # 内部编号：对账台账按文件名匹配，必须带文件名
            last[a] = d
        status = d.get("status")
        if status == "success" and st > last_ok.get(a, ""):
            last_ok[a] = st
        if status in ("failed", "timeout"):
            fails[a] = fails.get(a, 0) + 1

    now = _now()
    out: Dict[str, Dict[str, Any]] = {}
    resolutions = _load_resolutions()
    for a, d in last.items():
        ok_at = last_ok.get(a) or None
        status_eff = d.get("status") or "none"
        res_note = None
        # r82（B-PACKAGE-JOB-UI-STALE）：契约拒绝不是故障。
        # 只认**对账台账**里显式登记的 (action, 作业文件名) 对；不做任何子串猜测。
        # 这样「无升级对象」不会被显示成红色「失败」，而没有台账的动作一个都不受影响。
        _r = resolutions.get(a)
        _fname = None
        try:
            _fname = str(d.get("_file") or "").strip() or None
        except Exception:                                      # noqa: BLE001
            _fname = None
        if _r and status_eff in ("failed", "timeout"):
            files = {h.get("file") for h in (_r.get("history") or [])}
            if _fname and _fname in files and _r.get("verdict") == "OK":
                status_eff = "no_object"
                res_note = (_r.get("idempotency_policy") or {}).get(
                    "decision") or "无对象（预期拒绝）"
        rec = {
            "action": a,
            "last": d,
            "last_success_at": ok_at,
            "last_success_age_hours": _age_hours(ok_at, now),
            "last_fail_at": (d.get("started_at")
                             if d.get("status") in ("failed", "timeout") else None),
            "fail_count": fails.get(a, 0),
            "status_effective": status_eff,
        }
        if res_note:
            rec["resolution"] = {"kind": "no_object", "note": res_note,
                                 "ledger": f"_reconcile_{a.replace('/', '_')}.json"}
        out[a] = rec
    return out


def _load_resolutions() -> Dict[str, Dict[str, Any]]:
    """读 state/jobs/_reconcile_*.json（对账台账）。坏文件跳过，不猜。"""
    res: Dict[str, Dict[str, Any]] = {}
    for f in STATE_JOBS.glob("_reconcile_*.json"):
        try:
            d = json.loads(f.read_text(encoding="utf-8"))
        except Exception:                                      # noqa: BLE001
            continue
        a = d.get("action")
        if a:
            res[a] = d
    return res


def _age_hours(then: Optional[str], now_iso: str) -> Optional[float]:
    """ISO 时间差（小时）。解析不了就返回 None —— 编 0 会被读成「刚刚」。"""
    if not then:
        return None
    try:
        from datetime import datetime

        a = datetime.fromisoformat(str(then))
        b = datetime.fromisoformat(str(now_iso))
        return round((b - a).total_seconds() / 3600.0, 2)
    except Exception:                                          # noqa: BLE001
        return None

def preflight(action: str) -> Dict[str, Any]:
    """某个动作「现在能不能点」，供任务列表每行直接显示原因（内部编号）。

    为什么要在列表里给（不是点了才说）：老板的原话是「任务列表随便点一个就报错」。
    点完才告诉他 409，体验上就是「每个按钮都坏」；先把原因写在行上，
    「谁在跑、跑了多久、要不要等」一眼可见，按钮才不会像随机故障。
    """
    slug = _slug(action)
    p = _lock_path(slug)
    if not p.is_file():
        return {"action": action, "state": "free", "blocked_reason": None,
                "lock_path": str(p.relative_to(QUANT)) if str(p).startswith(str(QUANT)) else str(p)}
    try:
        raw = p.read_bytes().decode("utf-8", errors="replace").strip()
    except Exception as exc:                                    # noqa: BLE001
        return {"action": action, "state": "unknown",
                "blocked_reason": "{0} 的锁文件读不了：{1}".format(action, exc),
                "lock_path": str(p)}
    # 锁文件里放的是 **job_id 文本**（submit 用 job_id 直接写盘），不是 JSON 文档。
    # 首版把锁内容当 JSON、又把路径传给 _read()，实测 TypeError:
    # expected string or bytes-like object, got 'WindowsPath'。两种形态都兼容：
    # 能解析成 JSON 就用字段，否则整串当 job_id 去读 state/jobs/<job_id>.json。
    job_id, doc = raw[:120], {}
    try:
        _maybe = json.loads(raw)
        if isinstance(_maybe, dict):
            job_id = str(_maybe.get("job_id") or _maybe.get("id") or job_id)
            doc = _maybe
    except Exception:                                           # noqa: BLE001
        pass
    if not doc:
        doc = _read(job_id) or {}
    pid = doc.get("pid")
    started = doc.get("started_at") or doc.get("created_at")
    alive = _pid_alive(pid) if pid is not None else False
    if alive:
        return {
            "action": action, "state": "busy", "job_id": job_id, "pid": pid,
            "blocked_reason": "{0} 正被作业 {1} 占用（pid {2} 存活，{3} 启动）。"
                              "这不是故障，是互斥；等它结束再点。".format(
                                  action, job_id, pid, started or "时刻未知"),
            "lock_path": str(p),
        }
    return {
        "action": action, "state": "stale", "job_id": job_id, "pid": pid,
        "blocked_reason": "{0} 有陈旧锁 {1}（pid {2} 已不在）。现在点会先自动释放再开跑；"
                          "若释放失败会明确报 LOCK_STUCK 并给出要删的文件。".format(
                              action, job_id, pid),
        "lock_path": str(p),
    }

def _check_actions_probe(action: str):
    """复用 scripts/check_actions.py 的 probe（内部编号 · 内部编号 接线）。

    为什么必须复用而不是各自实现：内部编号 实测两套判据打架——CLI 判 b/parse
    「前置不满足（ALL_OFFICIAL）」，API 只查锁判 free。控制台于是显示「可点」，
    点下去却 409 —— 与本函数 docstring 承诺的「同一张表」不符。
    这里 lazy import（server.py 在请求期才调本函数，无循环导入问题）；
    导入失败**显式报错**写进返回，不静默降级回「只查锁」。
    """
    import sys
    scripts_dir = str(QUANT / "scripts")
    if scripts_dir not in sys.path:
        sys.path.insert(0, scripts_dir)
    import check_actions
    from ui import server as _server_mod
    return check_actions.probe(sys.modules[__name__], _server_mod, action)


def preflight_all(_params: Optional[Dict[str, Any]] = None) -> Dict[str, Any]:
    """`GET /api/actions/preflight`：13 个动作逐个给「现在能不能点 + 为什么」。

    内部编号 的验收要求「13 个动作逐个 dry-run 出表」。脚本 check_actions.py 已有，
    但那只有跑脚本的人看得见；控制台要能直接看到同一张表，否则老板还是得
    「点一下试试」才知道哪个按钮是坏的。
    r58（内部编号）：「同一张表」改成**字面意义**——每行叠加 check_actions.probe
    的前置判据（前置不满足 / 需参数 / plan 失败），锁状态仍以本模块 preflight()
    为准（它对锁文件编码、job_id 回读的处理更细）。
    """
    rows = []
    ca_errors = []
    for act in ACTIONS:
        try:
            st = preflight(act)
        except Exception as exc:                              # noqa: BLE001
            st = {"action": act, "state": "unknown",
                  "blocked_reason": "预检异常：{0}".format(exc)}
        st["label"] = ACTION_LABELS.get(act, act)
        # ---- 内部编号：叠加前置判据（单一真源 = check_actions.probe）----
        if st.get("state") == "free":
            try:
                ca = _check_actions_probe(act)
                verdict = str(ca.get("verdict") or "")
                if verdict and verdict != "可执行":
                    # 锁空闲但前置不满足（ALL_OFFICIAL/NO_PKG）或需参数：
                    # 点下去会 409/400。状态仍记 free（锁确实空闲、CLI 口径也算
                    # 「可执行/需参数」），但「为什么不能点」列必须给真原因。
                    st["blocked_reason"] = verdict
                    st["precond"] = True
            except Exception as exc:                          # noqa: BLE001
                ca_errors.append("{0}: {1}".format(act, exc))
        rows.append(st)
    if ca_errors:
        # 不静默：判据复用失败必须让看板与人都看得见（宪法 1）。
        return {
            "ok": False, "count": len(ACTIONS), "rows": rows,
            "clickable": 0, "blocked": len(ACTIONS),
            "note": "前置判据复用失败（check_actions 导入/执行异常）：" + "；".join(ca_errors[:3]),
            "src": "ui/api/jobs.preflight（读 state/jobs/.lock.* 与 pid 存活）",
        }
    bad = [r for r in rows if r.get("state") in ("busy", "unknown")]
    return {
        "ok": True, "count": len(rows), "rows": rows,
        "clickable": len(rows) - len(bad),
        "blocked": len(bad),
        "note": ("全部可点" if not bad else
                 "{0} 个动作当前不可点（锁被占或状态读不出），原因见行内".format(len(bad))),
        "src": "ui/api/jobs.preflight（读 state/jobs/.lock.* 与 pid 存活；前置判据复用 scripts/check_actions.probe）",
    }
