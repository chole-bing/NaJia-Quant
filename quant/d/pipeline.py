# -*- coding: utf-8 -*-
"""D 九步数据流水线 · 单入口（唯一新增文件，不改任何现有模块）

为什么要有它
--------------------------------------------------------------------------
九个阶段（源探测 → 资金流 → 事件采集 → 事件层 → 广度 → 因子 → 配置闸门 →
九步链 → 验收）此前只能靠人记顺序、逐条敲 `python -m d.xxx`。漏跑一步不会报错，
只会让 scores 里的某个输入静默变成 NULL/1.0 —— 这种"看起来跑完了"最难查。
所以把顺序写死在 STEPS 里，一次跑完、每步落状态、失败不掩盖。

三条设计取舍（都不是随手写的）
--------------------------------------------------------------------------
1. **能 import 就不 subprocess**：import 调用能拿到真实行数（scores 多少行、
   suspect 多少条），subprocess 只能靠解析 stdout。只有 `d.f.compute` /
   `d.f.backfill_tdx` / `accept/check.py` 走子进程——它们的主流程就是"算完落盘"，
   主函数返回的是打印结果而不是数据，重写一遍等于造第二套口径。
   子进程一律用 `sys.executable`，保证跑在 venv 里（系统 python 没有 pandas）。
2. **依赖失败 → 本步 skipped，不中断其它支线**：pipeline 的价值是"一次跑完并告诉
   你哪坏了"。probe 挂了不该拦住因子计算；但链产物依赖因子，因子失败还硬跑
   scores，等于拿缺 F 的产物冒充正常，所以 chain 显式声明 depends_on。
3. **每步结束立刻原子写 state/pipeline/<as_of>.json**：调度器/UI 随时可能来读，
   先写 .tmp 再 os.replace，避免读到半个 JSON。中途崩溃也能看出停在哪一步。

用法
--------------------------------------------------------------------------
    ./.venv/Scripts/python.exe -m d.pipeline --as-of 2026-11-16 --dry-run
    ./.venv/Scripts/python.exe -m d.pipeline --as-of 2026-11-16
    ./.venv/Scripts/python.exe -m d.pipeline --as-of 2026-11-16 --only f
    ./.venv/Scripts/python.exe -m d.pipeline --as-of 2026-11-16 --resume
"""
from __future__ import annotations

import argparse
import atexit
import datetime as dt
import io
import json
import os
import re
import signal
import subprocess
import sys
import threading
import time
import unicodedata
from contextlib import redirect_stdout
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[1]        # quant/
STATE_DIR = ROOT / "state" / "pipeline"

# breadth 需要覆盖 f_daily 的输出窗口（300 交易日）+ 5 日滚动缓冲；
# backfill_tdx 自带断点续跑，多要几天不会重复下载。
BREADTH_DAYS = 320

# 子进程超时（秒）：按实测耗时留 3 倍余量，超时按失败记，不无限等。
TIMEOUT = {"probe": 900, "breadth": 3600, "factors": 1800, "accept": 600}

# 单步看门狗（秒）：子进程有 TIMEOUT，纯 import 的步骤（chain/config/events）此前
# **没有任何超时**——一步卡死就会把整个进程挂在 running 上，state 文件永远停在
# status=running（2026-11-26/11-27 就是这么挂了一整天没人知道）。
# 0 = 关闭。可用环境变量 PIPELINE_STEP_TIMEOUT 覆盖。
STEP_TIMEOUT = int(os.environ.get("PIPELINE_STEP_TIMEOUT", "900"))


# ====================================================================== 基础工具
def _now_iso() -> str:
    return dt.datetime.now().isoformat(timespec="seconds")


def _state_path(as_of: str) -> Path:
    return STATE_DIR / f"{as_of}.json"


def _atomic_write(path: Path, payload: dict) -> None:
    """先写 .tmp 再 os.replace：读方永远看不到半个文件。"""
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_suffix(path.suffix + ".tmp")
    tmp.write_text(json.dumps(payload, ensure_ascii=False, indent=2), encoding="utf-8")
    os.replace(tmp, path)


def _run_cmd(args: list[str], timeout: int) -> tuple[int, str]:
    """子进程跑一条命令，返回 (rc, 合并输出)。cwd 固定 quant/，模块路径才解析得到。"""
    env = dict(os.environ)
    env["PYTHONIOENCODING"] = "utf-8"
    env["PYTHONUTF8"] = "1"
    try:
        p = subprocess.run(args, cwd=str(ROOT), capture_output=True, text=True,
                           encoding="utf-8", errors="replace", timeout=timeout, env=env)
        return p.returncode, (p.stdout or "") + (p.stderr or "")
    except subprocess.TimeoutExpired as e:
        return 124, f"TIMEOUT after {timeout}s: {e}"


def _run_module(mod: str, extra: list[str], timeout: int) -> tuple[int, str]:
    """`sys.executable -m <mod> ...`——用当前解释器，不写死 python 路径。"""
    return _run_cmd([sys.executable, "-m", mod, *extra], timeout)


def _tail(out: str, n: int = 6) -> str:
    """失败时只留末尾几行：HTTP/解析错误的根因基本都在最后。"""
    lines = [ln for ln in out.strip().splitlines() if ln.strip()]
    return " | ".join(lines[-n:])[:600]


