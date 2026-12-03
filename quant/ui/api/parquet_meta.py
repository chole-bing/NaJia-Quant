# -*- coding: utf-8 -*-
"""
parquet 元数据（纯标准库）
==========================
位置：quant/ui/api/parquet_meta.py

为什么需要它
------------
控制台要显示「这张表有几行」，而 8877 跑在系统 Python 上（**没有 pandas / pyarrow**）。
装依赖会污染运行环境，改用 parquet 文件尾部的 Thrift Compact footer 直接读 num_rows：
    [data ...][FileMetaData][footer_len:4 LE][PAR1:4]
FileMetaData 是 Thrift Compact Protocol 结构，num_rows 是第 3 号字段（i64）。

约束
----
1. 只读文件尾部，不加载数据页；单文件开销 ≈ footer 大小
2. 任何解析失败返回 None —— **不猜**，由调用方显示「行数未知」，绝不填 0 冒充
3. 结果按 (路径, mtime, size) 缓存，避免每次请求重复解析

已验证（2026-11-18）：data/etf_daily.parquet → 712503 行；d/out/scores_20261116 → 437 行。
"""
from __future__ import annotations

import struct
from pathlib import Path
from typing import Any, Dict, Optional, Tuple

_CACHE: Dict[Tuple[str, float, int], Optional[int]] = {}
_CACHE_MAX = 256


class _Reader:
    __slots__ = ("b", "i")

    def __init__(self, buf: bytes) -> None:
        self.b = buf
        self.i = 0

    def u8(self) -> int:
        v = self.b[self.i]
        self.i += 1
        return v

    def varint(self) -> int:
        shift = 0
        out = 0
        while True:
            c = self.b[self.i]
            self.i += 1
            out |= (c & 0x7F) << shift
            if not (c & 0x80):
                return out
            shift += 7

    def zigzag(self) -> int:
        n = self.varint()
        return (n >> 1) ^ -(n & 1)


def _skip(r: _Reader, t: int) -> None:
    if t in (1, 2):                     # true / false：无载荷
        return
    if t == 3:                          # byte
        r.i += 1
    elif t in (4, 5, 6):                # i16 / i32 / i64
        r.zigzag()
    elif t == 7:                        # double
        r.i += 8
    elif t == 8:                        # binary
        # 注意：不能写 `r.i += r.varint()`。
        # 增量赋值的求值顺序是「先取 r.i，再算右边」，右边会把 r.i 往前推，
        # 但最终仍用旧值相加 → 少算 varint 自身的字节数，整个 footer 从此错位一格。
        n = r.varint()
        r.i += n
    elif t in (9, 10):                  # list / set
        h = r.u8()
        size, et = h >> 4, h & 0x0F
        if size == 15:
            size = r.varint()
        for _ in range(size):
            _skip(r, et)
    elif t == 11:                       # map
        size = r.varint()
        if size:
            h = r.u8()
            kt, vt = h >> 4, h & 0x0F
            for _ in range(size):
                _skip(r, kt)
                _skip(r, vt)
    elif t == 12:                       # struct
        _struct(r, {})
    else:
        raise ValueError("未知 compact 类型: {0}".format(t))


def _struct(r: _Reader, sink: Dict[str, Any]) -> Dict[str, Any]:
    fid = 0
    while True:
        h = r.u8()
        if h == 0:                      # STOP
            return sink
        delta, t = h >> 4, h & 0x0F
        fid = fid + delta if delta else r.zigzag()
        if fid == 3 and t == 6:         # num_rows
            sink["num_rows"] = r.zigzag()
        else:
            _skip(r, t)


def num_rows(path: Path) -> Optional[int]:
    """parquet 行数；读不出返回 None（调用方不得用 0 顶替）。"""
    try:
        st = path.stat()
    except OSError:
        return None
    key = (str(path), st.st_mtime, st.st_size)
    if key in _CACHE:
        return _CACHE[key]

    val: Optional[int] = None
    try:
        with path.open("rb") as f:
            f.seek(-8, 2)
            tail = f.read(8)
            if len(tail) != 8 or tail[4:] != b"PAR1":
                raise ValueError("不是 parquet（尾部无 PAR1）")
            flen = struct.unpack("<I", tail[:4])[0]
            if flen <= 0 or flen > st.st_size:
                raise ValueError("footer 长度非法")
            f.seek(-8 - flen, 2)
            foot = f.read(flen)
        val = _struct(_Reader(foot), {}).get("num_rows")
    except Exception:
        val = None

    if len(_CACHE) > _CACHE_MAX:
        _CACHE.clear()
    _CACHE[key] = val
    return val


if __name__ == "__main__":     # 手工核对用：python ui/api/parquet_meta.py <file...>
    import sys
    for arg in sys.argv[1:]:
        print(arg, "->", num_rows(Path(arg)))
