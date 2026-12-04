#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""把十屏离线站打成一个可拷走的单 HTML 文件。

设计取舍（为什么不用"单文档 + 十个 section"）：
  - 十页各有自己的 <style> 和内联脚本，大量全局选择器（.p / .tag / .field-msg
    等）在单文档里会互相命中，必须改写选择器或给 document 做代理，风险高。
  - 用 iframe srcdoc：每页是独立文档，CSS/JS/ID 天然隔离，页面脚本一行不改。
  - 快照只在父文档放一份，子 iframe 通过 window.parent.__NJ_SNAP__ 读取
    （file:// 下 srcdoc 继承父 origin，已实测 PARENT-OK-42），总大小约 2.5MB
    而不是 10×897KB。

用法：
    python offline-board/tools/bundle.py
输出：
    offline-board/纳佳看板-单文件版.html
"""
from __future__ import annotations

import base64
import re
from pathlib import Path

HERE = Path(__file__).resolve().parent.parent          # offline-board/
ASSETS = HERE / "assets"

OUT = HERE / "纳佳看板-单文件版.html"

PAGES = [
    ("index", "总览"),
    ("mining", "因子挖掘"),
    ("convert", "通达信转换"),
    ("pitch", "盘感转策略"),
    ("risk", "风控网关"),
    ("review", "绩效复盘"),
    ("params", "参数台"),
    ("admin", "控制台"),
    ("trace", "运行追踪"),
    ("help", "说明"),
]
PAGE_KEYS = {name: ("a" if name == "mining" else
                    "b" if name == "convert" else
                    "c" if name == "pitch" else
                    "d" if name == "risk" else
                    "e" if name == "review" else name)
             for name, _ in PAGES}
PAGE_KEYS["index"] = ""

# 页面 href（build.py 已相对化）→ bundle 页名
HREF_MAP = {name + ".html": name for name, _ in PAGES}

# nav_common.js 的 currentKey() 在离线多页版里从文件名反推；srcdoc 下
# location.pathname 是父文件路径，必须换成 bundle 自己注入的页名。
CURRENT_KEY_RE = re.compile(
    r"  function currentKey\(\) \{.*?\n  \}\n",
    re.S,
)
CURRENT_KEY_NEW = """  function currentKey() {
    // BUNDLE: srcdoc iframe 的 pathname 是父文件路径，改由注入的页名决定
    var M = {"index": "", "mining": "a", "convert": "b", "pitch": "c", "risk": "d", "review": "e", "params": "params", "admin": "admin", "trace": "trace", "help": "help"};
    var p = window.__NJ_PAGE__ || 'index';
    return Object.prototype.hasOwnProperty.call(M, p) ? M[p] : '';
  }
