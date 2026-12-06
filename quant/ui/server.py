# -*- coding: utf-8 -*-
"""纳佳量化工作台 · 七屏本地服务（纯标准库 http.server）

启动：python ui/server.py --port 8877
浏览器：http://127.0.0.1:8877/

设计要点
--------
1. 路由 = `ROUTES` 精确表（页面 + API）+ `ROUTE_GLOB` 兜底（静态文件 / 未知端点 / 路径容错）
2. API 层是「薄适配」：真实产物存在就读真实产物（quant/d/out/orders_*.csv 等），
   读不到或读失败就退回 `api/stubs.py`，并在响应里用 `source` 字段说明数据来自哪
3. 展示格式化一律交给 `presenter.py`（百分比换算是它的独占职责）
4. 任何端点抛异常都返回 500 + JSON 错误体，前端统一渲染「加载失败 + 重试」
"""

from __future__ import annotations

import argparse
import copy
import csv
import glob
import json
import os
import re
import secrets
import sys
import threading
import time
import traceback
from datetime import datetime
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from typing import Any, Callable, Dict, List, Optional, Tuple
from urllib.parse import parse_qs, unquote, urlparse

BASE = Path(__file__).resolve().parent            # quant/ui
QUANT = BASE.parent                                # quant
sys.path.insert(0, str(BASE))

import presenter  # noqa: E402
from api import stubs  # noqa: E402
from api import overview_today  # noqa: E402  总览屏「今日」端口契约壳（15 号 P0-2 预留件）
from api import overview_brief  # noqa: E402  总览研判：快照 → dsh brief 技能 → 卡片
from api import provenance as provenance_adapt  # noqa: E402
from api import admin as admin_api  # noqa: E402  控制台：巡检 / 数据流 / 参数总控
from api import live_adapters as live  # noqa: E402  第二组真实产物适配器（D/E/A 屏）
from api import config_bridge as cbridge  # noqa: E402  参数真源桥 + 干预队列（含唯一写路径）
from api import param_docs as pdocs  # noqa: E402  参数悬停说明（含"暂无说明"显式标记）
from api import freshness as fresh  # noqa: E402  数据新鲜度：回答「我看到的是哪天的数」
from api import ask as ask_api  # noqa: E402  看板 → dsh 的文件工单通道（路径 C）
from api import param_api  # noqa: E402  参数改动：报告 → 批准 → 写入（65 项全开）
from api import trace_api  # noqa: E402  HR-44 运行追踪（只读 state/run_trace/**）
from api import probe_api  # noqa: E402  探针结果（只读 state/loop/probe_report_*.json，R46）
from api import loop_quality  # noqa: E402  质量闸门一屏（探针/裁定欠账/TU 体检，只读）
# 2026-11-20 第六组：第 1/2 批 stub 端点接真（只读文件，不跑计算）
from api import adapt_meta as meta_adapt  # noqa: E402  meta/enums ← 两份 registry
from api import adapt_b as b_adapt  # noqa: E402  B 屏对拍报告 / 网格空态
from api import adapt_c as c_adapt  # noqa: E402  C 屏类型 / 提问模板 / 预览
from api import adapt_a as a_adapt  # noqa: E402  A 屏任务列表 ← 账本 run
from api import adapt_overview as ov_adapt  # noqa: E402  总览四指标/行情/告警/流转 ← 真产物
from api import strategy_verdict as sv_adapt  # noqa: E402  策略研判 ← d/out/<date>/health_report.json（不依赖 dsh）
from api import adapt_actions as act_adapt  # noqa: E402  五屏动作端点：真调/如实报未接线
from api import adapt_runs as runs_adapt  # noqa: E402  运行记录 / 验收 C 组 / 测试集守卫
from api import pref as pref_api  # noqa: E402  HR-67 主题清单 / 外观偏好（localStorage + /api/pref）
from api import overview_sources as src_api  # noqa: E402  HR-68 总览七块数据源声明（只读）
from api import mining_api  # noqa: E402  HR-70 因子挖掘工具目录（AST 扫描）+ 九步链路（读真实记录）
from api import methods_api  # noqa: E402  HR-71 方法论库出口 + 自由文本 → 未校验骨架（三步闸门）
from api import param_six  # noqa: E402  HR-119 参数六段说明书 + 依赖箭头（缺就标缺）
from api import param_graph  # noqa: E402  NF72 参数依赖图（declared / co_site 两类边分开）
from api import factor_api  # noqa: E402  HR-78 因子分析真算（IC 从 parquet+指数算，不许硬编码）
from api import exposure_api  # noqa: E402  HR-103 四档 λ → 敞口实测（reject/trim 分开）
from api import jobs as jobs_api  # noqa: E402  HR-72 13 动作可点性（控制台表）

SERVER_VERSION = "NajiaUI/0.1.0-w7"
ENUMS = stubs.ENUMS

# ---------------------------------------------------------------------------
# 页面表（P-UI §二）
# ---------------------------------------------------------------------------
PAGES: Dict[str, str] = {
    "/": "pages/overview.html",
    "/a": "pages/mining.html",
    "/b": "pages/convert.html",
    "/c": "pages/pitch.html",
    "/d": "pages/risk.html",
    "/e": "pages/review.html",
    "/help": "pages/help.html",
    # 参数台（设计交接包 07 任务 A 的落点）。文件未产出前访问返回 404，
    # 不静默回落到别的页 —— 缺就报缺，不拿旧页面冒充。
    "/params": "pages/params.html",
    # 控制台（2026-11-18）：全链路巡检 + 当日数据流 + 参数总控
    "/admin": "pages/admin.html",
    # 运行追踪（HR-44，2026-11-30）：读 state/run_trace/<run_id>.json；
    # 无数据显式「本次运行未记录」，不画假图。
    "/trace": "pages/trace.html",
}

STATIC_ROOT = (BASE / "static").resolve()

# r58（R58-PAGE-ROUTE-404）：静态文件名 → 正规路由的别名表。
# 为什么不改 PAGES：正规路由名是七屏契约（/a /b /c /d /e），PAGES 加键会让
# 「页面路由清单」有两个真源；别名只做重定向映射，不产生新路由。
_PAGE_ALIASES: Dict[str, str] = {
    "/mining": "/a",      # mining.html（因子分析·挖掘）
    "/convert": "/b",     # convert.html（通达信转换）
    "/pitch": "/c",       # pitch.html（盘感转策略）
    "/risk": "/d",        # risk.html（风控网关）
    "/review": "/e",      # review.html（绩效复盘）
    "/overview": "/",     # overview.html（总览）
    "/trace/": "/trace",
}

# ---------------------------------------------------------------------------
# 真实产物薄适配（只读；失败即回退 stub，绝不改 d/ 与 e/ 的代码）
# ---------------------------------------------------------------------------
D_OUT = QUANT / "d" / "out"
C_PACKAGES = QUANT / "c" / "packages"
# 修正：健康度报告实际落在 e/out/ 下（e/ 根目录没有这两个文件）。
# 原写法少了一层 out/，导致 adapters_status() 里 "e/report" 的 available 永远是 false。
E_HEALTH = QUANT / "e" / "out" / "health_report.json"           # sim
E_HEALTH_LIVE = QUANT / "e" / "out" / "health_report_live.json"  # live

_CSV_COLUMNS = {
    "symbol": ("symbol", "code", "ts_code", "证券代码", "代码"),
    "name": ("name", "security", "证券名称", "名称"),
    "side": ("side", "action", "方向", "操作"),
    "price": ("price", "价格"),
    "qty": ("qty", "shares", "quantity", "数量"),
    "amount": ("amount", "金额", "成交额"),
    "w_capped": ("w_capped", "weight", "目标权重"),
    "emitted": ("emitted", "是否发单", "发单"),
    "reason": ("suppressed_reason", "reason", "未发单原因", "原因"),
}

_TRUE = {"1", "true", "yes", "y", "是", "已发单", "True"}


def _pick(row: Dict[str, Any], aliases: Tuple[str, ...]) -> Optional[str]:
    for a in aliases:
        if a in row and row[a] not in (None, ""):
            return row[a]
    # 大小写不敏感再试一次
    low = {str(k).lower(): v for k, v in row.items()}
    for a in aliases:
        if a.lower() in low and low[a.lower()] not in (None, ""):
            return low[a.lower()]
    return None


def _f(v: Any) -> Optional[float]:
    try:
        return float(str(v).replace(",", "").replace("%", ""))
    except (TypeError, ValueError):
        return None


def _i(v: Any) -> Optional[int]:
    f = _f(v)
    return None if f is None else int(f)


def _load_json_file(p: Path) -> Optional[Dict[str, Any]]:
    try:
        return json.loads(p.read_text(encoding="utf-8"))
    except Exception:
        return None


