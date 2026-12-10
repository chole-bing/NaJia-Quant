# -*- coding: utf-8 -*-
"""接口桩（stub）—— 结构与 P-UI §四 契约一致；真实实现由 P-A/D/E 提供。

约定
----
* 每个端点一个函数，签名 `fn(params: dict, payload: dict) -> dict`
* **这里返回的是「原始数据」**：比值一律 0–1、金额一律元、手数一律整数
* 展示串（百分比、千分位、t_low 的 26 分）一律由 `ui/presenter.py` 生成
* 本文件**不做任何百分比换算**（宪法 §2 第 1 项：换算只在 presenter）
* 桩内部可以有状态（SESS），让「点一次有反应」在无真实后端时也能演示
"""

from __future__ import annotations

import hashlib
import json
from datetime import date, datetime, timedelta
from typing import Any, Dict, List

AS_OF = "2026-11-16"
VERSION = "ui-0.1.0-w7"
UPDATED_AT = "2026-11-16 22:40"

# ---------------------------------------------------------------------------
# 会话内可变状态（仅用于演示交互；进程重启即复位）
# ---------------------------------------------------------------------------
SESS: Dict[str, Any] = {
    "a": {
        "task": None,
        "running": False,
        "round": 0,
        "total": 50,
        "used_backtests": 0,
        "budget_total": 300,
        "finalized": None,
    },
    "b": {"parsed": False, "translated": False, "verified": False, "packaged": None},
    "c": {"type": None, "answers": {}, "mode": "guided", "finalized": None},
    "d": {"saved": False, "trial_id": None, "liquidated": False},
    "e": {"locked": False, "imported": [], "approved": []},
}


def _now() -> str:
    return datetime.now().strftime("%Y-%m-%d %H:%M:%S")


def _sha(obj: Any) -> str:
    raw = json.dumps(obj, ensure_ascii=False, sort_keys=True).encode("utf-8")
    return hashlib.sha256(raw).hexdigest()


# ---------------------------------------------------------------------------
# meta
# ---------------------------------------------------------------------------
STATUS_ENUM = [
    {"value": "draft", "label": "草稿", "badge": "draft", "note": "绿：未过闸门，只能看不能上实盘"},
    {"value": "official", "label": "正式", "badge": "official", "note": "蓝：五闸门全过，可进风控"},
    {"value": "pending", "label": "待人工", "badge": "pending", "note": "黄：需要人确认，系统不自动推进"},
    {"value": "frozen", "label": "已冻结", "badge": "frozen", "note": "红：参数已锁或干预已冻结"},
    {"value": "running", "label": "运行中", "badge": "official", "note": "挖掘/回测进行中"},
    {"value": "interrupted", "label": "已中止", "badge": "pending", "note": "当前轮跑完后停止"},
]

ENUMS: Dict[str, List[Dict[str, Any]]] = {
    "strategy_type": [
        {"value": "ma_cross", "label": "双均线交叉"},
        {"value": "multi_factor", "label": "多因子打分"},
        {"value": "breakout", "label": "通道突破"},
        {"value": "mean_revert", "label": "均值回复"},
        {"value": "rotation", "label": "ETF 轮动"},
    ],
    "timeframe": [
        {"value": "1d", "label": "日线"},
        {"value": "1w", "label": "周线"},
        {"value": "1M", "label": "月线"},
    ],
    "status": STATUS_ENUM,
    "level": [
        {"value": "L0", "label": "L0 系统级", "note": "权重上限最高，一票压制全仓"},
        {"value": "L1", "label": "L1 市场级", "note": "全局风险，影响所有标的"},
        {"value": "L2", "label": "L2 板块级", "note": "主题/行业相关"},
        {"value": "L3", "label": "L3 个券级", "note": "单标的公告类"},
    ],
    "channel": [
        {"value": "paper", "label": "paper（纸上记账）", "note": "可通过三重校验驱动自动干预"},
        {"value": "csv_export", "label": "csv_export（券商交割单）", "note": "可驱动自动干预"},
        {"value": "ocr_screenshot", "label": "ocr_screenshot（截图 OCR）", "note": "仅对账，永久不可触发干预"},
        {"value": "manual_external", "label": "manual_external（手工补录）", "note": "仅对账，永久不可触发干预"},
    ],
    "verdict": [
        {"value": "pass", "label": "通过"},
        {"value": "fail", "label": "未过"},
        {"value": "suspect", "label": "存疑"},
        {"value": "pending", "label": "待定"},
        {"value": "invalid", "label": "字段缺失"},
    ],
    "rank": [
        {"value": "draft", "label": "draft（草稿包）"},
        {"value": "official", "label": "official（正式包）"},
    ],
    "side": [
        {"value": "buy", "label": "买入"},
        {"value": "sell", "label": "卖出"},
        {"value": "hold", "label": "持有"},
    ],
    "alert_level": [
        {"value": "info", "label": "提示"},
        {"value": "warn", "label": "警告"},
        {"value": "bad", "label": "严重"},
    ],
    "mode": [
        {"value": "guided", "label": "引导问答"},
        {"value": "freeform", "label": "自由草稿"},
    ],
    "gate": [
        {"value": "gate_t", "label": "gate_t（t 统计量 > 3.5 且有效天数 ≥ 120）"},
        {"value": "gate_dsr", "label": "gate_dsr（> 0.95）"},
        {"value": "gate_pbo", "label": "gate_pbo（< 0.40）"},
        {"value": "gate_corr", "label": "gate_corr（与已有因子相关 < 0.75）"},
        {"value": "gate_segment", "label": "gate_segment（≥ 3/4 季度同号）"},
    ],
    "factor": [
        {"value": "F_volume", "label": "F_volume 成交额"},
        {"value": "F_breadth", "label": "F_breadth 涨跌宽度"},
        {"value": "F_limit", "label": "F_limit 涨停/炸板"},
        {"value": "F_oil", "label": "F_oil 原油"},
        {"value": "F_fx", "label": "F_fx 汇率"},
        {"value": "F_rate", "label": "F_rate 利率"},
        {"value": "F_credit", "label": "F_credit 信用利差"},
        {"value": "F_vix", "label": "F_vix 波动率"},
        {"value": "F_commodity", "label": "F_commodity 商品"},
        {"value": "F_north", "label": "F_north 北向"},
        {"value": "F_margin", "label": "F_margin 两融"},
        {"value": "F_news", "label": "F_news 新闻密度"},
        {"value": "F_liquid", "label": "F_liquid 流动性（默认关）"},
        {"value": "F_share", "label": "F_share ETF 份额"},
        {"value": "F_valuation", "label": "F_valuation 估值"},
        {"value": "F_basis", "label": "F_basis 基差"},
    ],
    "suppressed_reason": [
        {"value": "below_min_amount", "label": "低于最小发单金额"},
        {"value": "black_list", "label": "黑名单（只拦买入）"},
        {"value": "no_signal", "label": "无有效信号"},
        {"value": "not_in_pool", "label": "不在当日池"},
        {"value": "price_suspect", "label": "价格源 suspect，不入 D"},
        {"value": "lot_zero", "label": "整手取整后为 0"},
    ],
}


def get_meta_enums(params: Dict[str, Any], payload: Dict[str, Any]) -> Dict[str, Any]:
    return {"enums": ENUMS, "as_of": AS_OF, "note": "下拉选项一律由本接口下发，页面不写死"}


def get_meta_health(params: Dict[str, Any], payload: Dict[str, Any]) -> Dict[str, Any]:
    return {
        "_source": "real",                         # routes/endpoints/pages 由 server 真算后注入
        "service": "纳佳量化工作台 · UI",
        "version": VERSION,
        "as_of": AS_OF,
        "started_at": _now(),
        "stub_mode": True,
        "python": "3.12",
        "backend": "http.server（标准库）",
        "endpoints": 34,
        "checks": [
            {"id": "static_pages", "label": "7 屏静态页", "ok": True},
            {"id": "api_contract", "label": "接口契约（stub）", "ok": True},
            {"id": "enums", "label": "枚举下发 ≥ 6 组", "ok": len(ENUMS) >= 6},
            {"id": "real_adapters", "label": "真实产物适配", "ok": True},
        ],
    }