def _parquet_rows(rel: str) -> int | None:
    """产物行数。文件不存在返回 None（不拿 0 冒充"跑了但没数据"）。"""
    p = ROOT / rel
    if not p.exists():
        return None
    import pandas as pd
    return int(len(pd.read_parquet(p)))


def _wc(s: Any) -> int:
    """显示宽度：中日韩字符占 2 列。只用于表格对齐，不影响数据。"""
    return sum(2 if unicodedata.east_asian_width(c) in "WF" else 1 for c in str(s))


def _pad(s: Any, width: int, right: bool = False) -> str:
    fill = " " * max(width - _wc(s), 0)
    return fill + str(s) if right else str(s) + fill


# ====================================================================== 九个步骤
# 每个 step 函数只做一件事：调用既有模块、返回真实指标（rows / sources_ok / suspects）。
# 任何异常都往上抛，由 runner 记 failed —— step 内部不吞异常，否则状态栏会骗人。

def _step_probe(as_of: str) -> dict:
    """34 源连通性。落盘会往 d/out 加 probe_*.json，pipeline 里只探测不落盘。"""
    from d.sources import _probe

    buf = io.StringIO()
    with redirect_stdout(buf):
        rc = _probe.main(["--no-save"])
    out = buf.getvalue()
    m = re.search(r"合计：(\d+) 源 → 可用 (\d+)", out)
    if rc != 0:
        raise RuntimeError(f"探测退出码 {rc}：{_tail(out)}")
    if not m:
        raise RuntimeError(f"未解析到汇总行：{_tail(out, 3)}")
    return {"rows": int(m.group(1)), "sources_ok": int(m.group(2))}


def _today_bj() -> str:
    """北京时间的今天（YYYY-MM-DD）。"""
    from datetime import datetime, timedelta, timezone

    return datetime.now(timezone(timedelta(hours=8))).strftime("%Y-%m-%d")


class SkipStep(RuntimeError):
    """步骤主动声明「本次不适用」，记为 skipped 而不是 failed。

    为什么需要它：flow / ingest 是**当日采集**（北向分钟、龙虎榜、财联社快讯），
    没有历史回补能力。补跑 as_of=11-18 时若照常采集，落盘文件名会用「今天」，
    于是 11-18 的复盘里混进了 11-19 的采集数据 —— 这种错很难在事后发现。
    以前只能靠人记住「别在补历史时跑这两步」；现在步骤自己拒绝，并留下原因。
    """


def _step_flow(as_of: str) -> dict:
    """资金流三类（北向分钟 / 龙虎榜 / 两市成交额）→ d/out/flow_<fetch_date>.parquet。"""
    from d.collect import flow

    today = _today_bj()
    if as_of != today:
        raise SkipStep(
            f"采集步只服务当日：as_of={as_of} ≠ 今天 {today}。"
            f"资金流是实时抓取，没有 {as_of} 的历史快照；强行跑会把今日数据记到别的日期名下。"
        )
    df = flow.collect()
    if df is None or not len(df):
        raise RuntimeError("三类资金源全空，拒绝落空表")
    path = flow.write(df)
    print(f"    → {path.relative_to(ROOT)}")
    return {"rows": int(len(df))}


def _step_ingest(as_of: str) -> dict:
    """财联社快讯候选 → d/out/events_<fetch_date>.parquet（不归簇、不进 E_score）。"""
    from d.events import ingest

    today = _today_bj()
    if as_of != today:
        raise SkipStep(
            f"采集步只服务当日：as_of={as_of} ≠ 今天 {today}。"
            f"财联社快讯是实时流，补历史日无从抓取；照跑会让 {as_of} 的事件混入今日快讯。"
        )
    df = ingest.collect("cls")
    if df is None or not len(df):
        raise RuntimeError("cls 抓到 0 条，不落空表")
    path = ingest.write(df)
    print(f"    → {path.relative_to(ROOT)}")
    return {"rows": int(len(df))}


def _step_events(as_of: str) -> dict:
    """事件层 E_score。读 d/events/manual.csv（人工归簇表），不吃 ingest 的候选流水。"""
    from d.events import resolve as ev

    df = ev.load_events()
    res = ev.resolve(df, as_of)
    print(f"    E_score={res['e_score']:.4f}")
    for w in res.get("warnings") or []:
        print(f"    [WARN] {w}")
    return {"rows": len(res.get("events") or [])}


def _step_breadth(as_of: str) -> dict:
    """市场广度（涨跌家数 / 涨停 / 炸板）→ d/out/breadth_daily.parquet。

    走子进程：backfill_tdx 的产出是"逐日下载 + 落盘"，主流程不返回 DataFrame，
    import 再抄一遍等于造第二套口径。已有日期自动跳过（断点续跑）。
    """
    rc, out = _run_module("d.f.backfill_tdx",
                          ["--end", as_of, "--trading-days", str(BREADTH_DAYS)],
                          TIMEOUT["breadth"])
    if rc != 0:
        raise RuntimeError(f"rc={rc}：{_tail(out)}")
    return {"rows": _parquet_rows("d/out/breadth_daily.parquet")}