def adapt_d_orders(params: Dict[str, Any]) -> Optional[Dict[str, Any]]:
    """quant/d/out/orders_YYYYMMDD.csv 存在则用它，否则返回 None（走 stub）。

    2026-12-03（HR-116）：同时读同一交易日的 limits_*.json 与 sells_*.csv。
    「限制 / 计划 / 分析」三样此前在界面上完全不可见——档位算完就丢、卖单从未产生。
    现在一律从 run_day 落盘的快照读，页面不自己算、也不写死任何数字。
    """
    files = sorted(glob.glob(str(D_OUT / "orders_*.csv")))
    if not files:
        return None
    path = files[-1]
    stamp = ""
    m = re.search(r"orders_(\d{8})\.csv$", path)
    if m:
        stamp = m.group(1)
    rows: List[Dict[str, Any]] = []
    suppressed: List[Dict[str, Any]] = []
    with open(path, "r", encoding="utf-8-sig", newline="") as fh:
        reader = csv.DictReader(fh)
        for raw in reader:
            symbol = _pick(raw, _CSV_COLUMNS["symbol"])
            if not symbol:
                continue
            emitted_raw = _pick(raw, _CSV_COLUMNS["emitted"])
            emitted = True if emitted_raw is None else str(emitted_raw).strip() in _TRUE
            reason = _pick(raw, _CSV_COLUMNS["reason"])
            item = {
                "symbol": symbol,
                "name": _pick(raw, _CSV_COLUMNS["name"]) or symbol,
                "side": (_pick(raw, _CSV_COLUMNS["side"]) or "buy").lower(),
                "price": _f(_pick(raw, _CSV_COLUMNS["price"])),
                "qty": _i(_pick(raw, _CSV_COLUMNS["qty"])),
                "amount": _f(_pick(raw, _CSV_COLUMNS["amount"])),
                "w_capped": _f(_pick(raw, _CSV_COLUMNS["w_capped"])),
                "emitted": emitted,
                "suppressed_reason": reason,
            }
            if emitted:
                rows.append(item)
            else:
                item["reason"] = reason or "unknown"
                item["reason_text"] = reason or "D 侧 CSV 未给出原因"
                suppressed.append(item)
    if not rows and not suppressed:
        return None
    as_of = "未知"
    if stamp:
        as_of = "{0}-{1}-{2}".format(stamp[:4], stamp[4:6], stamp[6:8])

    # 限制 / 分析：run_day 的 limits_*.json（同交易日）。读不到就显式空态，不编数。
    limits_snap = _load_json_file(D_OUT / ("limits_%s.json" % stamp)) if stamp else None
    # 计划（卖单）：主动调仓产出的 sells_*.csv。空文件也要说「0 笔」而不是让页面一片空白。
    sells: List[Dict[str, Any]] = []
    sells_path = D_OUT / ("sells_%s.csv" % stamp) if stamp else None
    sells_note = "当日卖单文件不存在（主动调仓未运行或未接档位）"
    if sells_path and sells_path.is_file():
        with open(sells_path, "r", encoding="utf-8-sig", newline="") as fh:
            for raw in csv.DictReader(fh):
                sells.append({"symbol": raw.get("symbol"), "side": raw.get("side"),
                              "qty": _i(raw.get("qty")), "price": _f(raw.get("price")),
                              "amount": _f(raw.get("amount")), "note": raw.get("note")})
        sells_note = "读自 quant/d/out/" + sells_path.name

    return {
        "as_of": as_of,
        "generated_at": datetime.fromtimestamp(os.path.getmtime(path)).strftime("%Y-%m-%d %H:%M:%S"),
        "orders": rows,
        "suppressed": suppressed,
        "emitted_count": len(rows),
        "suppressed_count": len(suppressed),
        "total_amount": sum(r["amount"] or 0.0 for r in rows),
        "no_auto_trade": True,
        # HR-116：限制（档位/敞口/单票上限/硬顶截断）、分析（逐条依据）、通道（local_csv/manual）
        "limits": limits_snap,
        "limits_missing": (None if limits_snap else
                           "缺 d/out/limits_%s.json：限制与分析无凭据，先跑一次 d 侧 run_day" % stamp),
        "sells": sells,
        "sells_note": sells_note,
        "channel": (limits_snap or {}).get("broker") if limits_snap else None,
        "note": "读自 quant/d/out/" + Path(path).name,
        "_adapter": "d/out/orders_*.csv + limits_*.json + sells_*.csv",
    }


def adapt_c_preview(params: Dict[str, Any]) -> Optional[Dict[str, Any]]:
    """给 C 屏预览附上真实已出包清单（只读目录，不参与渲染逻辑）。"""
    if not C_PACKAGES.is_dir():
        return None
    items = []
    for p in sorted(C_PACKAGES.glob("*/package.json"))[-5:]:
        try:
            meta = json.loads(p.read_text(encoding="utf-8"))
        except Exception:
            continue
        items.append({"package_id": meta.get("package_id"), "rank": meta.get("rank"),
                      "strategy_type": meta.get("strategy_type"),
                      "created_at": meta.get("created_at")})
    if not items:
        return None
    return {"existing_packages": items, "_adapter": "c/packages/*/package.json"}


# 适配器表：presenter_key -> 只接受「能独立产出该端点数据」的适配器
#
# 约定（两组适配器统一遵守）：
#   · 返回 dict  → 用真实数据，响应 source = "real"
#   · 返回 dict 且带 _unavailable=True → 用真实数据，但响应 source = "empty"
#     （用于「产物确认不存在」的空态，与「接口没接」的 stub 区分开）
#   · 返回 None  → 回退 stubs.py，响应 source = "stub"
def adapt_d_config_with_docs(params: Dict[str, Any]) -> Optional[Dict[str, Any]]:
    """参数台真源 + 逐项悬停说明。

    为什么包一层而不是塞进 config_bridge：说明表（d/param_docs.json）与真源是
    两个独立可变的文件，改说明不该触碰读配置的代码。两者拼装只发生在这里，
    且说明缺失会以 `explain.missing=True` 显式暴露（前端据此提示，不静默空白）。
    """
    data = cbridge.adapt_d_config(params)
    if isinstance(data, dict) and data.get("groups"):
        pdocs.attach(data["groups"])
        data["_docs"] = pdocs.stats()
    return data


def api_job_list(params: Dict[str, Any], payload: Optional[Dict[str, Any]] = None) -> Dict[str, Any]:
    """`GET /api/job`：13 个动作清单 + 最近作业（真正的分发在 Handler._handle_job）。

    R47 新增 `last_by_action`：每动作的最近一次 / 最近成功 / 失效小时数。
    面板原来只有 `jobs`（最近 20 条），前端自己按 action 取 max —— 冷门动作的最后
    一次可能被 20 条窗口挤掉，且失败没有时效，3 天前的 404 和 1 分钟前的挂掉同色。
    """
    from api import jobs
    return {"ok": True, "actions": list(jobs.ACTIONS), "jobs": jobs.recent(20),
            "last_by_action": jobs.last_by_action(),
            "server_now": jobs._now()}


def api_job_submit_missing(params: Dict[str, Any],
                           payload: Optional[Dict[str, Any]] = None) -> Dict[str, Any]:
    """`POST /api/job`（缺 action）：明确 400，不猜用户想跑哪个动作。"""
    return {"ok": False, "error_code": "MISSING_ACTION", "_source": "empty",
            "http": 400, "message": "缺少 action；用法 POST /api/job/<action>"}


