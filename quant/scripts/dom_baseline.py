# -*- coding: utf-8 -*-
"""页面结构基线（DOM 锚点回归）——补 L4「没有视觉回归」这个洞。

为什么需要它（2026-12-03 第 53 轮审核报告 L4 自己点出来的）
----------------------------------------------------------
`verify_board.py` 现在对页面只做三件事：能不能 200、字节数、空态词频。
它抓不到「某张卡片悄悄少了一个字段」「某个 pill 不显示了」这类回归——
因为字节数可能只差几十个，词频也不变。

本轮真实踩到两回：
  · 改 risk.html 后截图只剩两张卡，肉眼才看出来（我还误以为页面坏了，
    实际是自己用错了路由 /risk → 404）；
  · 加“有效档位”前，`reject` 五档里三档敞口都是 0%，页面上完全看不出来。

这两件事的共同点：**DOM 里少了一件事，没有任何机器信号。**
所以要建一份 DOM 锚点基线：把每页渲染后的结构特征记下来，
下次跑逐项比对，少一个锚点就判红并点名是哪个。

为什么用 DOM 锚点而不是像素 diff
--------------------------------
· 本机没有 PIL，纯 numpy 解 PNG 不划算；
· 更重要的：这个项目历史上的页面故障全是「内容没出来 / 标签写错」，
  不是「像素位移 3px」。锚点比像素更贴近真实故障。
· 代价：抓不到纯样式错位（间距、颜色）。这一点在报告里写明，不假装覆盖。

基线文件：state/dom_baseline/<page>.json
  { "route": "/d", "page": "risk", "recorded_at": ..., "sha": "<结构指纹>",
    "anchors": ["d-exp", "d-exp-chain", ...], "nodes": 1234 }

用法
----
  python scripts/dom_baseline.py --round 53            # 比对，缺锚点 exit=1
  python scripts/dom_baseline.py --round 53 --accept   # 首次建立/有意变更后更新基线
  python scripts/dom_baseline.py --round 53 --check    # 只验基线存在且七页齐全

退出码：0=一致（或已建立）/ 1=有锚点丢失或结构性变化 / 2=环境错（服务未起等）
"""
from __future__ import annotations

import argparse
import hashlib
import io
import json
import os
import re
import subprocess
import sys
import tempfile
import urllib.request
from datetime import datetime, timedelta, timezone
from pathlib import Path

QUANT = Path(__file__).resolve().parents[1]
BASE = QUANT / "state" / "dom_baseline"
CN = timezone(timedelta(hours=8))

PAGES = [("/", "overview"), ("/a", "mining"), ("/b", "convert"), ("/c", "pitch"),
         ("/d", "risk"), ("/e", "review"), ("/params", "params"),
         ("/admin", "admin"), ("/help", "help"), ("/trace", "trace")]

# 锚点 = 页面上必须存在的稳定 id / 关键文案。少一个就是「这张卡没了」。
# 只收「如果消失就说明功能丢了」的东西，不收会随数据变化的文本。
ANCHORS = {
    "overview": ["ov-asof", "ov-artifact", "ov-worst", "ov-today-count", "ov-snapshot",
                 "ov-mode", "ov-seven", "数据总览", "今日建议", "事件分析", "策略运行情况"],
    "risk": ["d-exp", "d-exp-chain", "敞口档位实测", "为什么是这个数", "有效档位"],
    "mining": ["因子分析", "工具"],
    "review": ["区间起", "区间止", "回全期"],
    "admin": ["flow", "daily-gaps"],
    "trace": ["runSel", "paramQ"],
    "params": ["六段"],
    "convert": [],
    "pitch": [],
    "help": [],
}


def now() -> str:
    return datetime.now(CN).isoformat(timespec="seconds")


def find_edge() -> str:
    cands = [
        r"C:\Program Files (x86)\Microsoft\Edge\Application\msedge.exe",
        r"C:\Program Files\Microsoft\Edge\Application\msedge.exe",
        os.path.expandvars(r"%LOCALAPPDATA%\Microsoft\Edge\Application\msedge.exe"),
        "/usr/bin/microsoft-edge", "/usr/bin/google-chrome",
    ]
    for c in cands:
        if c and Path(c).is_file():
            return c
    raise SystemExit("[ENV] 找不到 Edge/Chrome，无法 dump DOM")


def server_up(port: int) -> bool:
    try:
        with urllib.request.urlopen("http://127.0.0.1:%d/api/meta/health" % port, timeout=3):
            return True
    except Exception:                                # noqa: BLE001
        return False


def dump_dom(edge: str, port: int, route: str) -> str:
    """用 headless Edge 取渲染后的 DOM（不是源码，JS 必须已执行）。

    注意：不要用 `stdout=open(out,'wb')`——句柄不关，Windows 上临时目录删不掉，
    会抛 PermissionError: [WinError 32]（本轮第一版就是这么炸的）。
    直接吃进内存，别落临时文件。
    """
    with tempfile.TemporaryDirectory() as td:
        env = dict(os.environ)
        env.update({"TEMP": td, "TMP": td, "TMPDIR": td})
        p = subprocess.run([edge, "--headless=new", "--disable-gpu", "--no-sandbox",
                            "--disable-dev-shm-usage", "--dump-dom",
                            "--virtual-time-budget=9000",
                            "http://127.0.0.1:%d%s" % (port, route)],
                           capture_output=True, timeout=120, env=env)
        return (p.stdout or b"").decode("utf-8", errors="ignore")


