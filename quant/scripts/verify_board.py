# -*- coding: utf-8 -*-
"""看板验收 · 机器可判部分（供审核 Agent 在 L7 层调用）

为什么要有这个脚本
------------------
R1-13 曾被宣布「闭环」5 次，每次复核都判「只对一半」——病根是自己干活自己验收。
老板 2026-11-25 裁定：验收由审核 Agent 做（与开发方不是同一个），
且看板要按六维度评分卡打分（美学 / 布局 / 易用 / 信息清晰度 / 简单易学 / 参数说明）。

但「好不好看」机器判不了，「能不能用」机器能判。本脚本负责后者，输出客观数据 +
截图，交给审核 Agent 打分。**它自己不打分**，只提供证据。

覆盖：
  1. 页面可达性      9 个页面 HTTP 200
  2. 接口真数据率    25 个 GET 接口 source=real 占比（stub 点名）
  3. 契约完整性      前端调用 vs 后端 ROUTES 的差集（必须为 0）
  4. POST 键对账     ROUTES 的 presenter_key 是否真在 POST_ADAPTERS 里
  5. 插件三方对账    server.py PAGES / dsh client.js PAGES / nav_common.js NAV
  5b 运行时前置      status 探不通 → 三页账判「未执行」（R28-14：清单相等≠页面可用）
  6. 探活自检        调 node _selftest_probe.js，验「端口被占」时判否
  7. 动作可用性      13 个动作在 state/jobs 里的最近一次状态
  7b 动作真接线      跑 accept.endpoints_selftest（R28-17：作业写 success ≠ 端点真接了）
  7c 动作失败登记    HR-62：失败动作必带 reason_class=business|code，code 类判红，首段固定登记
  8. 空态统计        每页出现「今日无数据 / 待接入 / 未生成」次数
  9. 截图            Edge --headless=new，1440 宽，存 state/board_shots/<轮次>/

⚠ 截图方案说明（踩过的坑，别再试别的）：
  · 浏览器 MCP 截图在本机恒报「超 10 MiB」，全屏与 clip 都失败
  · Chrome `--headless` 报 ICU data 错误直接崩
  · 只有 **Edge `--headless=new`** 可用

用法
----
    .venv\\Scripts\\python.exe scripts/verify_board.py --round 15
    .venv\\Scripts\\python.exe scripts/verify_board.py --round 15 --port 8891

退出码
    0 = 无硬失败（可进入人工/视觉评分）
    1 = 有硬失败（页面不通 / 契约缺口 / 接口桩数据 / 键错位 / 插件漏页 / 动作接线自检红），看板视为不通过
    「未执行」项（运行时探不通、自检 0 条用例）不计通过，但也不改退出码：
    它们单列在 `not_executed` 里并打到屏幕末尾，避免「进程没起来」被当成「页面坏了」。
"""
from __future__ import annotations

import argparse
import ast
import json
import os
import re
import shutil
import socket
import subprocess
import sys
import time
import urllib.error
import urllib.request
from datetime import datetime
from pathlib import Path

QUANT = Path(__file__).resolve().parent.parent
UI = QUANT / "ui"
PAGES = [("/", "overview"), ("/a", "mining"), ("/b", "convert"), ("/c", "pitch"),
         ("/d", "risk"), ("/e", "review"), ("/params", "params"),
         ("/admin", "admin"), ("/help", "help"),
         # r49 补入（PT 运行追踪 / HR-44）：server.py / client.js / nav_common.js
         # 三份清单早在 2026-11-30 就有 /trace，唯独这张截图清单漏了它 ——
         # 于是这页建起来后一次都没被截图、没进空态词频、没进六维评分。
         # 「三方对账」比的全是源码清单，产出证据的第四份没人比。
         ("/trace", "trace")]

GETS = ["/api/meta/enums", "/api/meta/health", "/api/provenance", "/api/overview",
        "/api/overview/analysis", "/api/ask", "/api/a/tasks", "/api/a/form", "/api/a/round",
        "/api/b/report", "/api/c/types", "/api/c/template", "/api/c/preview",
        "/api/d/config", "/api/d/orders", "/api/d/conflicts", "/api/e/report",
        "/api/e/interventions", "/api/admin/inspect", "/api/admin/pipeline",
        "/api/admin/params", "/api/runs", "/api/params/tiers", "/api/params/audit",
        "/api/params/cutover",
        # r49：运行追踪数据面（HR-44）。清单页无参数必 200；详情页带 run_id。
        "/api/trace/runs", "/api/trace"]

ACTIONS = ["a/task", "a/run", "a/stop", "a/finalize", "b/parse", "b/translate",
           "b/verify", "b/package", "c/mode", "c/answer", "c/draft", "c/finalize",
           "d/liquidate"]

EDGE_CANDIDATES = [
    r"C:\Program Files (x86)\Microsoft\Edge\Application\msedge.exe",
    r"C:\Program Files\Microsoft\Edge\Application\msedge.exe",
]

EMPTY_WORDS = ["今日无数据", "待接入", "未生成", "暂无", "没有数据"]


# ---------------------------------------------------------------- 基础
def free_port(start=8890):
    for p in range(start, start + 40):
        with socket.socket() as s:
            if s.connect_ex(("127.0.0.1", p)) != 0:
                return p
    return start