ADAPTERS: Dict[str, Callable[[Dict[str, Any]], Optional[Dict[str, Any]]]] = {

    "d/orders": adapt_d_orders,
    "provenance": provenance_adapt.adapt_provenance,
    # 2026-11-18 第二组：四块屏从样例数换真数
    "e/report": live.adapt_e_report,
    "d/conflicts": live.adapt_d_conflicts,
    "a/round": live.adapt_a_round,
    # 2026-11-18 第三组：参数台从手抄副本改为读三处真源；干预队列接真产物
    "d/config": adapt_d_config_with_docs,
    "e/interventions": cbridge.adapt_e_interventions,
    # 2026-11-18 第四组：看板提问通道（磁盘是唯一不依赖 dsh 内部 API 的接口）
    "ask": ask_api.handle_get,
    # 2026-11-19 第五组：参数改动待审（三档风险 + 批准记录 + P0 记账）
    "params/tiers": param_api.get_tiers,
    "params/audit": param_api.get_audit,
    # R34-C 单项参数说明：正常路径走适配器（真数据 source=real）；
    # path 缺失/参数不存在时适配器抛 ValueError → 回退到 fn 同样抛 → 400 明确错误。
    "params/explain": param_api.get_explain,
    # 切分点：读当前值 + 改动历史（GET），改值走 set_cutover 强制留痕（POST）
    "params/cutover": param_api.get_cutover,
    # HR-44 运行追踪：读 state/run_trace/<run_id>.json（只读；无记录显式空态）
    "trace": trace_api.get_trace,
    "trace/runs": trace_api.get_runs,
    # 总览研判：读已有结论（不自动发工单，auto 由 ?brief_auto=1 控制）
    "overview/analysis": overview_brief.handle_get,
    # 2026-11-20 第六组：第 1 批——控制台三条**本来就该是 real** 的端点。
    # 它们早就在读磁盘/读 parquet，只因没进白名单而被标成 stub；注册后由
    # 「显式 _source > _unavailable > real」统一判定来源（见 _handle_api）。
    "admin/inspect": admin_api.adapt_inspect,
    "admin/pipeline": admin_api.adapt_pipeline,
    "admin/params": admin_api.adapt_params,
    # 运行记录：每次跑到哪一步 + 最近验收的 C 组逐条 + 测试集有没有被读过
    "runs": runs_adapt.adapt_runs,
    # meta 下拉选项的真源是两份 registry（不再下发手抄样例）
    "meta/enums": meta_adapt.adapt_meta_enums,
    # 第 2 批：只读现有产物即可出数的六条
    "b/report": b_adapt.adapt_b_report,
    "c/types": c_adapt.adapt_c_types,
    "c/template": c_adapt.adapt_c_template,
    "c/preview": c_adapt.adapt_c_preview,
    # HR-71：方法论库的第二个出口（验收命令写的是 /api/c/methods）。
    # 复用 adapt_c._methods()，不另写解析——两份解析必然给出两个数。
    "c/methods": methods_api.get_methods,
    # HR-70：工具目录（ast 扫描）+ 九步链路（读 state/pipeline 真实记录）
    "mining/tools": mining_api.get_tools,
    "mining/pipeline": mining_api.get_pipeline,
    # HR-121 三层：库层（import AST 聚合）+ 数据层（kh/复权 docstring + parquet 元数据）
    "mining/libs": mining_api.get_libs,
    "mining/data": mining_api.get_data,
    # HR-119：六段说明书（悬停气泡只够快查，这里是要能交付的完整说明）
    "params/six": param_six.get_six,
    "params/graph": param_graph.get_graph,
    # HR-78：因子分析三步闭环（真算 IC，不返回编造值）
    "factor/analyze": factor_api.analyze,
    "factor/series": factor_api.series,
    "exposure/levels": exposure_api.get_levels,
    "exposure/chain": exposure_api.chain,       # R50-05 解释链路：λ→三道门→敞口
    "actions/preflight": jobs_api.preflight_all,
    "a/tasks": a_adapt.adapt_a_tasks,
    # 2026-11-20 第七组：首屏四指标与健康度改真数据。
    # /api/overview 原来走 stubs（snapshot_id=SN20261116-07、信号 12 条、510300 价 4.117
    # 全是写死的），而 overview.html 首屏四块直接读它 —— 等于首屏长期在展示假数。
    "overview": ov_adapt.adapt_overview,
    "meta/health": ov_adapt.adapt_meta_health,
    "a/form": act_adapt.adapt_a_form,
    # 未接线动作清单：界面据此置灰并显示命令行替代（原来只有 JSON 里有 why_not_wired）
    "meta/not_wired": act_adapt.not_wired_catalog,
    # M4 作业端点：注册在 ROUTES 里让契约扫描可见；实际分发在 _handle_job
    "job": lambda p: api_job_list(p),
    # HR-67 外观偏好：主题清单 + 当前选择（只读），写走 POST_ADAPTERS["pref"]
    "theme/list": pref_api.get_theme_list,
    "pref": pref_api.get_pref,
    # R46：`/api/probes/latest` 之前只在 ROUTES 里带 fn，**没进 ADAPTERS** →
    # 虽然能出数，但 _handle_api 取不到 adapter，`source` 一路被判成 stub，
    # 于是「端点零 stub 全覆盖」长期报 55/56。probe_api 读的是
    # state/loop/probe_report_*.json（真文件），注册即真，不存在编数路径。
    "probes/latest": probe_api.get_latest,
    # r55：/api/loop/quality 首次落 ROUTES 时忘了登记 ADAPTERS，端点自检立刻报
    # 「69/70 有适配器」——这正是 R46 同型（能出数但 source 被判 stub）。
    # 它读 state/loop 三份真文件，注册即真。
    "loop/quality": loop_quality.get_quality,
}

# POST 端点也需要真实数据（d/preview 是试算，天然是 POST）。
# 单独一张表而不是给 ADAPTERS 加参数：GET 侧签名 (params,) 已在用，
# 混在一起会让 d/orders 之类的既有适配器莫名收到 payload。
POST_ADAPTERS: Dict[str, Callable[[Dict[str, Any], Dict[str, Any]],
                                  Optional[Dict[str, Any]]]] = {
    "d/preview": lambda params, payload: live.adapt_d_preview(
        dict(params or {}, **(payload or {}))),
    # 参数台的保存：原来只改内存 SESS 就回「已写入 trial 账本」，是假保存。
    # 现在真写 d/config.yaml（备份→改写→自校验→失败回滚），改不动的显式拒绝。
    "d/config_save": cbridge.adapt_d_config_save,
    # 看板的「问 dsh」：写工单落盘，dsh 侧消费者处理完写 answer 文件
    "ask_create": ask_api.handle_create,
    # 参数改动待审：报告 / 批准 / 写入。签名统一 (params, payload)。
    "params/report": param_api.post_report,
    "params/approve": param_api.post_approve,
    "params/apply": param_api.post_apply,
    "params/cutover": param_api.post_cutover,
    # 总览研判：把当日快照写成 brief 技能工单（幂等，当日已有则不重复建）
    "overview/analysis/request": overview_brief.handle_request,
    # 控制台唯一写路径：真写 d/config.yaml（备份→改写→自校验→失败回滚）。
    # apply_preset 签名本来就是 (params, payload)，可直接进这张表。
    # key 必须与 ROUTES 路径去掉 /api/ 后逐字一致（此处是 admin/params/apply）。
    # 原来写成 admin/params_apply，明明有真适配器却被统计成「未接线」。
    "admin/params/apply": admin_api.apply_preset,
    # HR-67 外观偏好落盘：白名单校验后原子写 ui/_pref/theme.json
    "pref": pref_api.set_pref,
    # B 屏参数网格：B 侧没有真源，适配器如实返回 _unavailable（source=empty）
    "b/grid": b_adapt.adapt_b_grid,
    # 2026-11-20 第八组：五屏「动作类」端点全部接线（原来 17 条走内存状态机编造成功）。
    # 三类处理见 ui/api/adapt_actions.py 头注：有真函数直接调（E 侧 lock/approve/import）、
    # 没执行入口就如实报 NOT_WIRED 并给真实命令行入口、GET 只读的读真源（a/form）。
    # M4：POST /api/job 缺 action 的 400（真正的 /api/job/<action> 在 _handle_job）
    "job": api_job_submit_missing,
    "a/task": act_adapt.post_a_task,
    "a/run": act_adapt.post_a_run,
    "a/stop": act_adapt.post_a_stop,
    "a/finalize": act_adapt.post_a_finalize,
    "b/parse": act_adapt.post_b_parse,
    "b/translate": act_adapt.post_b_translate,
    "b/verify": act_adapt.post_b_verify,
    "b/package": act_adapt.post_b_package,
    "c/mode": act_adapt.post_c_mode,
    "c/answer": act_adapt.post_c_answer,
    "c/draft": act_adapt.post_c_draft,
    # HR-71 自由文本兜底三步：draft(未校验) → confirm(人工确认) → materialize(落 config)
    "c/freeform": methods_api.post_freeform,
    "c/freeform/confirm": methods_api.post_confirm,
    "c/freeform/materialize": methods_api.post_materialize,
    "c/finalize": act_adapt.post_c_finalize,
    "d/liquidate": act_adapt.post_d_liquidate,
    "e/lock": act_adapt.post_e_lock,
    "e/approve": act_adapt.post_e_approve,
    "e/import": act_adapt.post_e_import,
}


def fallback_provenance(params: Dict[str, Any], payload: Dict[str, Any]) -> Dict[str, Any]:
    """溯源块禁止用 stub 冒充。

    这是本页唯一一个"宁可报错也不给样例数"的端点：
    其余屏用 stub 至少还标注了 source，而"数据新鲜度"一旦填假值，
    人就会相信数据是新的，该停的活会继续跑。所以读不到就明说读不到。
    """
    return {
        "as_of": None,
        "items": [],
        "summary": {
            "total": 0, "fresh": 0, "stale": 0, "missing": 0,
            "worst_age_hours": None,
            "verdict": "溯源不可用（adapter 未生效，请查 ui/api/provenance.py）",
        },
        "unavailable": True,
    }