# ---------------------------------------------------------------------------
# 总览（只读）
# ---------------------------------------------------------------------------
def get_overview(params: Dict[str, Any], payload: Dict[str, Any]) -> Dict[str, Any]:
    a = SESS["a"]
    return {
        "as_of": AS_OF,
        "snapshot_id": "SN20261116-07",
        "headline": "今日 3 条告警，其中 1 条需要人工确认",
        "mode": "dry",
        "cards": [
            {"key": "signals", "label": "今日信号数", "value": 12, "unit": "条", "fmt": "int",
             "sub": "Top-5 待执行，其余进观察名单", "tone": "flat", "href": "/a"},
            {"key": "position", "label": "当前仓位", "value": 0.62, "unit": "", "fmt": "pct",
             "sub": "上限 100%，单标的上限 20%", "tone": "flat", "href": "/d"},
            {"key": "budget", "label": "预算余量", "value": 300 - a["used_backtests"], "unit": "次回测",
             "fmt": "int", "sub": "本轮已用 {0} 次".format(a["used_backtests"]), "tone": "flat", "href": "/a"},
            {"key": "alerts", "label": "告警条数", "value": 3, "unit": "条", "fmt": "int",
             "sub": "1 严重 / 2 警告", "tone": "bad", "href": "/d"},
        ],
        "market": [
            {"name": "沪深300ETF", "code": "510300.SH", "last": 4.117, "chg": 0.0128, "digits": 3},
            {"name": "创业板ETF", "code": "159915.SZ", "last": 2.236, "chg": -0.0067, "digits": 3},
            {"name": "两市成交额", "code": "SUM", "last": 14845.0, "chg": 0.0361, "digits": 0},
            {"name": "涨停家数", "code": "LIMIT_UP", "last": 26.0, "chg": -0.2110, "digits": 0},
        ],
        "pipeline": [
            {"stage": "A", "name": "因子挖掘", "status": "running", "summary": "第 12/内部轮次，已用 86 次回测",
             "progress": 12, "progress_total": 50, "href": "/a"},
            {"stage": "B", "name": "通达信转换", "status": "pending", "summary": "1 个公式待复核回测",
             "progress": None, "progress_total": None, "href": "/b"},
            {"stage": "C", "name": "盘感转策略", "status": "draft", "summary": "2 个草稿包，风控入口已拦截",
             "progress": None, "progress_total": None, "href": "/c"},
            {"stage": "D", "name": "风控网关", "status": "official", "summary": "参数已保存，今日 4 单待人工执行",
             "progress": None, "progress_total": None, "href": "/d"},
            {"stage": "E", "name": "绩效复盘", "status": "pending", "summary": "1 条干预待审批，全局未锁",
             "progress": None, "progress_total": None, "href": "/e"},
        ],
        "alerts": [
            {"id": "AL-20261116-001", "level": "bad", "title": "东财数据源 403，已跳过本日（不重试）",
             "at": "2026-11-16 09:31", "href": "/d"},
            {"id": "AL-20261116-002", "level": "warn", "title": "F_volume M2 缩量触发（dry 模式，折减未生效）",
             "at": "2026-11-16 15:05", "href": "/d"},
            {"id": "AL-20261116-003", "level": "warn", "title": "paper 与 csv 交割单差异 0.4%，在容差内",
             "at": "2026-11-16 16:20", "href": "/e"},
        ],
        "alert_count": 3,
    }


# ---------------------------------------------------------------------------
# A 屏：因子挖掘
# ---------------------------------------------------------------------------
def get_a_tasks(params: Dict[str, Any], payload: Dict[str, Any]) -> Dict[str, Any]:
    a = SESS["a"]
    tasks = [
        {"id": "T-20261116-01", "name": "宽基轮动 v2（2022–2023 段）", "strategy_type": "rotation",
         "status": "running", "created_at": "2026-11-16 09:12", "locked_at": "2026-11-16 09:12",
         "progress": {"round": a["round"] if a["running"] else 12, "total": 50,
                      "used_backtests": a["used_backtests"] if a["running"] else 86, "budget": 300},
         "note": "参数启动即锁，改任一信号参数只能新建任务"},
        {"id": "T-20261115-03", "name": "行业主题动量 v1", "strategy_type": "multi_factor",
         "status": "official", "created_at": "2026-11-15 14:02", "locked_at": "2026-11-15 14:02",
         "progress": {"round": 50, "total": 50, "used_backtests": 287, "budget": 300},
         "note": "五闸门全过"},
        {"id": "T-20261114-02", "name": "均值回复实验（未过 PBO）", "strategy_type": "mean_revert",
         "status": "draft", "created_at": "2026-11-14 20:31", "locked_at": "2026-11-14 20:31",
         "progress": {"round": 50, "total": 50, "used_backtests": 265, "budget": 300},
         "note": "gate_pbo 0.46 超线，只能出草稿"},
    ]
    return {"tasks": tasks, "budget": {"total": 300, "used": 86, "left": 214}, "as_of": AS_OF}


def get_a_form(params: Dict[str, Any], payload: Dict[str, Any]) -> Dict[str, Any]:
    return {
        "locked": False,
        "lock_notice": "提交后参数立刻锁定（params_locked_at 落库）。锁定后要改任何一个影响信号的参数，只能新建任务——不能就地改。",
        "groups": [
            {"key": "pool", "title": "一、标的池", "fields": [
                {"key": "pool_size", "label": "池内标的数", "type": "number", "value": 62, "fmt": "int",
                 "min": 20, "max": 120, "help": "宽基 + 行业主题；排除跨境与商品"},
                {"key": "exclude_cross_border", "label": "排除跨境", "type": "checkbox", "value": True,
                 "help": "宪法 §2 第 16 项，固定为真"},
                {"key": "min_amount_wan", "label": "日均成交额下限（万元）", "type": "number", "value": 5000,
                 "fmt": "int", "min": 0, "max": 1000000, "help": "低于此值的标的剔除"},
                {"key": "category", "label": "类别", "type": "text", "value": "宽基+行业主题",
                 "help": "按 category 字段过滤"},
            ]},
            {"key": "split", "title": "二、三段切分", "fields": [
                {"key": "segment_year", "label": "切分方案", "type": "select", "enum": "timeframe",
                 "value": "1d", "help": "回测粒度：日线（一期固定）"},
                {"key": "seg1", "label": "第一段", "type": "text", "value": "2019–2021",
                 "help": "起点后移到 2019：2017–2018 池内仅 6–10 只，截面无统计意义"},
                {"key": "seg2", "label": "第二段", "type": "text", "value": "2022–2023", "help": "含 2022 熊市"},
                {"key": "seg3", "label": "第三段", "type": "text", "value": "2024–2025H1", "help": "含 2024 反转"},
                {"key": "embargo_days", "label": "embargo（交易日）", "type": "number", "value": 5,
                 "fmt": "int", "min": 0, "max": 30, "help": "防前视，固定 5"},
                {"key": "test_lock", "label": "测试集", "type": "checkbox", "value": False,
                 "help": "全局只开一次，开启需人工开锁并写日志"},
            ]},
            {"key": "gates", "title": "三、闸门阈值", "fields": [
                {"key": "gate_t", "label": "t 统计量 >", "type": "number", "value": 3.5, "fmt": "num2",
                 "min": 1, "max": 10, "step": 0.1, "help": "且有效天数 ≥ 120"},
                {"key": "gate_dsr", "label": "DSR >", "type": "number", "value": 0.95, "fmt": "num2",
                 "min": 0, "max": 1, "step": 0.01, "help": "生产策略立场"},
                {"key": "gate_pbo", "label": "PBO <", "type": "number", "value": 0.40, "fmt": "num2",
                 "min": 0, "max": 1, "step": 0.01, "help": "过拟合概率上限"},
                {"key": "gate_corr", "label": "与已有因子相关 <", "type": "number", "value": 0.75,
                 "fmt": "num2", "min": 0, "max": 1, "step": 0.01, "help": "超出则视为重复因子"},
                {"key": "gate_segment", "label": "分段一致性", "type": "text", "value": "≥ 3/4 季度同号",
                 "help": "按季度不按年"},
            ]},
            {"key": "generate", "title": "四、生成参数", "fields": [
                {"key": "n_hypothesis", "label": "每轮候选假设", "type": "number", "value": 20,
                 "fmt": "int", "min": 1, "max": 100, "help": "决定 N，不要动"},
                {"key": "n_backtest", "label": "每轮实回测", "type": "number", "value": 30,
                 "fmt": "int", "min": 1, "max": 100, "help": "直接消耗预算"},
                {"key": "mut_window", "label": "窗口变异概率", "type": "number", "value": 0.30,
                 "fmt": "num2", "min": 0, "max": 1, "step": 0.01, "help": "只影响收敛速度"},
                {"key": "mut_operator", "label": "算子变异概率", "type": "number", "value": 0.20,
                 "fmt": "num2", "min": 0, "max": 1, "step": 0.01, "help": "只影响收敛速度"},
                {"key": "seed", "label": "随机种子", "type": "number", "value": 20261116,
                 "fmt": "int", "help": "同种子可复现"},
            ]},
        ],
        "config_hash": "9f2c1ab4e0d7",
    }


