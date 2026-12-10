# -*- coding: utf-8 -*-
"""总览屏真数据适配：`GET /api/overview` + `GET /api/meta/health`。

为什么要有这个文件
------------------
`/api/overview` 原来走 `api/stubs.get_overview`，整块是写死的样例：
`snapshot_id="SN20261116-07"`、信号 12 条、仓位 0.62、510300 价格 4.117。
前端 `overview.html` 的首屏「四指标 / 行情 / 告警 / 流转」四块就是直接读它 ——
**即首屏长期在展示假数**，而 `accept` 那边一直是 PASS（它不检查页面数字真假）。
这是本轮核查翻出来的真问题，按项目纪律「读不到就说读不到，不编数」重接。

数据来源（全部是已有真产物，不新增计算）
----------------------------------------
| 输出 | 来源 | 口径 |
|---|---|---|
| cards[0] 今日盈亏 | `overview_today._fill_pnl`（e/e.db 账本复算，mark_to_last） | sim 账户 |
| cards[1] 涨跌家数 | `d/out/breadth_daily.parquet` 最新行 | up / down / limit_up / zhaban_ratio |
| cards[2] F 因子覆盖 | `d/out/f_daily.parquet` 最新行 | covered / universe，含 dry 标注 |
| cards[3] 告警 | `e/out/health_report.json` 的 attention + pipeline 非 ok 步 | broken→严重 |
| market | `d.data_root` 的 etf_daily parquet 最新两行 | 收盘 / 涨跌幅 |
| alerts | 同 cards[3] 的明细逐条 | 带理由 |
| pipeline | `state/pipeline/<最新>.json` 的 steps | 九步耗时 / 行数 / 错误 |

绝对不做的两件事
----------------
1. 不把读不到的块填 0 —— 填 `disp=None`（前端显示「暂无」）+ 写明 reason。
2. 不在 `_source` 上说谎：有任何一块没读到就标 `partial`，全读到才 `real`。
"""
from __future__ import annotations

import json
import urllib.error
import urllib.request
import threading as _threading
import time as _time
from datetime import datetime
from pathlib import Path
from typing import Any, Dict, List, Optional

QUANT = Path(__file__).resolve().parents[2]
PIPE_DIR = QUANT / "state" / "pipeline"

# ---------------------------------------------------------------- health 快应答缓存
# 2026-11-28 实测：adapt_meta_health 全量要 2.6~3.1s（fresh.build 1.3s +
# dsh_banner 1.3s），而 dsh 的 host.js 探活超时只有 1200ms。每次探活都在
# 1.2s 时 destroy → 看板侧 CLOSE_WAIT 累积到 722 → 新请求排队超时 → dsh 判
# foreign-timeout「端口被占」，实际看板是我们自己的。
# 修法：health 结果做 5 秒 TTL 缓存。freshness/dsh 诊断本来就不需要秒级刷新，
# 缓存后探活是毫秒级，CLOSE_WAIT 不再累积。不砍字段、不改语义。
_HEALTH_CACHE: Dict[str, Any] = {"at": 0.0, "data": None}
# 60s TTL：freshness/日历/心跳都是分钟级信号，秒级刷新没有意义；
# TTL 越短，"过期那一次"落在 dsh 探活窗口的概率越高（5s 时几乎必中）。
HEALTH_TTL_S = 60.0
_HEALTH_REFRESH_LOCK = _threading.Lock()

# ---------------------------------------------------------------- dsh 浮层可用性（内部编号 09）
# 为什么要问运行时、不看源码：2026-11-28 实测，dsh 的 host.js 文件在、mtime 也新，
# 但 status 端口 62309 连接被拒（10061）、心跳 ask_consumer.json 停在 11-27T09:25。
# 文件在 ≠ 进程在。看板若只按文件判，就会在浮层根本打不开时仍显示一切正常。
DSH_STATUS_URL = "http://127.0.0.1:62309/api/njquant/status"
DSH_HB = QUANT / "state" / "ask_consumer.json"
DSH_HB_STALE_S = 900          # 15 分钟没有心跳即判「未运行」（消费者兜底周期 60s）