def _step_factors(as_of: str) -> dict:
    """16 列 F 因子 → d/out/f_daily.parquet（dry 期 f_total 强制 1.0，f_raw 保真）。

    走子进程，理由同 breadth：主函数 `main()` 才是"算完落盘"的完整动作。
    """
    rc, out = _run_module("d.f.compute", ["--end", as_of], TIMEOUT["factors"])
    if rc != 0:
        raise RuntimeError(f"rc={rc}：{_tail(out)}")
    return {"rows": _parquet_rows("d/out/f_daily.parquet")}


def _step_config(as_of: str) -> dict:
    """配置闸门：三重校验（结构 / 倒挂 / 与事件层一致）。

    单独成一步是因为它便宜（毫秒级）且是后面 chain 的前置：配置不合规时
    load_config 直接抛 ConfigError，早失败比跑完半天链再报错省事。
    rows = 生效参数个数（能看出读的是哪一版配置）。
    """
    from d.gate import load_config, values

    v = values(load_config())
    return {"rows": len(v)}


def _step_chain(as_of: str) -> dict:
    """九步传导链端到端：S0 → E → Watch → F → S_final → t_low → H → cap → qty → 门槛。

    产出 scores_YYYYMMDD.parquet / orders_*.csv / alerts_*.json。
    build_alerts 内部就是三层突变（single/cusum/drift），所以 anomaly 不单列一步。
    """
    from d.gate import run_day

    res = run_day(as_of=as_of, write=True)
    scores = res["scores"]
    alerts = res["alerts"] or {}
    n_emit = int(scores["emitted"].sum())
    print(f"    {res['as_of']} 池内 {len(scores)} 只 / 发单 {n_emit} 只 / "
          f"E={res['e_score']:.4f} F_total={res['f']['f_total']}")
    return {"rows": int(len(scores)), "suspects": len(alerts.get("suspect") or [])}


def _step_accept(as_of: str) -> dict:
    """验收 D 组（数据与口径 6 条）。

    走子进程并 --json 指到 state/pipeline/ 下：accept/check.py 默认会覆盖
    accept/_last_check.json，那是现有产物，pipeline 不碰它。
    """
    outp = STATE_DIR / f"{as_of}.acceptD.json"
    rc, out = _run_cmd([sys.executable, "accept/check.py", "--groups", "D",
                        "--json", str(outp)], TIMEOUT["accept"])
    if not outp.exists():
        raise RuntimeError(f"验收未产出结果（rc={rc}）：{_tail(out)}")
    doc = json.loads(outp.read_text(encoding="utf-8"))
    rows = doc.get("results") or []
    bad = [r for r in rows if r.get("status") == "FAIL"]
    for r in rows:
        print(f"    {r.get('status')} | {r.get('id')} | {str(r.get('evidence'))[:80]}")
    if bad:
        raise RuntimeError(f"D 组 {len(bad)} 条 FAIL：" +
                           "; ".join(f"{r['id']} {str(r.get('evidence'))[:60]}" for r in bad))
    return {"rows": len(rows)}


# 顺序即依赖顺序。stage 用于 --only 前缀过滤（key 精确匹配也认）。
STEPS: list[dict[str, Any]] = [
    {"key": "probe", "name": "数据源连通性", "stage": "source", "needs_as_of": False,
     "depends_on": [], "call": _step_probe, "how": "import d.sources._probe.main(--no-save)"},
    {"key": "flow", "name": "资金流落盘", "stage": "collect", "needs_as_of": False,
     "as_of_policy": "today_only",
     "depends_on": [], "call": _step_flow, "how": "import d.collect.flow.collect+write"},
    {"key": "ingest", "name": "事件候选采集", "stage": "collect", "needs_as_of": False,
     "as_of_policy": "today_only",
     "depends_on": [], "call": _step_ingest, "how": "import d.events.ingest.collect+write"},
    {"key": "events", "name": "事件层 E_score", "stage": "events", "needs_as_of": True,
     "depends_on": [], "call": _step_events, "how": "import d.events.resolve.load_events+resolve"},
    {"key": "breadth", "name": "市场广度", "stage": "f", "needs_as_of": True,
     "depends_on": [], "call": _step_breadth, "how": "subprocess -m d.f.backfill_tdx --end"},
    {"key": "factors", "name": "F 因子", "stage": "f", "needs_as_of": True,
     "depends_on": [], "call": _step_factors, "how": "subprocess -m d.f.compute --end"},
    {"key": "config", "name": "配置闸门", "stage": "gate", "needs_as_of": False,
     "depends_on": [], "call": _step_config, "how": "import d.gate.load_config+values"},
    {"key": "chain", "name": "九步传导链", "stage": "gate", "needs_as_of": True,
     "depends_on": ["config", "factors"], "call": _step_chain, "how": "import d.gate.run_day"},
    {"key": "accept", "name": "验收 D 组", "stage": "verify", "needs_as_of": True,
     "depends_on": ["chain"], "call": _step_accept, "how": "subprocess accept/check.py --groups D"},
]
STEP_INDEX = {s["key"]: s for s in STEPS}
ORDER = [s["key"] for s in STEPS]


# ====================================================================== 选择与计划
def _select(only: str) -> list[str]:
    """--only 前缀匹配 stage，完整 key 匹配单步。

    只匹配 stage 不加 key 前缀，是因为 "f" 会同时命中 flow / factors——
    用户说「只跑因子」时显然不该把资金流也拖进来。
    不做隐式补依赖：选了 f 就只跑 f 两步，chain 的依赖不在选中集合里就忽略
    （否则 --only f 会把整条链都带起来，失去"只跑这些"的意义）。
    """
    if not only:
        return list(ORDER)
    wants = [x.strip() for x in only.split(",") if x.strip()]
    picked = []
    for key in ORDER:
        st = STEP_INDEX[key]
        if any(st["stage"].startswith(w) or key == w for w in wants):
            picked.append(key)
    return picked