def post_a_task(params: Dict[str, Any], payload: Dict[str, Any]) -> Dict[str, Any]:
    a = SESS["a"]
    name = (payload or {}).get("name") or "未命名任务"
    errors = []
    if not str(name).strip():
        errors.append({"field": "name", "message": "任务名不能为空"})
    if len(str(name)) > 60:
        errors.append({"field": "name", "message": "任务名不得超过 60 字"})
    if errors:
        return {"ok": False, "errors": errors, "status": "validate_failed"}
    tid = "T-" + date.today().strftime("%Y%m%d") + "-0{}".format(len(str(name)) % 9 + 1)
    task = {
        "id": tid, "name": name, "strategy_type": (payload or {}).get("strategy_type") or "rotation",
        "status": "draft", "created_at": _now(), "locked_at": _now(),
        "progress": {"round": 0, "total": 50, "used_backtests": 0, "budget": 300},
        "note": "参数已锁定（params_locked_at 写入），只能新建任务不能就地改",
    }
    a.update({"task": task, "running": False, "round": 0, "used_backtests": 0})
    return {"task": task, "locked_at": _now(), "locked": True,
            "warning": "参数已锁定且不可逆；要改只能新建任务"}


def post_a_run(params: Dict[str, Any], payload: Dict[str, Any]) -> Dict[str, Any]:
    a = SESS["a"]
    if not a.get("task"):
        return {"ok": False, "error_code": "PARAMS_NOT_LOCKED",
                "message": "参数未锁定：请先提交任务（第 3 步）", "state": "blocked"}
    if a["used_backtests"] + 30 > a["budget_total"]:
        return {"ok": False, "error_code": "BUDGET_EXHAUSTED",
                "message": "预算不足：剩余 {0} 次，本轮需 30 次".format(a["budget_total"] - a["used_backtests"]),
                "state": "blocked"}
    a["running"] = True
    a["round"] = min(a["total"], a["round"] + 1)
    a["used_backtests"] += 30
    a["task"]["status"] = "running"
    a["task"]["progress"].update({"round": a["round"], "used_backtests": a["used_backtests"]})
    return {"task_id": a["task"]["id"], "state": "running", "round": a["round"], "total": a["total"],
            "used_backtests": a["used_backtests"], "budget_total": a["budget_total"],
            "message": "第 {0} 轮已开始".format(a["round"])}


def get_a_round(params: Dict[str, Any], payload: Dict[str, Any]) -> Dict[str, Any]:
    a = SESS["a"]
    n = int(params.get("n") or a["round"] or 1)
    picks = [
        {"rank": 1, "factor": "amt_rank_60", "symbol": "510300.SH", "name": "沪深300ETF",
         "ic": 0.0612, "fitness": 0.842, "verdict": "pass"},
        {"rank": 2, "factor": "theme_mom_20", "symbol": "512480.SH", "name": "半导体ETF",
         "ic": 0.0487, "fitness": 0.791, "verdict": "pass"},
        {"rank": 3, "factor": "breadth_5d", "symbol": "159915.SZ", "name": "创业板ETF",
         "ic": 0.0395, "fitness": 0.755, "verdict": "suspect"},
        {"rank": 4, "factor": "zhaban_rate", "symbol": "512880.SH", "name": "证券ETF",
         "ic": 0.0281, "fitness": 0.701, "verdict": "pending"},
        {"rank": 5, "factor": "gap_open", "symbol": "588000.SH", "name": "科创50ETF",
         "ic": None, "fitness": 0.688, "verdict": "invalid"},
    ]
    return {
        "round": n, "total": a["total"], "task_id": (a["task"] or {}).get("id", "T-20261116-01"),
        "top5": picks,
        "lineage": "amt_rank_60 ← (rank(amt, 60) > 0.8) ∧ (theme_mom_20 > 0.55)",
        "budget": {"used": a["used_backtests"] or 86, "total": a["budget_total"]},
        "audit": [
            {"level": "warn", "text": "第 3 名 verdict=suspect：IC 集中在 7 个交易日，需扩样本"},
            {"level": "info", "text": "第 5 名缺 IC 字段，已标 invalid（不参与排名）"},
            {"level": "info", "text": "本轮 20 假设 / 30 实回测，预算扣减 30"},
        ],
        "finished_at": _now(),
    }


def post_a_stop(params: Dict[str, Any], payload: Dict[str, Any]) -> Dict[str, Any]:
    a = SESS["a"]
    a["running"] = False
    if a.get("task"):
        a["task"]["status"] = "interrupted"
    return {"state": "interrupted", "round": a["round"], "total": a["total"],
            "message": "当前轮跑完后停止；已产生的 run card 全部保留"}


def post_a_finalize(params: Dict[str, Any], payload: Dict[str, Any]) -> Dict[str, Any]:
    gates = [
        {"key": "gate_t", "label": "gate_t", "value": 3.82, "threshold": 3.5, "fmt": "num2", "passed": True,
         "detail": "有效天数 214 ≥ 120"},
        {"key": "gate_dsr", "label": "gate_dsr", "value": 0.962, "threshold": 0.95, "fmt": "num2", "passed": True},
        {"key": "gate_pbo", "label": "gate_pbo", "value": 0.46, "threshold": 0.40, "fmt": "num2", "passed": False,
         "detail": "超线 0.06，交叉验证选择次数偏多"},
        {"key": "gate_corr", "label": "gate_corr", "value": 0.62, "threshold": 0.75, "fmt": "num2", "passed": True},
        {"key": "gate_segment", "label": "gate_segment", "value": 3, "threshold": 3, "fmt": "int", "passed": True,
         "detail": "3/4 季度同号"},
    ]
    all_pass = all(g["passed"] for g in gates)
    rank = "official" if all_pass else "draft"
    pkg = "P" + date.today().strftime("%Y%m%d") + "-A-0001"
    SESS["a"]["finalized"] = {"package_id": pkg, "rank": rank}
    return {"package_id": pkg, "rank": rank, "gates": gates,
            "blockers": [{"gate": g["key"], "reason": g.get("detail") or "未达阈值"}
                         for g in gates if not g["passed"]],
            "artifact": "quant/a/packages/{0}/".format(pkg),
            "note": "五闸门全过才允许 official；否则只能出 draft 并进入风控预览"}


