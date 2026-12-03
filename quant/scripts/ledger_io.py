"""账本单写者工具：跨进程锁 + 原子写 + 丢失更新检测。

为什么要有这个文件
------------------
2026-12-03 16:46，两个实例先后写 ``state/loop/issues_53.json``：后写者按自己内存里的
旧快照整份 ``write_text``，把另一实例刚立的 4 条 issue（其中 2 条 open）静默抹掉。
P04 只校验「四本账彼此一致」，两边都被整份重写时它照样全绿——一致性不等于没丢东西。

本模块提供三件事：
1. ``file_lock``   同机跨进程互斥（Windows msvcrt / POSIX fcntl），不依赖第三方库；
2. ``update_json`` 读-改-写全程持锁，且写入是 tmp + os.replace 原子替换；
3. ``journal``     每次写追加一行 id 快照，供 P25 事后比对「曾经存在、现在没了」的条目。

用法::

    from scripts.ledger_io import update_json

    def add_issue(doc):
        doc["issues"].append(new_item)      # 追加，不整份替换

    update_json("state/loop/issues_53.json", add_issue, round_no=54, actor="driver")

注意：锁只能约束「愿意拿锁的人」。另一个 automation 实例若直接 ``open(...,'w')``，
锁拦不住它——所以还有 P25 做事后检测。这一点不粉饰。
"""

from __future__ import annotations

import hashlib
import json
import os
import tempfile
import time
from contextlib import contextmanager
from pathlib import Path
from typing import Any, Callable, Iterable

ROOT = Path(__file__).resolve().parents[1]
LOOP_DIR = ROOT / "state" / "loop"
JOURNAL_PATH = LOOP_DIR / "_ledger_journal.jsonl"
LOCK_DIR = LOOP_DIR / ".locks"
SUPERSEDE_PATH = LOOP_DIR / "supersede_map.json"


class LedgerBusy(RuntimeError):
    """锁等待超时。调用方必须显式失败，不许降级成无锁写。"""


def _lock_file_for(target: Path) -> Path:
    """锁文件贴着目标文件放，不集中到全局目录。

    早先把锁统一放 state/loop/.locks/，结果 selftest 在临时目录里造的文件也把锁
    留在了生产账本目录（issues_test.json.lock 就是这么进 git 的）。锁跟着目标走，
    临时文件用临时锁，互不污染。
    """
    return target.parent / (".%s.lock" % target.name)


@contextmanager
def file_lock(target: str | Path, timeout: float = 15.0, poll: float = 0.05):
    """对 ``target`` 加同机跨进程排他锁。超时抛 LedgerBusy，绝不静默放行。"""
    target = Path(target)
    lp = _lock_file_for(target)
    fh = open(lp, "a+b")
    if fh.tell() == 0:
        fh.write(b"0")
        fh.flush()
    acquired = False
    deadline = time.monotonic() + timeout
    try:
        while time.monotonic() < deadline:
            try:
                if os.name == "nt":
                    import msvcrt

                    fh.seek(0)
                    msvcrt.locking(fh.fileno(), msvcrt.LK_NBLCK, 1)
                else:
                    import fcntl

                    fcntl.flock(fh.fileno(), fcntl.LOCK_EX | fcntl.LOCK_NB)
                acquired = True
                break
            except OSError:
                time.sleep(poll)
        if not acquired:
            raise LedgerBusy(
                f"{target.name} 被其它进程占用超过 {timeout}s；锁文件 {lp}。"
                "另一实例可能正在写同一本账，本轮必须停手而不是抢写。"
            )
        yield
    finally:
        if acquired:
            try:
                if os.name == "nt":
                    import msvcrt

                    fh.seek(0)
                    msvcrt.locking(fh.fileno(), msvcrt.LK_UNLCK, 1)
                else:
                    import fcntl

                    fcntl.flock(fh.fileno(), fcntl.LOCK_UN)
            finally:
                fh.close()
        else:
            fh.close()


def read_json(path: str | Path, default: Any = None) -> Any:
    p = Path(path)
    if not p.exists():
        return default
    return json.loads(p.read_text(encoding="utf-8-sig"))


def atomic_write_json(path: str | Path, doc: Any) -> None:
    """同目录 tmp + os.replace，避免读到写了一半的文件。调用方负责持锁。"""
    p = Path(path)
    p.parent.mkdir(parents=True, exist_ok=True)
    fd, tmp = tempfile.mkstemp(prefix=p.name + ".", suffix=".tmp", dir=str(p.parent))
    try:
        with os.fdopen(fd, "w", encoding="utf-8", newline="\n") as f:
            json.dump(doc, f, ensure_ascii=False, indent=1)
            f.flush()
            os.fsync(f.fileno())
        os.replace(tmp, p)
    except BaseException:
        try:
            os.unlink(tmp)
        except OSError:
            pass
        raise


def _sha(text: str) -> str:
    return hashlib.sha256(text.encode("utf-8")).hexdigest()[:16]


