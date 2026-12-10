"""P27 · 对外页面上的供给数字不许写死在 HTML 里。

为什么有这条（第 内部轮次实测，元规则 35）
--------------------------------------
总览页「策略供给 · 三数同框」块里原本是这么写的：

    <span>已开发 <b style="font-size:20px">2</b> 套</span>
    <span>可交付生产 <b style="font-size:20px">0</b> 套</span>

而同一时刻 `scripts/tu_preflight.py` 从 24 个 package.json 现场算出
`distinct_strategy_type = 3`（ma_cross 14 / breakout 6 / pool_rotation 4）。
**对外卡写 2，真值 3**——这正是 R46「横幅比真源落后一整轮」的同型病：
数字一旦写进 HTML，就再也不跟着真源走了。

判据（三态）
------------
  事实：`/api/loop/quality` 的 tu 段（由 c/packages 现场统计）
  声明：`ui/static/pages/overview.html` 里那块卡片的数字
  对撞：① 三个数字位必须有 id（nf77-pkgs / nf77-sha / nf77-types）；
        ② 该 section 内不许出现 `>数字<` 形式的裸数字（必须由 JS 注入）；
        ③ 每个 id 必须在 JS 里被赋值（否则 id 是装饰品）；
        ④ 接口可达且 tu 段非空；接口 404/500 → RED，服务不通 → BLOCKED。

控制组（--selftest）：干净页 GREEN / 写死数字 RED / id 未接线 RED / 服务不可达 BLOCKED。
"""
from __future__ import annotations

import json
import re
import sys
import tempfile
import urllib.error
import urllib.request
from pathlib import Path

_HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(_HERE.parents[1]))

from scripts.probes._common import BLOCKED, GREEN, RED, emit  # noqa: E402
from scripts._uilive import listening, ui_live  # noqa: E402  （冷启动自起自收）
from contextlib import ExitStack  # noqa: E402

QUANT = _HERE.parents[1]
PAGE = QUANT / "ui" / "static" / "pages" / "overview.html"
BASE = "http://127.0.0.1:8877"
IDS = ("nf77-pkgs", "nf77-sha", "nf77-types")
SECTION_MARK = 'id="nf77-supply-trio"'


def _section(html: str) -> str:
    i = html.find(SECTION_MARK)
    if i < 0:
        return ""
    j = html.find("</section>", i)
    return html[i:j if j > 0 else len(html)]


def evaluate(html: str, api: dict | None, api_err: str) -> dict:
    sec = _section(html)
    problems = []
    if not sec:
        problems.append("页面里找不到 #nf77-supply-trio（卡片被删或改名）")
    missing_ids = [i for i in IDS if ('id="%s"' % i) not in sec]
    if missing_ids:
        problems.append("数字位缺 id：%s" % missing_ids)
    bare = re.findall(r">\s*(\d+)\s*<", sec)
    if bare:
        problems.append("卡片内还有裸数字 %s（必须由接口注入）" % bare)
    unbound = [i for i in IDS if ("'%s'" % i) not in html and ('"%s"' % i) not in html.split("</section>")[-1]]
    if unbound:
        problems.append("id 没在 JS 里被引用：%s（id 是装饰品）" % unbound)
    if api is None:
        problems.append("接口不可用（%s）" % api_err)
    else:
        tu = (api or {}).get("tu") or {}
        if not tu.get("distinct_strategy_type"):
            problems.append("接口 tu 段缺 distinct_strategy_type")
        if tu.get("distinct_strategy_type") == 2:
            # 这条是历史假数的指纹：写死那次正是 2
            problems.append("接口回报 distinct_strategy_type=2，与写死时代的旧值重合，需人工确认")
    return {"problems": problems, "section": sec[:400],
            "tu": (api or {}).get("tu")}


# 内部编号 修：原判据 `if api is None and "Connection" in err` 抓不到 Windows 的真错误串
# `URLError: <urlopen error [WinError 10061] 由于目标计算机积极拒绝，无法连接。>`
# （不含 "Connection"）→ 服务没起时被当 RED 假红。只修「服务没起」这一条分支：
# 按异常类型/错误码识别不可达，判 BLOCKED；HTTP 5xx、ok=false 等仍走 evaluate() 判 RED。
_UNREACHABLE_HINTS = (
    "URLError", "10061", "10060", "10065", "Connection", "refused",
    "积极拒绝", "拒绝", "timed out", "TimeoutError", "getaddrinfo",
    "Name or service not known", "Network is unreachable",
)


def _is_unreachable(err: str) -> bool:
    e = err or ""
    return any(h in e for h in _UNREACHABLE_HINTS)


def _fetch() -> tuple[dict | None, str]:
    try:
        with urllib.request.urlopen(BASE + "/api/loop/quality", timeout=5) as r:
            body = json.loads(r.read().decode("utf-8"))
        if not body.get("ok"):
            return None, "接口返回 ok=false"
        return (body.get("data") or {}), ""
    except urllib.error.HTTPError as exc:
        return None, "HTTP %s" % exc.code
    except Exception as exc:  # noqa: BLE001
        return None, "%s: %s" % (type(exc).__name__, exc)