def _print_plan(as_of: str, picked: list[str]) -> None:
    print(f"计划：as_of={as_of}  选中 {len(picked)}/{len(STEPS)} 步")
    cols = (("key", 10), ("名称", 16), ("stage", 9), ("需as_of", 9), ("依赖", 17))
    header = "".join(_pad(t, w) for t, w in cols) + "调用方式"
    print(header)
    print("-" * (_wc(header) + 22))
    for key in picked:
        s = STEP_INDEX[key]
        policy = ("仅当日" if s.get("as_of_policy") == "today_only"
                  else ("是" if s["needs_as_of"] else "否"))
        cells = (key, s["name"], s["stage"], policy,
                 ",".join(s["depends_on"]) or "-")
        print("".join(_pad(c, w) for c, (_, w) in zip(cells, cols)) + s["how"])



# ====================================================================== 执行
def _load_prev(as_of: str) -> dict[str, dict]:
    p = _state_path(as_of)
    if not p.exists():
        return {}
    try:
        doc = json.loads(p.read_text(encoding="utf-8"))
    except Exception:                     # 旧文件坏了就当没有，不因此拦住本次运行
        return {}
    return {r.get("key"): r for r in (doc.get("steps") or []) if r.get("key")}


def _blank_record(key: str) -> dict:
    return {"key": key, "name": STEP_INDEX[key]["name"], "status": "running",
            "started_at": None, "duration_ms": None,
            "rows": None, "sources_ok": None, "suspects": None, "error": None}


RUNNING_STATES = ("running", "pending")
RECOVER_NOTE = "进程中断无终态（被杀/断电/超时），由下次启动回收判 failed"


def _reap_stale(as_of: str) -> list[str]:
    """把上一次进程遗留的 running 改判 failed 并落盘。

    为什么必须有这一步：任何"先写 running、跑完再写终态"的流程，只要进程在中途
    被 kill（超时、Ctrl-C、机器休眠、看门狗），state 文件就永远停在 running。
    读方（看板 / 调度器）看到 running 会以为"还在跑"而跳过这一轮 —— 2026-11-26
    与 11-27 各挂了一整天就是这么来的，没人知道它其实早就死了。
    杀进程那一刻来不及收尾，就只能靠**下一次启动**补账：running 一律判 failed，
    并写清是"回收"而不是"跑失败"，避免把中断当成业务失败去查数据。
    """
    prev = _load_prev(as_of)
    stale = [k for k, r in prev.items() if (r.get("status") or "") in RUNNING_STATES]
    if not stale:
        return []
    for k in stale:
        r = prev[k]
        r["status"] = "failed"
        r["error"] = f"{RECOVER_NOTE}；started_at={r.get('started_at')}"
        r["recovered"] = True
    payload = {"as_of": as_of, "updated_at": _now_iso(),
               "steps": [prev[k] for k in ORDER if k in prev]}
    _atomic_write(_state_path(as_of), payload)
    return stale


# ====================================================================== 运行追踪（内部编号）
TRACE_DIR = ROOT / "state" / "run_trace"
TRACE_SCHEMA = "njquant.run_trace/v1"


def _rel(p: str | Path) -> str:
    """路径转相对 quant/ 的 posix 形式（trace 的 callsite 一律用这种）。"""
    try:
        return Path(p).resolve().relative_to(ROOT.resolve()).as_posix()
    except Exception:                   # noqa: BLE001 —— 不在项目内就原样给出
        return str(p).replace("\\", "/")


def _param_lines() -> dict[str, int]:
    """d/config.yaml 中每个参数节点的行号（1-based），键形如 `chain.t_low`。

    为什么用 yaml.compose 而不是正则：callsite 要指回**真源的真实行**。
    正则猜缩进在嵌套映射上极易错行，而错的 callsite 比没有更坏 ——
    它让人以为查过了（元规则 47：只给模块名 / 只给函数级单测都不算闭环）。
    2026-12-04 实测覆盖率 57/57。
    """
    import yaml

    cfg = ROOT / "d" / "config.yaml"
    out: dict[str, int] = {}
    try:
        root = yaml.compose(cfg.read_text(encoding="utf-8"))
    except Exception:                   # noqa: BLE001 —— 读不了就返回空，调用方记 callsite_exact=false
        return out

    def walk(node, prefix: str) -> None:
        if not isinstance(node, yaml.MappingNode):
            return
        for k, v in node.value:
            key = str(k.value)
            p = f"{prefix}.{key}" if prefix else key
            if isinstance(v, yaml.MappingNode):
                sub = {str(kk.value) for kk, _ in v.value}
                if "default" in sub:    # 参数叶子：{default, range, desc}
                    out[p] = v.start_mark.line + 1
                else:
                    walk(v, p)

    walk(root, "")
    return out