def wait_up(port, timeout=25):
    t0 = time.time()
    while time.time() - t0 < timeout:
        with socket.socket() as s:
            if s.connect_ex(("127.0.0.1", port)) == 0:
                return True
        time.sleep(0.4)
    return False


def http(port, path, timeout=30):
    url = "http://127.0.0.1:%d%s" % (port, path)
    try:
        with urllib.request.urlopen(url, timeout=timeout) as r:
            return r.status, r.read(), None
    except urllib.error.HTTPError as e:
        return e.code, e.read(), "HTTP %d" % e.code
    except Exception as e:  # noqa: BLE001
        return -1, b"", repr(e)[:120]


# ---------------------------------------------------------------- 契约
def contract_gap():
    """前端调用的 /api 路径 vs 后端 ROUTES 注册。返回 (缺口, 注册数, 前端数)。"""
    src = (UI / "server.py").read_text(encoding="utf-8")
    routes = set(re.findall(r'"(/api/[^"]+)"\s*:\s*\{', src))
    files = list((UI / "static" / "pages").glob("*.html")) + [
        UI / "static" / "nav_common.js", UI / "static" / "ask_widget.js"]
    pat = re.compile(r"['\"`](/api/[A-Za-z0-9_\-/]*)['\"`?]")
    used = set()
    for f in files:
        if f.exists():
            used |= {m.group(1).rstrip("/") for m in pat.finditer(f.read_text(encoding="utf-8", errors="replace"))}
    return sorted(used - routes), len(routes), len(used)


# ---------------------------------------------------------------- 用 AST 读真源
def server_contract():
    """用 ast 解析 server.py 的三张表，而不是正则捞字符串。

    为什么必须 ast：
      这三处都是**字面量结构**（dict / 嵌套 dict / tuple），正则一遇到
      跨行写法（比如
          "/api/d/config": {
              "GET": (...),
              "POST": (...)},
      ）就会漏。而"漏了"看起来和"没问题"一模一样 —— 又是一种静默通过。
      ast 拿到的是 Python 真正理解的那棵树，跨行、注释、尾逗号都不影响。
    """
    tree = ast.parse((UI / "server.py").read_text(encoding="utf-8"))

    def find_assign(name):
        for node in tree.body:
            if isinstance(node, ast.AnnAssign) and isinstance(node.target, ast.Name) \
                    and node.target.id == name:
                return node.value
            if isinstance(node, ast.Assign):
                for t in node.targets:
                    if isinstance(t, ast.Name) and t.id == name:
                        return node.value
        return None

    # PAGES: {"/": "pages/overview.html", ...}
    pages = set()
    node = find_assign("PAGES")
    if isinstance(node, ast.Dict):
        for k in node.keys:
            if isinstance(k, ast.Constant) and isinstance(k.value, str):
                pages.add(k.value)

    # POST_ADAPTERS: {"d/preview": func, ...}
    post_keys = set()
    node = find_assign("POST_ADAPTERS")
    if isinstance(node, ast.Dict):
        for k in node.keys:
            if isinstance(k, ast.Constant) and isinstance(k.value, str):
                post_keys.add(k.value)

    # ROUTES: {"/api/x": {"POST": ("presenter_key", func)}, ...}
    post_pairs = []   # [(path, presenter_key)]
    node = find_assign("ROUTES")
    if isinstance(node, ast.Dict):
        for k, v in zip(node.keys, node.values):
            if not (isinstance(k, ast.Constant) and isinstance(k.value, str)):
                continue
            if not isinstance(v, ast.Dict):
                continue
            for mk, mv in zip(v.keys, v.values):
                if not (isinstance(mk, ast.Constant) and mk.value == "POST"):
                    continue
                if isinstance(mv, ast.Tuple) and mv.elts:
                    e0 = mv.elts[0]
                    if isinstance(e0, ast.Constant) and isinstance(e0.value, str):
                        post_pairs.append((k.value, e0.value))
    return pages, post_keys, post_pairs


def post_adapter_gap():
    """ROUTES 的 presenter_key 是否真在 POST_ADAPTERS 里。返回 (错位列表, 键数, POST 数)。

    为什么这是硬缺陷：
      处理函数里的 `padapter = POST_ADAPTERS.get(key)` 用的就是这个 key。
      键写错 → 查不到 → 退回 stubs → 界面回一个漂亮的成功 JSON，实际什么也没做。
      R1-13 里 `admin/params_apply` 就是这么错的：明明有真适配器（apply_preset），
      却被当成「未接线」，参数台那个按钮点了不落盘。这种错不会抛异常，
      只会让人以为改成功了 —— 所以必须机器对账。
    """
    _, post_keys, post_pairs = server_contract()
    gaps = []
    for path, key in sorted(post_pairs):
        # stubs.post_* 是"明确尚未实现"，不算键错位（那是另一条线的问题）
        if key.startswith("stubs."):
            continue
        if key not in post_keys:
            gaps.append({"path": path, "presenter_key": key})
    return gaps, len(post_keys), len(post_pairs)