def ids_of(doc: Any) -> list[str]:
    """从账本里抽 id 集合。认三种形态：issues[].id / result.closed / recheck.items[].id。"""
    out: list[str] = []
    if isinstance(doc, dict):
        if isinstance(doc.get("issues"), list):
            out += [str(x.get("id")) for x in doc["issues"] if isinstance(x, dict) and x.get("id")]
        if isinstance(doc.get("closed"), list):
            out += [str(x) for x in doc["closed"] if isinstance(x, str) and x]
        if isinstance(doc.get("items"), list):
            out += [str(x.get("id")) for x in doc["items"] if isinstance(x, dict) and x.get("id")]
    return list(dict.fromkeys(out))


def journal_append(record: dict, journal_path: str | Path | None = None) -> None:
    """追加快照。journal 自身也持锁，避免两行交织成半行。"""
    jp = Path(journal_path) if journal_path else JOURNAL_PATH
    jp.parent.mkdir(parents=True, exist_ok=True)
    with file_lock(jp, timeout=10.0):
        with open(jp, "a", encoding="utf-8", newline="\n") as f:
            f.write(json.dumps(record, ensure_ascii=False) + "\n")
            f.flush()
            os.fsync(f.fileno())


def update_json(
    path: str | Path,
    mutate: Callable[[Any], Any | None],
    *,
    round_no: int | None = None,
    actor: str = "unknown",
    default: Any = None,
    journal_path: str | Path | None = None,
) -> Any:
    """持锁读 → 改 → 原子写 → 记 journal。

    ``mutate`` 拿到的永远是磁盘上的最新内容，不是调用方几轮前读进来的旧快照。
    ``mutate`` 返回 None 时表示原地修改；返回新对象则整体替换。
    """
    p = Path(path)
    with file_lock(p):
        before_raw = p.read_text(encoding="utf-8-sig") if p.exists() else ""
        doc = json.loads(before_raw) if before_raw.strip() else default
        ids_before = ids_of(doc)
        new_doc = mutate(doc)
        if new_doc is not None:
            doc = new_doc
        atomic_write_json(p, doc)
        after_text = p.read_text(encoding="utf-8")
        journal_append(
            {
                "ts": time.strftime("%Y-%m-%dT%H:%M:%S%z"),
                "file": p.name,
                "round": round_no,
                "actor": actor,
                "pid": os.getpid(),
                "rev_before": _sha(before_raw),
                "rev_after": _sha(after_text),
                "ids": ids_of(doc),
                "ids_dropped": sorted(set(ids_before) - set(ids_of(doc))),
            },
            journal_path=journal_path,
        )
        return doc


def load_supersede(base: Path | None = None) -> dict:
    doc = read_json((base or LOOP_DIR) / "supersede_map.json", default={}) or {}
    return doc


def detect_lost_updates(journal_path: Path | None = None, loop_dir: Path | None = None) -> dict:
    """比对 journal 历史 id 与当前账本：曾经出现、现在不见、又没登记接管的，判丢失。"""
    base = Path(loop_dir) if loop_dir else LOOP_DIR
    jp = Path(journal_path) if journal_path else base / "_ledger_journal.jsonl"
    if not jp.exists():
        return {"status": "BLOCKED", "reason": f"无 journal：{jp} 不存在，无法判定是否丢过条目"}

    seen: dict[str, set[str]] = {}
    records = 0
    for line in jp.read_text(encoding="utf-8").splitlines():
        line = line.strip()
        if not line:
            continue
        try:
            rec = json.loads(line)
        except json.JSONDecodeError:
            continue
        records += 1
        name = rec.get("file")
        if not name:
            continue
        seen.setdefault(name, set()).update(rec.get("ids") or [])
    if not records:
        return {"status": "BLOCKED", "reason": "journal 为空，还没有任何写入被记录"}

    sup = load_supersede(base)
    superseded: set[str] = set()
    for key in ("pairs", "superseded", "map", "by_old"):
        val = sup.get(key)
        if isinstance(val, dict):
            superseded.update(str(k) for k in val.keys())
        elif isinstance(val, list):
            for it in val:
                if isinstance(it, dict):
                    superseded.add(str(it.get("old") or it.get("from") or it.get("id")))
    # 生产格式：{ "_doc": ..., "R27-01": {"superseded_by": "R32-B1", ...} }
    for k, v in sup.items():
        if str(k).startswith("_"):
            continue
        if isinstance(v, dict) and v.get("superseded_by"):
            superseded.add(str(k))

    lost: list[dict] = []
    for name, ids in sorted(seen.items()):
        p = base / name
        if not p.exists():
            lost.append({"file": name, "missing_id": "<整个文件不见了>", "was": len(ids)})
            continue
        cur = set(ids_of(read_json(p)))
        gone = sorted(i for i in ids - cur if i not in superseded)
        if gone:
            lost.append({"file": name, "missing_id": gone, "was": len(ids), "now": len(cur)})

    return {"status": "RED" if lost else "GREEN", "records": records, "lost": lost,
            "files": {k: len(v) for k, v in seen.items()}}