# ---------------------------------------------------------------------------
# adapters 状态：32 行全量探测要 1.3~2.3s，超过 dsh 探活 1.2s 超时窗口。
# 与 adapt_overview 的 health 缓存同款口径：TTL 缓存 + 过期后台刷新 + 启动预热
# （预热在 main() 里与 ov_adapt.adapt_meta_health() 放一起），保证任何请求
# ——包括冷启动后的第一个——都直接拿缓存，不等全量重算。
# 注意：这里不动 adapt_overview.adapt_meta_health 的 stale-while-revalidate。
# ---------------------------------------------------------------------------
ADAPTERS_TTL_S = 60.0
_ADAPTERS_CACHE: Dict[str, Any] = {"at": 0.0, "data": None}
_ADAPTERS_REFRESH_LOCK = threading.Lock()


def _adapters_status_uncached() -> List[Dict[str, Any]]:
    out = []
    for key, fn in ADAPTERS.items():
        try:
            r = fn({})
            # 空态（_unavailable）不算 available：文件确实不存在，只是我们选择
            # 用空表而不是样例数来呈现它。
            ok = r is not None and not r.get("_unavailable")
            note = (r or {}).get("_adapter") or ""
        except ValueError as exc:
            # r48 修（真缺陷，不是放宽）：需要必填参数的端点（如 params/explain 的 path）
            # 被 `fn({})` 空调用 → 抛 ValueError → 这里判「不可用」，于是看板健康表把
            # 一个**完全能用的端点**标成 available:False。老板看到的「模块没法直接用」
            # 有一部分就是这么来的：不是端点坏，是体检方法错。
            # 判据：错误信息说的是「缺参数」→ 端点可用但需要参数；其它 ValueError 仍按不可用。
            _m = str(exc)
            if ("缺少" in _m) or ("必须" in _m and "参数" in _m) or ("required" in _m.lower()):
                ok, note = True, "需要参数（空调用无法判，端点本身可用）"
            else:
                ok, note = False, f"调用抛 ValueError：{_m[:80]}"
        except Exception:
            ok, note = False, ""
        out.append({"endpoint": key, "adapter": fn.__name__, "available": ok,
                    "note": note})
    # 2026-11-20：c/preview 已进 ADAPTERS（adapt_c.adapt_c_preview），不再单列假状态——
    # 原来那条只判 c/packages 目录存不存在，与"接口是否真出数"无关。
    # 下面三条不再是"文件在不在"，而是让适配器自己说能不能出数 ——
    # e/report 早就不读 health_report.json 了（它读 e.db 实算），
    # 再用文件存在性当判据会重新变成一次误报。
    out.append({"endpoint": "e/report(health)", "adapter": "e/out/health_report.json",
                "available": E_HEALTH.is_file(),
                "note": "健康度报告文件（供 E 屏健康度块使用，不是 e/report 的数据源）"})
    out.append({"endpoint": "e/report(health.live)", "adapter": "e/out/health_report_live.json",
                "available": E_HEALTH_LIVE.is_file(),
                "note": "live 账户健康度报告"})
    for key in ("d/preview", "d/config_save"):
        out.append({"endpoint": key,
                    "adapter": POST_ADAPTERS[key].__name__ if hasattr(POST_ADAPTERS[key], "__name__")
                    else "lambda",
                    "available": key in POST_ADAPTERS,
                    "note": ("试算预览，真读 scores parquet" if key == "d/preview"
                             else "唯一写路径：真写 d/config.yaml（备份→改写→自校验→回滚）")})
    out.append({"endpoint": "overview.today", "adapter": "api/overview_today.py",
                "available": True,
                "note": "端口契约壳 " + overview_today.SHELL_VERSION + "（pending/demo 两态，非真数据）"})
    return out


def adapters_status(force: bool = False) -> List[Dict[str, Any]]:
    """`adapters_status` 的 TTL 缓存包装（stale-while-revalidate）。

    有缓存就立即返回（过期也返回旧值，同时起后台线程刷新）；只有首次无缓存才
    同步算。服务启动时 main() 已预热，所以冷启动第一个请求也走缓存分支。
    `force=True` 供自检/管理端强制重算，正常请求不用。
    """
    cached = _ADAPTERS_CACHE.get("data")
    if cached is not None and not force:
        if (time.monotonic() - _ADAPTERS_CACHE["at"]) >= ADAPTERS_TTL_S:
            if _ADAPTERS_REFRESH_LOCK.acquire(blocking=False):
                def _refresh():
                    try:
                        fd = _adapters_status_uncached()
                        _ADAPTERS_CACHE["at"] = time.monotonic()
                        _ADAPTERS_CACHE["data"] = copy.deepcopy(fd)
                    except Exception:  # noqa: BLE001
                        pass  # 刷新失败保留旧值，下次请求再试
                    finally:
                        _ADAPTERS_REFRESH_LOCK.release()
                threading.Thread(target=_refresh, daemon=True,
                                 name="adapters-refresh").start()
        return copy.deepcopy(cached)
    # 首次无缓存或强制重算：同步算并写入
    fd = _adapters_status_uncached()
    _ADAPTERS_CACHE["at"] = time.monotonic()
    _ADAPTERS_CACHE["data"] = copy.deepcopy(fd)
    return copy.deepcopy(fd)


# ---------------------------------------------------------------------------
# 路由表：路径 -> {方法: (presenter_key, 处理函数)}
# ---------------------------------------------------------------------------
Endpoint = Tuple[str, Callable[[Dict[str, Any], Dict[str, Any]], Dict[str, Any]]]

