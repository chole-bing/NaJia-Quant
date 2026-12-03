# -*- coding: utf-8 -*-
"""自产 JSON 安全写盘（R29-06）。

背景：第 28 轮的 `state/loop/decision_request_28.json` 因为 cmd 字段里的引号未转义，
整份文件变成非法 JSON，裁定请求整轮作废、现场还看不出是格式问题。

做法固定四步（00 §2.9）：
    1. json.dumps(..., ensure_ascii=False, indent=1)
    2. 写到同目录的 .tmp 临时文件
    3. 立刻 json.load 回读自检 —— 读不回来就抛异常，原文件保持原样
    4. 自检通过才 os.replace 覆盖目标文件（原子替换，不会留半截文件）

用法：
    from scripts.write_json_safe import write_json_safe
    write_json_safe("state/loop/result_29.json", obj)
    # 或命令行自检：
    python scripts/write_json_safe.py state/loop/result_29.json
"""
from __future__ import annotations

import json
import os
import sys
from pathlib import Path


class JsonWriteError(RuntimeError):
    """写出后回读失败 —— 说明这份 JSON 不能交出去。"""


def write_json_safe(path, obj, *, indent: int = 1) -> str:
    p = Path(path)
    p.parent.mkdir(parents=True, exist_ok=True)
    text = json.dumps(obj, ensure_ascii=False, indent=indent)
    tmp = p.with_name(p.name + ".tmp")
    with open(tmp, "w", encoding="utf-8", newline="\n") as fh:
        fh.write(text)
        fh.flush()
        os.fsync(fh.fileno())
    try:
        with open(tmp, "r", encoding="utf-8") as fh:
            back = json.load(fh)
    except Exception as exc:  # 回读失败就把临时文件删掉，原文件不动
        tmp.unlink(missing_ok=True)
        raise JsonWriteError(f"{p}: 回读自检失败，原文件未改动 -> {exc}") from exc
    if back != obj:
        tmp.unlink(missing_ok=True)
        raise JsonWriteError(f"{p}: 回读内容与写入对象不一致，原文件未改动")
    os.replace(tmp, p)
    return str(p)


def _main(argv):
    if len(argv) != 2:
        print("用法: python scripts/write_json_safe.py <file.json>  # 只做合法性自检")
        return 2
    p = Path(argv[1])
    try:
        with open(p, "r", encoding="utf-8") as fh:
            json.load(fh)
    except Exception as exc:
        print(f"FAIL {p} -> {exc}")
        return 1
    print(f"OK {p}")
    return 0


if __name__ == "__main__":
    raise SystemExit(_main(sys.argv))