"""

# offline-theme.js 原本用 pathname 判断参数台；srcdoc 下同样失效
PARAMS_TEST_OLD = "/(^|\\/)params\\.html?$/.test(String(location.pathname || ''))"
PARAMS_TEST_NEW = "window.__NJ_PAGE__ === 'params'"


def js_safe(src: str) -> str:
    """内联 <script> 时避免内容里的 </script> 提前闭合标签。"""
    return re.sub(r"</script", "<\\/script", src, flags=re.I)


def css_safe(src: str) -> str:
    return re.sub(r"</style", "<\\/style", src, flags=re.I)


def inline_page(name: str, label: str) -> str:
    src = (HERE / f"{name}.html").read_text(encoding="utf-8")

    # 1) 外部 CSS → 内联
    def sub_css(m: re.Match) -> str:
        fname = m.group(1)
        body = (ASSETS / fname).read_text(encoding="utf-8")
        return "<style>/* " + fname + " · 单文件内联 */\n" + css_safe(body) + "\n</style>"

    src = re.sub(r'<link\s+rel="stylesheet"\s+href="assets/([\w.-]+\.css)">', sub_css, src)

    # 2) 外部 JS → 内联；快照改从父文档取（只存一份）
    def sub_js(m: re.Match) -> str:
        fname = m.group(1)
        if fname == "snapshot.js":
            return ("<script>/* 快照复用父文档那一份 */"
                    "window.__NJ_SNAP__=window.parent.__NJ_SNAP__;"
                    "window.__NJ_SNAP_AT__=window.parent.__NJ_SNAP_AT__;</script>")
        body = (ASSETS / fname).read_text(encoding="utf-8")
        if fname == "nav_common.js":
            body, n = CURRENT_KEY_RE.subn(CURRENT_KEY_NEW, body)
            if n != 1:
                raise SystemExit(f"FAIL: {name} nav_common.js currentKey 替换 {n} 次（应为 1）")
        if fname == "offline-theme.js":
            if PARAMS_TEST_OLD not in body:
                raise SystemExit(f"FAIL: offline-theme.js 参数台判据未找到，build.py 可能已升级")
            body = body.replace(PARAMS_TEST_OLD, PARAMS_TEST_NEW)
        return "<script>/* " + fname + " */\n" + js_safe(body) + "\n</script>"

    src = re.sub(r'<script\s+src="assets/([\w.-]+\.js)"(?:\s+defer)?\s*></script>', sub_js, src)

    if "assets/" in src and "assets/snapshot" not in src:
        leftover = re.findall(r'["\'](assets/[^"\']+)', src)
        if leftover:
            raise SystemExit(f"FAIL: {name}.html 仍有外部资源引用 {leftover[:3]}")

    # 3) 注入页名（必须早于任何脚本）——放在 <head> 开头
    tag = f'<script>window.__NJ_PAGE__={name!r};window.__NJ_PAGE_LABEL__={label!r};</script>'.replace("'", '"')
    src = re.sub(r"<head([^>]*)>", lambda m: "<head" + m.group(1) + ">" + tag, src, count=1)
    if "__NJ_PAGE__" not in src:
        src = tag + src  # 极简页面没有 <head>

    # 4) 尾部：导航改为切 iframe + 主题跨 iframe 同步
    tail = """<script>