# ---------------------------------------------------------------------------
# B 屏：通达信公式转换
# ---------------------------------------------------------------------------
WHITELIST = {"MA", "SMA", "EMA", "STD", "CROSS", "REF", "HHV", "LLV", "SUM", "MAX", "MIN",
             "ABS", "IF", "CLOSE", "OPEN", "HIGH", "LOW", "VOL"}

SAMPLE_FORMULA = """MA5:=MA(CLOSE,5);
MA20:=MA(CLOSE,20);
MID:=MA(CLOSE,20);
SD:=STD(CLOSE,20);
BUY:CROSS(MA5,MA20) AND CLOSE>MA(CLOSE,60);
SELL:CROSS(MA20,MA5) OR CLOSE<LLV(LOW,10);
"""


def _parse_lines(text: str) -> List[Dict[str, Any]]:
    import re
    out = []
    for i, line in enumerate(text.splitlines(), start=1):
        raw = line.strip()
        if not raw:
            out.append({"n": i, "text": "", "kind": "blank"})
            continue
        kind = "assign" if ":=" in raw else ("buy" if raw.upper().startswith("BUY") else
                                             ("sell" if raw.upper().startswith("SELL") else "expr"))
        out.append({"n": i, "text": raw, "kind": kind,
                    "funcs": sorted(set(re.findall(r"([A-Za-z_][A-Za-z0-9_]*)\s*\(", raw)))})
    return out


def post_b_parse(params: Dict[str, Any], payload: Dict[str, Any]) -> Dict[str, Any]:
    text = (payload or {}).get("formula") or SAMPLE_FORMULA
    lines = _parse_lines(text)
    errors, buy, sell, vars_ = [], [], [], []
    for ln in lines:
        for fn in ln.get("funcs") or []:
            if fn.upper() not in WHITELIST:
                errors.append({"fn": fn, "line": ln["n"], "message": "白名单外函数"})
        if ln["kind"] == "buy":
            buy.append({"line": ln["n"], "expr": ln["text"]})
        if ln["kind"] == "sell":
            sell.append({"line": ln["n"], "expr": ln["text"]})
        if ln["kind"] == "assign":
            name, _, expr = ln["text"].partition(":=")
            vars_.append({"name": name.strip(), "expr": expr.strip(), "kind": "number",
                          "children": [{"name": "arg", "expr": expr.strip(), "kind": "series"}]})
    SESS["b"]["parsed"] = True
    return {"formula": text, "formula_lines": lines, "buy": buy, "sell": sell, "vars": vars_,
            "errors": errors, "summary": "解析出 {0} 买 / {1} 卖 / {2} 中间变量".format(len(buy), len(sell), len(vars_))}


def post_b_translate(params: Dict[str, Any], payload: Dict[str, Any]) -> Dict[str, Any]:
    if not SESS["b"]["parsed"]:
        return {"ok": False, "error_code": "NOT_PARSED", "message": "请先解析公式（第 1 步）"}
    code = [
        "import numpy as np",
        "from khquant.api import series",
        "",
        "def build(ctx):",
        "    close = ctx.close",
        "    # SMA/STD 已映射到 khquant 的移动窗口算子，窗口 = 20",
        "    ma5 = series.ma(close, 5)",
        "    ma20 = series.ma(close, 20)",
        "    sd = series.std(close, 20)",
        "    buy = series.cross(ma5, ma20) & (close > series.ma(close, 60))",
        "    sell = series.cross(ma20, ma5) | (close < series.llv(ctx.low, 10))",
        "    return {'entry': buy, 'exit': sell}",
    ]
    SESS["b"]["translated"] = True
    return {"code": code, "unsupported": [], "target": "khquant 1.4",
            "note": "SMA/STD 处已加注释说明窗口映射"}


def post_b_verify(params: Dict[str, Any], payload: Dict[str, Any]) -> Dict[str, Any]:
    if not SESS["b"]["translated"]:
        return {"ok": False, "error_code": "NOT_TRANSLATED", "message": "请先翻译（第 3 步）"}
    SESS["b"]["verified"] = True
    return {"run_id": "KH-20261116-0042", "status": "ok", "exit_code": 0,
            "last_log": "kh run finished: 1482 bars, 37 trades, exit 0",
            "elapsed_sec": 5.2, "verdict": "pass",
            "metrics": {"return": 0.2841, "sharpe": 1.37, "mdd": -0.1832, "win_rate": 0.568},
            "result_dir": "%LOCALAPPDATA%\\khQuant\\backtest_results\\20261116-0042"}


def get_b_report(params: Dict[str, Any], payload: Dict[str, Any]) -> Dict[str, Any]:
    items = [
        {"key": "trades", "label": "成交笔数", "fmt": "int", "tdx": 37, "kh": 37, "same": True},
        {"key": "return", "label": "区间收益", "fmt": "pct", "tdx": 0.2841, "kh": 0.2841, "same": True},
        {"key": "mdd", "label": "最大回撤", "fmt": "pct", "tdx": 0.1832, "kh": 0.1907, "same": False},
        {"key": "win_rate", "label": "胜率", "fmt": "pct", "tdx": 0.5676, "kh": 0.5676, "same": True},
    ]
    return {"items": items, "pass_rate": 0.75, "total": 4,
            "note": "只高亮不一致的格子；一致性 ≥ 90% 才可出正式包"}


def post_b_grid(params: Dict[str, Any], payload: Dict[str, Any]) -> Dict[str, Any]:
    combos = int((payload or {}).get("count") or 12)
    if combos > 200:
        return {"ok": False, "error_code": "GRID_LIMIT", "message": "参数网格超过 200 组，已拒绝"}
    trials = []
    for i in range(min(combos, 8)):
        trials.append({"id": "G{0:03d}".format(i + 1),
                       "params": {"fast": 5 + i * 5, "slow": 20 + i * 10},
                       "status": "queued"})
    return {"count": combos, "trials": trials, "queued": True,
            "note": "每组参数一条 trial，实回测次数从预算里扣"}


def post_b_package(params: Dict[str, Any], payload: Dict[str, Any]) -> Dict[str, Any]:
    if not SESS["b"]["verified"]:
        return {"ok": False, "error_code": "NOT_VERIFIED",
                "message": "第 4 步没跑过 kh run，不能出包（硬门槛）",
                "blocked_reason": "未跑过 kh run 复核回测"}
    pass_rate = 0.75
    rank = "official" if pass_rate >= 0.90 else "draft"
    pkg = "P" + date.today().strftime("%Y%m%d") + "-B-0001"
    SESS["b"]["packaged"] = {"package_id": pkg, "rank": rank}
    return {"package_id": pkg, "rank": rank, "pass_rate": pass_rate,
            "d_entry_enabled": rank == "official",
            "blocked_reason": None if rank == "official" else "一致率 75% < 90%，只能出 draft，风控入口置灰"}


