# -*- coding: utf-8 -*-
"""第 56 轮：给 HR-68 补 1440 截图（复用 verify_board.shot，不新写截图实现）。"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import verify_board as vb  # noqa: E402

OUT = Path("E:/_NAJIA_ARCHIVE/hr68_overview_1440_r56.png")
OUT.parent.mkdir(parents=True, exist_ok=True)

edge = vb.find_edge()
if not edge:
    print("[FAIL] 找不到 Edge，无法截图（判 BLOCKED，不许当作已交付）")
    sys.exit(2)
print("edge:", edge)
# 总览页路由是 "/"，不是 "/overview"（后者实测 404）——第一版写错已修正，留痕
ok = vb.shot(edge, 8877, "/", OUT, width=1440, height=2600)
if not ok:
    print("[FAIL] 截图失败或文件过小")
    sys.exit(1)
print("shot ok:", OUT, OUT.stat().st_size, "bytes")
sys.exit(0)
