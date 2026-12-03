#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""兼容入口：HR-69 原文写的是 `scripts/gen_param_docs.py`，真源是 `scripts/gen_params_doc.py`。

为什么要有这个文件（而不是改名）
--------------------------------
HR-69 的验收原文照抄是 `python scripts/gen_param_docs.py --check → exit=0`，
而实际生成器叫 `gen_params_doc.py`（params 复数、doc 单数）。差两个字母，后果是
**任何人照验收原文敲一遍都会得到 No such file** —— 验收从此不可复现，只能靠人相信。
但也不能反过来把真源改名：`d/param_docs.json` 的 `_meta.generated_by`、若干台账、
历史 evidence 里都钉着 `gen_params_doc.py`，改名会炸一串引用。

所以这里放一个**只转发、不含逻辑**的薄入口：
  · 逻辑唯一真源 = scripts/gen_params_doc.py（本文件不解析参数、不读写产物）
  · 本文件只把 argv 原样交给它，并把它的退出码原样返回
  · 两个入口输出必须逐字节一致（见 scripts/selftest_param_docs_alias.py）

用法：
    .venv/Scripts/python.exe scripts/gen_param_docs.py --check     # == gen_params_doc.py --check
    .venv/Scripts/python.exe scripts/gen_param_docs.py             # 重新生成 d/param_docs.json
"""
from __future__ import annotations

import runpy
import sys
from pathlib import Path

_REAL = Path(__file__).with_name("gen_params_doc.py")
if not _REAL.is_file():
    print(f"[FAIL] 真源生成器缺失：{_REAL}", file=sys.stderr)
    raise SystemExit(2)

if __name__ == "__main__":
    sys.argv[0] = str(_REAL)
    runpy.run_path(str(_REAL), run_name="__main__")
