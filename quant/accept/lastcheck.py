# -*- coding: utf-8 -*-
"""找「最新的一份验收结果」—— 所有消费者的统一入口。

为什么需要这一层
----------------
本机有一条环境限制（2026-11-20 实测，与业务代码无关）：

| 操作 | 结果 |
|---|---|
| 新建文件 | 允许 |
| 覆盖写已存在文件 | `PermissionError: [Errno 13]` |
| `os.replace(tmp, out)` | `PermissionError: [WinError 5] 拒绝访问` |
| `Path.unlink()`（沙箱生效时） | 被重定向成 trash 操作，失败 |

于是 `accept/check.py` 在写 `_last_check.json` 失败时会降级写到
`_last_check_<时间戳>.json`。**只要消费者只认 `_last_check.json`，它就会永远
读到第一次那份** —— 静默读到旧结果，比直接报错危险得多（这正是 2026-11-20
修 bug 时踩到的坑：第一版修法「改名降级」把下游全废了）。

`resolve()` 的做法：把 `_last_check.json` 与所有 `_last_check_*.json` 放在一起，
按 **mtime** 取最新的一份，并把「选的是哪份、为什么」一并返回，
让调用方能显示来源而不是猜。
"""
from __future__ import annotations

import json
from pathlib import Path
from typing import List, Optional, Tuple

ACCEPT_DIR = Path(__file__).resolve().parents[1] / "accept"


def candidates(root: Optional[Path] = None) -> List[Path]:
    """候选结果文件，按 mtime 倒序（最新在前）。

    内部编号 10：单组跑/空跑会留下 `_last_check_part_*.json`（results=[]）。
    它们是「一次只跑某几组」的中间产物，不是"最新的一份验收结果"；
    按 mtime 取最新会选中它们，导致 /api/runs 的 C 组逐条为空、
    UI 端点接线自检假红。这里排除 results 为空的文件。
    """
    d = Path(root) if root else ACCEPT_DIR
    if not d.is_dir():
        return []
    out: List[Path] = []
    for p in d.glob("_last_check*.json"):
        try:
            p.stat()
        except OSError:
            continue
        if "_part_" in p.stem:
            # accept/check.py 明确把「只跑部分组」另存为 _last_check_part_*，
            # 那是局部抽查，不是一次完整验收；选中它会让下游把局部当全量
            continue
        try:
            if not (json.loads(p.read_text(encoding="utf-8")).get("results") or []):
                continue          # 空跑中间产物，不是完整验收结果
        except (OSError, ValueError):
            pass                  # 解析不了仍交给调用方报错，不静默吞掉
        out.append(p)
    return sorted(out, key=lambda p: p.stat().st_mtime, reverse=True)


def resolve(root: Optional[Path] = None) -> Tuple[Optional[Path], str]:
    """返回 (最新结果文件, 来源说明)。没有结果文件时返回 (None, 原因)。"""
    cs = candidates(root)
    if not cs:
        return None, "accept/ 下没有 _last_check*.json（还没跑过验收）"
    p = cs[0]
    if p.name == "_last_check.json":
        return p, "accept/_last_check.json（标准名）"
    return p, ("accept/{0}（标准名被拒写，按 mtime 取最新的一份；"
               "本机不允许覆盖已存在文件）".format(p.name))