(function(){
  var MAP = %s;
  function go(a){
    if(!a) return;
    var h = a.getAttribute('href') || '';
    var f = h.split(/[?#]/)[0].replace(/^\\//,'');
    if (Object.prototype.hasOwnProperty.call(MAP, f)) {
      a.addEventListener('click', function(e){ e.preventDefault(); window.parent.__NJ_GO__(MAP[f]); });
    } else if (h.charAt(0) === '/' && h.indexOf('/api/') !== 0) {
      // 单文件里没有磁盘绝对路径；拦住它，别把 iframe 导航到 file:///xxx
      a.addEventListener('click', function(e){ e.preventDefault(); });
    }
  }
  function wire(){
    Array.prototype.forEach.call(document.querySelectorAll('a[href]'), go);
  }
  if (document.readyState === 'loading') document.addEventListener('DOMContentLoaded', wire);
  else wire();

  // 一个 iframe 换肤后，其余 iframe 跟着变（srcdoc 同源，storage 事件可达）
  window.addEventListener('storage', function(e){
    if (e.key !== 'nj-ui-theme' || !e.newValue) return;
    document.documentElement.setAttribute('data-theme', e.newValue);
    var box = document.getElementById('ov-theme');
    if (box) Array.prototype.forEach.call(box.querySelectorAll('button'), function(b){
      b.setAttribute('aria-pressed', String(b.getAttribute('data-t') === e.newValue));
    });
  });
})();
</script>""" % (
        "{" + ",".join('"%s":"%s"' % (k, v) for k, v in HREF_MAP.items()) + "}"
    )
    idx = src.lower().rfind("</body>")
    if idx < 0:
        raise SystemExit(f"FAIL: {name}.html 没有 </body>")
    src = src[:idx] + tail + src[idx:]
    return src


def bundle() -> str:
    snap = (ASSETS / "snapshot.js").read_text(encoding="utf-8")
    if "window.__NJ_SNAP__" not in snap:
        raise SystemExit("FAIL: snapshot.js 里没有 window.__NJ_SNAP__")

    tmpl = []
    for name, label in PAGES:
        html = inline_page(name, label)
        b64 = base64.b64encode(html.encode("utf-8")).decode("ascii")
        tmpl.append(
            '<script type="text/plain" id="tpl-%s" data-label="%s">%s</script>' % (name, label, b64)
        )

    tabs = "".join(
        '<button type="button" data-go="%s" title="%s">%s</button>' % (name, label, label)
        for name, label in PAGES
    )

    doc = """<!doctype html>
<html lang="zh-CN">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<title>纳佳量化工作台 · 单文件离线版</title>
<style>
  html,body{margin:0;height:100%%;background:#0E1210;color:#E8EBE6;
            font:13px/1.5 system-ui,"Microsoft YaHei",sans-serif;overflow:hidden}
  #njbar{position:fixed;inset:0 0 auto 0;height:34px;z-index:99;display:flex;
         align-items:center;gap:2px;padding:0 8px;box-sizing:border-box;
         background:#151A17;border-bottom:1px solid #2A332D}
  #njbar .brand{font-weight:700;letter-spacing:.02em;margin-right:8px;
                white-space:nowrap;color:#C9F16A}
  #njbar .brand small{color:#8B968E;font-weight:400;margin-left:6px}
  #njbar button{border:1px solid transparent;background:transparent;color:#AAB5AD;
                border-radius:5px;padding:3px 8px;cursor:pointer;font-size:12px;
                white-space:nowrap}
  #njbar button:hover{color:#fff;background:#202822}
  #njbar button[aria-current="page"]{color:#0E1210;background:#C9F16A;font-weight:700}
  #njstage{position:fixed;inset:34px 0 0 0}
  #njstage iframe{width:100%%;height:100%%;border:0;display:none;background:#0A0C0B}
  #njstage iframe.on{display:block}
</style>
</head>
<body>
<div id="njbar"><span class="brand">纳佳量化<small>单文件离线版 · 十屏</small></span>%s</div>
<div id="njstage"></div>
<script>
/* ===== 唯一一份数据快照（43 个接口） ===== */
%s
</script>
%s
<script>
(function(){
  'use strict';
  var stage = document.getElementById('njstage');
  var tpls = {}, frames = {};
  Array.prototype.forEach.call(document.querySelectorAll('[id^="tpl-"]'), function(s){
    tpls[s.id.slice(4)] = {b64: s.textContent.trim(), label: s.getAttribute('data-label')};
  });
  function decode(b64){
    var bin = atob(b64), out = new Uint8Array(bin.length);
    for (var i = 0; i < bin.length; i++) out[i] = bin.charCodeAt(i);
    return new TextDecoder('utf-8').decode(out);
  }
  window.__NJ_GO__ = function(key){
    if (!tpls[key]) return;
    var fr = frames[key];
    if (!fr) {
      fr = document.createElement('iframe');
      fr.setAttribute('title', tpls[key].label);
      fr.dataset.key = key;
      fr.srcdoc = decode(tpls[key].b64);
      stage.appendChild(fr);
      frames[key] = fr;
    }
    Object.keys(frames).forEach(function(k){ frames[k].classList.toggle('on', k === key); });
    Array.prototype.forEach.call(document.querySelectorAll('#njbar button'), function(b){
      if (b.getAttribute('data-go') === key) b.setAttribute('aria-current','page');
      else b.removeAttribute('aria-current');
    });
    document.title = tpls[key].label + ' · 纳佳量化（单文件离线版）';
    if (location.hash !== '#/' + key) {
      try { history.pushState(null, '', '#/' + key); } catch(e){ location.hash = '#/' + key; }
    }
  };
  Array.prototype.forEach.call(document.querySelectorAll('#njbar button'), function(b){
    b.addEventListener('click', function(){ window.__NJ_GO__(b.getAttribute('data-go')); });
  });
  window.addEventListener('popstate', function(){
    var k = String(location.hash || '').replace(/^#\\//,'');
    window.__NJ_GO__(tpls[k] ? k : 'index');
  });
  var first = String(location.hash || '').replace(/^#\\//,'');
  window.__NJ_GO__(tpls[first] ? first : 'index');
  window.__NJ_BUNDLE__ = {pages: Object.keys(tpls), loaded: function(){ return Object.keys(frames); }};
})();
</script>
</body>
</html>
""" % (tabs, js_safe(snap), "\n".join(tmpl))

    OUT.write_text(doc, encoding="utf-8")
    return doc


if __name__ == "__main__":
    doc = bundle()
    print("生成:", OUT)
    print("大小: %.2f MB" % (len(doc.encode("utf-8")) / 1024 / 1024))
    print("页内模板:", len(re.findall(r'id="tpl-', doc)))