# ---------------------------------------------------------------------------
# C 屏：盘感转策略
# ---------------------------------------------------------------------------
C_QUESTIONS = [
    {"id": "q1", "text": "这套策略是给单只标的择时，还是在标的池里选股？", "kind": "select",
     "options": [{"value": "single_timing", "label": "单标的择时"},
                 {"value": "pool_ranking", "label": "标的池选股"}], "default": "single_timing",
     "why": "决定 config_json 的 universe 结构"},
    {"id": "q2", "text": "看什么周期？", "kind": "select", "enum": "timeframe",
     "options": [{"value": "1d", "label": "日线"}, {"value": "1w", "label": "周线"}], "default": "1d",
     "why": "一期只做日线"},
    {"id": "q3", "text": "买入条件用一句话描述", "kind": "text", "default": "双均线金叉买死叉卖",
     "why": "会被翻译成 entry 表达式"},
    {"id": "q4", "text": "要不要加趋势过滤？", "kind": "select",
     "options": [{"value": "ma60", "label": "加 60 日均线过滤"}, {"value": "none", "label": "不加"}],
     "default": "ma60", "why": "未指定具体均线时按 60 日 baseline，需核对"},
    {"id": "q5", "text": "仓位怎么给？", "kind": "select",
     "options": [{"value": "full", "label": "满仓"}, {"value": "half", "label": "半仓"}],
     "default": "full", "why": "最终仍受风控单标的上限 20% 约束"},
    {"id": "q6", "text": "成本假设？", "kind": "text", "default": "佣金 0.025%，滑点 1 跳",
     "why": "写进 costs 槽位"},
]


def get_c_types(params: Dict[str, Any], payload: Dict[str, Any]) -> Dict[str, Any]:
    return {"types": [
        {"value": "single_timing", "label": "单标的择时", "desc": "一个标的，只决定买/卖时点", "questions": 6},
        {"value": "pool_ranking", "label": "标的池选股", "desc": "池内排序，取前 N 建仓", "questions": 8},
    ]}


def _c_next_index() -> int:
    return len([k for k, v in SESS["c"]["answers"].items() if v not in (None, "")])


def get_c_template(params: Dict[str, Any], payload: Dict[str, Any]) -> Dict[str, Any]:
    t = params.get("type") or SESS["c"].get("type")
    if t and t not in ("single_timing", "pool_ranking"):
        return {"ok": False, "error_code": "TEMPLATE_NOT_FOUND", "message": "未注册该类型：{0}".format(t)}
    SESS["c"]["type"] = t or "single_timing"
    idx = _c_next_index()
    idx = min(idx, len(C_QUESTIONS) - 1)
    return {"type": SESS["c"]["type"], "total": len(C_QUESTIONS), "index": idx,
            "question": C_QUESTIONS[idx], "answers": SESS["c"]["answers"]}


def post_c_answer(params: Dict[str, Any], payload: Dict[str, Any]) -> Dict[str, Any]:
    p = payload or {}
    qid = p.get("id")
    val = p.get("value")
    if not qid:
        return {"ok": False, "error_code": "BAD_ANSWER", "message": "缺少 id"}
    if val in (None, ""):
        return {"ok": False, "error_code": "BAD_ANSWER", "message": "答案不能为空", "field": qid}
    SESS["c"]["answers"][qid] = val
    answers = SESS["c"]["answers"]
    idx = 0
    for i, q in enumerate(C_QUESTIONS):
        if q["id"] not in answers:
            idx = i
            break
    else:
        idx = len(C_QUESTIONS)
    nxt = C_QUESTIONS[idx] if idx < len(C_QUESTIONS) else None
    return {"id": qid, "index": idx, "total": len(C_QUESTIONS), "answered": answers,
            "next": nxt, "done": nxt is None,
            "recomputed": True, "note": "改了前面的答案会重算后续默认值"}


def get_c_preview(params: Dict[str, Any], payload: Dict[str, Any]) -> Dict[str, Any]:
    ans = SESS["c"]["answers"]
    cfg = {
        "strategy_type": "ma_cross",
        "template_id": SESS["c"].get("type") or "single_timing",
        "slots": {
            "universe": {"value": "510300.SH", "quote": "沪深300ETF"},
            "timeframe": {"value": ans.get("q2", "1d"), "quote": "日线"},
            "entry": {"value": "CROSS(MA(CLOSE,5),MA(CLOSE,20))", "quote": ans.get("q3", "双均线金叉买死叉卖")},
            "exit": {"value": "CROSS(MA(CLOSE,20),MA(CLOSE,5))", "quote": "死叉卖"},
            "filters": {"value": ["CLOSE>MA(CLOSE,60)"], "quote": "加趋势过滤", "assumed": True},
            "sizing": {"value": ans.get("q5", "full"), "quote": "满仓"},
            "costs": {"value": {"commission_rate": 0.0003, "slippage_ticks": 1}, "quote": "默认成本（内部编号 04：与真源 e/config.py / d/config.yaml cost.COMMISSION_RATE=0.0003 对齐）"},
        },
    }
    code = [
        "def build(ctx):",
        "    close = ctx.close",
        "    fast = series.ma(close, 5)   # 由 q3 回答生成",
        "    slow = series.ma(close, 20)",
        "    entry = series.cross(fast, slow)",
        "    exit_ = series.cross(slow, fast)",
        "    return {'entry': entry, 'exit': exit_}",
    ]
    field_map = [
        {"field": "entry.value", "slot": "entry", "line": 4, "source": "q3"},
        {"field": "exit.value", "slot": "exit", "line": 5, "source": "q3"},
        {"field": "filters.value", "slot": "filters", "line": 0, "source": "q4（assumed）"},
        {"field": "sizing.value", "slot": "sizing", "line": 0, "source": "q5"},
    ]
    return {"config_json": cfg, "code": code, "field_map": field_map,
            "assumed_fields": ["filters"], "mode": SESS["c"]["mode"]}


def post_c_finalize(params: Dict[str, Any], payload: Dict[str, Any]) -> Dict[str, Any]:
    ans = SESS["c"]["answers"]
    pkg = {"config": ans, "type": SESS["c"].get("type"), "mode": SESS["c"]["mode"]}
    sha = _sha(pkg)
    pid = "P" + date.today().strftime("%Y%m%d") + "-C-0004"
    SESS["c"]["finalized"] = {"package_id": pid, "sha256": sha}
    return {"package_id": pid, "sha256": sha,
            "rank": "draft" if SESS["c"]["mode"] == "freeform" else "official",
            "mode": SESS["c"]["mode"], "render_deterministic": True,
            "note": "两次渲染一致（sha256 相同）才允许出包"}


def post_c_mode(params: Dict[str, Any], payload: Dict[str, Any]) -> Dict[str, Any]:
    mode = (payload or {}).get("mode") or "freeform"
    SESS["c"]["mode"] = mode
    return {"mode": mode, "d_entry_enabled": mode == "guided",
            "banner": "自由草稿模式已开启：本次生成的包 rank=draft，「去风控」永久置灰（服务端拦截，改前端无效）"
                      if mode == "freeform" else None,
            "banner_level": "bad", "dismissible": False}


def post_c_draft(params: Dict[str, Any], payload: Dict[str, Any]) -> Dict[str, Any]:
    pid = "P" + date.today().strftime("%Y%m%d") + "-C-0005"
    return {"package_id": pid, "rank": "draft", "d_entry_enabled": False,
            "blocked_reason": "rank=draft 且 mode=freeform：D 入口在服务端抛异常，不靠界面置灰",
            "sha256": _sha({"pkg": pid}), "mode": SESS["c"]["mode"]}