def main() -> int:
    if "--selftest" in sys.argv:
        ok = True

        def run(name, html, api, want):
            ev = evaluate(html, api, "control")
            got = "RED" if ev["problems"] else "GREEN"
            good = got == want
            print(f"{name:26s} expect={want:6s} actual={got:6s} {ev['problems']}  "
                  f"{'OK' if good else 'FAIL'}")
            return good

        good_html = ('<section id="nf77-supply-trio">'
                     '<b id="nf77-pkgs">…</b><b id="nf77-sha">…</b><b id="nf77-types">…</b>'
                     '</section><script>set("nf77-pkgs",1);set("nf77-sha",1);set("nf77-types",1)</script>')
        ok &= run("G1 干净页", good_html, {"tu": {"distinct_strategy_type": 3}}, "GREEN")
        ok &= run("G2 写死数字", good_html.replace('>…<', '>2<', 1),
                  {"tu": {"distinct_strategy_type": 3}}, "RED")
        ok &= run("G3 id 未接线",
                  '<section id="nf77-supply-trio"><b id="nf77-pkgs">…</b>'
                  '<b id="nf77-sha">…</b><b id="nf77-types">…</b></section>',
                  {"tu": {"distinct_strategy_type": 3}}, "RED")
        ok &= run("G4 服务不可达", good_html, None, "RED")

        # G5/G6：内部编号 补的反例——「服务没起」这条分支必须判 BLOCKED 而不是 RED。
        # G5 用 Windows 真实错误串（不含 "Connection" 字样，旧判据在这里假红）。
        _NAMES = {GREEN: "GREEN", RED: "RED", BLOCKED: "BLOCKED"}

        def run_cls(name, err, want):
            got = BLOCKED if _is_unreachable(err) else RED
            good = got == want
            print(f"{name:26s} expect={_NAMES[want]:6s} actual={_NAMES[got]:6s} "
                  f"{str(err)[:60]}  {'OK' if good else 'FAIL'}")
            return good

        ok &= run_cls("G5 10061 必须 BLOCKED",
                      "URLError: <urlopen error [WinError 10061] 由于目标计算机积极拒绝，"
                      "无法连接。>", BLOCKED)
        ok &= run_cls("G6 HTTP 500 判 RED",
                      "HTTP 500", RED)
        print(f"[selftest] {'PASS' if ok else 'FAIL'}")
        return 0 if ok else 1

    if not PAGE.is_file():
        return emit("P27", BLOCKED, "总览页缺失，无法判定", fact=str(PAGE),
                    expect="ui/static/pages/overview.html 存在", actual="不存在",
                    source=str(PAGE), repro="ls ui/static/pages/overview.html",
                    impact="页面上墙的数字无法溯源则整屏不可信")
    html = PAGE.read_text(encoding="utf-8", errors="replace")

    # 内部编号 COLDSTART-EVIDENCE-RED（2026-12-07 修）：本探针原先要求 8877 已在监听，
    # 而 8877 是开发方会话里手工起的进程 → 关掉服务重跑必 BLOCKED，证据只在
    # 「有人手工起服」那次成立，不符合 00 §2.1「evidence 必须可复现」。
    # 修法：服务不在时自己起一个（复用 scripts/_uilive.ui_live，与 test_param_six /
    # test_pages_rename_counter / check_mining_three_layers 同一实现），跑完只收自己起的。
    # 判据一条不放宽：仍然要求页面值由接口注入；只有「自起也起不来」才 BLOCKED。
    global BASE
    with ExitStack() as stack:
        if not listening(8877):
            base, _own = stack.enter_context(ui_live())
            BASE = base
            print(f"[P27] 8877 不在监听 → 自起 {base}（本探针收尾自动停）")
        api, err = _fetch()
        if api is None and _is_unreachable(err):
            return emit("P27", BLOCKED, "看板服务未起且自起失败，无法判定页面实际取值",
                        fact=err, expect="127.0.0.1:8877 可访问 /api/loop/quality",
                        actual="连不上", source=BASE,
                        repro="python scripts/probes/p27_page_numbers_live.py",
                        impact="服务不在且自起失败=真·前置缺失，按 BLOCKED 处理，不许当绿")
        ev = evaluate(html, api, err)
        if ev["problems"]:
            return emit("P27", RED, "供给三数仍可能写死或未接线",
                        fact="；".join(ev["problems"])[:600],
                        expect="三个数字位有 id、无裸数字、JS 有赋值、接口 tu 段非空",
                        actual="；".join(ev["problems"])[:400],
                        source="ui/static/pages/overview.html + /api/loop/quality",
                        repro="python scripts/probes/p27_page_numbers_live.py",
                        impact="对外供给数字不跟真源则整屏可信度归零",
                        facts={"problems": len(ev["problems"])})
        return emit("P27", GREEN, "供给三数全部由接口注入，页面上没有裸数字",
                    fact="卡片三个数字位 id 齐全、无裸数字、JS 均有赋值；接口 tu=%s"
                         % json.dumps(ev["tu"], ensure_ascii=False)[:200],
                    expect="无写死数字、无未接线 id、接口可取",
                    actual="problems=0", source="ui/static/pages/overview.html",
                    repro="python scripts/probes/p27_page_numbers_live.py",
                    impact="本探针绿=三数同框跟着真源走")


if __name__ == "__main__":
    sys.exit(main())