def _effective_params() -> list[dict]:
    """本次运行真正生效的参数清单：路径 → 取值 → 来源 → callsite。

    source 一律 yaml_default：一期没有 UI 覆写层，`default` 即生效值
    （d/config.yaml 头部第 5 行原文）。将来若接入覆写层，这里必须跟着判，
    否则 trace 会把「被改过的值」报成默认值 —— 那正是 PT 反例要拦的事。
    """
    from d.gate import load_config, values

    v = values(load_config())
    lines = _param_lines()
    out = []
    for path in sorted(v):
        ln = lines.get(path)
        row = {
            "path": path,
            "value": v[path],
            "source": "yaml_default",
            "callsite": f"d/config.yaml:{ln}" if ln else "d/config.yaml:1",
        }
        if ln:
            row["line_exact"] = True
        else:                           # 不静默：显式标出这条 callsite 不精确
            row["line_exact"] = False
        out.append(row)
    return out


def _write_run_trace(as_of: str, records: dict, picked: list[str],
                     subset: bool = False) -> Path | None:
    """把本次运行落成 state/run_trace/<run_id>.json（内部编号 / PT 最小闭环）。

    为什么必须由管线自己写
    ----------------------
    2026-12-04 实测：`state/run_trace/` 里 7 个文件**全是手造的测试件**
    （R34/R45/内部编号），`d/` 与 `e/` 下 **0 处**引用 run_trace。看板 `/trace` 能读、
    `check_run_trace.py` 能验，但**没有任何一次真实运行会留下记录** ——
    典型「台上看得见，实际没人写」（元规则 47）。

    返回值：写成功返回路径；子集运行（--only）返回 None 不写 ——
    半条链的 trace 冒充「某次运行为什么失败」比没有更误导。
    """
    if subset:
        return None
    steps = []
    for i, key in enumerate(picked, 1):
        fn = STEP_INDEX[key]["call"]
        code = getattr(fn, "__code__", None)
        cs = (f"{_rel(code.co_filename)}:{code.co_firstlineno}"
              if code is not None else _rel("d/pipeline.py"))
        steps.append({"seq": i, "name": key,
                      "name_cn": STEP_INDEX[key]["name"],
                      "callsite": cs})
    n_fail = sum(1 for k in picked if (records.get(k) or {}).get("status") == "failed")
    n_skip = sum(1 for k in picked if (records.get(k) or {}).get("status") == "skipped")
    verdict = "red" if n_fail else "green"
    now = dt.datetime.now().astimezone()
    doc = {
        "schema": TRACE_SCHEMA,
        "run_id": f"RUN-{as_of.replace('-', '')}-{now.strftime('%H%M%S')}",
        "created_at": now.isoformat(timespec="seconds"),
        "generator": "d/pipeline.py::_write_run_trace",
        "entrypoint": f"python -m d.pipeline --as-of {as_of}",
        "driver_source": "d/pipeline.py",
        "counterfactual": False,
        "verdict": verdict,
        "invalid": verdict == "red",
        "invalid_reasons": [
            f"{k}: {(records.get(k) or {}).get('error') or ''}"[:300]
            for k in picked if (records.get(k) or {}).get("status") == "failed"
        ],
        "steps": steps,
        "effective_params": _effective_params(),
        "run_evidence": {
            "as_of": as_of,
            "n_ok": sum(1 for k in picked if (records.get(k) or {}).get("status") == "ok"),
            "n_failed": n_fail,
            "n_skipped": n_skip,
        },
        "no_silent_fallback": True,
    }
    TRACE_DIR.mkdir(parents=True, exist_ok=True)
    p = TRACE_DIR / f"{doc['run_id']}.json"
    _atomic_write(p, doc)
    return p