# ---------------------------------------------------------------------------
# D 屏：风控网关
# ---------------------------------------------------------------------------
D_CONFIG = {
    "t_low": 0.26,
    "thresholds": {"t_low": 0.26},
    # 内部编号：这里是**兜底副本**。v2.8.29 已解除 dry（accept/params.yaml dry.f_dry_run=false），
    # 副本若继续写 True 就会在真源读不到时告诉用户「还在干跑」——而兜底恰恰是最没人复核的那条路。
    # 副本与真源的漂移由 scripts/check_stub_copy_drift.py 机检（内部编号 新增，带反例）。
    "f_dry_run": False,
    "updated_at": UPDATED_AT,
    "groups": [
        {"key": "level", "title": "一、层级权重与门槛", "desc": "改这里会同时影响第 3、5、8 步",
         "params": [
             {"key": "t_low", "label": "t_low 叠加门槛", "value": 0.26, "fmt": "score100", "unit": "分",
              "tier": "fixed", "min": 0, "max": 1, "step": 0.01,
              "help": "存储 0–1，界面显示分数；只在乘健康度之前判一次"},
             {"key": "w_l0", "label": "W_L0（系统级）", "value": 0.80, "fmt": "num2", "tier": "fixed",
              "min": 0, "max": 1, "step": 0.01, "help": "必须 W_L0 ≥ W_L1 ≥ W_L2 ≥ W_L3"},
             {"key": "w_l1", "label": "W_L1（市场级）", "value": 0.40, "fmt": "num2", "tier": "fixed",
              "min": 0, "max": 1, "step": 0.01},
             {"key": "w_l2", "label": "W_L2（板块级）", "value": 0.20, "fmt": "num2", "tier": "fixed",
              "min": 0, "max": 1, "step": 0.01},
             {"key": "w_l3", "label": "W_L3（个券级）", "value": 0.10, "fmt": "num2", "tier": "fixed",
              "min": 0, "max": 1, "step": 0.01},
             {"key": "max_symbol_pos", "label": "单标的上限", "value": 0.40, "fmt": "pct", "tier": "fixed",
              "min": 0.05, "max": 1.0, "step": 0.01,
              "help": "运行时由 base×λ÷N 派生（内部编号）；此处只是未开档位时的兜底上限（内部编号 对齐真源 0.40，v2.8.31/内部编号 后 0.50 已废）"},
             {"key": "min_order_amount", "label": "最小发单金额", "value": 2000, "fmt": "money", "tier": "fixed",
              "min": 500, "max": 20000, "step": 500, "help": "只过滤碎单，不是仓位地板"},
         ]},
        {"key": "event", "title": "二、事件与衰减", "desc": "改这里影响第 2 步（事件层）",
         "params": [
             {"key": "decay_daily", "label": "每日衰减", "value": 0.90, "fmt": "num2", "tier": "fixed",
              "min": 0.5, "max": 1, "step": 0.01, "help": "从最后一次出现起算"},
             {"key": "recurrence", "label": "复发递减", "value": 0.80, "fmt": "num2", "tier": "fixed",
              "min": 0.5, "max": 1, "step": 0.01, "help": "0.8^(n−1)"},
             {"key": "cap_ratio", "label": "单主题封顶", "value": 1.20, "fmt": "num2", "tier": "suggest",
              "min": 1, "max": 2, "step": 0.05, "help": "≤ 本层 W_Lx × 本值"},
             {"key": "block_buy_blacklist", "label": "黑名单只拦买入", "value": True, "tier": "fixed",
              "help": "黑名单不清仓；清仓需人工勾选 force_liquidate"},
         ]},
        {"key": "factor", "title": "三、F 因子", "desc": "dry 期折减按代码强制 1.0",
         "params": [
             {"key": "f_dry_run", "label": "dry 模式（v2.8.29 已解除）", "value": False, "tier": "fixed",
              "help": "兜底副本；真值以 accept/params.yaml 的 dry.f_dry_run 为准。解除后 F_total 真实折减"},
             {"key": "f_enabled", "label": "启用因子", "value": "F_volume,F_breadth,F_limit", "tier": "suggest",
              "help": "其余 13 个默认关，关闭的写 NULL 不写 0"},
             {"key": "vol_pct", "label": "F_volume M1 分位", "value": 0.20, "fmt": "pct", "tier": "suggest",
              "min": 0, "max": 1, "step": 0.01},
             {"key": "vol_drop", "label": "F_volume M2 缩量", "value": -0.30, "fmt": "pct", "tier": "suggest",
              "min": -1, "max": 0, "step": 0.01},
             {"key": "breadth_ratio", "label": "F_breadth 宽度", "value": 0.50, "fmt": "num2", "tier": "suggest",
              "min": 0, "max": 1, "step": 0.01},
             {"key": "limit_up_cnt", "label": "F_limit 涨停数", "value": 20, "fmt": "int", "tier": "suggest",
              "min": 0, "max": 200, "step": 1},
             {"key": "zhaban_rate", "label": "F_limit 炸板率", "value": 0.40, "fmt": "pct", "tier": "suggest",
              "min": 0, "max": 1, "step": 0.01},
         ]},
        {"key": "exec", "title": "四、执行与通道", "desc": "改这里影响第 8、9 步",
         "params": [
             {"key": "lot", "label": "最小单位（股）", "value": 100, "fmt": "int", "tier": "fixed",
              "min": 100, "max": 1000, "step": 100},
             {"key": "commission_rate", "label": "佣金率", "value": 0.0003, "fmt": "num3", "tier": "suggest",
              "min": 0, "max": 0.01, "step": 0.00001},
             {"key": "slippage_ticks", "label": "滑点（跳）", "value": 1, "fmt": "int", "tier": "suggest",
              "min": 0, "max": 10, "step": 1},
             {"key": "force_liquidate_requires_confirm", "label": "清仓需手输确认", "value": True, "tier": "fixed",
              "help": "手输「确认」+ 显示影响范围 + 不可撤销提示，三项缺一不可"},
         ]},
    ],
}


def get_d_config(params: Dict[str, Any], payload: Dict[str, Any]) -> Dict[str, Any]:
    d = dict(D_CONFIG)
    d["groups"] = [dict(g) for g in D_CONFIG["groups"]]
    d["saved"] = SESS["d"]["saved"]
    d["trial_id"] = SESS["d"]["trial_id"]
    return d


def post_d_config(params: Dict[str, Any], payload: Dict[str, Any]) -> Dict[str, Any]:
    """服务端校验（与前端各写一遍，只写前端等于没写）。"""
    p = payload or {}
    errors = []
    weights = {}
    for k in ("w_l0", "w_l1", "w_l2", "w_l3"):
        if k in p:
            try:
                weights[k] = float(p[k])
            except (TypeError, ValueError):
                errors.append({"field": k, "message": "必须是数字"})
    if len(weights) == 4:
        order = [weights["w_l0"], weights["w_l1"], weights["w_l2"], weights["w_l3"]]
        for i in range(3):
            if order[i] < order[i + 1]:
                errors.append({"field": "w_l{0}".format(i + 1),
                               "message": "层级权重倒挂：必须 W_L0 ≥ W_L1 ≥ W_L2 ≥ W_L3（{0} < {1}）".format(
                                   order[i], order[i + 1])})
    if "min_order_amount" in p:
        try:
            if float(p["min_order_amount"]) < 2000:
                errors.append({"field": "min_order_amount",
                               "message": "低于 2000 元会让 Top-5 微调全部被抑制（宪法 §2 第 10 项）"})
        except (TypeError, ValueError):
            errors.append({"field": "min_order_amount", "message": "必须是数字"})
    if "max_symbol_pos" in p:
        try:
            if float(p["max_symbol_pos"]) > 1.0:
                # 2026-12-03：旧阈值 0.20 是 A5 授权前的宪法值；现值域 0.05–1.0，
                # 且运行时由 base×λ÷N 覆盖。写死 0.20 会让参数台永远判不合规。
                errors.append({"field": "max_symbol_pos",
                               "message": "单标的上限不得超过 1.0（满仓基准，A1）"})
        except (TypeError, ValueError):
            errors.append({"field": "max_symbol_pos", "message": "必须是数字"})
    if errors:
        return {"ok": False, "error_code": "CONFIG_INVALID", "saved": False, "errors": errors,
                "message": "参数未保存：{0} 项不合法".format(len(errors))}
    SESS["d"]["saved"] = True
    SESS["d"]["trial_id"] = "TR-" + date.today().strftime("%Y%m%d") + "-01"
    return {"saved": True, "trial_id": SESS["d"]["trial_id"], "errors": [],
            "impacts": [
                {"step": 3, "text": "t_low / W_Lx 变化会改变 S_final 与 E_score 的合成结果"},
                {"step": 5, "text": "事件衰减参数改变会让 WatchList 与事件折减重算"},
                {"step": 8, "text": "max_symbol_pos 变化会改变 qty 与 amount"},
            ],
            "applied_at": _now(),
            "note": "已写入 trial 账本；参数启动即锁，改信号参数建议新建 trial"}


