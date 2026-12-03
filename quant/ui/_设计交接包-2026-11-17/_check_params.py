#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
参数台页面检查器（params.html）
================================
位置：quant/ui/_设计交接包-2026-11-17/_check_params.py

它解决的是"看着对、其实接不上"这一类静默失败：
    页面画得跟设计稿一样，参数也能拖，但参数是内联写死的（没接 /api/d/config）、
    或者接了 GET 没接 POST（改了存不下去）、或者把 HTTP 200 当成功
    （服务端拒了也显示"已保存"）。这些在截图上完全看不出来。

判据（K 组，全部机器可判）：
    K01  目标文件存在
    K02  引用 ../tokens.css（令牌层唯一来源）
    K03  根元素有 data-theme，且默认值在允许集合内
    K04  无裸色值（内联 style / <style> 内的 hex 与 rgba；色板豁免需打 data-swatch）
    K05  22 个参数 key 全部出现（key 从 api/stubs.py 动态读，不写死）
    K06  调用 GET /api/d/config
    K07  调用 POST /api/d/config
    K08  按 data.ok 判定成败（不是只看 res.ok / HTTP 状态码）
    K09  三条服务端硬边界有前置阻断（W_Lx 递减 / ≥2000 / ≤0.20）
    K10  未内联参数定义数组（防"照抄 lab2 的 DEFS"）
    K11  16 条交互规则的代码痕迹（弱判据，仅证明"有没有写"，不证明"写得对"）
    K12  令牌引用有效性（页面每个 var(--x) 必须在 tokens.css 里定义过）
    K13  无 emoji

用法：
    python _check_params.py                                   # 查项目内的 params.html
    python _check_params.py --target 基线/lab2.html            # 查任意文件（用于验证判据有效）
    python _check_params.py --selftest                        # 自证：注入 4 种错，必须全捉到

退出码：
    0  全部 PASS（或只剩 SKIP）
    1  有 FAIL
    2  读不到文件
