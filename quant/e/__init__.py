# -*- coding: utf-8 -*-
"""E 屏包（W6 绩效复盘与自动干预）。

三条通道：paper（驱动）/ csv_export（校验）/ ocr_screenshot（审计，永久不可驱动）。
本包只读 D 的产物、只写 e/ 内文件；不改策略逻辑、不下单。
"""
import sys as _sys
from pathlib import Path as _Path

# 允许 `python e/xxx.py` 直接跑（也能 `python -m e.xxx`）
_QUANT = str(_Path(__file__).resolve().parents[1])
if _QUANT not in _sys.path:
    _sys.path.insert(0, _QUANT)

__version__ = "1.0.0"