def plugin_pages():
    """三方页面对账：server.py PAGES / dsh client.js PAGES / nav_common.js NAV。

    为什么要机器判：
      dsh 的 client.js 曾只列 8 个页面、漏了 /admin（控制台）。症状不是报错 ——
      看板自己 9 页全 200，但从 dsh 浮层进来永远看不到控制台，
      第一次验收时我据此得出过「看板没有控制台」的错误结论。
      三份清单各自演进、没人对账，就必然重演。

    返回 (srv, client, nav, errors)。errors 非空即视为硬失败 ——
    解析失败和"清单真的少了"必须分开报，否则又变成静默通过。
    """
    errors = []
    srv, _, _ = server_contract()
    if not srv:
        errors.append("server.py PAGES 解析为空（结构变了？）")

    cli_path = QUANT / "dsh-plugin" / "njquant-board" / "lib" / "client.js"
    cli = set()
    if not cli_path.exists():
        errors.append("dsh 插件 client.js 不存在：%s" % cli_path)
    else:
        txt = cli_path.read_text(encoding="utf-8", errors="replace")
        m = re.search(r"const PAGES\s*=\s*\[(.*?)\n\s*\]", txt, re.S)
        if not m:
            errors.append("client.js 的 PAGES 数组解析失败（结构变了？）")
        else:
            cli = {x for x in re.findall(r"\{\s*key:\s*'([^']+)'", m.group(1))}
            if not cli:
                errors.append("client.js PAGES 解析出 0 项")

    nav_path = UI / "static" / "nav_common.js"
    nav = set()
    if not nav_path.exists():
        errors.append("nav_common.js 不存在：%s" % nav_path)
    else:
        txt = nav_path.read_text(encoding="utf-8", errors="replace")
        m = re.search(r"var NAV\s*=\s*\[(.*?)\n\s*\];", txt, re.S)
        if not m:
            errors.append("nav_common.js 的 NAV 数组解析失败（结构变了？）")
        else:
            nav = {x for x in re.findall(r"href:\s*'([^']+)'", m.group(1))}
            if not nav:
                errors.append("nav_common.js NAV 解析出 0 项")

    return srv, cli, nav, errors


def shot_coverage(srv_pages, shot_routes):
    """第四方对账：截图清单是否覆盖服务端页面。返回 (verdict, missing)。

    srv_pages / shot_routes 都可传 list 或 set。
    提成函数是为了能在夹具上验红验绿 —— 内联在 main() 里的判据永远测不了，
    G18 当年就栽在这（硬编码目录 → 「控制组全绿、真文件恒红」）。
    """
    miss = sorted(set(map(str, srv_pages)) - set(map(str, shot_routes)))
    return ("PASS" if not miss else "FAIL"), miss


# ------------------------------------------------ 插件三页账的运行时前置（R28-14）
DSH_STATUS = "http://127.0.0.1:62309/api/njquant/status"


def dsh_runtime():
    """dsh 浮层运行时是否活着。返回 (reachable, detail)。

    为什么三页账必须有运行时前置：
      2026-11-28 01:13 实测，三份静态清单逐字相等（9/9/9 全绿），而同一分钟
      verify_dsh_runtime.py 的 D status / E skills / F 心跳三项全红（10061 连接被拒）。
      清单相等只能证明「源码里写了这一页」，进程没起来时从浮层根本进不去。
      把「文件相等」当「页面可用」，就是拿没比过冒充比过了。
    探不通时不判红（不是看板源码的缺陷），但也**绝不记绿**——上层必须判「未执行」。
    """
    try:
        with urllib.request.urlopen(DSH_STATUS, timeout=3) as r:
            raw = r.read().decode("utf-8", "replace")
        doc = json.loads(raw)
    except Exception as e:                                   # noqa: BLE001
        return False, "status 探不通（%r）" % (e,)
    need = ("service", "foreign", "reason", "hint")
    got = sum(1 for k in need if k in doc)
    return True, "status 200，契约字段 %d/4" % got


# ------------------------------------------------ 动作真接线（R28-17）
def actions_wiring():
    """直接跑 accept.endpoints_selftest，返回 (ok|None, detail)。

    为什么不能只看 job_status()：它读的是 state/jobs 里作业自己写的 status，
    作业可以写着 success，而端点其实走内存状态机编造成功——这正是这组自检防的失效。
    以自检为准的意思是：自检红就红，0 条用例判「未执行」也不许算绿
    （与 _selftest_all 的 0/0 规则同口径）。
    """
    try:
        if str(QUANT) not in sys.path:
            sys.path.insert(0, str(QUANT))
        import accept.endpoints_selftest as m
        res = m._selftest()
    except Exception as e:                                   # noqa: BLE001
        return None, "自检无法运行：%r" % (e,)
    n_all = len(res)
    n_pass = sum(1 for r in res if r[1])
    if n_all <= 0:
        return None, "0 条用例 → 未执行"
    bad = [r[0] for r in res if not r[1]][:4]
    return n_pass == n_all, "%d/%d%s" % (n_pass, n_all, "" if n_pass == n_all else " 红：%s" % bad)