def text_len_of(dom: str, node_id: str) -> int:
    """取某个 id 容器的**渲染后可见文本长度**（去标签、去空白）。

    为什么必须要有这个数（2026-12-03 第 53 轮的真实假绿）：
      控制台新增的 `#daily-gaps` 块，id 在、div 也在，但里面是空的——
      因为本页的 `$()` 收的是 CSS 选择器，代码写了裸 id 拿到 null，渲染直接 return。
      而我的「验证」是在整页 DOM 里搜「历史缺口」这个词：**搜到了**，
      因为搜到的是那段 JS 源码本身。于是空块被判成了通过。
      这正是 G18 那次踩过的坑：判据能认出夹具、却认不出真实产物。

    所以基线不能只记 id 集合，还要记「这个容器里到底有多少字」。
    字数从 N 掉到 0（或掉超过 70%）→ 就是「卡片在、内容没了」。
    """
    m = re.search(r'id="%s"' % re.escape(node_id), dom)
    if not m:
        return -1
    # 从该 id 处往后取一段，按同层 div 粗略截断（够用且不引入 HTML 解析器依赖）
    seg = dom[m.start():m.start() + 4000]
    inner = re.sub(r"(?is)<script.*?</script>", " ", seg)
    txt = re.sub(r"<[^>]+>", " ", inner)
    return len(re.sub(r"\s+", "", txt))


# 这些容器必须「有字」。id 在但内容是空的，比整块消失更难发现——眼睛扫过去像加载中。
TEXT_ANCHORS = {
    "overview": ["ov-seven"],
    "risk": ["d-exp", "d-exp-chain"],
    "admin": ["flow", "daily-gaps"],
    "trace": ["trMeta", "stepsTable", "paramsCard"],
}


# 数据派生的 id：内容是行数据的哈希/时间戳，数据一变 id 就变。
# 为什么必须排掉（2026-12-03 第 53 轮实测）：review 页的 3 条干预行 id 是
# `IV-<12 位哈希>`，我改了一次 issues_53.json 的内容，三条 id 全变 →
# 基线判「review 丢了 3 个 id」。但页面**并没有少东西**：`/api/e/interventions`
# 实测 queue 仍是 3 条（IV-955378ded95c / IV-9da84c30ae3e / IV-86 3aa6fccf22）。
# 拿哈希 id 当结构判据 = 每次改数据都红一次 = 天天红 = 没人看的判据。
# 处理：静态 id 参与 id 集合与 sha；动态 id 只报条数（同「节点数只报不判」的道理）。
DYN_ID = re.compile(r"-(?:[0-9a-f]{8,}|\d{8}T\d{6})$")


def fingerprint(dom: str) -> dict:
    """结构指纹：只保留 id/class/标签骨架，抹掉数据文本与时间戳。

    为什么要抹：页面上的数字（盈亏、落后几天）每天都会变，
    把数字算进指纹会导致「每天都是回归」，久了就没人看了——
    一条天天红的判据等于没有判据。
    """
    body = re.sub(r"(?is)<script.*?</script>", " ", dom)
    body = re.sub(r"(?is)<style.*?</style>", " ", body)
    ids_all = sorted(set(re.findall(r'\bid="([^"]+)"', body)))
    dyn = [i for i in ids_all if DYN_ID.search(i)]
    dyn_set = set(dyn)
    ids = [i for i in ids_all if i not in dyn_set]
    tags = re.findall(r"<([a-zA-Z][a-zA-Z0-9]*)", body)
    node_count = len(tags)
    tag_hist = {}
    for t in tags:
        tag_hist[t.lower()] = tag_hist.get(t.lower(), 0) + 1
    sha = hashlib.sha256(
        json.dumps({"ids": ids, "tags": sorted(tag_hist.items())},
                   ensure_ascii=False).encode("utf-8")).hexdigest()[:16]
    return {"ids": ids, "dyn_ids": dyn, "nodes": node_count, "sha": sha,
            "tag_hist": tag_hist}