ROUTES: Dict[str, Dict[str, Endpoint]] = {
    # M4 作业模型：`/api/job` 与 `/api/job/<id>` 走专门的扁平响应处理器。
    # ROUTES 里同时登记一条（下面），让前后端契约扫描能看见这个入口。
    "/api/job": {"GET": ("job", api_job_list),
                 "POST": ("job", api_job_submit_missing)},
    "/api/meta/enums": {"GET": ("meta/enums", stubs.get_meta_enums)},
    "/api/meta/health": {"GET": ("meta/health", stubs.get_meta_health)},
    "/api/meta/not_wired": {"GET": ("meta/not_wired", stubs.get_meta_enums)},
    # HR-67 主题清单 / 外观偏好：GET 读，POST 写（写走 POST_ADAPTERS["pref"]）
    "/api/theme/list": {"GET": ("theme/list", stubs.get_meta_enums)},
    "/api/pref": {"GET": ("pref", stubs.get_meta_enums),
                  "POST": ("pref", stubs.get_meta_enums)},
    "/api/provenance": {"GET": ("provenance", fallback_provenance)},
    "/api/overview": {"GET": ("overview", stubs.get_overview)},
    # 总览研判（快照 → dsh brief → 卡片）。GET 只读结论；POST 生成工单。
    "/api/overview/analysis": {"GET": ("overview/analysis", stubs.get_overview)},
    "/api/overview/analysis/request": {"POST": ("overview/analysis/request", stubs.get_overview)},
    # 看板「问 dsh」通道：GET 查工单状态，POST 建工单。
    # 走磁盘而不是 HTTP 转发，原因见 ui/api/ask.py 顶部说明。
    "/api/ask": {"GET": ("ask", lambda p, y: ask_api.handle_get(p)),
                 "POST": ("ask_create", ask_api.handle_create)},
    "/api/a/tasks": {"GET": ("a/tasks", stubs.get_a_tasks)},
    "/api/a/form": {"GET": ("a/form", stubs.get_a_form)},
    "/api/a/task": {"POST": ("a/task", stubs.post_a_task)},
    "/api/a/run": {"POST": ("a/run", stubs.post_a_run)},
    "/api/a/round": {"GET": ("a/round", stubs.get_a_round)},
    "/api/a/stop": {"POST": ("a/stop", stubs.post_a_stop)},
    "/api/a/finalize": {"POST": ("a/finalize", stubs.post_a_finalize)},
    "/api/b/parse": {"POST": ("b/parse", stubs.post_b_parse)},
    "/api/b/translate": {"POST": ("b/translate", stubs.post_b_translate)},
    "/api/b/verify": {"POST": ("b/verify", stubs.post_b_verify)},
    "/api/b/report": {"GET": ("b/report", stubs.get_b_report)},
    "/api/b/grid": {"POST": ("b/grid", stubs.post_b_grid)},
    "/api/b/package": {"POST": ("b/package", stubs.post_b_package)},
    "/api/c/types": {"GET": ("c/types", stubs.get_c_types)},
    "/api/c/template": {"GET": ("c/template", stubs.get_c_template)},
    "/api/c/answer": {"POST": ("c/answer", stubs.post_c_answer)},
    "/api/c/preview": {"GET": ("c/preview", stubs.get_c_preview)},
    "/api/c/finalize": {"POST": ("c/finalize", stubs.post_c_finalize)},
    "/api/c/mode": {"POST": ("c/mode", stubs.post_c_mode)},
    "/api/c/draft": {"POST": ("c/draft", stubs.post_c_draft)},
    "/api/d/config": {"GET": ("d/config", stubs.get_d_config),
                      "POST": ("d/config_save", stubs.post_d_config)},
    "/api/d/preview": {"POST": ("d/preview", stubs.post_d_preview)},
    "/api/d/orders": {"GET": ("d/orders", stubs.get_d_orders)},
    "/api/d/conflicts": {"GET": ("d/conflicts", stubs.get_d_conflicts)},
    "/api/d/liquidate": {"POST": ("d/liquidate", stubs.post_d_liquidate)},
    "/api/e/import": {"POST": ("e/import", stubs.post_e_import)},
    "/api/e/report": {"GET": ("e/report", stubs.get_e_report)},
    "/api/e/interventions": {"GET": ("e/interventions", stubs.get_e_interventions)},
    "/api/e/approve": {"POST": ("e/approve", stubs.post_e_approve)},
    "/api/e/lock": {"POST": ("e/lock", stubs.post_e_lock)},
    # ---- 控制台（admin）：只读巡检 + 唯一写路径 params/apply ----
    "/api/admin/inspect": {"GET": ("admin/inspect", admin_api.adapt_inspect)},
    "/api/admin/pipeline": {"GET": ("admin/pipeline", admin_api.adapt_pipeline)},
    "/api/admin/params": {"GET": ("admin/params", admin_api.adapt_params)},
    "/api/runs": {"GET": ("runs", runs_adapt.adapt_runs)},
    "/api/admin/params/apply": {"POST": ("admin/params/apply", admin_api.apply_preset)},
    # ---- 参数改动待审链路（dsh 提改动 / 参数台手动改都走这里）----
    # 与 /api/d/config 的 POST 分开：那条是「人工在参数台直接保存」，
    # 这条是「改动先出报告 → 人工确认 → 落盘」，硬锁项必须带批准记录。
    "/api/params/tiers": {"GET": ("params/tiers", param_api.get_tiers)},
    "/api/params/report": {"POST": ("params/report", param_api.post_report)},
    "/api/params/approve": {"POST": ("params/approve", param_api.post_approve)},
    "/api/params/apply": {"POST": ("params/apply", param_api.post_apply)},
    "/api/params/audit": {"GET": ("params/audit", param_api.get_audit)},
    # 单项参数说明（R34-C）：含义 / 当前取值 / 来源 / 依据 四要素，前端参数台
    # 依据行点击展开面板实时取这条。不进 ADAPTERS——path 缺失/参数不存在要
    # 以 400+明确错误返回，适配器路径会把异常吞成 stub 假成功。
    "/api/params/explain": {"GET": ("params/explain", param_api.get_explain)},
    # 切分点单独一条：它是「开发时能看多远」的边界，比普通参数敏感，
    # 所以页面上单独一张卡、单独一次确认，不和普通参数混在一次「应用变更」里。
    "/api/params/cutover": {"GET": ("params/cutover", param_api.get_cutover),
                            "POST": ("params/cutover", param_api.post_cutover)},
    # ---- HR-44 运行追踪（只读）----
    "/api/trace": {"GET": ("trace", trace_api.get_trace)},
    "/api/trace/runs": {"GET": ("trace/runs", trace_api.get_runs)},
    # ---- 探针结果（只读）R46：看板上墙的数字必须读这里，不许写死 ----
    "/api/probes/latest": {"GET": ("probes/latest", probe_api.get_latest)},
    # ---- 质量闸门一屏（r55）：探针退出码 / 裁定欠账 / TU 前置体检，全部只读 ----
    "/api/loop/quality": {"GET": ("loop/quality", loop_quality.get_quality)},
    # ---- HR-71 方法论库 / 自由文本兜底（三步闸门，未确认不许落 config）----
    "/api/c/methods": {"GET": ("c/methods", methods_api.get_methods)},
    "/api/c/freeform": {"POST": ("c/freeform", methods_api.post_freeform)},
    "/api/c/freeform/confirm": {"POST": ("c/freeform/confirm", methods_api.post_confirm)},
    "/api/c/freeform/materialize": {"POST": ("c/freeform/materialize",
                                             methods_api.post_materialize)},
    # ---- HR-70 因子挖掘工具目录 + 九步链路（状态读 state/pipeline，产物只做加严）----
    "/api/mining/tools": {"GET": ("mining/tools", mining_api.get_tools)},
    "/api/mining/pipeline": {"GET": ("mining/pipeline", mining_api.get_pipeline)},
    # ---- HR-121 三层：库层 + 数据层 ----
    "/api/mining/libs": {"GET": ("mining/libs", mining_api.get_libs)},
    "/api/mining/data": {"GET": ("mining/data", mining_api.get_data)},
    # ---- HR-119 参数六段说明书（缺失段逐段标 missing，不编）----
    "/api/params/six": {"GET": ("params/six", param_six.get_six)},
    # ---- NF72 参数依赖图（全图 / 1 跳子图）----
    "/api/params/graph": {"GET": ("params/graph", param_graph.get_graph)},
    # ---- HR-78 因子分析：选因子 → 设条件 → 出结果（IC 真算）----
    "/api/factor/analyze": {"GET": ("factor/analyze", factor_api.analyze)},
    "/api/factor/series": {"GET": ("factor/series", factor_api.series)},
    # ---- HR-103 敞口档位实测对照（读 bench 产物，不贴设计值）----
    "/api/exposure/levels": {"GET": ("exposure/levels", exposure_api.get_levels)},
    "/api/exposure/chain": {"GET": ("exposure/chain", exposure_api.chain)},
    # ---- HR-72 13 个动作的可点性（控制台直接看，不用点试试）----
    "/api/actions/preflight": {"GET": ("actions/preflight", jobs_api.preflight_all)},
}