def _run(as_of: str, picked: list[str], resume: bool, subset: bool = False) -> int:
    """跑选中的步骤。
    `subset=True`（`--only` 只跑了一部分）时**不许写当日正式账**：
    2026-12-04 实测踩到——为了验证第 0 步跑了一次 `--only config`，结果
    `state/pipeline/2026-12-04.json` 被写成「ok=1」，P06 立刻判「今日 9 步只 1 步 ok」。
    子集运行冒充当日账，与「静默少行」是同一类病：账面数字看着像事实，其实是残片。
    规矩：正式账 `<date>.json` 只有**全量**跑才写；子集跑要么不写（已有正式账时），
    要么落到 `<date>.partial.json`（供人看，不会被 P06 当当日结论）。
    """
    main_p = _state_path(as_of)
    partial_p = STATE_DIR / f"{as_of}.partial.json"
    if subset and main_p.exists():
        out_p = None                      # 已有正式账 → 一个字节都不动
    elif subset:
        out_p = partial_p
    else:
        out_p = main_p

    reaped = _reap_stale(as_of)
    if reaped:
        print(f"回收上次遗留 running → failed：{','.join(reaped)}")
    prev = _load_prev(as_of) if resume else {}
    records: dict[str, dict] = {}
    # resume + --only 时保留未选中步骤的旧记录：否则一次 `--only f --resume`
    # 会把其余 7 步的历史结果从 state 里抹掉，读方会误以为那些步骤没跑过。
    if resume:
        records.update({k: v for k, v in prev.items() if k in STEP_INDEX and k not in picked})
    t_all = time.monotonic()

    def flush() -> None:
        if out_p is None:
            return
        payload = {"as_of": as_of, "updated_at": _now_iso(),
                   "steps": [records[k] for k in ORDER if k in records]}
        _atomic_write(out_p, payload)

    # ---- 在飞步骤的终态保险：异常退出（未捕获异常 / Ctrl-C / SIGTERM / SIGBREAK）
    # 也要把当前 in-flight 的那一步写成 failed，而不是留在 running。
    inflight: dict[str, str] = {"key": ""}

    def _finalize(reason: str) -> None:
        k = inflight.get("key") or ""
        r = records.get(k)
        if not k or r is None or r.get("status") not in RUNNING_STATES:
            return
        r["status"] = "failed"
        r["error"] = (f"{RECOVER_NOTE}（{reason}）；started_at={r.get('started_at')}")[:800]
        r["duration_ms"] = 0
        try:
            flush()
        except Exception:                   # noqa: BLE001 —— 收尾时写盘失败也只能认了
            pass
        print(f"[abort] {k} → failed（{reason}）", flush=True)

    atexit.register(_finalize, "进程退出")
    for _sig in ("SIGINT", "SIGTERM", "SIGBREAK"):
        _s = getattr(signal, _sig, None)
        if _s is None:
            continue
        try:
            signal.signal(_s, lambda signum, frame, _n=_sig: (_finalize(f"收到 {_n}"), sys.exit(130)))
        except (ValueError, OSError):       # 非主线程/不支持的信号：忽略
            pass

    # 非 resume：先清空，避免上一次的 ok 记录被误读成本次结果
    if not resume:
        flush()

    for i, key in enumerate(picked, 1):
        st = STEP_INDEX[key]
        tag = f"[{i}/{len(picked)}] {key}"

        if resume and (prev.get(key) or {}).get("status") == "ok":
            records[key] = dict(prev[key])
            print(f"{tag} {st['name']} 跳过（resume：上次 ok）")
            continue

        bad_deps = [d for d in st["depends_on"]
                    if d in picked and (records.get(d) or {}).get("status") != "ok"]
        if bad_deps:
            rec = _blank_record(key)
            rec.update(status="skipped", started_at=_now_iso(), duration_ms=0,
                       error="依赖未完成：" + ",".join(bad_deps))
            records[key] = rec
            flush()
            print(f"{tag} {st['name']} 跳过（依赖 {','.join(bad_deps)} 未 ok）")
            continue

        rec = _blank_record(key)
        rec["started_at"] = _now_iso()
        records[key] = rec
        flush()                            # 先落 running，崩溃时能看出停在哪
        inflight["key"] = key
        t0 = time.monotonic()

        def _on_timeout(_key: str = key, _rec: dict = rec, _t0: float = t0) -> None:
            _rec["status"] = "failed"
            _rec["error"] = f"步骤超时（>{STEP_TIMEOUT}s）：看门狗判 failed 并终止进程"
            _rec["duration_ms"] = int((time.monotonic() - _t0) * 1000)
            try:
                flush()
            finally:
                print(f"[timeout] {_key} >{STEP_TIMEOUT}s → failed", flush=True)
                os._exit(4)

        dog = None
        if STEP_TIMEOUT > 0:
            dog = threading.Timer(STEP_TIMEOUT, _on_timeout)
            dog.daemon = True
            dog.start()

        print(f"{tag} {st['name']} …")
        try:
            metrics = st["call"](as_of) or {}
            rec["status"] = "ok"
            rec["rows"] = metrics.get("rows")
            rec["sources_ok"] = metrics.get("sources_ok")
            rec["suspects"] = metrics.get("suspects")
        except SkipStep as e:              # 主动声明不适用：skipped，不是 failed
            rec["status"] = "skipped"
            rec["error"] = f"SkipStep: {e}"[:800]
        except Exception as e:             # noqa: BLE001 —— 单步失败不中断整条流水线
            rec["status"] = "failed"
            rec["error"] = f"{type(e).__name__}: {e}"[:800]
        finally:
            if dog is not None:
                dog.cancel()
            inflight["key"] = ""
        rec["duration_ms"] = int((time.monotonic() - t0) * 1000)
        flush()
        tail = "" if rec["status"] == "ok" else f"  ← {rec['error'][:110]}"
        print(f"{tag} {st['name']} {rec['status']} "
              f"{rec['duration_ms'] / 1000:.1f}s rows={rec['rows']}{tail}")

    # ---- 汇总表
    print()
    kw = max([_wc("step")] + [_wc(k) for k in picked]) + 2
    print(_pad("step", kw) + _pad("status", 9) + _pad("duration", 10, True)
          + _pad("rows", 8, True) + "  error")
    print("-" * 78)
    for key in picked:
        r = records.get(key) or _blank_record(key)
        dur = "-" if r["duration_ms"] is None else f"{r['duration_ms'] / 1000:.1f}s"
        err = (r.get("error") or "")[:60]
        rows = "-" if r["rows"] is None else str(r["rows"])
        print(_pad(key, kw) + _pad(r["status"], 9) + _pad(dur, 10, True)
              + _pad(rows, 8, True) + "  " + err)
    print("-" * 78)


    n_ok = sum(1 for k in picked if (records.get(k) or {}).get("status") == "ok")
    n_fail = sum(1 for k in picked if (records.get(k) or {}).get("status") == "failed")
    n_skip = sum(1 for k in picked if (records.get(k) or {}).get("status") == "skipped")
    print(f"合计 ok={n_ok} failed={n_fail} skipped={n_skip}  "
          f"耗时 {time.monotonic() - t_all:.1f}s  → "
          f"{(out_p.relative_to(ROOT) if out_p else '未写账（子集运行且当日正式账已存在）')}")

    # 内部编号 运行追踪：无论成功失败都留痕（失败的 trace 恰恰最有用）。
    # 写失败不许影响退出码，但必须喊出来 —— 静默丢 trace 就是又一处「看起来有」。
    try:
        _tp = _write_run_trace(as_of, records, picked, subset=subset)
        if _tp is not None:
            print(f"运行追踪 → {_tp.relative_to(ROOT)}")
    except Exception as _e:             # noqa: BLE001
        print(f"[warn] 运行追踪写入失败（不影响本次结果）：{type(_e).__name__}: {_e}")

    # 内部编号 RUNS-LEDGER-STALE：日更九步跑完必须进 b/_ledger/runs.csv。
    # 以前只有 run_kh 与 e.run_daily 会写账本，d.pipeline 不写 → 账本停 11-30，
    # 产物到了 12-07，日更"查不到记录"（内部编号/内部编号 的证据缺口）。
    # 口径同 state：子集运行不记账（否则 --only 一次就写一条假日更）。
    if not subset:
        try:
            from e.ledger import record_pipeline_run
            _steps = [dict(records.get(k) or _blank_record(k)) for k in ORDER]
            _lg = record_pipeline_run(
                as_of, _steps,
                state_path=(str(out_p.relative_to(ROOT)) if out_p else ""))
            print("账本 → b/_ledger/runs.csv %s（%s，%s/%s ok）" % (
                _lg.get("run_id"), "新写" if _lg.get("written") else _lg.get("why"),
                _lg.get("ok_n"), _lg.get("total")))
        except Exception as _e:         # noqa: BLE001 —— 记账失败不许改退出码，但必须喊
            print(f"[warn] runs.csv 入账失败（不影响本次结果）：{type(_e).__name__}: {_e}")

    # 内部编号 ORDERS-NOT-IN-LEDGER：九步跑完必须把**当日指令**送进 e/e.db（order_trace）。
    # 为什么放在这里而不是新开第十步：全仓 171 处「九步」文案与 P06/连续计数/看板标签
    # 都以 9 为口径，加一步会把「九步」这四个字整体作废（信息清晰度更差）。
    # 所以做成「收尾钩子」：不进 steps[]、不计入 9/9，单独记在 state.post_hooks。
    # 2026-12-07 实测病根：orders_20261207.csv 有 434 行、4 笔真发单，而 order_trace
    # 今日 0 行 —— 发单与记账之间没有任何自动化，账本自 11-26 起就冻结。
    if not subset:
        try:
            _hook = _post_hook_ledger(as_of)
            print(f"收尾钩子 → e.db order_trace：{_hook['status']}"
                  f"{'' if _hook.get('status') == 'ok' else '（' + str(_hook.get('reason'))[:80] + '）'} "
                  f"rows={_hook.get('rows')}")
            if out_p is not None:
                _st = json.loads(Path(out_p).read_text(encoding="utf-8-sig"))
                _st.setdefault("post_hooks", {})["ledger"] = _hook
                Path(out_p).write_text(json.dumps(_st, ensure_ascii=False, indent=1),
                                       encoding="utf-8")
        except Exception as _e:         # noqa: BLE001 —— 钩子失败不改九步退出码，但必须喊
            print(f"[warn] 收尾钩子（指令入账）失败：{type(_e).__name__}: {_e}")

    return 1 if n_fail else 0