def post_d_preview(params: Dict[str, Any], payload: Dict[str, Any]) -> Dict[str, Any]:
    rows = [
        {"symbol": "510300.SH", "name": "沪深300ETF", "price": 4.117, "s0": 0.82, "e_score": 1.0,
         "watch": 1.0, "f_total": 1.0, "f_raw": 0.85, "s_final": 0.82, "w_target": 0.82,
         "w_capped": 0.20, "qty": 4800, "amount": 19761.6, "emitted": True, "suppressed_reason": None,
         "verdict": "pass"},
        {"symbol": "512480.SH", "name": "半导体ETF", "price": 1.062, "s0": 0.71, "e_score": 0.92,
         "watch": 1.0, "f_total": 1.0, "f_raw": 0.90, "s_final": 0.653, "w_target": 0.653,
         "w_capped": 0.20, "qty": 18800, "amount": 19965.6, "emitted": True, "suppressed_reason": None,
         "verdict": "pass"},
        {"symbol": "159915.SZ", "name": "创业板ETF", "price": 2.236, "s0": 0.55, "e_score": 1.0,
         "watch": 0.5, "f_total": 1.0, "f_raw": 0.90, "s_final": 0.275, "w_target": 0.275,
         "w_capped": 0.20, "qty": 8900, "amount": 19900.4, "emitted": True, "suppressed_reason": None,
         "verdict": "pass"},
        {"symbol": "512880.SH", "name": "证券ETF", "price": 1.188, "s0": 0.31, "e_score": 1.0,
         "watch": 1.0, "f_total": 1.0, "f_raw": 0.85, "s_final": 0.31, "w_target": 0.31,
         "w_capped": 0.20, "qty": 1600, "amount": 1900.8, "emitted": False,
         "suppressed_reason": "below_min_amount", "verdict": "fail"},
        {"symbol": "588000.SH", "name": "科创50ETF", "price": 0.986, "s0": 0.0, "e_score": 1.0,
         "watch": 1.0, "f_total": 1.0, "f_raw": 1.0, "s_final": 0.0, "w_target": 0.0,
         "w_capped": 0.0, "qty": 0, "amount": 0.0, "emitted": False,
         "suppressed_reason": "no_signal", "verdict": "fail"},
        {"symbol": "512170.SH", "name": "医疗ETF", "price": 0.412, "s0": 0.0, "e_score": 1.0,
         "watch": 0.5, "f_total": 1.0, "f_raw": 1.0, "s_final": 0.0, "w_target": 0.0,
         "w_capped": 0.0, "qty": 0, "amount": 0.0, "emitted": False,
         "suppressed_reason": "black_list", "verdict": "fail"},
    ]
    return {"as_of": AS_OF, "trial_id": SESS["d"]["trial_id"] or "TR-20261116-00",
            "t_low": 0.26, "f_dry_run": False, "orders": rows,   # 内部编号 兜底副本对齐真源
            "f_panel": [
                {"key": "F_volume", "label": "F_volume 成交额", "would_be": 0.85, "dry": True,
                 "sub": "M2 缩量触发"},
                {"key": "F_breadth", "label": "F_breadth 涨跌宽度", "would_be": 1.00, "dry": True,
                 "sub": "未触发"},
                {"key": "F_limit", "label": "F_limit 涨停/炸板", "would_be": 1.00, "dry": True,
                 "sub": "涨停 26 家未低于 20"},
                {"key": "F_liquid", "label": "F_liquid 流动性", "would_be": None, "dry": True,
                 "sub": "默认关闭"},
            ],
            "chain_note": "S_final = S₀ × E_score × WatchList × F_total；t_low 只在乘健康度之前判一次"}


def get_d_orders(params: Dict[str, Any], payload: Dict[str, Any]) -> Dict[str, Any]:
    orders = [
        {"symbol": "510300.SH", "name": "沪深300ETF", "side": "buy", "price": 4.117, "qty": 4800,
         "amount": 19761.6, "w_capped": 0.20, "emitted": True, "suppressed_reason": None},
        {"symbol": "512480.SH", "name": "半导体ETF", "side": "buy", "price": 1.062, "qty": 18800,
         "amount": 19965.6, "w_capped": 0.20, "emitted": True, "suppressed_reason": None},
        {"symbol": "159915.SZ", "name": "创业板ETF", "side": "buy", "price": 2.236, "qty": 8900,
         "amount": 19900.4, "w_capped": 0.20, "emitted": True, "suppressed_reason": None},
        {"symbol": "512980.SH", "name": "传媒ETF", "side": "sell", "price": 0.931, "qty": 6000,
         "amount": 5586.0, "w_capped": 0.0, "emitted": True, "suppressed_reason": None},
    ]
    suppressed = [
        {"symbol": "512880.SH", "name": "证券ETF", "side": "buy", "price": 1.188, "qty": 1600,
         "amount": 1900.8, "reason": "below_min_amount",
         "reason_text": "1600 股 × 1.188 元 = 1,900.80 元 < 最小发单 2,000 元"},
        {"symbol": "512170.SH", "name": "医疗ETF", "side": "buy", "price": 0.412, "qty": 0,
         "amount": 0.0, "reason": "black_list", "reason_text": "黑名单只拦买入，不清仓"},
    ]
    return {"as_of": AS_OF, "generated_at": "2026-11-16 15:10", "orders": orders,
            "suppressed": suppressed, "emitted_count": len(orders),
            "suppressed_count": len(suppressed),
            "total_amount": sum(o["amount"] for o in orders), "no_auto_trade": True,
            "note": "一期只出指令清单，人工执行；不得自动下单"}


def get_d_conflicts(params: Dict[str, Any], payload: Dict[str, Any]) -> Dict[str, Any]:
    return {"conflicts": [
        {"id": "CF-0001", "symbol": "159915.SZ", "name": "创业板ETF",
         "channel_a": "paper（D 侧信号）", "channel_b": "csv_export（真实成交）",
         "a_score": 0.653, "b_score": 0.412, "verdict": "suspect",
         "allowed_actions": ["score"], "note": "只能给分，不能给方向；跨日冲突已拒绝裁决"},
        {"id": "CF-0002", "symbol": "512880.SH", "name": "证券ETF",
         "channel_a": "paper", "channel_b": "ocr_screenshot",
         "a_score": 0.310, "b_score": None, "verdict": "invalid",
         "allowed_actions": ["score"], "note": "OCR 通道仅对账，不参与裁决"},
    ], "as_of": AS_OF}


def post_d_liquidate(params: Dict[str, Any], payload: Dict[str, Any]) -> Dict[str, Any]:
    p = payload or {}
    missing = []
    if p.get("confirm") != "确认":
        missing.append({"field": "confirm", "message": "必须手输「确认」两个汉字"})
    if not p.get("scope"):
        missing.append({"field": "scope", "message": "必须选择影响范围（全部 / 指定标的）"})
    if not p.get("reason"):
        missing.append({"field": "reason", "message": "必须填写清仓原因"})
    if missing:
        return {"ok": False, "error_code": "CONFIRM_INCOMPLETE", "done": False,
                "errors": missing, "message": "三项缺一不可，已拒绝执行"}
    SESS["d"]["liquidated"] = True
    return {"done": True, "confirmed_at": _now(), "irreversible": True,
            "impact": [{"symbol": "510300.SH", "qty": 4800, "amount": 19761.6},
                       {"symbol": "512480.SH", "qty": 18800, "amount": 19965.6},
                       {"symbol": "159915.SZ", "qty": 8900, "amount": 19900.4}],
            "message": "已生成清仓指令清单（人工执行）；该操作不可撤销"}