# ---------------------------------------------------------------------------
# HTTP handler
# ---------------------------------------------------------------------------
class Handler(BaseHTTPRequestHandler):
    server_version = SERVER_VERSION
    protocol_version = "HTTP/1.1"
    force_fail = False
    quiet = False

    # ---------- 基础设施 ----------
    def log_message(self, fmt: str, *args: Any) -> None:  # noqa: D401
        if not self.quiet:
            sys.stderr.write("[ui] {0} {1}\n".format(self.log_date_time_string(), fmt % args))

    def _send(self, code: int, body: bytes, ctype: str, extra: Optional[Dict[str, str]] = None,
              head_only: bool = False) -> None:
        self.send_response(code)
        self.send_header("Content-Type", ctype)
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Cache-Control", "no-store")
        self.send_header("X-Content-Type-Options", "nosniff")
        for k, v in (extra or {}).items():
            self.send_header(k, v)
        self.end_headers()
        if not head_only:
            self.wfile.write(body)

    def _send_json(self, code: int, obj: Any, head_only: bool = False) -> None:
        body = json.dumps(obj, ensure_ascii=False, indent=2).encode("utf-8")
        self._send(code, body, "application/json; charset=utf-8", head_only=head_only)

    def _send_text(self, code: int, text: str, head_only: bool = False) -> None:
        self._send(code, text.encode("utf-8"), "text/plain; charset=utf-8", head_only=head_only)

    def _send_error_json(self, code: int, message: str, detail: str = "",
                         head_only: bool = False) -> None:
        # v2.8.32 已修过「409 吞原因」（nav_common.js 只认 body.error）；
        # R52 补齐另一半：业务错误码原来被塞在 `detail` 里，客户端要拿它分支
        # 只能做字符串比较。`detail` 形如 CONFIRM_REQUIRED 时同时给出 error_code，
        # 其他情况（长句说明）保持原样，不改变既有字段含义与顺序。
        err: Dict[str, Any] = {"code": code, "message": message, "detail": detail}
        if detail and re.fullmatch(r"[A-Z][A-Z0-9_]{2,}", detail):
            err["error_code"] = detail
        self._send_json(code, {"ok": False, "error": err}, head_only=head_only)

    def _read_payload(self) -> Dict[str, Any]:
        length = int(self.headers.get("Content-Length") or 0)
        if length <= 0:
            return {}
        if length > 4 * 1024 * 1024:
            raise ValueError("请求体超过 4MB")
        raw = self.rfile.read(length)
        if not raw:
            return {}
        try:
            data = json.loads(raw.decode("utf-8"))
        except Exception as exc:
            raise ValueError("JSON 解析失败：{0}".format(exc))
        if not isinstance(data, dict):
            raise ValueError("请求体必须是 JSON 对象")
        return data

    # ---------- 路由 ----------
    def do_GET(self) -> None:  # noqa: N802
        self._dispatch("GET", head_only=False)

    def do_HEAD(self) -> None:  # noqa: N802
        self._dispatch("GET", head_only=True)

    def do_POST(self) -> None:  # noqa: N802
        self._dispatch("POST", head_only=False)

    def do_OPTIONS(self) -> None:  # noqa: N802
        self._send(204, b"", "text/plain; charset=utf-8",
                   extra={"Allow": "GET, POST, HEAD, OPTIONS"})

    def _dispatch(self, method: str, head_only: bool = False) -> None:
        _ctx["h"] = self  # 供 ROUTE_GLOB 的兜底处理函数取回当前 handler
        try:
            parsed = urlparse(self.path)
            path = unquote(parsed.path or "/")
            params = {k: (v[0] if v else "") for k, v in parse_qs(parsed.query).items()}

            # 自证钩子：任意 API 加 ?__fail=500 即返回 500，用于验证前端「加载失败 + 重试」
            if path.startswith("/api/") and (params.get("__fail") or (self.force_fail and path != "/api/meta/enums")):
                code = int(params.get("__fail") or 500)
                self._send_error_json(code, "自检注入的失败（__fail={0}）".format(code),
                                      "该响应由 ui/server.py 的失败注入钩子产生，用于验证兜底渲染")
                return

            if path == "/api/job" or path.startswith("/api/job/"):
                self._handle_job(path, method, params, head_only)
                return
            if path in ROUTES:
                self._handle_api(path, method, params, head_only)
                return
            handler = self._match_glob(path)
            if handler:
                handler(path, params, method, head_only)
                return
            self._send_error_json(404, "未知端点：{0}".format(path), head_only=head_only)
        except BrokenPipeError:
            return
        except Exception as exc:  # 最后一道兜底：任何情况下都不许连接直接断掉
            try:
                self._send_error_json(500, "服务内部错误", "{0}: {1}".format(type(exc).__name__, exc),
                                      head_only=head_only)
            except Exception:
                self.close_connection = True

    def _handle_job(self, path: str, method: str, params: Dict[str, Any],
                    head_only: bool) -> None:
        """M4 作业模型：`POST /api/job/<action>` 提交，`GET /api/job/<id>` 查状态。

        响应是**扁平 JSON**（不再包 data），因为验收命令直接对响应取
        status/started_at/finished_at/exit_code/log_tail 五个键。
        """
        from api import jobs

        rest = path[len("/api/job"):].strip("/")

        if method == "GET" and not rest:
            self._send_json(200, {"ok": True, "actions": list(jobs.ACTIONS),
                                  "jobs": jobs.recent(20)}, head_only=head_only)
            return

        if method == "POST":
            if not rest:
                self._send_error_json(400, "缺少 action",
                                      "用法：POST /api/job/<action>，action 见 /api/job",
                                      head_only=head_only)
                return
            try:
                payload = self._read_payload()
            except ValueError as exc:
                self._send_error_json(400, "请求体不合法", str(exc), head_only=head_only)
                return
            try:
                res = jobs.submit(rest, params, payload)
            except jobs.ActionError as exc:
                self._send_json(exc.http, {"ok": False, "error_code": exc.code,
                                           "message": exc.message, "action": rest},
                                head_only=head_only)
                return
            except Exception as exc:                            # noqa: BLE001
                self._send_error_json(500, "作业提交失败",
                                      "{0}: {1}".format(type(exc).__name__, exc),
                                      head_only=head_only)
                return
            self._send_json(200, res, head_only=head_only)
            return

        if method == "GET":
            if rest in jobs.ACTIONS:
                latest = next((j for j in jobs.recent(50) if j.get("action") == rest), None)
                if not latest:
                    self._send_json(200, {"ok": False, "error_code": "NEVER_RUN",
                                          "action": rest, "message": "该动作还没有作业记录"},
                                    head_only=head_only)
                    return
                rest = str(latest.get("job_id"))
            doc = jobs.get(rest)
            if not doc:
                self._send_error_json(404, "作业不存在：{0}".format(rest),
                                      "job_id 见 POST /api/job/<action> 的返回",
                                      head_only=head_only)
                return
            self._send_json(200, doc, head_only=head_only)
            return

        self._send_error_json(405, "方法不允许：{0} {1}".format(method, path),
                              "作业端点只支持 GET / POST", head_only=head_only)

    def _handle_api(self, path: str, method: str, params: Dict[str, Any], head_only: bool) -> None:
        table = ROUTES[path]
        entry = table.get(method)
        if not entry:
            self._send_error_json(405, "方法不允许：{0} {1}".format(method, path),
                                  "允许：{0}".format(",".join(sorted(table))), head_only=head_only)
            return
        key, fn = entry

        # POST 端点也需要真实数据（d/preview 是试算，天然是 POST）。
        # FUNC-03：13 个看板动作在 POST 分发处包台账，ledger_* 记本次作业的
        # job_id / started_at，最终原样带进响应（见函数尾部 _send_json）。
        ledger_job: Optional[str] = None
        ledger_started: Optional[str] = None
        payload: Dict[str, Any] = {}
        if method == "POST":
            try:
                payload = self._read_payload()
            except ValueError as exc:
                self._send_error_json(400, "请求体不合法", str(exc), head_only=head_only)
                return

        source = "stub"
        data = None
        # 来源判定（2026-11-20 统一）：GET/POST 两条适配器路径走**同一套规则**，
        # 不再各写一遍，也不再靠"是否在白名单里"反推。
        #   1) 适配器自己给 _source（real / empty / stub）→ 以它为准
        #   2) 否则带 _unavailable=True → empty（产物确认不存在，不是接口没接）
        #   3) 否则 → real
        # _source 一律 pop 掉，避免混进响应体。
        adapter = ADAPTERS.get(key)
        if adapter is not None and method == "GET":
            try:
                data = adapter(params)
            except Exception as exc:
                self.log_message("adapter %s 失败，回退 stub：%s", key, exc)
                data = None
        if data is None and method == "POST":
            # POST 也给了真实适配器就用真数；没给或失败照旧走 stub
            padapter = POST_ADAPTERS.get(key)
            if padapter is not None:
                # FUNC-03：13 个看板动作先写一条 running 台账，返回后回填结果。
                ledger_job = None
                ledger_started = None
                if key in JOB_LEDGER_ACTIONS:
                    try:
                        ledger_job, ledger_started = _ledger_start(key, params, payload)
                    except Exception as exc:                # noqa: BLE001
                        self.log_message("作业台账写入失败（不拦截动作）：%s", exc)
                try:
                    data = padapter(params, payload)
                except Exception as exc:
                    if ledger_job:
                        _ledger_finish(ledger_job, "failed",
                                       "{0}: {1}".format(type(exc).__name__, exc), exit_code=-1)
                        raise          # 动作类端点失败不许回落 stub 假成功
                    self.log_message("POST adapter %s 失败，回退 stub：%s", key, exc)
                    data = None
                if ledger_job:
                    d2 = data if isinstance(data, dict) else {}
                    rejected = (d2.get("ok") is False
                                or (isinstance(d2.get("http"), int) and d2["http"] >= 400))
                    if rejected:
                        msg = str(d2.get("message") or d2.get("error_code")
                                  or d2.get("blocked_reason") or "动作被拒")
                        _ledger_finish(ledger_job, "rejected", msg, exit_code=-1)
                    else:
                        _ledger_finish(ledger_job, "success",
                                       str(d2.get("message") or "动作已执行"), exit_code=0)
        if data is not None and isinstance(data, dict):
            explicit = data.pop("_source", None)
            if explicit:
                source = str(explicit)
            elif data.get("_unavailable"):
                source = "empty"
            else:
                source = "real"
        if data is None:
            try:
                data = fn(params, payload)
                # 显式来源标记优先（2026-11-19）：由 handler 自己声明 real / empty / stub，
                # 不再靠「是否在 ADAPTERS 白名单」推断——admin/* 与 meta/* 就是被那条误标成 stub 的。
                # pop 掉，避免 _source 混进响应体。
                if isinstance(data, dict) and data.get("_source"):
                    source = str(data.pop("_source"))
                elif isinstance(data, dict) and data.get("_unavailable"):
                    source = "empty"
            except ValueError as exc:
                # 参数不合法（含 ask.AskError / 请求体字段错误）：400 比 500 更诚实，
                # 500 会让人以为服务端崩了，其实只是调用方给错了。
                self.log_message("端点 %s 参数不合法：%s", key, exc)
                self._send_error_json(400, "参数不合法", str(exc), head_only=head_only)
                return
            except Exception as exc:
                self.log_message("端点 %s 抛异常：%s", key, exc)
                self._send_error_json(500, "接口执行失败：{0}".format(key),
                                      "{0}: {1}\n{2}".format(type(exc).__name__, exc,
                                                             traceback.format_exc(limit=3)),
                                      head_only=head_only)
                return

        # 总览屏「今日」端口壳：把 today 结构挂上（只加键，不动九字段）
        if key == "overview":
            try:
                data = overview_today.attach(data, params)
            except Exception as exc:
                self.log_message("today 端口壳挂载失败：%s", exc)
            # 总览研判。默认只读已有结论（auto=False）——不在用户没点的时候
            # 往 state/ask/ 里塞工单。要自动发单就带 ?brief_auto=1。
            try:
                data = overview_brief.attach(data, auto=bool(params.get("brief_auto")))
            except Exception as exc:
                self.log_message("总览研判挂载失败：%s", exc)
                data = dict(data)
                data["analysis"] = {"status": "error",
                                    "message": "研判挂载异常：%s" % exc}
            # 策略研判（T3 已落盘结论）：独立于 dsh 工单通道。
            # dsh 没运行时 analysis 恒空，但 health_report 里本来就有 verdict/IR/MDD，
            # 这里如实挂出来，让"判断分析结果"不依赖宿主进程。只加键，不改 analysis。
            data = sv_adapt.attach(data)
            # HR-68 七块数据源声明（只加 `sources` 键，不碰 analysis / strategy_verdict）
            try:
                data = src_api.attach(data)
            except Exception as exc:
                self.log_message("sources 挂载失败：%s", exc)

        if key == "meta/health":
            data = dict(data)
            # 新鲜度挂在 health 上而不是单开端点：它是所有页面的公共前提，
            # 前端各屏都能从这里拿到同一份判定，避免各自算一套口径。
            try:
                data["freshness"] = fresh.build()
            except Exception as exc:
                self.log_message("freshness 计算失败：%s", exc)
                data["freshness"] = {"status": "unknown", "message": "新鲜度计算异常：%s" % exc}
            data["adapters"] = adapters_status()
            data["routes"] = len(ROUTES)
            # 端点数 = (路径, 方法) 对数，从 ROUTES 实算，避免文档与代码漂移
            data["endpoints"] = sum(len(table) for table in ROUTES.values())
            data["glob_routes"] = len(ROUTE_GLOB)
            data["pages"] = sorted(PAGES)
        if key.startswith("admin/"):
            # 路由表 / adapter 实况 / 页面表只有 server 知道，从这里注入，避免 admin.py 反向 import
            try:
                data = admin_api.attach_runtime(data, ROUTES, adapters_status(), PAGES,
                                             list(ADAPTERS.keys()) + list(POST_ADAPTERS.keys()))
            except Exception as exc:
                self.log_message("admin 运行期事实注入失败：%s", exc)
        if key == "c/preview":
            try:
                extra = adapt_c_preview(params)
                if extra:
                    data = dict(data)
                    data.update(extra)
            except Exception:
                pass

        # M4：动作端点被判 409（同一动作在跑 / kh 被占）时，必须回真实状态码，
        # 不许把「被拒」包成 200。`_submit` 在自己身上带 http 字段，这里统一翻。
        if isinstance(data, dict) and isinstance(data.get("http"), int) and data["http"] >= 400:
            code = int(data.pop("http"))
            self._send_error_json(code, str(data.get("message") or "作业提交被拒"),
                                  "{0}".format(data.get("error_code") or ""),
                                  head_only=head_only)
            return

        self._send_json(200, {
            "ok": True,
            "endpoint": key,
            "method": method,
            "source": source,
            "ts": datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
            # FUNC-03：动作类端点把作业 id 与开始时刻带回，界面每条作业据此
            # 能在 state/jobs/<job_id>.json 查到同 id 同 started_at 的记录。
            "job_id": ledger_job,
            "job_started_at": ledger_started,
            "data": presenter.present(key, data, ENUMS),
        }, head_only=head_only)

    # ---------- 页面与静态文件 ----------
    def _match_glob(self, path: str) -> Optional[Callable[..., None]]:
        for pattern, handler in ROUTE_GLOB:
            if pattern.match(path):
                return handler
        return None

    def _serve_page(self, page: str, head_only: bool) -> None:
        target = (STATIC_ROOT / page).resolve()
        if not self._inside_static(target) or not target.is_file():
            self._send_error_json(404, "页面文件缺失：{0}".format(page), head_only=head_only)
            return
        self._send(200, target.read_bytes(), "text/html; charset=utf-8", head_only=head_only)

    def _inside_static(self, target: Path) -> bool:
        try:
            target.relative_to(STATIC_ROOT)
            return True
        except ValueError:
            return False

    def _serve_static(self, rest: str, head_only: bool) -> None:
        rel = rest.lstrip("/")
        if not rel:
            self._send_error_json(404, "缺少静态文件路径", head_only=head_only)
            return
        target = (STATIC_ROOT / rel).resolve()
        if not self._inside_static(target) or not target.is_file():
            self._send_error_json(404, "静态文件不存在：{0}".format(rel), head_only=head_only)
            return
        ctype = {
            ".css": "text/css; charset=utf-8",
            ".js": "application/javascript; charset=utf-8",
            ".html": "text/html; charset=utf-8",
            ".json": "application/json; charset=utf-8",
            ".svg": "image/svg+xml",
            ".png": "image/png",
            ".ico": "image/x-icon",
        }.get(target.suffix.lower(), "application/octet-stream")
        self._send(200, target.read_bytes(), ctype, head_only=head_only)


