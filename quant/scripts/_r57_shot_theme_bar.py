# -*- coding: utf-8 -*-
"""第 57 轮预备：截看板顶部，核对「皮肤调整按钮」在 1440 / 1024 / 800 三种宽度下的可用性。

判据（视觉可用性，不是「有按钮就算」）：
  - 按钮组不与页面标题/登录/刷新等元素重叠
  - 每个色点可点击区域 ≥ 20px（15px 视觉尺寸 + 内边距不足时判问题）
  - 窄屏下按钮组不溢出视口右边
"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import verify_board as vb  # noqa: E402

OUT_DIR = Path("E:/_NAJIA_ARCHIVE")
OUT_DIR.mkdir(parents=True, exist_ok=True)

edge = vb.find_edge()
if not edge:
    print("[FAIL] 找不到 Edge（判 BLOCKED，不许当已交付）")
    sys.exit(2)

rc = 0
for w in (1440, 1024, 800):
    out = OUT_DIR / f"r57_theme_bar_{w}.png"
    ok = vb.shot(edge, 8877, "/", out, width=w, height=360)
    if not ok:
        print(f"[FAIL] {w}px 截图失败")
        rc = 1
    else:
        print(f"ok {w}px -> {out} ({out.stat().st_size} B)")
sys.exit(rc)