def _post_hook_ledger(as_of: str) -> dict[str, Any]:
    """把当日 orders CSV 送进 e/e.db（幂等）。返回 status/rows/reason。

    判据只有三条，都能真红：
      1. 当日无 orders 文件 → skipped（不是 failed：那天本来就没指令）；
      2. 跑 e/run_daily.py 非 0 → failed，reason 带尾部输出（不许吞）；
      3. 跑成功后回读 order_trace 当日行数，必须 > 0 且与本次调用后一致（回读一致才算 ok）。
    """
    stamp = as_of.replace("-", "")
    orders = ROOT / "d" / "out" / f"orders_{stamp}.csv"
    if not orders.is_file():
        return {"status": "skipped", "rows": 0,
                "reason": f"当日无指令文件 {orders.name}（本来就没发单）",
                "orders_file": None}
    rc, out = _run_cmd([sys.executable, "e/run_daily.py", "--date", as_of,
                        "--orders", str(orders)], timeout=600)
    if rc != 0:
        return {"status": "failed", "rows": None, "reason": _tail(out, 8),
                "orders_file": str(orders.relative_to(ROOT)), "exit": rc}
    try:
        import sqlite3
        conn = sqlite3.connect(str(ROOT / "e" / "e.db"))
        n = conn.execute("select count(*) from order_trace where trade_date=?",
                         (as_of,)).fetchone()[0]
        conn.close()
    except Exception as exc:                                    # noqa: BLE001
        return {"status": "failed", "rows": None,
                "reason": f"回读 order_trace 失败：{type(exc).__name__}: {exc}",
                "orders_file": str(orders.relative_to(ROOT)), "exit": rc}
    if n <= 0:
        return {"status": "failed", "rows": 0,
                "reason": "run_daily 返回 0 但 order_trace 当日仍 0 行（假成功）",
                "orders_file": str(orders.relative_to(ROOT)), "exit": rc}
    return {"status": "ok", "rows": n, "orders_file": str(orders.relative_to(ROOT)),
            "exit": rc, "reason": "指令已入账且回读一致"}