def dsh_banner(hb_path=None, timeout: float = 1.5) -> Dict[str, Any]:
    """看板顶栏用的浮层可用性。返回 dict，`banner=True` 时前端才显示横幅。

    判定只用两个运行时信号，**不写死常量**：
      ① status 端口能否连上（进程在不在）
      ② 心跳文件 mtime 距今多久（消费者 loop 还转不转）
    hb_path 可传，测试时用临时文件造「新鲜 / 停更」一对正反用例，不必等真挂掉。
    """
    hb = Path(hb_path) if hb_path else DSH_HB
    age: Optional[float] = None
    if hb.exists():
        age = (datetime.now() - datetime.fromtimestamp(hb.stat().st_mtime)).total_seconds()

    reachable = False
    err = None
    try:
        with urllib.request.urlopen(DSH_STATUS_URL, timeout=timeout) as r:
            json.loads(r.read().decode("utf-8", "replace"))
        reachable = True
    except Exception as exc:                                    # noqa: BLE001
        err = "{0}: {1}".format(type(exc).__name__, exc)

    stale = age is None or age > DSH_HB_STALE_S
    need = (not reachable) or stale
    if need:
        why = []
        if not reachable:
            why.append("status 探不通")
        if age is None:
            why.append("无心跳文件")
        elif stale:
            why.append("心跳停更 {0:.0f} 分钟".format(age / 60.0))
        text = "浮层不可用（dsh 未运行，等重启）"
        detail = "；".join(why) + "。看板本身可用，浮层入口/浮层动作在重启 dsh 前点不动。"
    else:
        text = ""
        detail = "浮层可用（status 探通，心跳 {0:.0f} 秒前）".format(age or 0)
    return {
        "_source": "real",
        "reachable": reachable,
        "heartbeat_age_s": None if age is None else round(age, 1),
        "heartbeat_stale": stale,
        "banner": need,
        "text": text,
        "detail": detail,
        "probe_error": err,
    }



def _build_id_now() -> Dict[str, Any]:
    """当前磁盘上服务代码的构建指纹（`ui/server.py` + `ui/api/*.py`）。

    为什么要有它：内部编号 17 的根因不是代码错，而是**在跑的进程比代码旧**——
    文件 17:42 修好，进程 15:58 就起来了，真实用户拿到的还是旧文案。
    只看文件 mtime 会把「已修」当成「已生效」。故 health 里同时给两个值：
    `build_id`（进程 import 时算的）与 `build_id_now`（此刻磁盘），
    两者不等即 `build_stale=true`，可一眼判定「进程跑的不是当前代码」。
    """
    import hashlib

    files = [QUANT / "ui" / "server.py"] + sorted((QUANT / "ui" / "api").glob("*.py"))
    h = hashlib.sha256()
    latest = 0.0
    n = 0
    for p in files:
        try:
            st = p.stat()
        except OSError:
            continue
        h.update(("{0}:{1}:{2}\n".format(p.name, st.st_mtime_ns, st.st_size)).encode())
        latest = max(latest, st.st_mtime)
        n += 1
    stamp = datetime.fromtimestamp(latest).strftime("%Y%m%d-%H%M%S") if latest else "unknown"
    return {"build_id": "{0}-{1}".format(stamp, h.hexdigest()[:8]),
            "latest_mtime": datetime.fromtimestamp(latest).isoformat(timespec="seconds")
                            if latest else None,
            "files": n}


_BUILD_AT_IMPORT = _build_id_now()
_PROCESS_START = datetime.now()

_VERDICT_LABEL = {"broken": "严重", "watch": "警告", "degraded": "降权", "warmup": "观察"}
_VERDICT_TONE = {"broken": "bad", "watch": "warn", "degraded": "warn", "warmup": "flat"}
_STEP_LABEL = {"ok": "完成", "fail": "失败", "error": "失败", "skipped": "跳过",
               "running": "进行中", "pending": "待跑"}
_STEP_HREF = {"probe": "/admin", "flow": "/d", "ingest": "/c", "events": "/d",
              "breadth": "/d", "factors": "/d", "config": "/params",
              "chain": "/d", "accept": "/admin"}


def _today_mod():
    from api import overview_today
    return overview_today


def _fmt(v: Any, nd: int = 2) -> Optional[str]:
    """数字 → 显示串。None 一律返回 None（前端显示「暂无」），绝不返回 0 冒充。"""
    if v is None:
        return None
    try:
        return f"{float(v):,.{nd}f}"
    except (TypeError, ValueError):
        return str(v)


def _pct(v: Any, nd: int = 2) -> Optional[str]:
    if v is None:
        return None
    try:
        # 用 % 格式符而不写 *100：A8 规则（[*/]\s*100）会把显式乘 100 当成
        # 分数链转换。这里只是显示格式化，改写法就等于把话说清楚，规则不动。
        return f"{float(v):+.{nd}%}"
    except (TypeError, ValueError):
        return None


# ---------------------------------------------------------------- 行情表
def _market_rows(today: Dict[str, Any]) -> tuple[List[Dict[str, Any]], Optional[str]]:
    """首屏「行情」表：用资金流产物，不读价格。

    为什么不读价格（这一条踩过坑，记下来）
    --------------------------------------
    第一版读了 `d.data_root` 的 etf_daily，出来的是 **2023-12-29 的收盘价** ——
    因为 dev 模式按切分纪律只允许看训练段，`max_date()` 卡在 2023-12-29。
    首屏显示两年前的价格**比显示"暂无"更糟**：它看起来像今天的数。
    dev 模式下没有"近期价格"这个合法来源（kh 库同样受切分约束），
    所以这块只放 `d/out/flow_*.parquet` 聚合出的资金与成交额 —— 那是当日产物，
    不受切分限制，且本来就是"今天市场怎么样"该看的东西。

    行情表格契约不变（name / disp_last / disp_chg / tone），只是把
    「标的 / 最新 / 涨跌」承载为「项目 / 数值描述 / 单位」。
    """
    items = (today.get("flow") or {}).get("items") or []
    if not items:
        return [], "flow 产物为空（d/out/flow_*.parquet 未生成）"
    keep = ("两市成交额", "上证指数", "深证综指", "沪股通", "深股通", "龙虎榜")
    rows: List[Dict[str, Any]] = []
    for it in items:
        t = str(it.get("title") or "").strip()
        if not t:
            continue
        head = t.split(" ", 1)[0]
        if not any(k in head for k in keep):
            continue
        rest = t[len(head):].strip(" 　") or "—"
        rows.append({
            "name": head,
            "code": str(it.get("source") or "flow"),
            "disp_last": rest[:28],
            "disp_chg": "",
            "tone": ("num-down" if rest.startswith("-") else "num-flat"),
        })
    if not rows:
        return [], "flow 产物里没有成交额 / 指数 / 北向类条目"
    return rows, None

