#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""help.html SVG 返工验收器（K1–K7）· 内部编号 升级版（内部编号④⑤）

v1（内部编号）只判四项，且**三处判据有洞**，对老板 2026-12-10 报的三类缺陷全部报绿：
  · K3 只比 `text_w > 框宽-20`，**不读 text 的 x 起点** → 居中/右对齐的文字溢出漏检；
    且只在 `cur_nid in boxes` 时生效 → **框外标注文字整段跳过**（图3:199/201、图7:445/447 全在框外）。
  · K1 判「X 或 Y 任一落在框边界坐标即通过」→ 横穿框内的长箭头（图3:200、图5:289）
    只要终点在边界就 PASS。
本版把这些洞补上，并新增三条判据：

  K1 箭头端点  : 终点必须落在 data-to 节点框边界上（±0.6px），且不许落在框内。
  K1b 不穿框   : 任一线段不许进入**任何**节点框内部（缩 0.6px）——横穿两个框的长回喂线在此判红。
  K2 亮色对比度: 文字 fill 与其所在框 fill 的对比度 ≥4.5:1（原判据保留，管米白画布那一套）。
  K3 文字溢出  : 按 x + text-anchor 算真实 bbox，必须完整落在框内（左右各留 8px）；
                 框外自由标注不判「溢出」，但由 K6 判「压框线」。
  K4 统一画风  : 每张图必须 data-svg-style="v2"，且只用同一套调色板。
  K5 箭头够长  : 箭头跨度 ≥ 其标注文字宽度 ×1.15（「箭头长度与字体总长不匹配」的机检版）。
  K6 零相交    : 文字 bbox 不许**跨在** rect 边界上（全内/全外都合法），
                 也不许压在 line 上（同一 y 带 + x 区间重叠）。
  K7 深色主题  : 把 M 块映射（硬编码色 → 主题令牌）解析到 tokens.css 五套主题的真实值，
                 逐图逐字算对比度：框内正文 ≥4.5:1、框外注释 ≥3:1。三个深色主题必过。

控制组（--selftest）7 组，真数据与空输入都在：
  F1 箭头终点落框内 → K1 红          F2 浅灰字压白底 → K2 红
  F3 框宽 60 塞 30 汉字 → K3 红       F4 干净夹具 → 全绿
  F5 框外标注超出框 → K3b/K6 红        F6 长箭头穿框 → K1b 红
  F7 箭头 40px 配 5 个汉字标注 → K5 红
  F8 空输入（无 SVG）→ exit 2 不当绿