def _guard_backfill(as_of: str, force: bool, resume: bool = False) -> str | None:
    """补跑历史日时，禁止静默清空已有的 state 文件。

    为什么要有这道闸：`_run` 的非 resume 分支会先 flush 一份空记录（pipeline.py
    「非 resume：先清空」），把 state/pipeline/<as_of>.json 里原有的九步历史结果
    全部抹掉。2026-11-29 晚对 11-27/11-28 的补跑正是这样把历史记录覆盖掉的：
    11-27 变成 7 ok + 2 skipped（flow/ingest 是当日采集，补跑必 skip），11-28
    只剩 1 步。历史日的采集步根本无法重跑（没有历史快照），补跑只会让记录变差。

    规则（精确到不误伤）：
    · as_of == 今天（北京时间）→ 永远放行（当日重跑本来就是设计）。
    · state 文件不存在 → 放行（首次补跑，auto-ingest D2-6 依赖这条路）。
    · --dry-run 不写盘 → 放行。
    · --resume → 放行（不先清空，只补缺的步，是历史日修复的推荐路径）。
    · 已有文件且非 --force 且非 --resume → 拒绝（exit 2）：
      要增量补齐缺的步用 --resume，确认要覆盖用 --force-backfill。
    返回 None 表示放行，返回字符串为拒绝原因。
    """
    if as_of == _today_bj():
        return None
    if not _state_path(as_of).exists():
        return None
    if force or resume:
        return None
    return (
        f"补跑守卫：state/pipeline/{as_of}.json 已存在，非 --resume 的补跑会先清空"
        f"它再逐步覆盖——历史日的 flow/ingest 采集步无法重跑（只有当日快照），"
        f"覆盖只会让记录变差。要增量补齐缺的步加 --resume；确认覆盖加 --force-backfill。"
    )


def _ensure_calendar(today: dt.date) -> str:
    """日更第 0 步：交易日历必须是「今天构建的」，否则现场重建；重建不成 → 硬失败。

    为什么放在管线里而不是靠人记得跑
    --------------------------------
    2026-12-04 实测：日历停在 2026-12-03，于是 `is_trade_day('2026-12-04')` 直接返回
    **False** ——「日历里没有」被当成了「这一天不是交易日」。
    所有基于日历的判断（f 步新鲜度、`expect_as_of`、本轮新加的 f 步硬失败）都会因此静默放行。
    而全项目此前 **0 处** `rebuild=True`：日历维护完全挂在人的记性上。

    判据只看一件事：`meta.generated_at` 是不是今天。不想用「末日 < 今天」——
    周末/节假日末日永远小于今天，会把「正常」判成「过期」，每天白重建一次。
    """
    from d import trade_cal

    try:
        cal, note = trade_cal.ensure_fresh(today)
    except Exception as exc:                                    # noqa: BLE001
        raise RuntimeError(f"读不到/建不出当天有效的交易日历：{type(exc).__name__}: {exc}") from exc
    return note


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description="D 九步数据流水线（单入口）")
    ap.add_argument("--as-of", default=dt.date.today().isoformat(), help="YYYY-MM-DD（默认今天）")
    ap.add_argument("--only", default="", help="只跑某些步：按 stage 前缀，如 f / gate / collect；逗号分隔")
    ap.add_argument("--resume", action="store_true", help="读 state json，跳过上次 status=ok 的步")
    ap.add_argument("--force-backfill", action="store_true",
                    help="补跑历史日且 state 已存在时，确认清空覆盖（默认拒绝）")
    ap.add_argument("--dry-run", action="store_true", help="只打印计划，不执行")
    a = ap.parse_args(argv)

    try:
        as_of = dt.date.fromisoformat(a.as_of).isoformat()
    except ValueError:
        print(f"--as-of 不是合法日期：{a.as_of}（要 YYYY-MM-DD）", file=sys.stderr)
        return 2

    picked = _select(a.only)
    if not picked:
        print(f"--only {a.only} 没匹配到任何步骤；可用 stage："
              f"{sorted({s['stage'] for s in STEPS})}，key：{ORDER}", file=sys.stderr)
        return 2

    if a.dry_run:
        _print_plan(as_of, picked)
        print("\n--dry-run：未执行、未写 state")
        return 0

    blocked = _guard_backfill(as_of, a.force_backfill, a.resume)
    if blocked:
        print(blocked, file=sys.stderr)
        return 2

    # 第 0 步：日历先自证有效，再谈九步。失败一律非零退出（不许用旧日历继续）。
    try:
        print(f"[0/9] calendar 交易日历 {_ensure_calendar(dt.date.today())}")
    except Exception as exc:                                    # noqa: BLE001
        print(f"[FATAL] 交易日历无效：{type(exc).__name__}: {exc}", file=sys.stderr)
        return 3

    return _run(as_of, picked, a.resume, subset=(set(picked) != set(ORDER)))


if __name__ == "__main__":
    try:
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    except Exception:                       # noqa: BLE001 —— 老终端不支持就算了
        pass
    sys.exit(main())