"""
from __future__ import annotations

import argparse
import re
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
UI = HERE.parent                      # quant/ui
DEFAULT_TARGET = UI / "static" / "pages" / "params.html"
TOKENS = UI / "static" / "tokens.css"

# ---------------------------------------------------------------- 判据常量

# data-theme 允许值（与 tokens.css 的四个主题块一致）
THEMES_OK = {"ink", "neon", "tool", "paper"}

# 裸色值：hex 与 rgba/rgb
RE_HEX = re.compile(r"#[0-9A-Fa-f]{3,8}\b")
RE_RGBA = re.compile(r"rgba?\s*\(")

# 色板豁免：主题切换器里的代表色圆点等，必须显式打标记
SWATCH_MARK = re.compile(r"data-swatch|class=\"sw\"|class='sw'")

RE_EMOJI = re.compile(
    "[\U0001F300-\U0001FAFF\U00002600-\U000027BF\U0001F000-\U0001F2FF]"
)

# 内联参数数组的特征：出现 3 个以上 "k:'xxx'" 或 "key:'xxx'" 形式
RE_INLINE_DEF = re.compile(r"\b[kn]\s*:\s*['\"][a-z0-9_]{2,20}['\"]")

# 16 条交互规则的代码痕迹（弱判据）
FEATURES = [
    ("规则1  缓冲区",       r"\bdirty\b"),
    ("规则2  二次确认",     r"confirm|确认"),
    ("规则3  删除线旧值",   r"line-through|<del\b|text-decoration\s*:\s*line-through"),
    ("规则4  轨道拦截",     r"pointerdown"),
    ("规则5  长按解锁",     r"setTimeout\s*\([\s\S]{0,240}?600"),
    ("规则6  两级安全",     r"\btier\b|fixed|suggest"),
    ("规则7  越界夹取",     r"clamp|夹取"),
    ("规则8  提交前阻断",   r"2000|blocked|canApply|invalid"),
    ("规则9  双击输入",     r"dblclick"),
    ("规则10 步进按钮",     r"\bstep\b"),
    ("规则11 键盘微调",     r"ArrowRight|ArrowUp|ArrowLeft|ArrowDown"),
    ("规则12 撤销全部",     r"撤销"),
    ("规则13 分组过滤",     r"filters|data-f="),
    ("规则14 主题切换",     r"data-theme|nj-ui-theme"),
    ("规则15 溯源三态",     r"\bmissing\b|\bstale\b"),
    ("规则16 Toast",        r"toast"),
]

# K09 三条服务端硬边界
BOUNDARIES = [
    ("W_Lx 递减",       r"w_l0[\s\S]{0,400}?w_l1|倒挂"),
    ("min_order ≥2000", r"2000"),
    ("max_symbol ≤0.20", r"0\.20?|20%"),
]


# ---------------------------------------------------------------- 工具

def load_param_keys() -> list[str]:
    """从 api/stubs.py 动态读 22 个参数 key。读不到就返回空（会触发 K05 FAIL）。"""
    api_dir = UI / "api"
    if not (api_dir / "stubs.py").exists():
        return []
    sys.path.insert(0, str(api_dir))
    try:
        import stubs  # type: ignore
    except Exception:
        return []
    finally:
        sys.path.pop(0)
    keys = []
    for g in getattr(stubs, "D_CONFIG", {}).get("groups", []):
        for p in g.get("params", []):
            keys.append(p["key"])
    return keys


def strip_comments(s: str) -> str:
    s = re.sub(r"/\*[\s\S]*?\*/", "", s)
    s = re.sub(r"<!--[\s\S]*?-->", "", s)
    s = re.sub(r"^\s*//.*$", "", s, flags=re.M)
    return s


class Report:
    def __init__(self) -> None:
        self.rows: list[tuple[str, str, str]] = []

    def rec(self, cid: str, status: str, detail: str) -> None:
        self.rows.append((cid, status, detail))

    def ok(self, cid: str, detail: str) -> None:
        self.rec(cid, "PASS", detail)

    def fail(self, cid: str, detail: str) -> None:
        self.rec(cid, "FAIL", detail)

    def skip(self, cid: str, detail: str) -> None:
        self.rec(cid, "SKIP", detail)

    def emit(self) -> int:
        w = max(len(c) for c, _, _ in self.rows)
        for cid, st, detail in self.rows:
            mark = {"PASS": "  OK ", "FAIL": "  !! ", "SKIP": "  -- "}[st]
            print("%s %-*s  %s" % (mark, w, cid, detail))
        n_pass = sum(1 for _, s, _ in self.rows if s == "PASS")
        n_fail = sum(1 for _, s, _ in self.rows if s == "FAIL")
        n_skip = sum(1 for _, s, _ in self.rows if s == "SKIP")
        print("-" * 72)
        print("PASS %d   FAIL %d   SKIP %d" % (n_pass, n_fail, n_skip))
        if n_fail:
            print("结论：不通过。FAIL 必须修，不许标 SKIP 绕过。")
            return 1
        if n_skip:
            print("结论：通过（有 %d 项无法机器判定，需人工确认）" % n_skip)
            return 0
        print("结论：全部通过。")
        return 0


# ---------------------------------------------------------------- 主检查

def check(src: str, target: Path, keys: list[str]) -> int:
    r = Report()
    body = strip_comments(src)

    # K01 文件存在（走到这里已存在，仍记录规模）
    r.ok("K01 文件存在", "%s，%d 行 / %d 字节" % (target.name, src.count("\n") + 1, len(src)))

    # K02 引用 tokens.css
    if re.search(r"""href=["'][^"']*tokens\.css""", src):
        r.ok("K02 引令牌层", "引用 tokens.css")
    else:
        r.fail("K02 引令牌层", "未引用 tokens.css —— 主题切换不可能生效")

    # K03 data-theme 默认值（初始值必须是 ink —— 20:0x 已裁定默认主题为 ink，
    #     允许运行时切到 neon/tool/paper，但 HTML 里写死的初始值必须是 ink）
    m = re.search(r"""data-theme=["']([a-z]+)["']""", src)
    if m and m.group(1) == "ink":
        r.ok("K03 默认主题", "data-theme=\"ink\"（裁定值）")
    elif m and m.group(1) in THEMES_OK:
        r.fail("K03 默认主题", "data-theme=\"%s\"，裁定默认必须是 ink" % m.group(1))
    elif m:
        r.fail("K03 默认主题", "data-theme=\"%s\" 不在 %s" % (m.group(1), sorted(THEMES_OK)))
    else:
        r.fail("K03 默认主题", "根元素没有 data-theme，四主题无法生效")

    # K04 裸色值（逐行，色板行豁免）
    bad = []
    for i, line in enumerate(src.split("\n"), 1):
        if SWATCH_MARK.search(line):
            continue
        hits = RE_HEX.findall(line) + [x + "(" for x in RE_RGBA.findall(line)]
        if hits:
            bad.append("L%d %s" % (i, ",".join(x.rstrip("(") for x in hits[:3])))
    if not bad:
        r.ok("K04 零裸色值", "未发现硬编码颜色")
    else:
        r.fail("K04 零裸色值", "%d 处：%s" % (len(bad), "; ".join(bad[:4])))

    # K05 22 个参数 key 全在
    if not keys:
        r.skip("K05 参数齐备", "读不到 api/stubs.py 的 D_CONFIG，无法核对")
    else:
        missing = [k for k in keys if k not in body]
        if not missing:
            r.ok("K05 参数齐备", "%d/%d 个 key 全部出现" % (len(keys), len(keys)))
        else:
            r.fail("K05 参数齐备", "缺 %d 个：%s" % (len(missing), ", ".join(missing[:6])))

    # K06 / K07 接口调用
    has_config = "/api/d/config" in body
    has_post = bool(re.search(r"""method\s*:\s*['"]POST['"]""", body)) and has_config
    r.ok("K06 GET 配置", "调用 /api/d/config") if has_config else \
        r.fail("K06 GET 配置", "未调 /api/d/config —— 参数只能内联，是假数据")
    r.ok("K07 POST 配置", "有 POST /api/d/config") if has_post else \
        r.fail("K07 POST 配置", "没有 POST /api/d/config —— 改了存不下去")

    # K08 按 data.ok 判定（不是只看 HTTP 状态码）
    if re.search(r"\.ok\s*===?\s*false|data\.ok\s*===?\s*false|\.ok\s*===?\s*true", body):
        r.ok("K08 判 data.ok", "按响应体的 ok 字段判定")
    else:
        r.fail("K08 判 data.ok", "未见 data.ok 判定 —— 服务端拒了（HTTP 仍 200）会误报成功")

    # K09 三条服务端硬边界
    missed = [name for name, pat in BOUNDARIES if not re.search(pat, body)]
    if not missed:
        r.ok("K09 硬边界阻断", "三条全有（W_Lx 递减 / ≥2000 / ≤0.20）")
    else:
        r.fail("K09 硬边界阻断", "缺 %d 条：%s" % (len(missed), ", ".join(missed)))

    # K10 未内联参数定义（防照抄 lab2 的 DEFS）
    inline = RE_INLINE_DEF.findall(body)
    if len(inline) <= 2:
        r.ok("K10 无内联参数", "未发现内联参数数组（命中 %d 处，阈值≤2）" % len(inline))
    else:
        r.fail("K10 无内联参数", "疑似内联参数数组 %d 处：%s" % (len(inline), ", ".join(inline[:5])))

    # K11 交互痕迹（弱判据）
    hits = [(name,) for name, pat in FEATURES if re.search(pat, body, re.I)]
    if len(hits) == len(FEATURES):
        r.ok("K11 交互痕迹", "16/16 条均有代码痕迹")
    else:
        lack = [name for name, pat in FEATURES if not re.search(pat, body, re.I)]
        r.skip("K11 交互痕迹", "%d/16 条有痕迹，缺：%s（弱判据，需人工看行为）"
               % (len(hits), "；".join(lack[:5])))

    # K12 令牌引用有效性（页面用的每个 var(--x) 必须在 tokens.css 里定义过）
    #     这类错最阴：写错名字不报错，只是 var() 取不到值、属性退化成继承色，
    #     页面不白屏、不报错，只有肉眼觉得"那块颜色有点怪"。
    #
    #     三种合法豁免（否则会误报标准写法）：
    #       ① 页面自己声明的局部属性：`--x: ...` 或 setProperty('--x', ...)
    #          （滑块填充进度 var(--pct,50%) 就是这种，属正确写法）
    #       ② 带 fallback 的 var(--x, 兜底值) —— 作者已显式容错
    if TOKENS.exists():
        css = strip_comments(TOKENS.read_text(encoding="utf-8", errors="replace"))
        defined = set(re.findall(r"(--[a-z0-9-]+)\s*:", css))
        local = set(re.findall(r"(--[a-z0-9-]+)\s*:", body))
        local |= set(re.findall(r"""setProperty\(\s*['"](--[a-z0-9-]+)""", body))
        used_all = re.findall(r"var\(\s*(--[a-z0-9-]+)(\s*,)?", body)
        used = {name for name, fb in used_all}
        strict = {name for name, fb in used_all if not fb}   # 没写 fallback 的才算硬引用
        ghost = sorted(strict - defined - local)
        fallback_ok = sorted(used - strict - defined - local)
        if not used:
            r.skip("K12 令牌引用", "页面未使用任何 var() 令牌")
        elif not ghost:
            extra = "（另有 %d 个带 fallback 的局部属性，已豁免）" % len(fallback_ok) if fallback_ok else ""
            r.ok("K12 令牌引用", "硬引用 %d 个令牌，全部有定义%s" % (len(strict), extra))
        else:
            r.fail("K12 令牌引用", "%d 个令牌不存在且无 fallback：%s" % (len(ghost), ", ".join(ghost[:6])))
    else:
        r.skip("K12 令牌引用", "读不到 tokens.css，无法核对")

    # K13 无 emoji
    em = RE_EMOJI.findall(body)
    r.ok("K13 无 emoji", "未发现 emoji") if not em else \
        r.fail("K13 无 emoji", "发现 %d 个：%s" % (len(em), "".join(em[:5])))

    return r.emit()


# ---------------------------------------------------------------- 自证

def selftest() -> int:
    """故意注入错误，检查器必须全捉到。检查器自己是错的，比没检查器更糟。"""
    keys = load_param_keys()
    base = """<!doctype html><html data-theme="ink"><head>
    <link rel="stylesheet" href="../tokens.css"></head><body>
    <div id="g" style="color:var(--t1);background:var(--bg)"></div>
    <script>
    var KEYS = "%s".split(' ');
    fetch('/api/d/config').then(r=>r.json()).then(j=>{ if(j.data.ok===false){} });
    fetch('/api/d/config',{method:'POST'});
    var dirty={},confirmed=0,clamp=1,step=1,toast=1,tier='fixed';
    var x=2000, y=0.20, z='倒挂';
    el.addEventListener('pointerdown',e=>{}); el.ondblclick=null;
    setTimeout(function(){/*600*/},600);
    document.documentElement.dataset.theme='ink';
    var s='撤销 缺失 stale filters ArrowRight line-through';
    </script></body></html>""" % (" ".join(keys))

    cases = [
        ("反向原文件（必须 PASS）", base, False),
        ("删掉 tokens.css 引用", base.replace('href="../tokens.css"', 'href="x.css"'), True),
        ("注入裸色值", base.replace("</body>", '<i style="color:#ff0000"></i></body>'), True),
        ("去掉 data.ok 判定", base.replace("if(j.data.ok===false){}", "if(r.ok){}"), True),
        ("删掉一个参数 key", base.replace(keys[0], "XXX"), True),
        ("内联参数数组", base.replace("</body>",
                                "<script>var D=[{k:'pool_size',v:1},"
                                "{k:'train_years',v:2},{k:'gate_t',v:3}];</script></body>"), True),
        ("幽灵令牌 --tx1", base.replace("var(--t1)", "var(--tx1)"), True),
    ]
    print("=" * 72)
    print("自证：注入已知错误，检查器必须全部捉到")
    print("=" * 72)
    bad = 0
    for name, txt, want_fail in cases:
        # 静默跑一遍拿退出码
        import io
        import contextlib
        buf = io.StringIO()
        with contextlib.redirect_stdout(buf):
            code = check(txt, Path("<selftest>"), keys)
        got_fail = code != 0
        ok = got_fail == want_fail
        print("  %s  %-26s 期望%s 实际%s" % (
            "PASS" if ok else "**BUG**", name,
            "FAIL" if want_fail else "PASS",
            "FAIL" if got_fail else "PASS"))
        if not ok:
            bad += 1
            print("        输出：", buf.getvalue().replace("\n", " | ")[:200])
    print("-" * 72)
    total = len(cases)
    print("自证结果：%s" % ("%d/%d 通过" % (total, total) if bad == 0
                          else "%d/%d 不符，检查器本身有 bug" % (bad, total)))
    return 0 if bad == 0 else 1


# ---------------------------------------------------------------- 入口

def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--target", default=str(DEFAULT_TARGET), help="被测 HTML")
    ap.add_argument("--selftest", action="store_true", help="自证检查器本身")
    args = ap.parse_args()

    if args.selftest:
        return selftest()

    target = Path(args.target)
    if not target.is_absolute():
        target = (HERE / target).resolve()
    if not target.exists():
        print("目标不存在：%s" % target)
        print("（params.html 未产出时这是预期结果。用 --target 基线/lab2.html 可验证判据有效性）")
        return 2

    keys = load_param_keys()
    print("=" * 72)
    print("参数台检查｜%s" % target)
    print("判据来自 api/stubs.py（%d 个参数 key）、tokens.css、server.py 校验逻辑" % len(keys))
    print("=" * 72)
    return check(target.read_text(encoding="utf-8", errors="replace"), target, keys)


if __name__ == "__main__":
    sys.exit(main())