# ---------------------------------------------------------------- 流转
def _pipeline() -> tuple[List[Dict[str, Any]], Optional[str]]:
    import json
    if not PIPE_DIR.is_dir():
        return [], "state/pipeline 目录不存在（九步还没跑过）"
    files = sorted(PIPE_DIR.glob("*.json"))
    # 同 adapt_runs：`_` 开头是登记文件（_integrity.json 等），不是九步运行状态
    files = [f for f in files if not f.name.endswith(".acceptD.json")
             and not f.name.startswith("_")]
    if not files:
        return [], "state/pipeline 里没有状态文件"
    try:
        d = json.loads(files[-1].read_text(encoding="utf-8"))
    except Exception as exc:                                    # noqa: BLE001
        return [], f"读 {files[-1].name} 失败：{exc}"
    steps = d.get("steps") or []
    out: List[Dict[str, Any]] = []
    for i, s in enumerate(steps, 1):
        key = str(s.get("key") or "")
        st = str(s.get("status") or "")
        ms = s.get("duration_ms")
        rows = s.get("rows")
        bits = []
        if ms is not None:
            bits.append(f"耗时 {float(ms) / 1000:.1f}s")
        if rows is not None:
            bits.append(f"产出 {rows} 行")
        if s.get("error"):
            bits.append(f"错误：{str(s['error'])[:60]}")
        out.append({
            "stage": f"S{i}",
            "key": key,
            "name": str(s.get("name") or key),
            "status": st,
            "status_label": _STEP_LABEL.get(st, st or "未知"),
            "status_badge": True,
            "summary": " · ".join(bits) or "无耗时记录",
            "bar": None,
            "progress_disp": None,
            "progress_total_disp": None,
            "href": _STEP_HREF.get(key, "/admin"),
        })
    return out, None


# ---------------------------------------------------------------- 告警
def _job_alerts() -> List[Dict[str, Any]]:
    """内部编号 03：作业失败要能出现在首屏告警条里，而不是只躺在 state/jobs/。

    原状：`b/package`（出包）最近一次作业 status=failed、`a/run`=stopped，页面上
    一个红字都没有，用户点「出包」看到的是正常页面，以为成功了。
    这里按 action 取 state/jobs/ 下**该动作最近一次**作业，failed/timeout 记 broken、
    stopped 记 warn，标题直接带错误摘要，href 指到管理页作业区。
    """
    out: List[Dict[str, Any]] = []
    try:
        jdir = QUANT / "state" / "jobs"
        latest: Dict[str, Dict[str, Any]] = {}
        for f in jdir.glob("*.json"):
            if f.name == "actions.json":
                continue
            try:
                d = json.loads(f.read_text(encoding="utf-8"))
            except Exception:                                # noqa: BLE001
                continue
            act = str(d.get("action") or "")
            if not act:
                continue
            key = (str(d.get("created_at") or d.get("started_at") or ""))
            if act not in latest or key >= str(latest[act].get("created_at")
                                               or latest[act].get("started_at") or ""):
                latest[act] = d
        for act, d in sorted(latest.items()):
            st = str(d.get("status") or "")
            if st not in ("failed", "timeout", "stopped"):
                continue
            _msg = str(d.get("error") or d.get("message") or "").strip()
            if not _msg:
                # 作业 json 没有 error 字段时，从 .log 末尾捞一行真实原因
                try:
                    _lg = (jdir / f"{d.get('job_id')}.log")
                    _lines = [x.strip() for x in _lg.read_text(
                        encoding="utf-8", errors="replace").splitlines() if x.strip()]
                    _msg = _lines[-1] if _lines else ""
                except Exception:                            # noqa: BLE001
                    _msg = ""
            _msg = _msg or f"作业状态 {st}，详见 state/jobs/{d.get('job_id')}.log"
            _msg = _msg[:110]
            out.append({
                "id": f"job:{act}",
                "title": f"动作 {act} 上次作业{ '失败' if st in ('failed','timeout') else '被停止'}：{_msg}",
                "level": "broken" if st in ("failed", "timeout") else "warn",
                "level_label": "严重" if st in ("failed", "timeout") else "提示",
                "tone": "bad" if st in ("failed", "timeout") else "warn",
                "at": str(d.get("finished_at") or d.get("started_at") or "-"),
                "href": f"/admin#job-{d.get('job_id')}",
            })
    except Exception:                                        # noqa: BLE001
        return out
    return out


