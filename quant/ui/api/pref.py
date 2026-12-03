"""看板外观偏好（HR-67）：主题清单 + 用户选择的只读/写入通道。

为什么服务端也要存一份：
    浏览器 localStorage 只在当前浏览器生效；dsh 里的看板是 iframe，
    换一个宿主/清一次缓存，皮肤就"丢了"。所以选完同时写两处：
      · localStorage —— 本浏览器立刻生效（无网络也能切）
      · /api/pref    —— 服务端落盘，下次任何入口进来都能读回同一套皮肤
    与 localStorage 冲突时以 localStorage 为准（用户在该设备的显式选择优先）。

存盘位置刻意放在 ui/_pref/ 而不是 state/：
    这是纯外观偏好，不是运行产物，也不是 loop 状态；
    放进 state/ 会被九步/闸门扫到，污染账本。ui/_pref/ 归看板自己管。

只读语义：GET 永不写盘；POST 先校验白名单再原子落盘，非法 id 明确 400。
"""

from __future__ import annotations

import json
import os
from datetime import datetime
from pathlib import Path
from typing import Any, Dict, Optional

HERE = Path(__file__).resolve().parent
UI_ROOT = HERE.parent
PREF_FILE = UI_ROOT / "_pref" / "theme.json"

# 唯一真源：id 与 tokens.css 的 :root[data-theme="x"] 一一对应。
# 加主题必须先加 tokens.css 块并过 ui/_check_tokens.py，再在这里登记。
THEMES = [
    {"id": "ink", "label": "青柠暗色", "desc": "低饱和青柠，长时间看不刺眼", "scheme": "dark"},
    {"id": "neon", "label": "科幻霓虹", "desc": "紫主 / 绿健康 / 青刻度，带网格", "scheme": "dark"},
    {"id": "tool", "label": "冷灰日间", "desc": "亮底冷灰，投屏与打印友好", "scheme": "light"},
    {"id": "paper", "label": "暖纸文档", "desc": "亮底暖纸，文档感", "scheme": "light"},
    {"id": "ocean", "label": "深海蓝", "desc": "蓝主 / 青健康，低刺激长看", "scheme": "dark"},
]
DEFAULT_THEME = "ink"
VALID = {t["id"] for t in THEMES}


class PrefError(ValueError):
    """偏好参数不合法。"""


def _atomic_write(path: Path, payload: Dict[str, Any]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_suffix(path.suffix + ".tmp")
    tmp.write_text(json.dumps(payload, ensure_ascii=False, indent=1), encoding="utf-8")
    os.replace(tmp, path)


def get_theme_list(params: Optional[Dict[str, Any]] = None) -> Dict[str, Any]:
    """GET /api/theme/list → 5 套主题的 id / 名称 / 说明。"""
    return {"themes": [dict(t) for t in THEMES], "count": len(THEMES),
            "default": DEFAULT_THEME}


def get_pref(params: Optional[Dict[str, Any]] = None) -> Dict[str, Any]:
    """GET /api/pref → 服务端当前保存的主题（只读，不写盘）。"""
    saved = DEFAULT_THEME
    saved_at = None
    if PREF_FILE.is_file():
        try:
            d = json.loads(PREF_FILE.read_text(encoding="utf-8"))
            cand = str(d.get("theme") or "")
            if cand in VALID:
                saved = cand
            saved_at = d.get("saved_at")
        except Exception:
            # 偏好文件损坏就回默认，不把解析异常抛成 500（外观不该拖垮页面）
            saved, saved_at = DEFAULT_THEME, None
    return {"theme": saved, "saved_at": saved_at, "themes": sorted(VALID),
            "from_file": PREF_FILE.is_file()}


def set_pref(params: Optional[Dict[str, Any]], payload: Optional[Dict[str, Any]]) -> Dict[str, Any]:
    """POST /api/pref {theme} → 校验白名单后原子落盘。

    非法输入**不抛异常**：server 的 POST 适配器路径会把任意异常吞掉回退 stub
    （见 server.py `_handle_api`），那样「拒绝」会被伪装成 200 成功。
    这里按 server 约定返回 `http>=400 + message`，由 server 统一翻成真实状态码。
    """
    payload = payload or {}
    theme = str(payload.get("theme") or (params or {}).get("theme") or "").strip()
    if not theme:
        return {"ok": False, "http": 400, "error_code": "MISSING_THEME",
                "message": "缺少 theme"}
    if theme not in VALID:
        return {"ok": False, "http": 400, "error_code": "UNKNOWN_THEME",
                "message": "未知主题 {!r}，可用：{}".format(theme, ", ".join(sorted(VALID)))}
    doc = {"theme": theme, "saved_at": datetime.now().isoformat(timespec="seconds")}
    _atomic_write(PREF_FILE, doc)
    return {"theme": theme, "saved_at": doc["saved_at"], "file": str(PREF_FILE)}


if __name__ == "__main__":
    import sys as _sys
    try:
        _sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    except Exception:
        pass
    print(json.dumps(get_theme_list(), ensure_ascii=False))