# ---------------------------------------------------------------------------
# ROUTE_GLOB：兜底路由（顺序敏感）
# ---------------------------------------------------------------------------
def _g_static(path: str, params: Dict[str, Any], method: str, head_only: bool) -> None:
    if method != "GET":
        _ctx["h"]._send_error_json(405, "静态资源只支持 GET")
        return
    _ctx["h"]._serve_static(path[len("/static/"):], head_only)


def _g_page(path: str, params: Dict[str, Any], method: str, head_only: bool) -> None:
    if method != "GET":
        _ctx["h"]._send_error_json(405, "页面只支持 GET")
        return
    norm = path.rstrip("/") or "/"
    if norm == "/index.html":
        norm = "/"
    # r58（R58-PAGE-ROUTE-404）：常见同义名别名 → 正规路由。
    # 静态文件名（mining.html/review.html…）与路由名（/a /e…）不一致，外部链接按文件名猜必踩 404。
    norm = _PAGE_ALIASES.get(norm, norm)
    page = PAGES.get(norm)
    if not page:
        body = (
            "<!DOCTYPE html><html lang=\"zh-CN\"><head><meta charset=\"utf-8\">"
            "<title>404 · 纳佳量化工作台</title>"
            "<link rel=\"stylesheet\" href=\"/static/tokens.css\">"
            "<link rel=\"stylesheet\" href=\"/static/ui_common.css\"></head>"
            "<body><div data-nav></div><div class=\"wrap\"><div class=\"empty\">"
            "<div class=\"empty__title\">页面不存在：{0}</div>"
            # r58（R58-PAGE-ROUTE-404）：旧文案「七屏只有 / /a /b /c /d /e /help」早过时——
            # /params /admin /trace 2026-11 起已上线，外部链接按文件名猜路由（/mining 等）极易踩 404。
            # 文案列全真实路由；顺带把常见同义名 301 到正规路由（下方 _PAGE_ALIASES）。
            "<div class=\"small\">全部页面路由：/（总览）、/a（因子分析·挖掘）、/b（通达信转换）、/c（盘感转策略）、"
            "/d（风控网关）、/e（绩效复盘）、/params（参数台）、/admin（控制台）、/trace（运行追踪）、/help（说明）。</div>"
            "<div class=\"row\"><a class=\"btn\" href=\"/\">回总览</a></div>"
            "</div></div><script src=\"/static/nav_common.js\"></script></body></html>"
        ).format(path)
        _ctx["h"]._send(404, body.encode("utf-8"), "text/html; charset=utf-8", head_only=head_only)
        return
    _ctx["h"]._serve_page(page, head_only)


def _g_api_missing(path: str, params: Dict[str, Any], method: str, head_only: bool) -> None:
    _ctx["h"]._send_error_json(404, "未知 API：{0}".format(path),
                               "可用端点见 /api/meta/health", head_only=head_only)