def probe_selftest():
    """跑 node 侧身份探活自检。返回 (passed, detail)。

    为什么放在看板验收里跑：
      8877 的探活判据属于"dsh 与看板怎么连"的一部分。它写错时的表现是
      「dsh 以为看板已就绪、永不启动自己的服务，iframe 里跑着别人的页面，
      而状态灯是绿的」—— 全靠关掉/占住端口才能显形，光看代码看不出来。
      所以必须真起假服务去验（见 _selftest_probe.js 的五个用例）。
    """
    node = shutil.which("node")
    if not node:
        return None, "node 不在 PATH，无法运行探活自检（未判定，不等于通过）"
    script = QUANT / "dsh-plugin" / "njquant-board" / "_selftest_probe.js"
    if not script.exists():
        return False, "自检脚本不存在：%s" % script
    try:
        # 显式带上 NJQUANT_SELFTEST=1：host.js 一被 require 就会往 dsh 的启动日志写一行，
        # 不打这个标记的话，自检产生的行和真 dsh 宿主产生的行在日志里长得一模一样，
        # 后续审核方就看不出「这条时间很新的日志到底是谁写的」。
        env = dict(os.environ)
        env["NJQUANT_SELFTEST"] = "1"
        r = subprocess.run([node, str(script)], capture_output=True, timeout=180,
                           cwd=str(script.parent), env=env)
    except Exception as e:  # noqa: BLE001
        return False, "自检脚本执行异常：%r" % e
    out = (r.stdout or b"").decode("utf-8", "replace")
    tail = [ln for ln in out.strip().splitlines() if ln.strip()][-3:]
    return r.returncode == 0, "  ".join(tail)[:400]



# ---------------------------------------------------------------- 截图
def find_edge():
    for p in EDGE_CANDIDATES:
        if Path(p).exists():
            return p
    return None


def shot(edge, port, route, out, width=1440, height=2400):
    if out.exists():
        out.unlink()
    cmd = [edge, "--headless=new", "--disable-gpu", "--hide-scrollbars", "--no-sandbox",
           "--disable-dev-shm-usage", "--screenshot=%s" % out,
           "--window-size=%d,%d" % (width, height),
           "--virtual-time-budget=9000", "http://127.0.0.1:%d%s" % (port, route)]
    try:
        subprocess.run(cmd, capture_output=True, timeout=90)
    except Exception:
        return False
    for _ in range(20):
        if out.exists() and out.stat().st_size > 1000:
            return True
        time.sleep(0.4)
    return False


# ---------------------------------------------------------------- 作业状态
def _scan_jobs(jobs_dir=None) -> list[dict]:
    """读一次 state/jobs，返回全部作业 doc（带 _stem / _mtime 便于排序）。

    R47（2026-12-01）：`job_status()` 与 `failed_action_details()` 原来各扫一次目录、
    各排一次序，且都按 mtime —— 于是同一个动作在两个表里能显示两种状态
    （实测 `a/run`：`actions` 表 failed、失败登记表不登记）。现在统一从这里取，
    排序统一走 `_job_order`（started_at 优先），保证「最近一次」只有一种定义。
    """
    d = Path(jobs_dir) if jobs_dir is not None else QUANT / "state" / "jobs"
    if not d.is_dir():
        return []
    docs = []
    for f in d.glob("*.json"):
        try:
            doc = json.loads(f.read_text(encoding="utf-8"))
        except Exception:
            continue
        doc["_stem"] = f.stem
        try:
            doc["_mtime"] = f.stat().st_mtime
        except OSError:
            doc["_mtime"] = 0
        docs.append(doc)
    return docs


def _mine(docs: list[dict], action: str) -> list[dict]:
    """某个动作的全部作业，按发生顺序倒排（最新在前）。"""
    key = action.replace("/", "-")
    picked = [x for x in docs
              if str(x.get("action") or "") == action
              or str(x.get("_stem") or "").startswith(key)]
    picked.sort(key=_job_order, reverse=True)
    return picked


def job_status():
    """读 state/jobs 目录，给每个动作的最近一次作业状态。作业系统尚未建设时如实标注。"""
    d = QUANT / "state" / "jobs"
    if not d.is_dir():
        return {a: "NOT_BUILT" for a in ACTIONS}, False
    docs = _scan_jobs(d)
    out = {}
    for a in ACTIONS:
        mine = _mine(docs, a)
        if not mine:
            out[a] = "NEVER_RUN"
        else:
            out[a] = mine[0].get("status") or "?"
    return out, True


# ---------------------------------------------------------------- HR-62：动作失败原因分类
# 背景：r37 看板 13 动作里 b/package 真失败，但 round37 判 ok=true/hard_fail=[]，
# 报告一字不提——「失败不判红」可以接受（业务原因），但**静默**不可接受。
# HR-62 裁定三条：①每个失败动作给 reason_class ∈ {business, code}；
# ②报告首段固定「动作失败登记」段；③code 类必须进 hard_fail 判红。
BUSINESS_PATTERNS = [
    "契约冲突", "不许二次升级", "已是 official", "已是official",
    "依赖未完成", "依赖未达", "上游无合格", "无合格项", "无候选",
    "未过阈值", "阈值未过", "未达阈值", "无数据", "没有数据",
    "不可用", "未产生", "status=404", "404", "已存在",
]


def classify_action_failure(doc):
    """HR-62 ①：对 failed 作业分类。返回 (reason_class, detail)。

    判据顺序：
      1. 作业 JSON 显式带 reason_class 字段（作业系统将来可直接标注）→ 照用；
      2. error_summary 命中业务特征词（上游无合格项/阈值未过/依赖未完成等）→ business，
         detail 取命中的具体行——必须指名哪一项、哪个数没过阈值，不许只写「失败了」；
      3. 都不命中 → 默认 code（宁可误报判红，也不静默放过真代码缺陷）。
    """
    explicit = doc.get("reason_class")
    if explicit in ("business", "code"):
        lines = [ln.strip() for ln in str(doc.get("error_summary") or "").splitlines() if ln.strip()]
        return explicit, (lines[-1] if lines else "（作业未留 error_summary）")[:200]
    summary = str(doc.get("error_summary") or "")
    lines = [ln for ln in summary.splitlines() if ln.strip()]
    hits = []
    for ln in lines:
        for pat in BUSINESS_PATTERNS:
            if pat in ln:
                hits.append(ln.strip())
                break
    if hits:
        return "business", (" ｜ ".join(dict.fromkeys(hits)))[:220]
    tail = lines[-1] if lines else "（作业未留 error_summary）"
    return "code", tail[:200]


