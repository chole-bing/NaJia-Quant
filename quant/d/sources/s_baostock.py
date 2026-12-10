# -*- coding: utf-8 -*-
"""baostock（必选）—— 换手率 / 上市退市日 / 成交额 / 复权日线

铁律（任务卡 §3.1）：查询 10–15 次后卡死，**必须单会话批量**。
实现：模块级会话，进程内只 `login()` 一次；批量走 `fetch_many()`。
任何适配器都不得逐只调用 `fetch()`——那等于每只登录一次，必然卡死。
"""
from __future__ import annotations

import contextlib
import io
import threading
import time

from .base import FetchResult, finalize

SID = "baostock"

_LOCK = threading.Lock()
_LOGGED_IN = False
_LOGIN_ERROR = ""
DEFAULT_FIELDS = "date,open,high,low,close,volume,amount,turn,tradestatus,pctChg"


def _login() -> None:
    """进程内只登录一次；baostock 的 login 会往 stdout 打「login success!」，这里吞掉。"""
    global _LOGGED_IN, _LOGIN_ERROR
    if _LOGGED_IN:
        return
    with _LOCK:
        if _LOGGED_IN:
            return
        import baostock as bs
        with contextlib.redirect_stdout(io.StringIO()):
            lg = bs.login()
        code = getattr(lg, "error_code", "?")
        if code != "0":
            _LOGIN_ERROR = f"login error_code={code} msg={getattr(lg, 'error_msg', '')}"
            raise RuntimeError(_LOGIN_ERROR)
        _LOGGED_IN = True


def _reset_login() -> None:
    """会话可能被服务端踢掉（或 socket 已坏）时复位，下次调用重新登录。"""
    global _LOGGED_IN
    _LOGGED_IN = False


def _query(code: str, fields: str, start_date: str, end_date: str, adjustflag: str = "3"):
    """单次查询。**必须校验 error_code**——baostock 对不存在的代码返回
    error_code=0 / msg=success / 0 行，只看行数会把"查无此码"当成成功。"""
    import baostock as bs
    _login()
    try:
        rs = bs.query_history_k_data_plus(
            code, fields, start_date=start_date, end_date=end_date,
            frequency="d", adjustflag=adjustflag)
        err = str(getattr(rs, "error_code", "0"))
        if err != "0":
            raise RuntimeError(f"{code} query error_code={err} "
                               f"msg={getattr(rs, 'error_msg', '')}")
        rows = []
        while rs.next():
            rows.append(rs.get_row_data())
        return rs, rows
    except Exception:
        _reset_login()      # 连接类失败后强制重登，避免一直复用坏会话
        raise


def fetch(keep_raw: bool = False):
    """探测/单次用：复用模块级会话，不重复 login。"""
    t0 = time.monotonic()
    try:
        rs, rows = _query("sh.510300", DEFAULT_FIELDS, "2026-11-01", "2026-11-16")
    except Exception as e:  # noqa: BLE001
        return finalize(FetchResult(sid=SID, status="error",
                                    elapsed=time.monotonic() - t0),
                        note=f"{type(e).__name__}: {str(e)[:140]}")
    fields = len(getattr(rs, "fields", []) or [])
    code = getattr(rs, "error_code", "?")
    note = (f"单会话复用（已登录，不重复 login）；query error_code={code}；"
            f"批量取数请用 fetch_many()")
    return finalize(FetchResult(sid=SID, status=200, elapsed=time.monotonic() - t0),
                    payload=rows[:3], n_fields=fields, n_rows=len(rows),
                    note=note, total_rows=len(rows))


_BATCH_LOCK = threading.Lock()


def fetch_many(codes, start_date: str, end_date: str,
               fields: str = DEFAULT_FIELDS, adjustflag: str = "3") -> dict:
    """在一个会话内批量取多只——第四节按 1640 只取数必须走这里。

    返回 {rows, errors, empty, elapsed, n_codes, n_ok, n_empty}：
      - n_ok    = **真有行**的代码数（不是"没抛异常"的代码数）
      - n_empty = 查到了但 0 行（新股未上市 / 停牌区间 / 代码不存在）
      - errors  = 查询报错或 error_code != 0
    baostock 的 socket 不是线程安全的，本函数必须串行调用（并发会直接抢锁失败）。
    """
    codes = list(codes)
    if not _BATCH_LOCK.acquire(blocking=False):
        raise RuntimeError("fetch_many 必须串行调用：baostock socket 非线程安全")
    try:
        t0 = time.monotonic()
        out: dict[str, list] = {}
        errors: dict[str, str] = {}
        empty: dict[str, str] = {}
        for code in codes:
            try:
                _, rows = _query(code, fields, start_date, end_date, adjustflag)
                if rows:
                    out[code] = rows
                else:
                    empty[code] = "查询成功但 0 行（未上市/停牌/代码不存在）"
            except Exception as e:  # noqa: BLE001
                errors[code] = f"{type(e).__name__}: {str(e)[:80]}"
        return {"rows": out, "errors": errors, "empty": empty,
                "elapsed": round(time.monotonic() - t0, 2),
                "n_codes": len(codes), "n_ok": len(out), "n_empty": len(empty)}
    finally:
        _BATCH_LOCK.release()


def close() -> None:
    """显式登出（仅测试/收尾用；正常流程保持会话复用）。"""
    global _LOGGED_IN
    if not _LOGGED_IN:
        return
    import baostock as bs
    with contextlib.redirect_stdout(io.StringIO()):
        bs.logout()
    _LOGGED_IN = False