# ---------------------------------------------------------------------------
# E 屏：绩效复盘
# ---------------------------------------------------------------------------
def _nav_series(n: int = 40) -> List[Dict[str, Any]]:
    out = []
    sim = 1.0
    live = 1.0
    start = date(2026, 9, 21)
    for i in range(n):
        d = start + timedelta(days=i)
        if d.weekday() >= 5:
            continue
        drift = 0.0042 * ((i * 7) % 11 - 4) / 4.0
        sim *= (1.0 + drift)
        live *= (1.0 + drift * 0.94 - 0.0004)
        out.append({"date": d.strftime("%Y-%m-%d"), "sim": round(sim, 4), "live": round(live, 4)})
    return out


def post_e_import(params: Dict[str, Any], payload: Dict[str, Any]) -> Dict[str, Any]:
    p = payload or {}
    channel = p.get("channel") or "csv_export"
    if channel not in ("paper", "csv_export", "ocr_screenshot", "manual_external"):
        return {"ok": False, "error_code": "CHANNEL_UNKNOWN",
                "message": "格式不识：仅支持 paper / csv_export / ocr_screenshot / manual_external"}
    rows = int(p.get("rows") or 128)
    ocr = channel in ("ocr_screenshot", "manual_external")
    SESS["e"]["imported"].append(channel)
    return {"channel": channel, "rows": rows, "dropped": 3, "strategies": 2,
            "period": {"start": "2026-09-21", "end": "2026-11-14"},
            "interventions_triggered": 0 if ocr else 2,
            "can_trigger_intervention": not ocr,
            "ocr_note": "仅对账，不触发干预（代码级拦截，通道丢失即报错）" if ocr else None,
            "dedup": {"kept": rows, "dropped": 3, "priority": "paper > csv > ocr"},
            "imported_at": _now()}


def get_e_report(params: Dict[str, Any], payload: Dict[str, Any]) -> Dict[str, Any]:
    return {"as_of": AS_OF, "nav": _nav_series(40),
            "summary": {
                "sim": {"return": 0.0843, "win_rate": 0.571, "pl_ratio": 1.68, "mdd": -0.0512, "trades": 96},
                "live": {"return": 0.0712, "win_rate": 0.552, "pl_ratio": 1.51, "mdd": -0.0638, "trades": 88},
            },
            "counts": {"interventions": 2, "pending": 1},
            "lock_note": "全局锁只冻结自动干预，信号照常产出",
            "data_note": "sim 与 live 分开统计，不合并"}


def get_e_interventions(params: Dict[str, Any], payload: Dict[str, Any]) -> Dict[str, Any]:
    e = SESS["e"]
    queue = [
        {"id": "IV-0007", "source_channel": "csv_export", "action": "减仓 0.10",
         "reason": "csv 与 paper 差异 0.4%，仍在容差内，但连续 3 日同向",
         "cooling": {"elapsed": 5, "need": 5, "ok": True},
         "quota": {"used": 2, "limit": 4, "ok": True},
         "checks": [{"key": "channel", "label": "来源可驱动干预", "ok": True},
                    {"key": "cooling", "label": "冷却期已满", "ok": True},
                    {"key": "quota", "label": "额度未用尽", "ok": True}],
         "status": "pending"},
        {"id": "IV-0008", "source_channel": "ocr_screenshot", "action": "加仓 0.05",
         "reason": "截图 OCR 识别到一笔成交",
         "cooling": {"elapsed": 2, "need": 5, "ok": False},
         "quota": {"used": 2, "limit": 4, "ok": True},
         "checks": [{"key": "channel", "label": "来源可驱动干预", "ok": False},
                    {"key": "cooling", "label": "冷却期已满", "ok": False},
                    {"key": "quota", "label": "额度未用尽", "ok": True}],
         "status": "frozen"},
        {"id": "IV-0009", "source_channel": "paper", "action": "调仓 0.03",
         "reason": "纸上记账偏离基准 0.6%",
         "cooling": {"elapsed": 6, "need": 5, "ok": True},
         "quota": {"used": 4, "limit": 4, "ok": False},
         "checks": [{"key": "channel", "label": "来源可驱动干预", "ok": True},
                    {"key": "cooling", "label": "冷却期已满", "ok": True},
                    {"key": "quota", "label": "额度未用尽", "ok": False}],
         "status": "pending"},
    ]
    return {"queue": queue, "locked": e["locked"], "as_of": AS_OF}


def post_e_approve(params: Dict[str, Any], payload: Dict[str, Any]) -> Dict[str, Any]:
    p = payload or {}
    iv = p.get("id") or "IV-0007"
    missing = []
    if iv == "IV-0008":
        missing.append({"check": "channel", "message": "OCR / 手工补录通道永久不可生成干预指令"})
        missing.append({"check": "cooling", "message": "冷却期未满：2/5 天"})
    if iv == "IV-0009":
        missing.append({"check": "quota", "message": "额度已用尽：4/4"})
    if missing:
        return {"ok": False, "error_code": "APPROVE_REJECTED", "approved": False,
                "missing": missing, "message": "三重校验未通过，已拒绝"}
    SESS["e"]["approved"].append(iv)
    return {"approved": True, "id": iv, "approved_at": _now(),
            "checks": [{"key": "channel", "label": "来源可驱动干预", "ok": True},
                       {"key": "cooling", "label": "冷却期已满", "ok": True},
                       {"key": "quota", "label": "额度未用尽", "ok": True}],
            "next": "已写入干预账本，下一交易日按指令清单执行"}


def post_e_lock(params: Dict[str, Any], payload: Dict[str, Any]) -> Dict[str, Any]:
    p = payload or {}
    locked = bool(p.get("locked", True))
    if locked and p.get("confirm") != "确认":
        return {"ok": False, "error_code": "CONFIRM_REQUIRED", "locked": SESS["e"]["locked"],
                "message": "冻结干预需手输「确认」"}
    SESS["e"]["locked"] = locked
    return {"locked": locked, "signals_running": True,
            "note": "锁的是干预（自动调参/自动减仓），不是信号；信号照常产出，指令清单照常生成"}


# ---------------------------------------------------------------------------
# 端点表（server.py 用）
# ---------------------------------------------------------------------------
ENDPOINTS: Dict[str, Dict[str, Any]] = {
    "overview": {"GET": get_overview},
    "a/tasks": {"GET": get_a_tasks},
    "a/form": {"GET": get_a_form},
    "a/task": {"POST": post_a_task},
    "a/run": {"POST": post_a_run},
    "a/round": {"GET": get_a_round},
    "a/stop": {"POST": post_a_stop},
    "a/finalize": {"POST": post_a_finalize},
    "b/parse": {"POST": post_b_parse},
    "b/translate": {"POST": post_b_translate},
    "b/verify": {"POST": post_b_verify},
    "b/report": {"GET": get_b_report},
    "b/grid": {"POST": post_b_grid},
    "b/package": {"POST": post_b_package},
    "c/types": {"GET": get_c_types},
    "c/template": {"GET": get_c_template},
    "c/answer": {"POST": post_c_answer},
    "c/preview": {"GET": get_c_preview},
    "c/finalize": {"POST": post_c_finalize},
    "c/mode": {"POST": post_c_mode},
    "c/draft": {"POST": post_c_draft},
    "d/config": {"GET": get_d_config, "POST": post_d_config},
    "d/preview": {"POST": post_d_preview},
    "d/orders": {"GET": get_d_orders},
    "d/conflicts": {"GET": get_d_conflicts},
    "d/liquidate": {"POST": post_d_liquidate},
    "e/import": {"POST": post_e_import},
    "e/report": {"GET": get_e_report},
    "e/interventions": {"GET": get_e_interventions},
    "e/approve": {"POST": post_e_approve},
    "e/lock": {"POST": post_e_lock},
}