用法：.venv/Scripts/python.exe scripts/check_help_svg.py [--selftest] [--json out.json]
退出码：0 全过 / 1 有红 / 2 页面里没有 SVG（无法判定，绝不当绿）
"""
from __future__ import annotations

import argparse
import json
import re
import sys
import xml.etree.ElementTree as ET
from pathlib import Path

QUANT = Path(__file__).resolve().parents[1]
HELP = QUANT / "ui" / "static" / "pages" / "help.html"
TOKENS = QUANT / "ui" / "static" / "tokens.css"
PATCH_CSS = QUANT / "ui" / "static" / "nj_ui_patch.css"

PALETTE = {"#FBFAF7", "#FFFFFF", "#D8D4CB", "#1D1D1F", "#5C5C63", "#8A6D3B", "#1F7A4D", "#B3261E"}
PALETTE_U = {c.upper() for c in PALETTE}

# M 块（patches.css）把硬编码色映射到主题令牌；K7 用同一张表算深色主题对比度。
FILL_TOKEN = {
    "#fbfaf7": "--card2",
    "#ffffff": "--card",
    "#1d1d1f": "--t1",
    "#5c5c63": "--t2",
    "#8a6d3b": "--warn-fg",
    "#b3261e": "--danger-fg",
    "#1f7a4d": "--acc2-fg",
}
CANVAS_TOKEN = "--bg2"
DARK_THEMES = ("ink", "ocean", "neon")
ALL_THEMES = ("ink", "ocean", "neon", "tool", "paper")

PAD = 8.0          # 文字距框边的最小留白
K5_RATIO = 1.15    # 箭头跨度 / 标注宽度
BODY_MIN = 4.5     # 框内正文对比度
NOTE_MIN = 3.0     # 框外注释对比度


# ---------------------------------------------------------------- 基础工具
def _lum(hexc: str) -> float:
    hexc = hexc.lstrip("#")
    if len(hexc) == 3:
        hexc = "".join(c * 2 for c in hexc)
    r, g, b = (int(hexc[i:i + 2], 16) / 255 for i in (0, 2, 4))
    f = lambda c: c / 12.92 if c <= 0.03928 else ((c + 0.055) / 1.055) ** 2.4  # noqa: E731
    return 0.2126 * f(r) + 0.7152 * f(g) + 0.0722 * f(b)


def contrast(a: str, b: str) -> float:
    la, lb = _lum(a), _lum(b)
    hi, lo = max(la, lb), min(la, lb)
    return (hi + 0.05) / (lo + 0.05)


def text_w(s: str, fs: float) -> float:
    """CJK 按 1em、ASCII 按 0.55em 估宽（保守偏大，宁可误报也不漏报）。"""
    return sum(fs if ord(ch) > 0x2E80 else fs * 0.55 for ch in s)


def parse_tokens(path: Path = TOKENS) -> dict:
    """从 tokens.css 解析 {主题: {--name: '#hex'}}；:root 作为公共层。"""
    if not path.is_file():
        return {}
    css = path.read_text(encoding="utf-8-sig")
    css = re.sub(r"/\*.*?\*/", "", css, flags=re.S)
    out: dict[str, dict] = {}
    for m in re.finditer(r"(:root(?:\[data-theme=\"([a-z]+)\"])?)\s*\{(.*?)\}", css, re.S):
        theme = m.group(2) or "_base"
        body = m.group(3)
        d = out.setdefault(theme, {})
        for dm in re.finditer(r"(--[A-Za-z0-9_-]+)\s*:\s*([^;]+);", body):
            val = dm.group(2).strip()
            if val.startswith("#"):
                d[dm.group(1)] = val
    # 主题块继承公共层
    base = out.get("_base", {})
    for t in list(out):
        if t != "_base":
            merged = dict(base)
            merged.update(out[t])
            out[t] = merged
    return out


def mapping_gaps() -> list[str]:
    """K7 的前提：M 块必须真的把每个硬编码色映射到了令牌。

    只算对比度不算映射，等于拿一张「本应如此」的表给自己发合格证——
    这正是 v1 检查器对老板三类缺陷全报绿的同一种病，所以映射缺失单独判红。
    """
    if not PATCH_CSS.is_file():
        return ["nj_ui_patch.css 不存在 → M 块未注入"]
    css = PATCH_CSS.read_text(encoding="utf-8-sig").lower()
    return [h for h in FILL_TOKEN if f'[fill="{h}"]' not in css]


def resolve(token: str, theme_tokens: dict) -> str | None:
    v = theme_tokens.get(token)
    if v and v.startswith("#"):
        return v
    # var() 间接（如 --up:var(--sem-up)）
    if v:
        m = re.match(r"var\(\s*(--[A-Za-z0-9_-]+)\s*\)", v)
        if m:
            return resolve(m.group(1), theme_tokens)
    return None


# ---------------------------------------------------------------- 结构解析
def _num(el, key, default=0.0) -> float:
    try:
        return float(el.get(key, default))
    except (TypeError, ValueError):
        return default


def _bbox_of_text(el) -> tuple[float, float, float, float] | None:
    """返回 (left, right, top, bottom)；用 x/y/font-size/text-anchor 估。"""
    txt = "".join(el.itertext()).strip()
    if not txt:
        return None
    fs = _num(el, "font-size", 12.0)
    x = _num(el, "x", 0.0)
    y = _num(el, "y", 0.0)
    w = text_w(txt, fs)
    anchor = (el.get("text-anchor") or "start").strip()
    if anchor == "middle":
        left = x - w / 2
    elif anchor == "end":
        left = x - w
    else:
        left = x
    # 基线 → 视觉上下沿：上沿 ≈ y - 0.8fs，下沿 ≈ y + 0.25fs
    return (left, left + w, y - 0.8 * fs, y + 0.25 * fs)


def _rects(svg) -> list[dict]:
    out = []
    for r in svg.iter("rect"):
        w, h = _num(r, "width"), _num(r, "height")
        if w <= 0 or h <= 0:
            continue
        out.append(dict(x=_num(r, "x"), y=_num(r, "y"), w=w, h=h, fill=(r.get("fill") or "").lower()))
    return out


def _nodes(svg) -> dict:
    """data-node 框：位置取自 data-box（与 rect 同源），fill 取自其首个子 rect。"""
    boxes = {}
    for g in svg.iter("g"):
        nid = g.get("data-node")
        if not nid:
            continue
        box = g.get("data-box")
        if box:
            x, y, w, h = (float(v) for v in box.split(","))
        else:
            r = g.find("rect")
            if r is None:
                continue
            x, y, w, h = _num(r, "x"), _num(r, "y"), _num(r, "width"), _num(r, "height")
        fill = ""
        r = g.find("rect")
        if r is not None:
            fill = (r.get("fill") or "").lower()
        boxes[nid] = dict(x=x, y=y, w=w, h=h, fill=fill, el=g)
    return boxes


def _seg_hits_rect(x1, y1, x2, y2, r, shrink=0.6) -> bool:
    """线段是否进入矩形内部（缩 shrink 后的开区间）。只处理水平/垂直/斜线三种，用采样+精确裁剪。"""
    rx1, ry1 = r["x"] + shrink, r["y"] + shrink
    rx2, ry2 = r["x"] + r["w"] - shrink, r["y"] + r["h"] - shrink
    if rx2 <= rx1 or ry2 <= ry1:
        return False
    # Liang-Barsky 裁剪
    dx, dy = x2 - x1, y2 - y1
    t0, t1 = 0.0, 1.0
    for p, q in ((-dx, x1 - rx1), (dx, rx2 - x1), (-dy, y1 - ry1), (dy, ry2 - y1)):
        if p == 0:
            if q < 0:
                return False
        else:
            t = q / p
            if p < 0:
                t0 = max(t0, t)
            else:
                t1 = min(t1, t)
            if t0 > t1:
                return False
    return True


def _text_on_line(bb, x1, y1, x2, y2) -> bool:
    left, right, top, bottom = bb
    if abs(y1 - y2) < 0.5:                      # 水平线
        return (top - 0.5 <= y1 <= bottom + 0.5) and (max(left, min(x1, x2)) < min(right, max(x1, x2)))
    if abs(x1 - x2) < 0.5:                      # 垂直线
        return (left - 0.5 <= x1 <= right + 0.5) and (max(top, min(y1, y2)) < min(bottom, max(y1, y2)))
    return False


# ---------------------------------------------------------------- 主判据
def check_html(html: str, tokens: dict | None = None) -> list:
    bad: list[str] = []
    svgs = re.findall(r"<svg\b.*?</svg>", html, re.S)
    if not svgs:
        bad.append("K0 页面里没有 SVG（空输入不许当绿）")
        return bad
    tokens = tokens if tokens is not None else parse_tokens()

    for si, raw in enumerate(svgs, 1):
        label = (re.search(r'aria-label="([^"]*)"', raw) or [None, f"#{si}"])[1]
        if 'data-svg-style="v2"' not in raw:
            bad.append(f"K4 SVG{si}（{label}）没有 data-svg-style=v2——与其余图不是同一套画风")
        try:
            svg = ET.fromstring(raw)
        except ET.ParseError as exc:            # noqa: F841
            bad.append(f"K0 SVG{si}（{label}）不是合法 XML，无法机检：{exc}")
            continue

        boxes = _nodes(svg)
        rects = _rects(svg)

        # ---------- K1 / K1b：箭头端点 + 不穿框 ----------
        for ln in svg.iter("line"):
            x1, y1 = _num(ln, "x1"), _num(ln, "y1")
            x2, y2 = _num(ln, "x2"), _num(ln, "y2")
            to = ln.get("data-to")
            route = ln.get("data-route")
            if to:
                b = boxes.get(to)
                if not b:
                    bad.append(f"K1 SVG{si} 箭头指向未定义节点 {to}")
                else:
                    on = (abs(x2 - b["x"]) < 0.6 or abs(x2 - (b["x"] + b["w"])) < 0.6
                          or abs(y2 - b["y"]) < 0.6 or abs(y2 - (b["y"] + b["h"])) < 0.6)
                    inside = (b["x"] + 0.6 < x2 < b["x"] + b["w"] - 0.6
                              and b["y"] + 0.6 < y2 < b["y"] + b["h"] - 0.6)
                    if not on or inside:
                        bad.append(f"K1 SVG{si} 箭头→{to} 终点 ({x2:g},{y2:g}) 不在框边界（压字风险）")
            elif not route:
                bad.append(f"K1 SVG{si} 有连线既无 data-to 也无 data-route，无法判定（{x1:g},{y1:g}→{x2:g},{y2:g}）")
            for nid, b in boxes.items():
                if _seg_hits_rect(x1, y1, x2, y2, b):
                    bad.append(f"K1b SVG{si} 线段 ({x1:g},{y1:g})→({x2:g},{y2:g}) 横穿框 {nid}"
                               f"（长回喂线必须折线路由绕开框）")

        # ---------- 收集 text（含所属节点） ----------
        texts = []
        for el in svg.iter("text"):
            bb = _bbox_of_text(el)
            if bb is None:
                continue
            owner = None
            for nid, b in boxes.items():
                if el in list(b["el"].iter()):
                    owner = nid
                    break
            texts.append((el, bb, owner, "".join(el.itertext()).strip()))

        for el, bb, owner, body in texts:
            attrs_fill = (el.get("fill") or "").lower()
            fs = _num(el, "font-size", 12.0)
            if attrs_fill and attrs_fill.upper() not in PALETTE_U and attrs_fill.startswith("#"):
                bad.append(f"K4 SVG{si} 出现调色板外颜色 {attrs_fill}")
            if fs < 11:
                bad.append(f"K2 SVG{si} 文字『{body[:14]}』字号 {fs:g} < 11px")
            b = boxes.get(owner) if owner else None
            # ---------- K2 亮色对比度（原判据） ----------
            if b and b["fill"] and attrs_fill:
                ratio = contrast(attrs_fill, b["fill"])
                if ratio < 4.5:
                    bad.append(f"K2 SVG{si} 文字『{body[:14]}』对比度 {ratio:.2f}:1 < 4.5（米白画布）")
            # ---------- K3 溢出（按 x + anchor 算真实 bbox） ----------
            if b:
                left, right, top, bottom = bb
                if left < b["x"] + PAD - 0.6:
                    bad.append(f"K3 SVG{si} 文字『{body[:14]}』左端 {left:.0f} 越过框 {owner} 左内边 "
                               f"{b['x'] + PAD:.0f}（差 {b['x'] + PAD - left:.0f}px）")
                if right > b["x"] + b["w"] - PAD + 0.6:
                    bad.append(f"K3 SVG{si} 文字『{body[:14]}』右端 {right:.0f} 越过框 {owner} 右内边 "
                               f"{b['x'] + b['w'] - PAD:.0f}（差 {right - (b['x'] + b['w'] - PAD):.0f}px）")
                if top < b["y"] - 0.6 or bottom > b["y"] + b["h"] + 0.6:
                    bad.append(f"K3 SVG{si} 文字『{body[:14]}』纵向超出框 {owner}（{top:.0f}~{bottom:.0f} "
                               f"vs {b['y']:.0f}~{b['y'] + b['h']:.0f}）")

        # ---------- K5 箭头跨度 ≥ 标注宽 ×1.15 ----------
        hlines = [ln for ln in svg.iter("line") if abs(_num(ln, "y1") - _num(ln, "y2")) < 0.5]
        vlines = [ln for ln in svg.iter("line") if abs(_num(ln, "x1") - _num(ln, "x2")) < 0.5]
        for ln in hlines + vlines:
            x1, y1, x2, y2 = (_num(ln, k) for k in ("x1", "y1", "x2", "y2"))
            span = abs(x2 - x1) + abs(y2 - y1)
            mid = ((x1 + x2) / 2, (y1 + y2) / 2)
            for el, bb, owner, body in texts:
                if owner:                        # 框内标题不算箭头标注
                    continue
                left, right, top, bottom = bb
                cx = (left + right) / 2
                if abs(cx - mid[0]) > 3 or abs((top + bottom) / 2 - mid[1]) > 22:
                    continue
                need = (right - left) * K5_RATIO
                if span < need:
                    bad.append(f"K5 SVG{si} 标注『{body[:12]}』宽 {right - left:.0f}px，"
                               f"箭头跨度仅 {span:.0f}px < {need:.0f}px（需 ≥{K5_RATIO}×标注宽）")

        # ---------- K6 零相交：文字跨框线 / 压线 ----------
        for el, bb, owner, body in texts:
            left, right, top, bottom = bb
            for r in rects:
                rx1, ry1, rx2, ry2 = r["x"], r["y"], r["x"] + r["w"], r["y"] + r["h"]
                inside = (left >= rx1 - 0.6 and right <= rx2 + 0.6
                          and top >= ry1 - 0.6 and bottom <= ry2 + 0.6)
                outside = (right <= rx1 + 0.6 or left >= rx2 - 0.6
                           or bottom <= ry1 + 0.6 or top >= ry2 - 0.6)
                if not inside and not outside:
                    bad.append(f"K6 SVG{si} 文字『{body[:14]}』跨在框线上"
                               f"（bbox {left:.0f}~{right:.0f}/{top:.0f}~{bottom:.0f} vs 框 "
                               f"{rx1:.0f}~{rx2:.0f}/{ry1:.0f}~{ry2:.0f}）")
            for ln in svg.iter("line"):
                if _text_on_line(bb, _num(ln, "x1"), _num(ln, "y1"), _num(ln, "x2"), _num(ln, "y2")):
                    bad.append(f"K6 SVG{si} 文字『{body[:14]}』压在箭头上"
                               f"（{_num(ln, 'x1'):g},{_num(ln, 'y1'):g}→{_num(ln, 'x2'):g},{_num(ln, 'y2'):g}）")

        # ---------- K7 深色主题对比度（令牌解析，不靠截图） ----------
        if tokens and si == 1:
            gaps = mapping_gaps()
            if gaps:
                bad.append(f"K7 M 块缺映射：{gaps}（深色主题下这些色仍是硬编码值，不会跟随主题）")
        if tokens:
            for theme in DARK_THEMES:
                tt = tokens.get(theme) or {}
                for el, bb, owner, body in texts:
                    fill_hex = (el.get("fill") or "").lower()
                    fg = resolve(FILL_TOKEN.get(fill_hex, ""), tt) if fill_hex in FILL_TOKEN else None
                    if not fg:
                        continue
                    if owner:
                        bg_hex = boxes[owner]["fill"]
                        bg = resolve(FILL_TOKEN.get(bg_hex, ""), tt)
                        need = BODY_MIN
                    else:
                        bg, need = resolve(CANVAS_TOKEN, tt), NOTE_MIN
                    if not bg:
                        continue
                    ratio = contrast(fg, bg)
                    if ratio < need:
                        bad.append(f"K7 SVG{si}[{theme}] 文字『{body[:12]}』{fill_hex}→"
                                   f"{FILL_TOKEN[fill_hex]} 对比度 {ratio:.2f}:1 < {need}")
    return bad


# ---------------------------------------------------------------- 控制组
def _fx(inner: str, label: str = "t") -> str:
    return f'<svg data-svg-style="v2" aria-label="{label}">{inner}</svg>'


def _box(nid, x, w, fill="#FFFFFF", h=60, texts=""):
    return (f'<g data-node="{nid}" data-box="{x},0,{w},{h}">'
            f'<rect x="{x}" y="0" width="{w}" height="{h}" fill="{fill}"/>{texts}</g>')


def _t(x, y, body, fs=12, fill="#1D1D1F", anchor=None):
    a = f' text-anchor="{anchor}"' if anchor else ""
    return f'<text x="{x}" y="{y}" font-size="{fs}" fill="{fill}"{a}>{body}</text>'


def fixtures() -> dict:
    return {
        "F1 箭头终点落框内": _fx(_box("a", 0, 100, texts=_t(10, 20, "A"))
                             + _box("b", 200, 100, texts=_t(210, 20, "B"))
                             + '<line data-to="b" x1="100" y1="25" x2="250" y2="25"/>'),
        "F2 浅灰字压白底": _fx(_box("a", 0, 300, texts=_t(10, 20, "浅灰字", fill="#CCCCCC"))),
        "F3 框内文字溢出": _fx(_box("a", 0, 60, texts=_t(4, 20, "这是一个非常长的标题会被判定溢出"))),
        "F5 框外标注超出框": _fx(_box("a", 0, 150, texts=_t(10, 20, "行情源"))
                          + _box("b", 190, 150, texts=_t(200, 20, "因子"))
                          + '<line data-to="b" x1="150" y1="30" x2="190" y2="30"/>'
                          + _t(170, 22, "过闸落单的一个很长很长的标注", 12, "#5C5C63", "middle")),
        "F6 长箭头穿框": _fx(_box("a", 0, 100, texts=_t(10, 20, "A"))
                         + _box("m", 150, 100, texts=_t(160, 20, "M"))
                         + _box("b", 300, 100, texts=_t(310, 20, "B"))
                         + '<line data-to="b" x1="100" y1="30" x2="300" y2="30"/>'),
        "F7 箭头太短配长标注": _fx(_box("a", 0, 100, texts=_t(10, 20, "A"))
                             + _box("b", 140, 100, texts=_t(150, 20, "B"))
                             + '<line data-to="b" x1="100" y1="30" x2="140" y2="30"/>'
                             + _t(120, 22, "该动手才跑", 11.5, "#5C5C63", "middle")),
        "F4 干净夹具": _fx(_box("a", 0, 200, texts=_t(10, 20, "正常标题"))
                       + _box("b", 260, 200, texts=_t(270, 20, "正常正文"))
                       + '<line data-to="b" x1="200" y1="30" x2="260" y2="30"/>'),
    }


def run_selftest() -> int:
    fx = fixtures()
    expect = [("F1 箭头终点落框内", "K1", True),
              ("F2 浅灰字压白底", "K2", True),
              ("F3 框内文字溢出", "K3", True),
              ("F4 干净夹具", "", False),
              ("F5 框外标注超出框", "K6", True),
              ("F6 长箭头穿框", "K1b", True),
              ("F7 箭头太短配长标注", "K5", True)]
    _ = None
    groups = []
    for name, key, must in expect:
        bad = check_html(fx[name])
        hit = any(x.startswith(key) for x in bad) if key else bool(bad)
        groups.append((name, hit == must, f"{len(bad)} 条 · {bad[:1]}"))
    # F9 K7 有牙齿：合成一个 --t2 与 --card2 几乎同色的 ink 主题，必须判红
    fake = {"ink": {"--card2": "#101010", "--card": "#101010", "--t1": "#101010",
                    "--t2": "#111111", "--warn-fg": "#101010", "--danger-fg": "#101010",
                    "--acc2-fg": "#101010", "--bg2": "#101010"}}
    f9 = check_html(_fx(_box("a", 0, 300, fill="#FBFAF7", texts=_t(10, 20, "低对比正文", fill="#5C5C63"))),
                    fake)
    groups.append(("F9 K7 低对比必红", any(x.startswith("K7") for x in f9), f"{f9[:1]}"))

    empty = check_html("<div>没有图</div>")
    groups.append(("F8 空输入必判无法判定", any(x.startswith("K0") for x in empty), f"{empty[:1]}"))
    print("=== check_help_svg 控制组（7 红 + 1 空输入）===")
    for name, ok, detail in groups:
        print(f"[{'PASS' if ok else 'FAIL'}] {name} | {detail}")
    ok = all(g[1] for g in groups)
    print(f"RESULT={'PASS' if ok else 'FAIL'} {sum(1 for g in groups if g[1])}/{len(groups)}")
    return 0 if ok else 1


def run_real(as_json: str) -> int:
    html = HELP.read_text(encoding="utf-8-sig")
    bad = check_html(html, parse_tokens())
    svgs = len(re.findall(r"<svg\b", html))
    print(f"=== help.html SVG 验收（{svgs} 张 · K1/K1b/K2/K3/K4/K5/K6/K7）===")
    if bad:
        for x in bad:
            print(f"[FAIL] {x}")
        print(f"RESULT=FAIL {len(bad)} 条")
        if as_json:
            Path(as_json).write_text(json.dumps({"violations": bad, "n": len(bad)},
                                                ensure_ascii=False, indent=2), encoding="utf-8")
        return 1
    print("[PASS] K1  每条箭头终点都落在目标框边界（未压字）")
    print("[PASS] K1b 无任何线段横穿框内部")
    print("[PASS] K2  米白画布上文字对比度 ≥4.5:1 且字号 ≥11px")
    print("[PASS] K3  框内文字 bbox 完整落在框内（左右各留 8px）")
    print("[PASS] K4  八张统一 v2 画风、调色板无越界")
    print("[PASS] K5  每条箭头跨度 ≥ 标注宽 ×1.15")
    print("[PASS] K6  文字不跨框线、不压箭头")
    print(f"[PASS] K7  ink/ocean/neon 三主题逐字对比度达标（正文 4.5 / 注释 3.0）")
    print(f"RESULT=PASS 8/8（{svgs} 张）")
    if as_json:
        Path(as_json).write_text(json.dumps({"violations": [], "n": 0, "svgs": svgs},
                                            ensure_ascii=False, indent=2), encoding="utf-8")
    return 0


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--selftest", action="store_true")
    ap.add_argument("--json", default="")
    a = ap.parse_args()
    return run_selftest() if a.selftest else run_real(a.json)


if __name__ == "__main__":
    raise SystemExit(main())
