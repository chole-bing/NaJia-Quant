# -*- coding: utf-8 -*-
"""第 57 轮：重截五套主题截图（HR-67 验收项）。

为什么必须重截：
  原截图 docs/theme_shots/*.png 落于 2026-12-02 14:31，而 overview.html 在
  2026-12-03 17:42 才新增「质量闸门」卡（第一个用 .card__head 的块）。
  → 截图验收早于页面结构改动 27 小时，之后新增的组件从未被截图验收过。
  这正是「浅色主题卡头黑底黑字」能一路过关的原因：没人再看过这个页面。

做法：用本轮新增的 ?theme=<id> 参数（只 applyTheme 不写 localStorage），
      每套主题各截一张 1440 宽全页图，直接覆盖 docs/theme_shots/<id>.png。
"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import verify_board as vb  # noqa: E402

OUT_DIR = Path(__file__).resolve().parents[1] / "docs" / "theme_shots"
THEMES = ["ink", "neon", "tool", "paper", "ocean"]

edge = vb.find_edge()
if not edge:
    print("[BLOCKED] 找不到 Edge，无法截图（不许当已交付）")
    sys.exit(2)

OUT_DIR.mkdir(parents=True, exist_ok=True)
rc = 0
for t in THEMES:
    out = OUT_DIR / f"{t}.png"
    ok = vb.shot(edge, 8877, f"/?theme={t}", out, width=1440, height=2600)
    if ok:
        print(f"ok  {t:6s} -> {out.name} ({out.stat().st_size} B)")
    else:
        print(f"[FAIL] {t} 截图失败或文件过小")
        rc = 1
sys.exit(rc)