def _job_order(doc: dict) -> str:
    """作业发生顺序的排序键（越大越新）。

    R47（2026-12-01 · BOARD-STALE-FAILREG）：原实现按**文件 mtime** 排序，
    而 mtime 是「文件写完时间」，会被「跑了 5 秒的作业晚写完」搞乱 ——
    实测 `a-run-20261201-075503-d037`（07:55:03 开始、07:56:57 才写完失败）
    mtime 晚于 `a-run-20261201-075625-7a28`（07:56:25 提交被拒），
    于是「最近一次」被判成 32 秒前那次提交之前的作业。
    口径改为 started_at；缺失时从文件名 `-YYYYMMDD-HHMMSS-` 里取；都没有才退回 mtime。
    """
    st = doc.get("started_at")
    if st:
        return str(st)
    stem = str(doc.get("_stem") or "")
    m = re.search(r"-(\d{8})-(\d{6})-", stem)
    if m:
        return f"{m.group(1)[:4]}-{m.group(1)[4:6]}-{m.group(1)[6:8]}T" \
               f"{m.group(2)[:2]}:{m.group(2)[2:4]}:{m.group(2)[4:6]}"
    return datetime.fromtimestamp(doc.get("_mtime") or 0).strftime("%Y-%m-%dT%H:%M:%S")


def _age_hours(doc: dict) -> float | None:
    """作业结束（或开始）距今小时数。解析不了返回 None —— 编 0 会被读成「刚刚」。"""
    ref = doc.get("finished_at") or doc.get("started_at")
    if not ref:
        return None
    try:
        return round((datetime.now() - datetime.fromisoformat(str(ref))).total_seconds() / 3600.0, 2)
    except Exception:                                       # noqa: BLE001
        return None


def failed_action_details(jobs_dir=None):
    """HR-62 ①：扫描作业目录，给每个 failed 的动作取最近一次失败并分类。

    返回 {action: {"reason_class","detail","job_id","started_at","age_hours","stale"}}。
    目录参数可注入（自测用），默认 state/jobs。

    R47（2026-12-01 · BOARD-STALE-FAILREG）两处口径修正：
      ① 排序从 mtime 改为 started_at（见 `_job_order` 的说明）——
         否则「最近一次」会被晚写完的旧作业顶掉；
      ② 登记带 `age_hours` 与 `stale`（>24h 未再运行）。原来只写 status=failed，
         于是 07:55 那次因「盘后包 404」的失败挂了一整天还在首段当现状打印，
         而盘后包随后已发布 —— 读的人无从判断这是刚刚坏掉还是昨天的残留。
         这里不替它洗白（仍登记），只把时效摆出来让人自己判。
    """
    d = Path(jobs_dir) if jobs_dir is not None else QUANT / "state" / "jobs"
    reg = {}
    if not d.is_dir():
        return reg
    docs = _scan_jobs(d)
    for a in ACTIONS:
        mine = _mine(docs, a)
        if not mine:
            continue
        head = mine[0]
        if head.get("status") != "failed":
            continue
        rc, detail = classify_action_failure(head)
        age = _age_hours(head)
        reg[a] = {
            "reason_class": rc,
            "detail": detail,
            "job_id": head.get("job_id") or head.get("_stem"),
            "started_at": head.get("started_at"),
            "finished_at": head.get("finished_at"),
            "age_hours": age,
            "stale": bool(age is not None and age > 24),
        }
    return reg


def actions_exit_code(register):
    """HR-62 ③：失败登记 → 退出码语义。business 只登记不判红；code 必须判红。"""
    return 1 if any(r["reason_class"] == "code" for r in register.values()) else 0


