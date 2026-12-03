# -*- coding: utf-8 -*-
"""写「留痕产物」的统一出口：写不进去就降级改名，绝不以 traceback 收尾。

为什么需要它
------------
本机对「覆盖已存在的文件」有限制（2026-11-20 实测）：

| 操作 | 结果 |
|---|---|
| 新建文件 | 允许 |
| `write_text` 覆盖已存在文件 | `PermissionError: [Errno 13]` |
| `os.replace(tmp, out)` | `PermissionError: [WinError 5]` |
| `unlink()`（沙箱生效时） | 被重定向成 trash，失败 |

验收结果、逐门明细、复现对账这些都是**留痕副本**，不是判定结论本身 ——
写不进去应该降级改名并明确告知，而不是让整条命令以 traceback 收尾
（那样连已经算出来的汇总都看不到）。

调用方拿到 `(path, note)`：`note == "ok"` 表示按原名写入；否则 `path` 是改名后的
路径（可能为 `None`，表示彻底写不进去）。**不要静默忽略 note。**
"""
from __future__ import annotations

from datetime import datetime
from pathlib import Path
from typing import Optional, Tuple


def write_report(path, text: str, *, encoding: str = "utf-8",
                 newline: Optional[str] = None) -> Tuple[Optional[Path], str]:
    p = Path(path)
    try:
        if newline is None:
            p.write_text(text, encoding=encoding)
        else:
            p.write_text(text, encoding=encoding, newline=newline)
        return p, "ok"
    except OSError as exc:
        alt = p.with_name(
            "{0}_{1}{2}".format(p.stem, datetime.now().strftime("%Y%m%d-%H%M%S"), p.suffix))
        try:
            if newline is None:
                alt.write_text(text, encoding=encoding)
            else:
                alt.write_text(text, encoding=encoding, newline=newline)
            return alt, "被拒写（{0}），已改写到 {1}".format(type(exc).__name__, alt.name)
        except OSError as exc2:
            return None, "写不进去（{0} / {1}）".format(type(exc).__name__,
                                                       type(exc2).__name__)