ROUTE_GLOB: List[Tuple[re.Pattern, Callable[..., None]]] = [
    (re.compile(r"^/static/.+$"), _g_static),
    (re.compile(r"^/favicon\.ico$"), lambda path, params, method, head_only:
        _ctx["h"]._send(204, b"", "image/x-icon", head_only=head_only)),
    (re.compile(r"^/api(/|$)"), _g_api_missing),
    (re.compile(r"^/[^/]*$"), _g_page),          # 单段路径 → 页面（含 404 页）
]

# 供 ROUTE_GLOB 处理函数取当前 handler 的上下文
_ctx: Dict[str, Any] = {}

# ---------------------------------------------------------------------------
# FUNC-03 / R33-04（2026-12-01）：看板动作作业台账
#
# 病根：13 个动作的界面按钮走 POST_ADAPTERS（act_adapt.post_*），不经过 M4
# 作业模型（ui/api/jobs.py 只服务 POST /api/job/<action>），所以从界面触发的
# 作业在 state/jobs/ 里找不到同 id 同 started_at 的记录（全仓 0 处真实路由）。
#
# 修法：在这 13 个动作的 POST 分发处包一层台账——动作开始前生成 job_id +
# started_at 写一条 status=running 的记录，适配器返回后回填结果（success /
# rejected / failed + 摘要），并把 job_id、started_at 原样带进 HTTP 响应，
# 保证「界面每条作业」都能在 state/jobs/<job_id>.json 按 id+started_at 对上。
# 记录格式与 jobs.py 的作业元数据同构（job_id/action/label/status/started_at/
# finished_at/exit_code），jobs.recent() 能直接把它们列进作业历史。
# ---------------------------------------------------------------------------
JOB_LEDGER_ACTIONS = frozenset({
    "a/task", "a/run", "a/stop", "a/finalize",
    "b/parse", "b/translate", "b/verify", "b/package",
    "c/mode", "c/answer", "c/draft", "c/finalize",
    "d/liquidate",
})
JOB_LEDGER_DIR = QUANT / "state" / "jobs"
_JOB_LEDGER_ID = re.compile(r"^[A-Za-z0-9][A-Za-z0-9._-]{0,80}$")


def _ledger_write(doc: Dict[str, Any]) -> None:
    p = JOB_LEDGER_DIR / (str(doc["job_id"]) + ".json")
    tmp = p.with_suffix(".json.tmp")
    tmp.write_text(json.dumps(doc, ensure_ascii=False, indent=2), encoding="utf-8")
    tmp.replace(p)


def _ledger_read(job_id: str) -> Dict[str, Any]:
    if not _JOB_LEDGER_ID.match(job_id or ""):
        return {}
    try:
        return json.loads((JOB_LEDGER_DIR / (job_id + ".json")).read_text(encoding="utf-8"))
    except Exception:                                          # noqa: BLE001
        return {}


def _ledger_start(key: str, params: Dict[str, Any],
                  payload: Dict[str, Any]) -> Tuple[str, str]:
    """动作开跑前写一条 running 记录，返回 (job_id, started_at)。"""
    from api import jobs as jobmod
    JOB_LEDGER_DIR.mkdir(parents=True, exist_ok=True)
    job_id = "{0}-{1}-{2}".format(key.replace("/", "-"),
                                  datetime.now().strftime("%Y%m%d-%H%M%S"),
                                  secrets.token_hex(2))
    started = datetime.now().isoformat(timespec="seconds")
    doc: Dict[str, Any] = {
        "job_id": job_id, "action": key,
        "label": getattr(jobmod, "ACTION_LABELS", {}).get(key, key),
        "status": "running", "started_at": started, "finished_at": None,
        "exit_code": None, "requested_by": "ui/post-adapter",
        "params": {k: v for k, v in (params or {}).items() if k != "__fail"},
        "payload_keys": sorted((payload or {}).keys()),
    }
    _ledger_write(doc)
    return job_id, started


def _ledger_finish(job_id: str, status: str, result: str,
                   exit_code: int = 0) -> None:
    """动作返回后回填结果（result 一句话摘要 + status）。"""
    doc = _ledger_read(job_id)
    if not doc:
        return
    doc.update({"status": status, "finished_at": datetime.now().isoformat(timespec="seconds"),
                "exit_code": exit_code, "result": str(result)[:600]})
    _ledger_write(doc)


# ---------------------------------------------------------------------------
# 启动
# ---------------------------------------------------------------------------
def _port_free(host: str, port: int) -> bool:
    import socket
    s = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
    s.settimeout(0.35)
    try:
        return s.connect_ex((host, port)) != 0
    except OSError:
        return True
    finally:
        s.close()


def build_server(host: str, port: int, force_fail: bool = False, quiet: bool = False) -> ThreadingHTTPServer:
    Handler.force_fail = force_fail
    Handler.quiet = quiet

    # Windows 上 SO_REUSEADDR 会让第二个进程静默抢占已占用的端口（两个服务同时「监听」，
    # 请求被谁接走不确定）。所以先探测一次，占用了就明确拒绝启动，绝不假装起来了。
    if not _port_free(host, port):
        raise RuntimeError(
            "端口 {0}:{1} 已被占用（可能有旧服务在跑）。请换端口：--port 8790，"
            "或换地址：--host 127.0.0.2。".format(host, port))

    class Server(ThreadingHTTPServer):
        daemon_threads = True
        allow_reuse_address = (os.name != "nt")

        def handle_error(self, request: Any, client_address: Any) -> None:  # noqa: D401
            exc = sys.exc_info()[1]
            if isinstance(exc, (BrokenPipeError, ConnectionResetError)):
                return
            super().handle_error(request, client_address)

    srv = Server((host, port), Handler)
    return srv


def main(argv: Optional[List[str]] = None) -> int:
    ap = argparse.ArgumentParser(description="纳佳量化工作台 · 七屏本地服务")
    ap.add_argument("--port", type=int, default=8877)
    ap.add_argument("--host", default="127.0.0.1")
    ap.add_argument("--force-fail", action="store_true",
                    help="自检用：所有 API 返回 500，用于验证「加载失败 + 重试」")
    ap.add_argument("--quiet", action="store_true")
    args = ap.parse_args(argv)

    # 预热必须在 bind（build_server）之前：dsh 探活超时只有 1200ms，而 health 全量
    # 诊断要 2.7s、adapters 全量探测要 1.3~2.3s。若先 bind 再预热，端口已经打开
    # 但 serve_forever 还没跑，探活连接被 backlog 接住却不回包——冷启动第一个
    # 探活照样超时 → CLOSE_WAIT 堆积 → 被误判成「8877 被外部程序占用」。
    # 先预热、后 bind，保证端口一打开就能在 1.2s 内回话。
    try:
        ov_adapt.adapt_meta_health()
    except Exception as exc:  # noqa: BLE001
        print("  ⚠ health 预热失败（不影响服务）：{0}: {1}".format(type(exc).__name__, exc))
    # 预热 adapters 缓存（同一原因）。不加这段，冷启动后第一个 /api/meta/health
    # 仍会同步跑全量扫描 → 超时。
    try:
        adapters_status(force=True)
    except Exception as exc:  # noqa: BLE001
        print("  ⚠ adapters 预热失败（不影响服务）：{0}: {1}".format(type(exc).__name__, exc))

    # 处理函数通过 _ctx 拿 handler（BaseHTTPRequestHandler 每请求一个实例）
    try:
        srv = build_server(args.host, args.port, args.force_fail, args.quiet)
    except (RuntimeError, OSError) as exc:
        sys.stderr.write("[ui] 启动失败：{0}\n".format(exc))
        return 2
    url = "http://{0}:{1}/".format(args.host, args.port)
    print("纳佳量化工作台 · 七屏服务已启动")
    print("  地址   : {0}".format(url))
    print("  页面   : " + " ".join(sorted(PAGES)))
    print("  端点   : {0} 条（ROUTES）+ ROUTE_GLOB {1} 条".format(len(ROUTES), len(ROUTE_GLOB)))
    print("  数据源 : quant/d/out/orders_*.csv 存在则用真实产物，否则 stub")
    print("  自检   : curl {0}api/meta/health  |  失败注入 ?__fail=500".format(url))
    if args.force_fail:
        print("  ⚠ --force-fail 已开启：所有 API 返回 500（自检用）")
    try:
        srv.serve_forever(poll_interval=0.2)
    except KeyboardInterrupt:
        print("\n收到中断，正在停止…")
    finally:
        srv.shutdown()
        srv.server_close()
        print("已停止 {0}".format(url))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