# ---------------------------------------------------------------- 主流程
def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--round", type=int, required=True, help="本轮轮次（用于截图目录与产物命名）")
    ap.add_argument("--port", type=int, default=0, help="连已有服务；不给则自起一个临时服务")
    ap.add_argument("--reuse-port", action="store_true", help="强制连 8877（dsh 拉起的那个）")
    args = ap.parse_args()

    port = args.port or (8877 if args.reuse_port else free_port())
    proc = None
    started = False
    if not args.reuse_port and not args.port:
        env = dict(os.environ)
        env.setdefault("TEMP", r"E:\_NAJIA_TMP")
        env.setdefault("TMP", r"E:\_NAJIA_TMP")
        env.setdefault("TMPDIR", r"E:\_NAJIA_TMP")
        proc = subprocess.Popen([sys.executable, str(UI / "server.py"), "--port", str(port), "--quiet"],
                                cwd=str(QUANT), env=env,
                                stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        started = True
        if not wait_up(port):
            print("!! 服务启动失败（端口 %d 25 秒内未监听）" % port)
            return 1

    result = {"round": args.round, "checked_at": datetime.now().astimezone().isoformat(timespec="seconds"),
              "port": port, "hard_fail": [], "stats": {}}
    try:
        # 1 页面
        pages = []
        for route, name in PAGES:
            code, body, err = http(port, route)
            ok = code == 200 and len(body) > 2000
            txt = body.decode("utf-8", "replace")
            empt = sum(txt.count(w) for w in EMPTY_WORDS)
            pages.append({"route": route, "name": name, "code": code, "bytes": len(body),
                          "ok": ok, "empty_hits": empt, "err": err})
            if not ok:
                result["hard_fail"].append("页面 %s 不通（code=%s）" % (route, code))
        result["stats"]["pages"] = pages
        result["stats"]["pages_ok"] = sum(1 for p in pages if p["ok"])
        result["stats"]["pages_total"] = len(pages)

        # 2 接口
        eps = []
        for p in GETS:
            code, body, err = http(port, p)
            src = None
            if code == 200:
                try:
                    doc = json.loads(body.decode("utf-8"))
                    src = doc.get("source")
                except Exception:
                    src = "NON_JSON"
            eps.append({"path": p, "code": code, "source": src, "err": err})
            if code != 200:
                result["hard_fail"].append("接口 %s 不可达（%s）" % (p, err))
            elif src == "stub":
                result["hard_fail"].append("接口 %s 仍是桩数据（source=stub）" % p)
        result["stats"]["endpoints"] = eps
        result["stats"]["real_count"] = sum(1 for e in eps if e["source"] == "real")
        result["stats"]["stub_count"] = sum(1 for e in eps if e["source"] == "stub")
        result["stats"]["endpoints_total"] = len(eps)

        # 3 契约
        gap, n_routes, n_used = contract_gap()
        result["stats"]["contract"] = {"gap": gap, "routes": n_routes, "used": n_used}
        if gap:
            result["hard_fail"].append("前后端契约缺口 %d 个：%s" % (len(gap), gap[:6]))

        # 3b POST 键对账
        pkeys, n_pkeys, n_post = post_adapter_gap()
        result["stats"]["post_keys"] = {"gaps": pkeys, "adapter_keys": n_pkeys, "post_routes": n_post}
        for g in pkeys:
            result["hard_fail"].append(
                "POST 键错位：%s 的 presenter_key=%r 不在 POST_ADAPTERS 里"
                "（点了只会回退 stub，界面上照样显示成功）" % (g["path"], g["presenter_key"]))

        # 3c 插件三方页面对账
        srv_pg, cli_pg, nav_pg, pg_err = plugin_pages()
        result["stats"]["plugin_pages"] = {
            "server": sorted(srv_pg), "client": sorted(cli_pg), "nav": sorted(nav_pg),
            "errors": pg_err,
            "client_missing": sorted(srv_pg - cli_pg) if not pg_err else [],
            "nav_missing": sorted(srv_pg - nav_pg) if not pg_err else [],
            "client_extra": sorted(cli_pg - srv_pg) if not pg_err else [],
        }
        for e in pg_err:
            result["hard_fail"].append("插件页面对账无法判定：%s" % e)
        miss_cli = sorted(srv_pg - cli_pg) if not pg_err else []
        miss_nav = sorted(srv_pg - nav_pg) if not pg_err else []
        if miss_cli:
            result["hard_fail"].append(
                "dsh 插件漏页 %d 个：%s —— 从 dsh 浮层进不去，页面上又不报错" % (len(miss_cli), miss_cli))
        if miss_nav:
            result["hard_fail"].append("看板导航漏页 %d 个：%s" % (len(miss_nav), miss_nav))

        # 3c-1 第四方对账：截图清单必须覆盖服务端页面（r49 新增，PT/HR-44 的直接教训）
        # 为什么要比第四份：server.py / client.js / nav_common.js 三份清单在 2026-11-30
        # 就都有 /trace，三份逐字相等 → 「三方对账」全绿；而本文件的 PAGES 只有 9 页，
        # /trace 于是从未被截图、从未进空态词频、从未进六维评分。清单相等只证明
        # 「源码里写了这一页」，**不证明这一页被验过**——这正是 R28-14 的老病灶换了个位置。
        shot_routes = {r for r, _ in PAGES}
        miss_shot = sorted(srv_pg - shot_routes) if not pg_err else []
        _sv, _sm = shot_coverage(srv_pg if not pg_err else [], shot_routes)
        result["stats"]["plugin_pages"]["shot_missing"] = miss_shot
        result["stats"]["plugin_pages"]["shot_routes"] = sorted(shot_routes)
        result["stats"]["plugin_pages"]["shot_coverage"] = {"verdict": _sv, "missing": _sm}
        if miss_shot:
            result["hard_fail"].append(
                "截图清单漏页 %d 个：%s —— 这三份源码清单相等也没用，"
                "这些页从未出过截图、从未被打分" % (len(miss_shot), miss_shot))

        # 3c-2 运行时前置（R28-14 裁定 A_runtime_precondition）
        # 静态清单相等 ≠ 页面可用。status 探不通时这一项判「未执行」，不进 hard_fail
        # （dsh 没起来不是看板源码的缺陷），但必须显式列在 not_executed 里，不许沉默。
        rt_ok, rt_msg = dsh_runtime()
        result["stats"]["plugin_pages"]["runtime"] = {"reachable": rt_ok, "detail": rt_msg}
        result["stats"]["plugin_pages"]["verdict"] = (
            "已执行（静态清单 + 运行时探通）" if rt_ok else "未执行（运行时不通）")
        if not rt_ok:
            result.setdefault("not_executed", []).append(
                "插件三页账：%s → 静态清单相等不判通过" % rt_msg)

        # 3d 探活自检
        probe_ok, probe_msg = probe_selftest()
        result["stats"]["probe_selftest"] = {"ok": probe_ok, "detail": probe_msg}
        if probe_ok is False:
            result["hard_fail"].append("身份探活自检未通过：%s" % probe_msg)
        elif probe_ok is None:
            # 不能当通过：判据没验过就写「通过」= 把「没比过」伪装成「比过了」
            result["hard_fail"].append("身份探活自检未执行（未判定）：%s" % probe_msg)

        # 7 动作
        jobs, built = job_status()
        result["stats"]["actions"] = jobs
        result["stats"]["job_system_built"] = built

        # 7b 动作真接线（R28-17 裁定 A_selftest_authority）
        # 「动作能在列表里看到 status」和「动作真的接到了端点」是两件事。
        # 以自检为准：红就红（进 hard_fail），跑不起来判「未执行」也不许当绿。
        aw_ok, aw_msg = actions_wiring()
        result["stats"]["actions_wiring"] = {"ok": aw_ok, "detail": aw_msg}
        if aw_ok is False:
            result["hard_fail"].append(
                "动作真接线自检红：%s —— 端点可能走内存状态机编造成功" % aw_msg)
        elif aw_ok is None:
            result["hard_fail"].append(
                "动作真接线自检未执行（未判定，不等同通过）：%s" % aw_msg)

        # 8 空态
        result["stats"]["empty_state_total"] = sum(p["empty_hits"] for p in pages)

        # 8b 运行时七项明细（R28-14）：3c-2 的 status 探活只判「通不通」，
        # 这里补 D/E/F 的逐项原因，供审核方复看。判「未执行」的口径已在 3c-2 落定，
        # 这里不再重复追加 hard_fail/not_executed（同一件事报两次会让人以为有两处缺陷）。
        dsh = {"pass": None, "total": 7, "raw": ""}
        try:
            rp = subprocess.run(
                [str(QUANT / ".venv" / "Scripts" / "python.exe"),
                 str(QUANT / "scripts" / "verify_dsh_runtime.py")],
                cwd=str(QUANT), capture_output=True, text=True, timeout=120)
            txt = (rp.stdout or "") + (rp.stderr or "")
            dsh["raw"] = txt.strip().splitlines()[-1][:200] if txt.strip() else ""
            m = re.search(r"不通过\s*(\d+)/(\d+)", txt) or re.search(r"通过\s*(\d+)/(\d+)", txt)
            if m:
                fail = int(m.group(1)) if "不通过" in m.group(0) else 0
                dsh["total"] = int(m.group(2))
                dsh["pass"] = dsh["total"] - fail
        except Exception as e:                                # noqa: BLE001
            dsh["raw"] = f"{type(e).__name__}: {e}"
        result["stats"]["dsh_runtime"] = dsh

        # 8c 动作失败登记（HR-62 落地）
        # 注意：这是「作业写过什么状态」，不是「动作接没接线」——接线由 7b 的自检判。
        # HR-62 裁定：失败不判红可接受（业务原因），但**不许静默**——每个失败动作
        # 必须带 reason_class ∈ {business, code}，code 类进 hard_fail 判红，
        # 报告首段固定输出「动作失败登记」段（见屏幕输出）。
        reg = failed_action_details()
        # R47：`actions_failed` 原来从 `jobs` 派生（job_status 的最近一次状态），
        # 与 `actions_failure_register` 各自算一遍 —— 实测同一轮里前者写
        # ["a/run","b/package"]、后者只登记 b/package，报告自相矛盾。
        # 现在统一从 reg 派生：它才是「当前仍未解决的失败」。
        result["stats"]["actions_failed"] = sorted(reg.keys())
        # 历史失败过但最近一次已恢复的动作：留着备查，但**不算**当前失败。
        result["stats"]["actions_recovered"] = sorted(
            k for k, v in jobs.items() if v == "success" and k not in reg)
        result["stats"]["actions_failure_register"] = [
            {"action": a, "reason_class": v["reason_class"], "detail": v["detail"],
             "job_id": v["job_id"], "started_at": v.get("started_at"),
             "age_hours": v.get("age_hours"), "stale": v.get("stale", False)}
            for a, v in sorted(reg.items())]
        for a, v in sorted(reg.items()):
            if v["reason_class"] == "code":
                result["hard_fail"].append(
                    "动作 %s 失败且为 code 类（代码原因必须判红）：%s" % (a, v["detail"]))

        # 9 截图
        edge = find_edge()
        shot_dir = QUANT / "state" / "board_shots" / ("round%02d" % args.round)
        shots = []
        if edge is None:
            result["hard_fail"].append("找不到 Edge，无法生成截图 → 审核方六维评分将无效")
        else:
            shot_dir.mkdir(parents=True, exist_ok=True)
            for route, name in PAGES:
                f = shot_dir / ("%s.png" % name)
                ok = shot(edge, port, route, f)
                shots.append({"page": name, "path": str(f) if ok else None, "ok": ok})
                if not ok:
                    result["hard_fail"].append("截图失败：%s（%s）" % (name, route))
        result["stats"]["shots"] = shots
        result["stats"]["shot_dir"] = str(shot_dir)

        result["ok"] = not result["hard_fail"]
    finally:
        if started and proc is not None:
            proc.terminate()
            try:
                proc.wait(timeout=8)
            except Exception:
                proc.kill()

    out = QUANT / "state" / "board_verify" / ("round%02d.json" % args.round)
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(json.dumps(result, ensure_ascii=False, indent=2), encoding="utf-8")

    s = result["stats"]
    print("=== 看板验收（第 %d 轮）===" % args.round)
    # —— 首段固定：动作失败登记（HR-62 裁定②：有失败必须列明分类与指向，无失败也要给空清单，不许静默）——
    reg_items = s.get("actions_failure_register") or []
    if reg_items:
        print("动作失败登记（HR-62）：%d 个动作失败" % len(reg_items))
        for it in reg_items:
            # R47：带时效。原来只印 status/detail，于是 07:55 那次「盘后包 404」的失败
            # 挂了一整天还在首段当现状 —— 盘后包随后已发布，读的人看不出来。
            _age = it.get("age_hours")
            _when = ("%.1fh 前" % _age) if isinstance(_age, (int, float)) else "时间未知"
            _flag = " ·**陈旧**（>24h 未再运行，原因可能已变化）" if it.get("stale") else ""
            print("   - %-12s [%s] %s（job=%s · %s%s）" % (
                it["action"], it["reason_class"], it["detail"], it["job_id"], _when, _flag))
        print("   分类说明：business=业务原因（上游无合格项/阈值未过，只登记不判红）；"
              "code=代码原因（已进 hard_fail 判红）。")
        print("   时效说明：age=该作业结束至今；标「陈旧」= 此后未再运行，"
              "不等于此刻仍坏 —— 需重跑确认。")
        print("   \"actions_failed\": %s" % json.dumps(s.get("actions_failed"), ensure_ascii=False))
    else:
        print("动作失败登记（HR-62）：无")
        print("   \"actions_failed\": []")
    print()
    print("  页面可达   : %d / %d" % (s["pages_ok"], s["pages_total"]))
    print("  接口真数据 : %d / %d（桩 %d）" % (s["real_count"], s["endpoints_total"], s["stub_count"]))
    print("  契约缺口   : %d（后端注册 %d / 前端调用 %d）" % (
        len(s["contract"]["gap"]), s["contract"]["routes"], s["contract"]["used"]))
    pk = s["post_keys"]
    print("  POST 键对账: 错位 %d（适配器键 %d / POST 路由 %d）" % (
        len(pk["gaps"]), pk["adapter_keys"], pk["post_routes"]))
    pg = s["plugin_pages"]
    print("  插件三页账 : 后端 %d / dsh 浮层 %d / 看板导航 %d%s" % (
        len(pg["server"]), len(pg["client"]), len(pg["nav"]),
        "" if not pg["errors"] else "（解析失败，见硬失败）"))
    if pg["client_missing"]:
        print("      dsh 浮层缺页 : %s" % pg["client_missing"])
    if pg["nav_missing"]:
        print("      看板导航缺页 : %s" % pg["nav_missing"])
    if pg["client_extra"]:
        print("      dsh 浮层多页 : %s（后端没有这个路由）" % pg["client_extra"])
    print("      运行时前置 : %s" % (
        "已执行（status 探通，%s）" % pg["runtime"]["detail"] if pg["runtime"]["reachable"]
        else "未执行 —— %s；清单相等不算通过" % pg["runtime"]["detail"]))
    dr = s.get("dsh_runtime") or {}
    if dr.get("pass") is not None:
        print("        七项明细 : %d/%d 通过%s" % (
            dr["pass"], dr["total"], "" if dr["pass"] == dr["total"] else "（见 verify_dsh_runtime.py）"))
    po = s["probe_selftest"]
    print("  探活自检   : %s" % (
        "通过（端口被占时判否）" if po["ok"] is True
        else ("未通过" if po["ok"] is False else "未执行（不等同通过）")))
    print("  动作作业   : %s" % ("已建作业系统" if s["job_system_built"] else "作业系统尚未建设（13 个动作全为 NOT_BUILT）"))
    for a, st in s["actions"].items():
        if st not in ("ok",):
            print("      %-14s %s" % (a, st))
    aw = s["actions_wiring"]
    print("  动作真接线 : %s" % (
        "通过（%s）" % aw["detail"] if aw["ok"] is True
        else ("红（%s）" % aw["detail"] if aw["ok"] is False
              else "未执行（%s）" % aw["detail"])))
    print("  空态词频   : %d 处" % s["empty_state_total"])
    print("  截图       : %d / %d  -> %s" % (
        sum(1 for x in s["shots"] if x["ok"]), len(s["shots"]), s["shot_dir"]))
    print()
    ne = result.get("not_executed") or []
    if ne:
        print("未执行 %d 项（不计通过、也不改退出码——如实标注，别当绿看）：" % len(ne))
        for x in ne:
            print("   -", x)
        print()
    if result["hard_fail"]:
        print("硬失败 %d 项：" % len(result["hard_fail"]))
        for x in result["hard_fail"]:
            print("   -", x)
    else:
        print("无硬失败：可进入审核方六维评分（美学/布局/易用/信息清晰度/简单易学/参数说明）")
    print()
    print("产物：", out)
    return 0 if result["ok"] else 1


if __name__ == "__main__":
    sys.exit(main())
