# -*- coding: utf-8 -*-
"""auto-ingest 自动抓取包（HR-42 / R33-01）。

对外只暴露 `d.ingest.scheduler`：触发源判定、幂等、完整性闸门、限流退避、
断点续抓、后处理编排、运行台账七项都在那里，命令行入口在 `scripts/auto_ingest.py`。
"""
from __future__ import annotations

from d.ingest.scheduler import (  # noqa: F401
    MIN_COVERAGE,
    CLOSE_HOUR,
    run,
    check_due,
)

__all__ = ["MIN_COVERAGE", "CLOSE_HOUR", "run", "check_due"]