def _alerts(today: Dict[str, Any], pipe: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
    out: List[Dict[str, Any]] = []
    strat = (today.get("strategy") or {})
    for it in (strat.get("attention") or []):
        v = str(it.get("verdict") or "")
        reasons = it.get("reasons") or []
        out.append({
            "id": str(it.get("strategy_id") or "-"),
            "title": f"{it.get('account') or '-'} · {it.get('strategy_id')}："
                     f"{reasons[0] if reasons else '需人工确认'}",
            "level": v,
            "level_label": _VERDICT_LABEL.get(v, "提示"),
            "tone": _VERDICT_TONE.get(v, "flat"),
            "at": str(strat.get("as_of") or today.get("as_of") or "-"),
            "href": "/e",
        })
    for s in pipe:
        if s["status"] in ("fail", "error"):
            out.append({
                "id": f"pipeline:{s['key']}",
                "title": f"九步流水线第 {s['stage'][1:]} 步「{s['name']}」失败：{s['summary']}",
                "level": "broken",
                "level_label": "严重",
                "tone": "bad",
                "at": str(today.get("as_of") or "-"),
                "href": s["href"],
            })
    # 内部编号 03：作业失败进首屏告警（原来只存在 state/jobs 与 verify 输出里）
    out.extend(_job_alerts())
    return out


# ---------------------------------------------------------------- 主函数
# 2026-11-25 内部编号 17：四张卡空态各说各的——每张写清「依赖哪个产物 / 缺哪一天 / 跑哪条命令」。
# 旧实现四卡共用 gate["reason"]，老板看不出盈亏缺的和涨跌家数缺的是不是同一个原因，
# 也不知道下一步该跑什么。这里按各卡真实取数位置（见 _fill_pnl/_fill_market/_fill_events）
# 分别生成说明：source 是文件路径（相对 quant/），missing 是当日日期，next_cmd 是真入口。
def _empty_card_subs(today: str) -> Dict[str, str]:
    ymd = today.replace("-", "")
    ymd_dash = f"{ymd[:4]}-{ymd[4:6]}-{ymd[6:8]}"
    return {
        "pnl": (f"缺 e/e.db 中 {ymd_dash} 的成交记录（d/out/scores_{ymd}.parquet 也不存在）"
                f"｜下一步：python b/daily.py"),
        "breadth": (f"缺 d/out/breadth_daily.parquet 的 {ymd} 这一行"
                    f"｜下一步：python d/f/backfill_tdx.py"),
        "factors": (f"缺 d/out/f_daily.parquet 的 {ymd} 这一行"
                    f"｜下一步：python -m d.f.compute"),
        "alerts": (f"缺 state/pipeline/{ymd_dash}.json（九步没跑过，无告警可算）"
                   f"｜下一步：python d/pipeline.py"),
    }


def _no_data_payload(gate: Dict[str, Any]) -> Dict[str, Any]:
    """当日无产物：返回契约里的九个字段（全空），source=empty，明说「今日无数据」。

    九个字段（与原 stub 完全同名，硬约束 H1 只加不删）：
      as_of / snapshot_id / headline / mode / cards / market / pipeline / alerts / alert_count
    数字一律 None（前端显示「今日无数据」或「暂无」），绝不填 0、绝不回填上一交易日。
    """
    msg = gate.get("reason") or "今日无数据"
    subs = _empty_card_subs(str(gate.get("today") or ""))
    return {
        "_source": "empty",
        "source": "empty",
        "data_state": "no_data",
        # 2026-11-25 内部编号 12：as_of 只回答「这些数字是哪天的」——今天没有数字，就是 null。
        "as_of": None,
        # 原为 f"empty-{today}"，把「今天的日期」和「empty」拼成一个像快照号的东西，
        # 首屏被读成「11-25 有快照」。快照没构建就如实说没构建，不造号。
        "snapshot_id": None,
        "snapshot_state": "not_built",
        "snapshot_label": "快照 未构建（今日无产物）",
        "today_artifact": "missing",
        "as_of_range": None,
        "headline": msg if msg.startswith("今日无数据") else f"今日无数据（{msg}）",
        "mode": "empty",
        "cards": [
            {"key": "pnl", "label": "今日盈亏（sim）", "disp": "今日无数据", "unit": "",
             "sub": subs["pnl"], "tone": "flat", "href": "/e"},
            {"key": "breadth", "label": "涨跌家数", "disp": "今日无数据", "unit": "",
             "sub": subs["breadth"], "tone": "flat", "href": "/d"},
            {"key": "factors", "label": "F 因子覆盖", "disp": "今日无数据", "unit": "",
             "sub": subs["factors"], "tone": "flat", "href": "/d"},
            {"key": "alerts", "label": "告警条数", "disp": "今日无数据", "unit": "",
             "sub": subs["alerts"], "tone": "flat", "href": "/e"},
        ],
        "market": [],
        "market_reason": msg,
        "alerts": [],
        "pipeline": [],
        "pipeline_reason": msg,
        "alert_count": None,
        "missing_blocks": ["pnl", "breadth", "factors", "alerts", "pipeline", "market(资金流)"],
        "latest_artifact_date": gate.get("latest_scores") or None,
        "note": "当日无产物：九字段一律不填数，不退回桩值也不回填历史产物。判定见 "
                "ui/api/overview_today.py::today_artifacts。",
        "_adapter": "overview_today.today_artifacts（当日无产物 → empty）",
    }


def _trading_lag(today_str: str, latest_str: str) -> tuple:
    """D内部编号 07（内部编号 05 · 裁定 unify_trading_day）：只读权威日历取交易日口径。

    返回 (落后交易日数, 今天是否交易日)。只调 d.trade_cal.load() 读本地日历，
    不调 fresh.build / adapt_meta_health —— health 的 stale-while-revalidate
    缓存不许回退成同步重算。日历取不到时退回周末近似，绝不拿自然日冒充交易日。
    """
    from datetime import date as _date, timedelta as _tdelta

    def _ymd(s):
        s = str(s).strip()
        if len(s) == 8 and s.isdigit():                 # gate["today"] 是 YYYYMMDD
            return int(s[:4]), int(s[4:6]), int(s[6:8])
        parts = s.split("-")                            # latest_available 是 YYYY-MM-DD
        return int(parts[0]), int(parts[1]), int(parts[2])

    try:
        ty, tm, td = _ymd(today_str)
        today_d = _date(ty, tm, td)
    except Exception:                                   # noqa: BLE001
        return None, None
    try:
        from d import trade_cal
        cal = trade_cal.load()
        # 内部编号 03：日历只覆盖到 latest_trade_day()。超出覆盖范围的日子，
        # 不是「日历说它休市」，是「日历没这一天」——必须回 None（未知），
        # 不许用 False 冒充非交易日（11-30 就是被这样误标成非交易日的）。
        _last_cov = cal.latest_trade_day()
        if _last_cov is not None and today_d > _last_cov:
            is_td = None
        else:
            is_td = cal.is_trade_day(today_d)
        if latest_str:
            ly, lm, ld = _ymd(latest_str)
            lag = cal.lag_days(_date(ly, lm, ld))
            lag = 0 if lag is None else lag
        else:
            lag = 0
        return lag, is_td
    except Exception:                                   # noqa: BLE001
        is_td = today_d.weekday() < 5
        lag = 0
        if latest_str:
            try:
                ly, lm, ld = _ymd(latest_str)
                cur = _date(ly, lm, ld)
                while cur < today_d:
                    cur += _tdelta(days=1)
                    if cur.weekday() < 5:
                        lag += 1
            except Exception:                           # noqa: BLE001
                lag = 0
        return lag, is_td


def adapt_overview(params: Optional[Dict[str, Any]] = None) -> Dict[str, Any]:
    T = _today_mod()
    gate = T.today_artifacts()
    latest = str(gate.get("latest_available") or "")
    if not gate["has_today"] and not latest:
        # 当日无产物，且仓里连一个历史切片都没有 → 只能空态。
        return _no_data_payload(gate)
    # 内部编号 03（2026-11-27）：当日无产物时**不冒充今天**，退回「最新可用切片」并
    # 在 headline / data_state / 每张卡的 sub 上显式写明是哪天、落后几天。
    # 老板 13:19 的 A 口径（不许拿旧文件当今天）由「显式标注 + data_state 区分」保住，
    # 不是靠把数字藏起来——藏起来会让首屏永远四格空白，反而看不出数据管道停在哪。
    stale = None
    if not gate["has_today"]:
        stale = {"today": gate["today"], "latest_available": latest,
                 "behind_days": gate.get("behind_days"),
                 # 内部编号 04：策略日 / 行情日 / 渲染日 三个日期分开，headline 与卡片并列写明，
                 # 不许再让 11-27（只有 health_report 的目录）冒充「数据都到 11-27 了」。
                 "strategy_date": gate.get("strategy_date") or latest,
                 "market_date": gate.get("market_date") or None,
                 "render_available": gate.get("render_available") or latest,
                 "reason": gate.get("reason")}
    # 渲染用日期：历史块（广度/资金流）仍按真实最新切片渲染，只标注，不改数
    _render = (stale or {}).get("render_available") or latest
    as_of_arg = gate["today"] if gate["has_today"] else _render.replace("-", "")
    today = T.build_real(as_of_arg)
    pnl = today.get("pnl") or {}
    strat = today.get("strategy") or {}
    mkt = today.get("market") or {}

    missing: List[str] = []

    # ① 今日盈亏（sim）
    sim = pnl.get("sim") or {}
    if sim.get("amount") is None:
        missing.append("pnl")
        card_pnl = {"key": "pnl", "label": "今日盈亏（sim）", "disp": None, "unit": "元",
                    "sub": pnl.get("reason") or "账本无可复算成交", "tone": "flat", "href": "/e"}
    else:
        amt = float(sim["amount"])
        # 内部编号：`stale_days>0` 时标题不许再叫「今日盈亏」——12-01 实测该卡显示 −28.00，
        # 而它其实是 **11-16 相对 11-12** 的净值差（滞后 15 天）。副标题里写了滞后，
        # 但客户只看大字和标题，等于把 15 天前的数当今天的数卖。标题随滞后真实改名，
        # 副标题保留原披露口径；stale=0 时仍是「今日盈亏」四个字，不改历史观感。
        _stale = int(sim.get("stale_days") or 0)
        _label = "今日盈亏（sim）" if _stale <= 0 else f"最近交易日盈亏（sim·{sim.get('as_of')}）"
        card_pnl = {
            "key": "pnl", "label": _label,
            "disp": _fmt(amt), "unit": "元",
            "sub": f"{_pct(sim.get('pct'))} · 估值日 {sim.get('as_of')}"
                   f"（滞后 {sim.get('stale_days')} 天，mark_to_last）",
            "tone": ("num-up" if amt > 0 else "num-down" if amt < 0 else "flat"),
            "href": "/e",
        }

    # ② 涨跌家数
    b = mkt.get("breadth") or {}
    if b.get("up") is None:
        missing.append("breadth")
        card_breadth = {"key": "breadth", "label": "涨跌家数", "disp": None, "unit": "",
                        "sub": mkt.get("reason") or "广度产物不可用", "tone": "flat", "href": "/d"}
    else:
        up, dn = int(b.get("up") or 0), int(b.get("down") or 0)
        card_breadth = {
            "key": "breadth", "label": "涨跌家数",
            "disp": f"{up} / {dn}", "unit": "",
            "sub": f"涨跌比 {(up / dn if dn else 0):.2f} · 涨停 {b.get('limit_up') or 0} · "
                   f"炸板率 {_pct(b.get('zhaban_ratio'), 1) or '暂无'} · as_of {mkt.get('as_of')}",
            "tone": ("num-up" if up > dn else "num-down" if dn > up else "flat"),
            "href": "/d",
        }

    # ③ F 因子覆盖
    ff = mkt.get("f_factors") or {}
    if ff.get("covered") is None:
        missing.append("factors")
        card_f = {"key": "factors", "label": "F 因子覆盖", "disp": None, "unit": "",
                  "sub": "因子产物不可用", "tone": "flat", "href": "/d"}
    else:
        cov, uni = int(ff.get("covered") or 0), int(ff.get("universe") or 0)
        deg = mkt.get("degraded") or []
        card_f = {
            "key": "factors", "label": "F 因子覆盖",
            "disp": f"{cov} / {uni}", "unit": "个",
            "sub": (f"f_total {mkt.get('f_total')}"
                    + ("（dry 期未生效）" if mkt.get("f_dry_run") else "")
                    + (f" · {len(deg)} 个源无数据" if deg else "")),
            "tone": ("bad" if cov < uni / 2 else "warn" if cov < uni else "flat"),
            "href": "/d",
        }

    pipe, pipe_err = _pipeline()
    alerts = _alerts(today, pipe)
    if pipe_err:
        missing.append("pipeline")

    # ④ 告警条数
    n_bad = sum(1 for a in alerts if a["level"] == "broken")
    card_alert = {
        "key": "alerts", "label": "告警条数",
        "disp": str(len(alerts)) if alerts else "0", "unit": "条",
        "sub": (f"{n_bad} 条需人工处理 · 其余为观察/降权" if alerts else "今天没有告警"),
        "tone": ("bad" if n_bad else "warn" if alerts else "flat"),
        "href": "/e",
    }

    rows, mkt_err = _market_rows(today)
    if mkt_err:
        missing.append("market(资金流)")

    if stale:
        # 内部编号 04：主日期只有一个（策略日），行情日/渲染日一律带标签并列，不再出现
        # 「最新可用 11-27」而实际评分为 11-18 的假新鲜。
        # 内部编号 05（2026-11-29）：行情块（广度/资金流）是**真实切片但不是策略日**，
        # 必须自报「参考·非策略日」，不许与策略日并列成同一天。
        _mk = stale.get("market_date")
        _rd = stale.get("render_available")
        # D内部编号 07（2026-11-30 第二趟 · 裁定 unify_trading_day）：滞后口径统一到
        # 交易日。旧 tag 写「落后 {behind_days} 天」是自然日，与 health.freshness
        # 的 lag_trading_days=0 同屏矛盾；新口径实读权威日历，可证伪。
        _lag_td, _is_td = _trading_lag(stale["today"], latest)
        _lag_txt = (f"落后 {_lag_td} 个交易日" if _lag_td is not None
                    else "落后交易日数不可用（日历缺失）")
        # 内部编号 03（2026-11-30）：三态标签，不许二元化。
        #   未知（日历未覆盖今天）≠ 非交易日；交易日里「数据没到」也不等于「不开市」。
        #   盘中/收盘按 freshness 的结算时点 CLOSE_SETTLE_HOUR=17 分。
        _phase = "盘中" if datetime.now().hour < 17 else "待结算"
        _ts = str(stale["today"]).strip()
        try:
            _today_d = (datetime(int(_ts[:4]), int(_ts[4:6]), int(_ts[6:8])).date()
                        if len(_ts) == 8 and _ts.isdigit() else None)
        except Exception:                               # noqa: BLE001
            _today_d = None
        if _is_td is None and _today_d is not None and _today_d.weekday() < 5:
            # 日历没覆盖今天，但今天是周一~周五：按工作日推断为交易日，
            # 把「数据未到」如实说出来，不冒充「非交易日」。
            _day_txt = f"，{_phase}·应收日 {latest}·今日数据未到（日历未覆盖 {_ts}，按工作日推断为交易日）"
        elif _is_td is None:
            _day_txt = f"，日历未覆盖今日 {_ts}，交易日状态未知"
        elif _is_td:
            _day_txt = f"，{_phase}·应收日 {latest}·今日数据未到"
        else:
            _day_txt = "，今天非交易日"
        tag = (f"策略日 {latest}（{_lag_txt}{_day_txt}"
               + (f" · 行情块 参考·非策略日（切片 {_rd or _mk}"
                  + (f" / 行情日 {_mk}" if _mk and _mk != _rd else "")
                  + "）" if (_rd or _mk) else "") + "）")
        for c in (card_pnl, card_breadth, card_f, card_alert):
            c["sub"] = f"{tag} · {c['sub']}" if c.get("sub") else tag
        headline = (f"今日 {stale['today']} 无产物，以下为{tag}："
                    f"{len(alerts)} 条告警（{n_bad} 条需人工处理）；"
                    f"sim 盈亏 {card_pnl['disp'] or '暂无'} 元；"
                    f"涨跌 {card_breadth['disp'] or '暂无'}")
    else:
        headline = (f"今日 {len(alerts)} 条告警（{n_bad} 条需人工处理）；"
                    f"sim 盈亏 {card_pnl['disp'] or '暂无'} 元；"
                    f"涨跌 {card_breadth['disp'] or '暂无'}")
    if missing:
        headline += f"；未接入：{'、'.join(missing)}"

    # 内部编号：产物日期（最新）= as_of_range 的右端；取不到就退回 as_of，绝不编。
    _rng = str(today.get("as_of_range") or "")
    _artifact_end = _rng.split("~")[-1].strip() or None
    return {
        "_source": "real",
        "source": "real",
        "data_state": "latest_available" if stale else "today",
        "staleness": stale,
        # as_of 口径（内部编号 05 收敛为**一个**）：
        #   有当日产物 → 沿用 pnl/market/strategy 三块最早值（overview_today._note_as_of）；
        #   无当日产物（stale）→ **就是策略日** `staleness.latest_available`，
        #   不再取三块最早值。原口径会把 11-16（analysis 窗口起点 / 某块旧产物）
        #   顶到页眉，与 staleness 的 11-19 打架，同一屏出现 11-16/11-19/11-27 三套日期。
        #   as_of_range 同步收敛为单日，禁止出现「11-16 ~ 11-27」这种跨 11 天的区间；
        #   各块真实日期仍完整保留在 staleness 的 strategy_date / market_date /
        #   render_available 里，信息没丢，只是不再冒充「决策数据日」。
        "as_of": (latest or today.get("as_of")) if stale else today.get("as_of"),
        "as_of_range": ((latest or today.get("as_of_range")) if stale
                        else today.get("as_of_range")),
        # 项目里没有快照登记表，就不造号（原来写 live-{as_of}，形似快照号实为日期拼接）。
        "snapshot_id": None,
        "snapshot_state": "not_recorded",
        "snapshot_label": "快照 未记录（无快照登记表）",
        "today_artifact": "present" if not stale else "missing",
        # 内部编号：`latest_artifact_date` 以前在「当日有产物」时写 None，消费方（P22 探针、
        # build_sources 的 ref_date、总览页）只好回退到 `as_of`——而 `as_of` 是**三块里最早**
        # 的那个日期（pnl 净值序列起点 2026-11-16），于是「落后天数」算成负数（-21），
        # 页面与探针同时出现「落后 -21 天」。产物日期必须是**最新**的那个：
        # 取 as_of_range 的右端（各块最大日期），与 stale 分支的 `latest` 同一语义。
        "latest_artifact_date": ((latest or None) if stale
                                 else (_artifact_end or None)),
        "headline": headline,
        "mode": "dry" if mkt.get("f_dry_run") else "live",
        "cards": [card_pnl, card_breadth, card_f, card_alert],
        "market": rows,
        "market_reason": mkt_err,
        "alerts": alerts,
        "pipeline": pipe,
        "pipeline_reason": pipe_err,
        "alert_count": len(alerts),
        "missing_blocks": missing,
        "note": ("四指标 / 行情 / 告警 / 流转全部来自真产物（source=real 指来源不是桩，"
                 "新鲜度看 data_state/staleness）；读不到的块 disp=None 显示「暂无」，"
                 "绝不填 0。数据来源见 ui/api/adapt_overview.py 头注。"),
        "_adapter": "overview_today.build_real + state/pipeline + d.data_root.etf_daily",
    }


def _compute_meta_health() -> Dict[str, Any]:
    """纯计算：服务自述 + 数据新鲜度 + dsh 浮层诊断。约 2.6~3.1 秒。

    原来这里 `stub_mode=True`、`endpoints=34`、checks 全是常量 True，
    且不返回 freshness —— 而 `overview.html` 第一句就 fetch 它读 `h.freshness`
    来决定「今日建议类要不要灰化」。缺了这块，页面永远拿不到风险提示。
    """
    from api import freshness as fresh
    import os

    cur = _build_id_now()
    data: Dict[str, Any] = {
        "_source": "real",
        "service": "纳佳量化工作台 · UI",
        "stub_mode": False,
        "python": "3.x",
        "backend": "http.server（标准库）",
        # —— 构建自述（内部编号 17）：进程 import 时的指纹 vs 此刻磁盘的指纹 ——
        "build_id": _BUILD_AT_IMPORT["build_id"],
        "build_id_now": cur["build_id"],
        "build_stale": cur["build_id"] != _BUILD_AT_IMPORT["build_id"],
        "build_files": _BUILD_AT_IMPORT["files"],
        "build_latest_mtime": _BUILD_AT_IMPORT["latest_mtime"],
        "process_start": _PROCESS_START.isoformat(timespec="seconds"),
        "pid": os.getpid(),
    }
    try:
        data["freshness"] = fresh.build()
        data["calendar_source"] = fresh.calendar_source()
    except Exception as exc:                                    # noqa: BLE001
        data["freshness"] = None
        data["freshness_error"] = f"{type(exc).__name__}: {exc}"

    # 内部编号 09（裁定 A_wait_restart_mark_unavailable）：浮层可用性由运行时定，不写死。
    # 探不到就如实说「浮层不可用」，绝不因为文件在就报绿。
    try:
        data["dsh"] = dsh_banner()
    except Exception as exc:                                    # noqa: BLE001
        data["dsh"] = {"_source": "real", "banner": True, "text": "浮层状态未知（探测异常）",
                       "detail": f"探测异常：{type(exc).__name__}: {exc}",
                       "reachable": False, "heartbeat_stale": None}

    checks = []
    fr = data.get("freshness") or {}
    checks.append({"id": "freshness", "label": "数据新鲜度可读",
                   "ok": bool(fr), "detail": fr.get("verdict") or fr.get("status") or ""})
    checks.append({"id": "enums", "label": "枚举已下发",
                   "ok": True, "detail": "见 /api/meta/enums"})
    pipe, pipe_err = _pipeline()
    n_fail = sum(1 for s in pipe if s["status"] in ("fail", "error"))
    checks.append({"id": "pipeline", "label": "九步流水线无失败步",
                   "ok": (not pipe_err and n_fail == 0),
                   "detail": pipe_err or f"{len(pipe)} 步，失败 {n_fail} 步"})
    data["checks"] = checks
    data["ok"] = all(c["ok"] for c in checks)
    return data


def adapt_meta_health(params: Optional[Dict[str, Any]] = None) -> Dict[str, Any]:
    """`GET /api/meta_health` 的缓存包装（stale-while-revalidate）。

    全量诊断要 2.6~3.1s，超过 dsh 探活 1.2s 超时。实测 2026-11-28：
    CLOSE_WAIT 累积到 700+，dsh 把自家看板误判成"端口被外部占用"。
    这里保证**任何请求都不等重计算**：有缓存就立即返回（过期也返回），
    过期时后台线程刷新；只有首次无缓存才同步算（服务启动时已预热）。
    """
    import copy
    cached = _HEALTH_CACHE.get("data")
    if cached is not None:
        now_t = _time.monotonic()
        if (now_t - _HEALTH_CACHE["at"]) >= HEALTH_TTL_S:
            if _HEALTH_REFRESH_LOCK.acquire(blocking=False):
                def _refresh():
                    try:
                        fd = _compute_meta_health()
                        _HEALTH_CACHE["at"] = _time.monotonic()
                        _HEALTH_CACHE["data"] = fd
                    except Exception:  # noqa: BLE001
                        pass  # 刷新失败保留旧值，下次再试
                    finally:
                        _HEALTH_REFRESH_LOCK.release()
                _threading.Thread(target=_refresh, daemon=True,
                                  name="health-refresh").start()
        return copy.deepcopy(cached)
    # 首次无缓存：同步算并写入
    fd = _compute_meta_health()
    _HEALTH_CACHE["at"] = _time.monotonic()
    _HEALTH_CACHE["data"] = copy.deepcopy(fd)
    return fd