def main() -> int:
    ap = argparse.ArgumentParser(description="页面 DOM 锚点基线")
    ap.add_argument("--round", type=int, required=True)
    ap.add_argument("--port", type=int, default=8877)
    ap.add_argument("--accept", action="store_true", help="建立/更新基线")
    ap.add_argument("--check", action="store_true", help="只验基线文件齐不齐")
    a = ap.parse_args()
    BASE.mkdir(parents=True, exist_ok=True)

    if a.check:
        miss = [n for _, n in PAGES if not (BASE / (n + ".json")).is_file()]
        if miss:
            print("[FAIL] 缺基线 {0} 个：{1}".format(len(miss), ", ".join(miss)))
            return 1
        print("[PASS] {0} 页基线齐全".format(len(PAGES)))
        return 0

    if not server_up(a.port):
        print("[ENV] 服务未起（127.0.0.1:{0}），先跑 ui.server".format(a.port))
        return 2
    edge = find_edge()

    rows, problems = [], []
    for route, name in PAGES:
        dom = dump_dom(edge, a.port, route)
        if not dom:
            problems.append("{0}: DOM 为空（页面没渲染出来）".format(name))
            continue
        fp = fingerprint(dom)
        want = ANCHORS.get(name) or []
        missing = [w for w in want if (w not in fp["ids"] and w not in dom)]
        tl = {nid: text_len_of(dom, nid) for nid in (TEXT_ANCHORS.get(name) or [])}
        cur = {"route": route, "page": name, "recorded_at": now(),
               "sha": fp["sha"], "nodes": fp["nodes"],
               "anchors": want, "ids": fp["ids"][:400], "text_lens": tl,
               "dyn_count": len(fp["dyn_ids"]),
               "dyn_sample": fp["dyn_ids"][:6]}
        old = None
        bp = BASE / (name + ".json")
        if bp.is_file():
            try:
                old = json.loads(bp.read_text(encoding="utf-8-sig"))
            except Exception:                        # noqa: BLE001
                old = None

        rec = {"page": name, "route": route, "nodes": fp["nodes"],
               "missing_anchors": missing, "new": old is None}
        if old and not a.accept:
            lost_ids = sorted(set(old.get("ids") or []) - set(fp["ids"]))
            rec["lost_ids"] = lost_ids
            rec["sha_changed"] = old.get("sha") != fp["sha"]
            rec["node_delta"] = fp["nodes"] - int(old.get("nodes") or 0)
            if lost_ids:
                problems.append("{0}: 丢了 {1} 个 id（{2}）".format(
                    name, len(lost_ids), ", ".join(lost_ids[:6])))
            # 节点数只报不判。
            # 为什么：实测 admin 页两次 dump 得到 1663 / 1104 个节点——异步接口谁先回来
            # 是不确定的，节点数天生带噪声。拿它当硬判据会天天红，而天天红的判据
            # 等于没有判据（P22 那条也踩过同一个坑）。真正稳定的是 id 集合与结构 sha。
            if abs(rec["node_delta"]) > max(50, int(0.25 * (old.get("nodes") or 1))):
                rec["node_note"] = ("节点数变化 {0:+d}（仅提示：异步加载时序会导致"
                                    "节点数抖动，不作判据）".format(rec["node_delta"]))
            # 动态 id 条数也只报不判：它随数据变化，判它等于判「今天有没有改过数据」。
            od = int(old.get("dyn_count") or 0)
            if od != len(fp["dyn_ids"]):
                rec["dyn_note"] = ("动态 id 条数 {0}→{1}（仅提示：哈希/时间戳 id 随数据变，"
                                   "不作判据）".format(od, len(fp["dyn_ids"])))
        if missing:
            problems.append("{0}: 缺锚点 {1}".format(name, ", ".join(missing)))

        # 内容判据：容器在但字没了（或掉超过 70%）→ 与「整块消失」同等严重
        rec["text_lens"] = tl
        if old and not a.accept:
            for nid, cur_len in tl.items():
                old_len = (old.get("text_lens") or {}).get(nid)
                if not isinstance(old_len, int) or old_len <= 0:
                    continue
                if cur_len <= 0:
                    problems.append("{0}: #{1} 容器在但内容为空（基线 {2} 字）".format(
                        name, nid, old_len))
                elif cur_len < old_len * 0.3:
                    problems.append("{0}: #{1} 内容缩水 {2}→{3} 字（超过 70%）".format(
                        name, nid, old_len, cur_len))
        if a.accept or old is None:
            bp.write_text(json.dumps(cur, ensure_ascii=False, indent=1) + "\n",
                          encoding="utf-8")
            rec["baseline"] = "written"
        rows.append(rec)

    print("{0:<10}{1:>8}{2:>10}{3:>8}  {4}".format("页面", "节点", "节点变化", "锚点", "说明"))
    for r in rows:
        d = r.get("node_delta")
        print("{0:<10}{1:>8}{2:>10}{3:>8}  {4}".format(
            r["page"], r["nodes"], ("%+d" % d) if isinstance(d, int) else "—",
            "ok" if not r["missing_anchors"] else "缺%d" % len(r["missing_anchors"]),
            r.get("baseline") or ("sha 变化" if r.get("sha_changed") else "一致")))

    doc = {"round": a.round, "at": now(), "accept": a.accept,
           "pages": rows, "problems": problems}
    (QUANT / "state" / "loop" / ("dom_baseline_r%d.json" % a.round)).write_text(
        json.dumps(doc, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")

    if problems:
        print("\n[FAIL] {0} 个结构问题：".format(len(problems)))
        for p in problems:
            print("  -", p)
        return 1
    print("\n[PASS] {0} 页结构与基线一致，无锚点丢失".format(len(rows)))
    return 0


if __name__ == "__main__":
    try:
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    except Exception:                                # noqa: BLE001
        pass
    sys.exit(main())
