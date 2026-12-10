# -*- coding: utf-8 -*-
"""
后台控制器（admin 屏）
=======================
位置：quant/ui/api/admin.py

它回答三个此前页面都没回答的问题：
    1. W0→W8 九个阶段，哪些产物真的在、哪些接口还在吐 stub、哪些屏没接上
    2. 当天的数据流走到了第几步，每步的真实行数与新鲜度
    3. 参数到底有哪些、改了会连带影响什么（含出处标注）

设计约束（与 provenance.py 同一套纪律，不重复踩坑）：
    1. **纯读**优先。唯一写路径是 `/api/admin/params/apply`，且必须 备份 → 改写 → 自校验 → 失败回滚。
    2. **不猜**。行数读不出就是 null，页面显示「未知」；缺文件就是 missing，不拿 0 冒充。
    3. **不吞异常**。单个探针失败只影响自己，原因写进 note，其它照常返回。
    4. **阈值显式**。每个探针自带 fresh_hours，不做全局魔法数。
    5. **零第三方依赖**。8877 跑在系统 Python 上（无 pandas / pyarrow / yaml），
       parquet 行数走 api/parquet_meta.py 直读 footer，YAML 走本文的受限解析器。

参数真相源只有一个：`d/config.yaml`（文件头自述「改这个不用改代码」）。
`api/stubs.py::D_CONFIG` 曾是它的**手抄副本**——2026-11-18 起不再被接口使用：
`/api/d/config` 改由 `api/config_bridge.py` 读三处真源（d/config.yaml +
d/f/registry.yaml + e/config.py）并输出漂移台账。stubs.D_CONFIG 现在只剩
「UI 键名 / 中文 label / 显示格式」这类人工元数据的载体作用，值一律不采信。
"""
from __future__ import annotations

import csv
import json
import shutil
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

try:                                            # server 以包方式导入：api.admin
    from api.parquet_meta import num_rows as _pq_num_rows
except ImportError:                             # 直接跑脚本时（sys.path 含 ui/）
    from parquet_meta import num_rows as _pq_num_rows  # type: ignore

QUANT = Path(__file__).resolve().parents[2]     # quant/
WORKROOT = QUANT.parent                         # 纳佳量化工作台/
CST = timezone(timedelta(hours=8))

CONFIG_YAML = QUANT / "d" / "config.yaml"
F_REGISTRY = QUANT / "d" / "f" / "registry.yaml"
LAST_CHECK = QUANT / "accept" / "_last_check.json"


# ---------------------------------------------------------------------------
# 基础探针
# ---------------------------------------------------------------------------
def _iso(ts: float) -> str:
    return datetime.fromtimestamp(ts, CST).isoformat(timespec="seconds")


def _now_iso() -> str:
    return datetime.now(CST).isoformat(timespec="seconds")


def _age_hours(ts: float, now: float) -> float:
    return round((now - ts) / 3600.0, 1)


def _csv_stats(path: Path, truthy_cols: Tuple[str, ...] = ()) -> Dict[str, Any]:
    """CSV 行数 + 可选的真值列计数。读失败返回 note，不返回假数。"""
    out: Dict[str, Any] = {"rows": None, "counts": {}, "note": ""}
    try:
        with path.open("r", encoding="utf-8-sig", newline="") as fh:
            reader = csv.DictReader(fh)
            header = reader.fieldnames or []
            n = 0
            counts = {c: 0 for c in truthy_cols if c in header}
            truthy = {"1", "true", "yes", "y", "是", "已发单", "True"}
            for row in reader:
                n += 1
                for c in counts:
                    if str(row.get(c, "")).strip() in truthy:
                        counts[c] += 1
        out["rows"] = n
        out["counts"] = counts
    except Exception as exc:
        out["note"] = "{0}: {1}".format(type(exc).__name__, exc)
    return out


def probe(rel: str, kind: str = "file", fresh_hours: float = 48,
          pattern: Optional[str] = None, base: str = "quant",
          truthy_cols: Tuple[str, ...] = ()) -> Dict[str, Any]:
    """单点探针。

    kind:
      file / dir                    —— 存在性 + mtime
      parquet / csv                 —— 行数（parquet 走 footer，csv 走 stream）
      glob                          —— 目录下匹配文件个数 + 最新 mtime
      newest_parquet/newest_csv     —— 目录下最新一个匹配文件，报**它的**行数
    """
    root = QUANT if base == "quant" else WORKROOT
    p = root / rel
    out: Dict[str, Any] = {
        "path": rel, "kind": kind, "fresh_hours": fresh_hours,
        "exists": False, "mtime": None, "age_hours": None,
        "rows": None, "rows_unit": "", "files": None,
        "size_kb": None, "state": "missing", "note": "",
        "counts": {},
    }
    try:
        target: Optional[Path] = None
        if kind in ("glob", "newest_parquet", "newest_csv", "newest_file"):
            if not p.exists():
                out["note"] = "目录不存在"
                return out
            hits = sorted([h for h in p.glob(pattern or "*") if h.is_file()],
                          key=lambda x: x.stat().st_mtime, reverse=True)
            out["exists"] = True
            out["files"] = len(hits)
            if kind == "glob":
                out["rows"], out["rows_unit"] = len(hits), "个文件"
                if not hits:
                    out["note"] = "目录存在但无匹配 {0}".format(pattern)
                    out["state"] = "empty"
                    return out
                target = hits[0]
                out["note"] = "最新 {0}".format(hits[0].name)
            else:
                if not hits:
                    out["note"] = "目录存在但无匹配 {0}".format(pattern)
                    out["state"] = "empty"
                    return out
                target = hits[0]
                out["note"] = "最新 {0}（共 {1} 个）".format(hits[0].name, len(hits))
        elif kind == "dir":
            if not p.is_dir():
                out["note"] = "目录不存在"
                return out
            out["exists"] = True
            out["rows"], out["rows_unit"] = len(list(p.iterdir())), "项"
            target = p
        else:
            if not p.is_file():
                out["note"] = "文件不存在"
                return out
            out["exists"] = True
            target = p
        assert target is not None

        st = target.stat()
        out["mtime"] = _iso(st.st_mtime)
        out["age_hours"] = _age_hours(st.st_mtime, datetime.now(CST).timestamp())
        try:
            size = st.st_size if target.is_file() else sum(
                x.stat().st_size for x in target.rglob("*") if x.is_file())
            out["size_kb"] = round(size / 1024.0, 1)
        except OSError:
            pass

        # 行数：按「被探测的那个文件」的真实类型决定读法
        read_as = kind
        if kind == "newest_parquet":
            read_as = "parquet"
        elif kind == "newest_csv":
            read_as = "csv"

        if read_as == "parquet":
            out["rows"] = _pq_num_rows(target)
            out["rows_unit"] = "行"
            if out["rows"] is None:
                out["note"] = (out["note"] + " · " if out["note"] else "") + \
                    "行数未知（parquet footer 解析失败）"
        elif read_as == "csv":
            stats = _csv_stats(target, truthy_cols)
            out["rows"], out["rows_unit"] = stats["rows"], "行"
            out["counts"] = stats["counts"]
            if stats["note"]:
                out["note"] = stats["note"]

        if out["state"] != "empty":
            out["state"] = "fresh" if (out["age_hours"] or 0) <= fresh_hours else "stale"
    except Exception as exc:
        out["note"] = "{0}: {1}".format(type(exc).__name__, exc)
    return out


# ---------------------------------------------------------------------------
# 一、W0–W8 阶段台账
# ---------------------------------------------------------------------------
# 每阶段的检查项来自「这个阶段该产出什么」——依据 交付包/W*/ 与各模块 README，
# 不是猜的：先用 ls 核过一遍真实产物，再把存在的写进来。
STAGES: List[Dict[str, Any]] = [
    {
        "id": "W0", "name": "主控", "page": None, "page_label": "无屏（卡片与宪法）",
        "endpoints": [],
        "intro": "任务卡、公共宪法、多代理调度规则的源头。控制台只核对卡是否在位。",
        "checks": [
            {"label": "W0 卡目录", "rel": "../交付包/W0-主控", "kind": "dir",
             "fresh": 720, "critical": True},
            {"label": "公共宪法 P0", "rel": "../交付包/00-先看这个.md", "kind": "file",
             "fresh": 720, "critical": True},
        ],
    },
    {
        "id": "W1", "name": "数据", "page": "/", "page_label": "总览",
        "endpoints": ["overview", "provenance", "meta/health"],
        "intro": "ETF 日线与名单。所有下游分数的原料，冻结 sha256，补行只写 daily_ext。",
        "checks": [
            {"label": "ETF 日线（正式集）", "rel": "data/etf_daily.parquet", "kind": "parquet",
             "fresh": 720, "critical": True},
            {"label": "ETF 日线（全档）", "rel": "data/etf_daily_full_archive.parquet",
             "kind": "parquet", "fresh": 720},
            {"label": "ETF 名单", "rel": "data/etf_list.parquet", "kind": "parquet",
             "fresh": 720, "critical": True},
            {"label": "数据清单", "rel": "data/_manifest.json", "kind": "file", "fresh": 720},
            {"label": "补行目录", "rel": "d/data/daily_ext", "kind": "dir", "fresh": 720},
        ],
    },
    {
        "id": "W2", "name": "挖掘（A）", "page": "/a", "page_label": "因子挖掘",
        "endpoints": ["a/tasks", "a/form", "a/round", "a/task", "a/run", "a/stop", "a/finalize"],
        "intro": "轮次跑批 → 五闸门 → 双段验收。gate_report 与账本 N 必须同源，这是 A2 的老账。",
        "checks": [
            {"label": "轮次结果", "rel": "runs/RUN-001/rounds", "kind": "glob",
             "pattern": "round_*.json", "fresh": 168, "critical": True},
            {"label": "闸门报告", "rel": "runs/RUN-001/gate_report.json", "kind": "file",
             "fresh": 168, "critical": True},
            {"label": "池快照", "rel": "runs/RUN-001/pool_snapshot.parquet", "kind": "parquet",
             "fresh": 168},
            {"label": "参数锁审计", "rel": "runs/RUN-001/params_lock_audit.json", "kind": "file",
             "fresh": 168},
        ],
    },
    {
        "id": "W3", "name": "转换（B）", "page": "/b", "page_label": "通达信转换",
        "endpoints": ["b/parse", "b/translate", "b/verify", "b/report", "b/grid", "b/package"],
        "intro": "公式 → 代码 → k-h run 自检 → 出包。INBOX 是幂等账本，包目录是最终交付物。",
        "checks": [
            {"label": "入库台账 INBOX", "rel": "b/_ledger/INBOX.csv", "kind": "csv",
             "fresh": 24, "critical": True},
            {"label": "已出包（check_pkg 通过）", "rel": "b/packages", "kind": "glob",
             "pattern": "*/package.json", "fresh": 168, "critical": True},
        ],
    },
    {
        "id": "W4", "name": "盘感（C）", "page": "/c", "page_label": "盘感转策略",
        "endpoints": ["c/types", "c/template", "c/answer", "c/preview", "c/finalize", "c/mode",
                      "c/draft"],
        "intro": "问句式口述 → config.json。cfg_id 是 config 内容 sha 前 12 位。",
        "checks": [
            {"label": "策略工作区", "rel": "c/work", "kind": "glob", "pattern": "*/config.json",
             "fresh": 168, "critical": True},
            {"label": "已出包", "rel": "c/packages", "kind": "glob", "pattern": "*",
             "fresh": 168},
        ],
    },
    {
        "id": "W5", "name": "风控（D）", "page": "/d", "page_label": "风控网关",
        "endpoints": ["d/config", "d/preview", "d/orders", "d/conflicts", "d/liquidate"],
        "intro": "九步传导链。今天真正落地的产物是分值与指令表，因子/事件/宽度是它们的输入。",
        "checks": [
            {"label": "参数真源 config.yaml", "rel": "d/config.yaml", "kind": "file",
             "fresh": 720, "critical": True},
            {"label": "分值表 scores_*", "rel": "d/out", "kind": "newest_parquet",
             "pattern": "scores_*.parquet", "fresh": 24, "critical": True},
            {"label": "指令表 orders_*", "rel": "d/out", "kind": "newest_csv",
             "pattern": "orders_*.csv", "fresh": 24, "critical": True,
             "truthy_cols": ["emitted"]},
            {"label": "告警 alerts_*", "rel": "d/out", "kind": "glob",
             "pattern": "alerts_*.json", "fresh": 24},
            {"label": "因子日频 f_daily", "rel": "d/out/f_daily.parquet", "kind": "parquet",
             "fresh": 48},
            {"label": "事件层 events_*", "rel": "d/out", "kind": "newest_parquet",
             "pattern": "events_*.parquet", "fresh": 24},
            {"label": "宽度 breadth_daily", "rel": "d/out/breadth_daily.parquet",
             "kind": "parquet", "fresh": 48},
            {"label": "资金流 flow_*", "rel": "d/out", "kind": "newest_parquet",
             "pattern": "flow_*.parquet", "fresh": 24},
        ],
    },
    {
        "id": "W6", "name": "复盘（E）", "page": "/e", "page_label": "绩效复盘",
        "endpoints": ["e/report", "e/interventions", "e/import", "e/approve", "e/lock"],
        "intro": "三通道入账、策略健康度、干预审批。健康度是 D 第 6b 步的输入。",
        "checks": [
            {"label": "健康度（模拟）", "rel": "e/out/health_report.json", "kind": "file",
             "fresh": 48, "critical": True},
            {"label": "健康度（实盘）", "rel": "e/out/health_report_live.json", "kind": "file",
             "fresh": 48},
            {"label": "干预账本", "rel": "e/out/interventions.json", "kind": "file", "fresh": 168},
            {"label": "复盘库 e.db", "rel": "e/e.db", "kind": "file", "fresh": 720},
        ],
    },
    {
        "id": "W7", "name": "界面", "page": None, "page_label": "九屏 + 导航",
        "endpoints": ["meta/enums", "meta/health"],
        "intro": "令牌层 + 公共样式 + 导航脚本 + 页面文件。控制台也挂在这一层。",
        "checks": [
            {"label": "设计令牌", "rel": "ui/static/tokens.css", "kind": "file", "fresh": 720},
            {"label": "导航脚本", "rel": "ui/static/nav_common.js", "kind": "file", "fresh": 720},
            {"label": "页面文件", "rel": "ui/static/pages", "kind": "glob", "pattern": "*.html",
             "fresh": 720, "critical": True},
            {"label": "本地服务", "rel": "ui/server.py", "kind": "file", "fresh": 720,
             "critical": True},
        ],
    },
    {
        "id": "W8", "name": "验收", "page": "/admin", "page_label": "控制台（本屏）",
        "endpoints": [],
        "intro": "accept/ 双段验收 + golden case。_last_check.json 是最近一次全量结果。",
        "checks": [
            {"label": "验收器", "rel": "accept/check.py", "kind": "file", "fresh": 720,
             "critical": True},
            {"label": "最近一次结果", "rel": "accept/_last_check.json", "kind": "file",
             "fresh": 168, "critical": True},
            {"label": "黄金样例", "rel": "accept/golden_case.json", "kind": "file", "fresh": 720},
            {"label": "基线哈希", "rel": "accept/_check_baseline.sha256", "kind": "file",
             "fresh": 720},
        ],
    },
]

# 「产物已存在，但接口还在吐 stub」——这是 W6/W8 之前最难发现的一类缺口。
# 判定方式：产物存在 且 该 key 不在 ADAPTERS 里（由 attach_runtime 注入的实况决定）。
ARTIFACT_ENDPOINT_HINTS: List[Tuple[str, str, str, str]] = [
    # (endpoint key, 产物相对路径, 阶段, 说明)
    # 2026-11-18：这四条当年都是「产物已落盘但接口仍 stub」，现已全部接上
    # （e/report / d/conflicts / d/preview / a/round 进了 ADAPTERS 或 POST_ADAPTERS），
    # 所以这个列表现在常态为空跑。留着不是为了报警，是为了回归时能自动报出来：
    # 谁把适配器摘了，这里会重新长出缺口。
    ("e/report", "e/out/health_report.json", "W6",
     "健康度文件已落盘，但 /api/e/report 没有 adapter —— 已被 live.adapt_e_report 接管"),
    ("d/conflicts", "d/out/alerts_20261116.json", "W5",
     "已被 live.adapt_d_conflicts 接管（改读 e.db 三通道持仓，alerts 是数据突变告警不是冲突）"),
    ("d/preview", "d/out/scores_20261116.parquet", "W5",
     "已被 POST_ADAPTERS 的 live.adapt_d_preview 接管"),
    ("a/round", "runs/RUN-001/rounds/round_06.json", "W2",
     "已被 live.adapt_a_round 接管"),
    ("e/interventions", "e/out/interventions.json", "W6",
     "已被 config_bridge.adapt_e_interventions 接管"),
]


def _read_last_check() -> Dict[str, Any]:
    """最近一次验收结果：只读 summary，不重算。"""
    out: Dict[str, Any] = {"available": False, "note": ""}
    try:
        # 最新的一份，不是固定名：本机不允许覆盖已有文件，标准名可能被拒写而落到
        # _last_check_<时间戳>.json（见 accept/lastcheck.py）。只认标准名会读到旧数据。
        try:
            from accept.lastcheck import resolve as _resolve_last_check
        except ImportError:
            import sys as _sys
            if str(QUANT) not in _sys.path:
                _sys.path.insert(0, str(QUANT))
            from accept.lastcheck import resolve as _resolve_last_check
        path, _note = _resolve_last_check()
        if path is None:
            out["note"] = _note
            return out
        out["path"] = "accept/{0}".format(path.name)
        out["note"] = _note
        raw = json.loads(path.read_text(encoding="utf-8"))
        res = raw.get("results") or []
        by: Dict[str, int] = {}
        fails: List[Dict[str, str]] = []
        for r in res:
            st = str(r.get("status") or "?")
            by[st] = by.get(st, 0) + 1
            if st != "PASS":
                fails.append({"id": str(r.get("id")), "status": st,
                              "evidence": str(r.get("evidence") or "")[:220]})
        out.update({
            "available": True,
            "generated_at": raw.get("generated_at"),
            "total": len(res),
            "by_status": by,
            "fails": fails[:12],
            "summary": raw.get("summary") or {},
        })
    except Exception as exc:
        out["note"] = "{0}: {1}".format(type(exc).__name__, exc)
    return out


def adapt_inspect(_params: Optional[Dict[str, Any]] = None,
                  _payload: Optional[Dict[str, Any]] = None) -> Dict[str, Any]:
    """W0→W8 巡检。返回每阶段检查项实况 + 汇总 + 缺口清单。"""
    now = datetime.now(CST).timestamp()
    stages: List[Dict[str, Any]] = []
    totals = {"ok": 0, "stale": 0, "gap": 0}

    for st in STAGES:
        checks = []
        for c in st["checks"]:
            item = probe(c["rel"], c.get("kind", "file"), c.get("fresh", 48),
                         c.get("pattern"), c.get("base", "quant"),
                         tuple(c.get("truthy_cols", ())))
            item["label"] = c["label"]
            item["critical"] = bool(c.get("critical"))
            checks.append(item)

        missing_crit = [c for c in checks if c["critical"] and not c["exists"]]
        stale = [c for c in checks if c["state"] == "stale"]
        verdict = "gap" if missing_crit else ("stale" if stale else "ok")
        totals[verdict] += 1

        stages.append({
            "id": st["id"], "name": st["name"], "page": st["page"],
            "page_label": st["page_label"], "endpoints": st["endpoints"],
            "intro": st["intro"], "checks": checks, "verdict": verdict,
            "n_ok": sum(1 for c in checks if c["state"] in ("fresh", "empty")),
            "n_stale": len(stale),
            "n_missing": sum(1 for c in checks if not c["exists"]),
            "missing_critical": [c["label"] for c in missing_crit],
        })

    # 缺口清单：分三档，都能落到「谁该改什么」
    gaps: List[Dict[str, str]] = []
    for s in stages:
        for c in s["checks"]:
            if c["critical"] and not c["exists"]:
                gaps.append({
                    "stage": s["id"], "level": "P0",
                    "title": "{0} 关键产物缺失：{1}".format(s["id"], c["label"]),
                    "detail": "{0} 不存在（{1}）".format(c["path"], c["note"] or "无说明"),
                    "fix": "先补产物再谈接线；此阶段缺它，下游全部不可信",
                })
            elif c["state"] == "stale":
                gaps.append({
                    "stage": s["id"], "level": "P1",
                    "title": "{0} 产物过期：{1}".format(s["id"], c["label"]),
                    "detail": "{0} 距今 {1} 小时（阈值 {2}）".format(
                        c["path"], c["age_hours"], c["fresh_hours"]),
                    "fix": "确认日更/批跑调度是否还在跑（当前无调度器，需手工或补 cron）",
                })

    last = _read_last_check()
    return {
        "_source": "real",                         # 逐个 probe 磁盘产物，真读盘
        "as_of": _iso(now),
        "stages": stages,
        "summary": dict(totals, stages=len(stages)),
        "gaps": gaps,
        "accept": last,
        "threshold_note": "阈值按产物节奏设定：日更 24h / 周迭代 168h / 冻结源 720h",
    }


# ---------------------------------------------------------------------------
# 二、当日数据流九步
# ---------------------------------------------------------------------------
def _chain_steps() -> List[Dict[str, Any]]:
    """九步传导链。每步给「产物 / 行数 / 新鲜度 / 谁在用」，不给结论性评分（那是 D 的活）。"""
    return [
        {"n": 1, "name": "S₀ 上游信号",
         "how": "A/B/C 信号表 或 动量横截面分位占位（config.signal.source）",
         "checks": [
             {"label": "信号源配置", "rel": "d/config.yaml", "kind": "file", "fresh": 720},
         ],
         "note": "S₀ 目前写进 scores 的 s0 列，无独立产物文件；source=proxy_momentum_rank 表示仍是占位"},
        {"n": 2, "name": "事件层 E_score",
         "how": "抓取 → 归簇 → 主题折减（cap_ratio / recur_base / daily_base）",
         "checks": [
             {"label": "事件结果", "rel": "d/out", "kind": "newest_parquet",
              "pattern": "events_*.parquet", "fresh": 24},
             {"label": "人工归簇表", "rel": "d/events/manual.csv", "kind": "csv", "fresh": 720},
         ],
         "note": "resolve 只读 manual.csv；它为 0 行时 E_score 恒 1.0，这不是 bug 是没喂料"},
        {"n": 3, "name": "观察名单", "optional": True,
         "how": "watch_coeff 0.5 折减 / 黑名单 block_buy",
         "checks": [
             {"label": "名单源", "rel": "d/out/watchlist.csv", "kind": "csv", "fresh": 720},
         ],
         "note": "config.watchlist.source=none → watch=1.0、block_buy=false（黑名单永不清仓）"},
        {"n": 4, "name": "F_total 因子",
         "how": "min(启用因子)；dry 期强制 1.0",
         "checks": [
             {"label": "因子日频", "rel": "d/out/f_daily.parquet", "kind": "parquet", "fresh": 48},
             {"label": "因子注册表", "rel": "d/f/registry.yaml", "kind": "file", "fresh": 720},
         ],
         "note": "f_dry_run=true → f_raw 真实值保留，写入 S_final 前被覆盖为 1.0"},
        {"n": 5, "name": "宽度与情绪",
         "how": "涨跌家数、涨跌停、赚钱率（F_breadth / F_limit 的输入）",
         "checks": [
             {"label": "宽度日频", "rel": "d/out/breadth_daily.parquet", "kind": "parquet",
              "fresh": 48},
         ],
         "note": ""},
        {"n": 6, "name": "资金流",
         "how": "板块/个股资金流向，供 F_volume 与事件强度参考",
         "checks": [
             {"label": "资金流", "rel": "d/out", "kind": "newest_parquet", "pattern": "flow_*.parquet",
              "fresh": 24},
         ],
         "note": ""},
        {"n": 7, "name": "S_final 合成",
         "how": "S₀ × 事件 × 名单 × F → 分值表",
         "checks": [
             {"label": "分值表", "rel": "d/out", "kind": "newest_parquet", "pattern": "scores_*.parquet",
              "fresh": 24},
         ],
         "note": "控制台只报行数与时间；逐标的分数请到 D 屏看"},
        {"n": 8, "name": "t_low 准入 + 健康度 + 仓位上限",
         "how": "第 6/6b/7 步：过门槛 → 乘 H → min(max_symbol_pos, 预算)",
         "checks": [
             {"label": "健康度（进入 6b）", "rel": "e/out/health_report.json", "kind": "file",
              "fresh": 48},
             {"label": "参数", "rel": "d/config.yaml", "kind": "file", "fresh": 720},
         ],
         "note": "h_strategy / h_regime 当前均 1.0（占位，W6 未接）；t_low=0.26 锁定"},
        {"n": 9, "name": "指令表",
         "how": "Top-N 截断 → lot 对齐 → min_order_amount 过滤",
         "checks": [
             {"label": "指令表", "rel": "d/out", "kind": "newest_csv", "pattern": "orders_*.csv",
              "fresh": 24, "truthy_cols": ("emitted",)},
         ],
         "note": ""},
    ]


def adapt_pipeline(_params: Optional[Dict[str, Any]] = None,
                   _payload: Optional[Dict[str, Any]] = None) -> Dict[str, Any]:
    steps = []
    for st in _chain_steps():
        checks = []
        for c in st["checks"]:
            item = probe(c["rel"], c.get("kind", "file"), c.get("fresh", 48),
                         c.get("pattern"), "quant", tuple(c.get("truthy_cols", ())))
            item["label"] = c["label"]
            checks.append(item)
        primary = checks[0] if checks else None
        optional = bool(st.get("optional"))

        if primary and primary["exists"]:
            state = "stale" if primary["state"] == "stale" else "ok"
        else:
            state = "optional" if optional else "missing"

        bits = []
        if primary:
            if primary.get("rows") is not None:
                bits.append("{0} {1}".format(primary["rows"], primary.get("rows_unit") or "行"))
            for col, n in (primary.get("counts") or {}).items():
                bits.append("{0}={1}".format(col, n))
            bits.append(primary["path"] if not primary.get("note") else primary["note"])
        steps.append({
            "n": st["n"], "name": st["name"], "how": st["how"], "note": st["note"],
            "optional": optional, "checks": checks, "state": state,
            "headline": " · ".join([b for b in bits if b]) or "无产物",
        })

    required = [s for s in steps if not s["optional"]]
    done = sum(1 for s in required if s["state"] == "ok")
    return {
        "_source": "real",                         # 九步产物逐个 stat 磁盘
        "as_of": _now_iso(),
        "chain": "S₀ → 事件 → 名单 → F → 宽度 → 资金流 → S_final → 准入门槛 → 指令表",
        "steps": steps,
        "summary": {
            "steps": len(steps), "required": len(required),
            "ok": done,
            "stale": sum(1 for s in required if s["state"] == "stale"),
            "missing": sum(1 for s in required if s["state"] == "missing"),
            "optional_skipped": sum(1 for s in steps if s["state"] == "optional"),
            "verdict": ("九步全部就绪" if done == len(required)
                        else "{0}/{1} 步产物就绪（灰色为可选步）".format(done, len(required))),
        },
    }


# ---------------------------------------------------------------------------
# 三、参数：受限 YAML 解析（无第三方依赖）
# ---------------------------------------------------------------------------
class YamlLiteError(ValueError):
    pass


def _strip_comment(line: str) -> str:
    """去掉行内注释：仅在引号外、且 # 前是空白或行首时才算注释。"""
    out = []
    quote = ""
    prev = ""
    for ch in line:
        if quote:
            out.append(ch)
            if ch == quote:
                quote = ""
            prev = ch
            continue
        if ch in ("'", '"'):
            quote = ch
            out.append(ch)
        elif ch == "#" and (prev == "" or prev in " \t"):
            break
        else:
            out.append(ch)
        prev = ch
    return "".join(out).rstrip()


def _scalar(tok: str) -> Any:
    tok = tok.strip()
    if not tok:
        return ""
    if len(tok) >= 2 and tok[0] == tok[-1] and tok[0] in "'\"":
        return tok[1:-1]
    low = tok.lower()
    if low in ("true", "false"):
        return low == "true"
    if tok.startswith("[") and tok.endswith("]"):
        inner = tok[1:-1].strip()
        if not inner:
            return []
        parts, buf, quote = [], [], ""
        for ch in inner:
            if quote:
                buf.append(ch)
                if ch == quote:
                    quote = ""
            elif ch in "'\"":
                quote = ch
                buf.append(ch)
            elif ch == ",":
                parts.append("".join(buf))
                buf = []
            else:
                buf.append(ch)
        parts.append("".join(buf))
        return [_scalar(x) for x in parts if x.strip()]
    try:
        if "." in tok or "e" in low:
            return float(tok)
        return int(tok)
    except ValueError:
        return tok


def parse_config(text: str) -> Tuple[List[Dict[str, Any]], List[str]]:
    """把 d/config.yaml 解析成 [{section,key,fields,line}]。

    只支持该文件实际用到的子集：两空格缩进、section/key/字段三层、标量与行内列表。
    遇到不认识的形状就记警告并跳过——**不猜**。
    """
    params: List[Dict[str, Any]] = []
    warns: List[str] = []
    section = ""
    cur: Optional[Dict[str, Any]] = None

    for i, raw in enumerate(text.splitlines(), 1):
        line = _strip_comment(raw)
        if not line.strip():
            continue
        indent = len(line) - len(line.lstrip(" "))
        body = line.strip()
        if ":" not in body:
            warns.append("第 {0} 行无法解析：{1}".format(i, body[:60]))
            continue
        k, _, v = body.partition(":")
        k, v = k.strip(), v.strip()

        try:
            if indent == 0:
                section, cur = k, None
            elif indent == 2 and not v:
                cur = {"section": section, "key": k, "fields": {}, "line": i}
                params.append(cur)
            elif indent >= 4 and cur is not None:
                cur["fields"][k] = _scalar(v)
            else:
                warns.append("第 {0} 行缩进异常（{1} 空格）：{2}".format(i, indent, body[:50]))
        except Exception as exc:
            warns.append("第 {0} 行解析失败：{1}".format(i, exc))

    return [p for p in params if p["fields"].get("default") is not None], warns


# 参数说明的「影响面」层。raise/lower/result 都锚在代码语义上，出处写在 src。
IMPACT: Dict[str, Dict[str, str]] = {
    "chain.t_low": {
        "raise": "更多标的被挡在第 6 步之前，指令表条数下降、单笔金额上升（能过门槛的不多）",
        "lower": "更多标的进入指令表，分散度上升但噪音也随之进来",
        "result": "锁定 0.26，改它需重走 P0；控制台不会允许你点",
        "src": "d/config.yaml#chain.t_low + d/gate/score.py",
    },
    "chain.max_symbol_pos": {
        "raise": "单只最多 2 万 → 3 万，集中度上升，Top-5 之外的标的更难挤进来",
        "lower": "更分散，但 top_n 内可能出现「有分数却被上限压住买不满」",
        "result": "硬顶在 w_capped，第 7 步生效；锁定值 0.20",
        "src": "d/gate/score.py 宪法锁定值",
    },
    "chain.min_order_amount": {
        "raise": "低于门槛的碎单被记 suppressed（below_min_order_amount 计数上升）",
        "lower": "更多小单放行；但过小会让调仓变成频繁碎单，成本被佣金吃掉",
        "result": "只过滤碎单，不是仓位地板；2000 元以下的小仓照常发单",
        "src": "d/gate/orders.py",
    },
    "chain.lot": {
        "raise": "对齐单位变大（100 → 500 份），小仓位更容易被对齐成 0 手",
        "lower": "对齐更细，成交更贴近目标权重",
        "result": "ETF 场内 1 份起，但仍按 lot 对齐下单",
        "src": "d/config.yaml#chain.lot",
    },
    "chain.total_asset": {
        "raise": "单标的金额上限随之放大（= total_asset × max_symbol_pos）",
        "lower": "单笔金额缩小，碎单过滤开始频繁命中",
        "result": "本金 10 万（P0 §1）",
        "src": "d/config.yaml#chain.total_asset",
    },
    "chain.cash_budget": {
        "raise": "允许更满仓，资金利用率上升，回撤弹性也变大",
        "lower": "强制留现金，收益与回撤同时下降",
        "result": "1.0 = 允许满仓；第 7 步「账户剩余」上限",
        "src": "d/config.yaml#chain.cash_budget",
    },
    "chain.top_n": {
        "raise": "指令表条数上限抬高，持仓更分散、单笔更小",
        "lower": "更集中，被截断的记 out_of_top_n",
        "result": "按 w_capped 降序截断，与 Top-5 调仓粒度对齐",
        "src": "d/config.yaml#chain.top_n",
    },
    "levels.W_L0": {
        "raise": "系统级事件的影响上限抬高（W_Lx 是折减上限，不是加成）",
        "lower": "系统级事件被压得更狠",
        "result": "必须 W_L0 ≥ W_L1 ≥ W_L2 ≥ W_L3，倒挂直接拒绝启动",
        "src": "d/config.yaml#levels + d/events/resolve.py 镜像校验",
    },
    "levels.W_L3": {
        "raise": "个券级事件影响放大，单票波动更依赖自身新闻",
        "lower": "个券级事件近乎被忽略",
        "result": "同上，层级权重倒挂即加载报错",
        "src": "d/config.yaml#levels.W_L3",
    },
    "events.cap_ratio": {
        "raise": "单主题折减封顶抬高（W_Lx × 1.2 → ×1.5），主线能拿到更多权重",
        "lower": "主线被压平，主题间差异变小",
        "result": "公式常数，改了历史 E_score 全部不可比 → 锁定",
        "src": "d/config.yaml#events.cap_ratio（P0 第 18 项）",
    },
    "events.recur_base": {
        "raise": "复发衰减更慢（0.8 → 0.9），重复事件保留更多权重",
        "lower": "第二次出现就近乎清零",
        "result": "0.8^(n−1)：第 1 次 1.0、第 2 次 0.8。公式常数",
        "src": "d/config.yaml#events.recur_base",
    },
    "events.daily_base": {
        "raise": "事件存活更久（0.9 → 0.95），旧闻仍有余温",
        "lower": "过期更快，只有当天新闻有分",
        "result": "0.9^days，从最后一次出现起算。公式常数",
        "src": "d/config.yaml#events.daily_base",
    },
    "events.w_min": {
        "raise": "层内弱事件被抬到底线以上，等于强行放大噪音（不建议）",
        "lower": "层内弱事件被裁掉，只有强事件参与合成",
        "result": "当前 0.0 = 未设置（unset），06 给出权威值后填入",
        "src": "d/config.yaml#events.w_min",
    },
    "signal.momentum_window": {
        "raise": "占位 S₀ 更平滑，换手降低、信号更慢",
        "lower": "更灵敏，但横截面排名更容易天天翻",
        "result": "proxy 占位法：adj_close_t / adj_close_(t−N) − 1 的横截面百分位",
        "src": "d/config.yaml#signal.momentum_window",
    },
    "signal.min_history": {
        "raise": "池内标的更多被剔除（S₀=NULL），池变小但每个都算得准",
        "lower": "池变大，但短历史标的的 S₀ 稳定性下降",
        "result": "不足则 S₀ 置空并从池中剔除，不编造",
        "src": "d/config.yaml#signal.min_history",
    },
    "signal.exclude_qdii_name": {
        "raise": "关掉 → 名称含 QDII 的标的会进池（实测 etf_list 有 10 只漏标 is_cross_border）",
        "lower": "多一道兜底，跨境标的被二次排除",
        "result": "违反 P0 第 16 项的风险点，默认必须 true",
        "src": "d/config.yaml#signal.exclude_qdii_name",
    },
    "watchlist.watch_coeff": {
        "raise": "观察名单折减变轻（0.5 → 0.8），被观察标的仍能买到",
        "lower": "折减更狠，等于接近禁买（但不清仓）",
        "result": "只折减分数；黑名单走 block_buy，不用分数表达",
        "src": "d/config.yaml#watchlist.watch_coeff",
    },
    "health.h_strategy": {
        "raise": "策略健康度中性偏好，回撤中的策略仍被允许满仓",
        "lower": "策略病重时自动缩仓，收益与风险同时下降",
        "result": "当前 1.0 是占位（W6 未接），接上后按证据下调，禁止拍脑袋",
        "src": "d/config.yaml#health.h_strategy",
    },
    "anomaly.z_threshold": {
        "raise": "单日突变更难触发，误报下降、漏报上升",
        "lower": "更敏感，dry 期会被大量假信号淹没",
        "result": "|z| ≥ 此值触发 single；dry 期可用真实序列校准误报率",
        "src": "d/config.yaml#anomaly.z_threshold",
    },
    "anomaly.cusum_h": {
        "raise": "持续漂移更难触发（要累积更久）",
        "lower": "轻微漂移就报警，噪音上升",
        "result": "CUSUM ≥ 此值触发 cusum；触发阈值，dry 期可校准",
        "src": "d/config.yaml#anomaly.cusum_h",
    },
    "anomaly.drift_threshold": {
        "raise": "N 日累积更难触发",
        "lower": "慢漂移也报警",
        "result": "N 日累积 ≥ 此值触发 drift",
        "src": "d/config.yaml#anomaly.drift_threshold",
    },
    "anomaly.tracking_fast": {
        "raise": "快档源观察天数变长（如北向/涨跌家数），异常确认更慢、误报更少",
        "lower": "快档更快报警，但单日噪音会直接进异常流",
        "result": "快档源（原油/商品期货、北向、涨跌家数、热点情绪、全市场成交额）连续 N 日越界才登记",
        "src": "d/config.yaml#anomaly.tracking_fast",
    },
    "anomaly.tracking_mid": {
        "raise": "中档源确认窗口变长，VIX/期权 IV 类漂移上报更迟",
        "lower": "中档更敏感，新闻密度/ETF 份额的短扰动会被记为异常",
        "result": "中档源（VIX/期权 IV、新闻密度、ETF 份额、基差、ETF 成交额）连续 N 份/日越界才登记",
        "src": "d/config.yaml#anomaly.tracking_mid",
    },
    "anomaly.tracking_slow": {
        "raise": "慢档源（汇率/利率/信用利差）观察窗变长，趋势级异常上报更迟",
        "lower": "慢档更快登记，但利率日常波动会造成周期性误报",
        "result": "慢档源（汇率、10Y 国债、DR007、信用利差、指数估值）连续 N 日越界才登记",
        "src": "d/config.yaml#anomaly.tracking_slow",
    },
    "anomaly.sources_registry": {
        "raise": "不适用：这是结构路径不是校准旋钮",
        "lower": "不适用：这是结构路径不是校准旋钮",
        "result": "34 源登记表位置（d/sources/registry.yaml），单值 range，无校准语义；参数台显式拒绝写入（STRUCT_NO_ADJUST），迁移登记表属结构改造须走代码变更流程",
        "src": "d/config.yaml#anomaly.sources_registry",
    },
    "f_factors.daily_days": {
        "raise": "f_daily 覆盖更多交易日，250 日分位更稳，但跑批更久",
        "lower": "窗口不够会让分位长期不可用（250 日不足）",
        "result": "临时值 300（够 250 日分位 + 50 缓冲）；全历史另跑后台任务",
        "src": "d/config.yaml#f_factors.daily_days",
    },
}

KIND_LABEL = {
    "formula_constant": "公式常数",
    "threshold": "触发阈值",
    "structural": "结构参数",
}


def _param_view(p: Dict[str, Any]) -> Dict[str, Any]:
    f = p["fields"]
    path = "{0}.{1}".format(p["section"], p["key"])
    kind = str(f.get("kind") or "structural")
    locked = bool(f.get("locked"))
    editable = (kind != "formula_constant") and not locked
    rng = f.get("range")
    dflt = f.get("default")
    if isinstance(dflt, bool):
        disp = "开" if dflt else "关"
    elif isinstance(dflt, float):
        disp = ("{0:.4f}".format(dflt)).rstrip("0").rstrip(".")
    else:
        disp = str(dflt)
    flags = [k for k in ("unset", "placeholder", "temporary", "assumed") if f.get(k)]
    if locked:
        tier, tier_label = "locked", "锁定"
    elif kind == "formula_constant":
        tier, tier_label = "formula", "公式常数"
    elif kind == "threshold":
        tier, tier_label = "tunable", "可校准"
    else:
        tier, tier_label = "struct", "结构"
    impact = IMPACT.get(path) or {}
    return {
        "path": path, "section": p["section"], "key": p["key"],
        "value": dflt, "disp": disp,
        "range": rng if isinstance(rng, list) else None,
        "kind": kind, "kind_label": KIND_LABEL.get(kind, kind),
        "locked": locked, "locked_value": f.get("locked_value"),
        "editable": editable, "tier": tier, "tier_label": tier_label,
        "flags": flags,
        "desc": str(f.get("desc") or ""),
        "impact": {
            "raise": impact.get("raise", ""),
            "lower": impact.get("lower", ""),
            "result": impact.get("result", ""),
            "src": impact.get("src", "d/config.yaml#{0}".format(path)),
            "inferred": not bool(impact),
        },
        "line": p.get("line"),
    }


# 预设合集：只碰「可校准」的旋钮，锁定/公式常数一个都不动。
PRESETS: List[Dict[str, Any]] = [
    {
        "id": "reset", "name": "出厂值（推荐先跑这个）",
        "who": "第一次用、或改乱了想回退",
        "cost": "无代价：全部回到 d/config.yaml 的 default",
        "values": {},   # 空 = 全部回 default
    },
    {
        "id": "safe", "name": "稳妥 · 少动手",
        "who": "看不懂参数、只想别乱开仓",
        "cost": "信号更少、仓位更轻，可能错过一部分机会",
        "values": {
            "anomaly.z_threshold": 3.5,
            "anomaly.cusum_h": 5.0,
            "anomaly.drift_threshold": 3.5,
            "signal.momentum_window": 30,
            "signal.min_history": 60,
            "chain.top_n": 5,
            "chain.cash_budget": 0.8,
        },
    },
    {
        "id": "balanced", "name": "均衡 · 当前值",
        "who": "已经跑过一段时间、想保持现有手感",
        "cost": "不改行为，只把散落的临时改动收回到一组一致值",
        "values": {
            "anomaly.z_threshold": 3.0,
            "anomaly.cusum_h": 4.0,
            "anomaly.drift_threshold": 3.0,
            "signal.momentum_window": 20,
            "signal.min_history": 21,
            "chain.top_n": 5,
            "chain.cash_budget": 1.0,
        },
    },
    {
        "id": "sensitive", "name": "敏感 · 多信号",
        "who": "盯盘强度高、愿意人工筛掉噪音",
        "cost": "报警变多、调仓变频繁，佣金与滑点吃掉更多收益",
        "values": {
            "anomaly.z_threshold": 2.0,
            "anomaly.cusum_h": 3.0,
            "anomaly.drift_threshold": 2.0,
            "signal.momentum_window": 10,
            "signal.min_history": 21,
            "chain.top_n": 8,
            "chain.cash_budget": 1.0,
        },
    },
]


def _load_params() -> Tuple[List[Dict[str, Any]], List[str], Optional[str]]:
    """读 d/config.yaml → (参数列表, 警告, 读取错误)。永远不抛。"""
    try:
        if not CONFIG_YAML.is_file():
            return [], [], "d/config.yaml 不存在"
        text = CONFIG_YAML.read_text(encoding="utf-8")
    except Exception as exc:
        return [], [], "{0}: {1}".format(type(exc).__name__, exc)
    params, warns = parse_config(text)
    return params, warns, None


def adapt_params(_params: Optional[Dict[str, Any]] = None,
                 _payload: Optional[Dict[str, Any]] = None) -> Dict[str, Any]:
    params, warns, err = _load_params()
    views = [_param_view(p) for p in params]

    sections: Dict[str, Dict[str, Any]] = {}
    title_map = {
        "chain": "一、传导链（第 5–9 步）", "dry": "二、dry 期", "levels": "三、层级权重",
        "events": "四、事件衰减", "signal": "五、S₀ 与池", "watchlist": "六、观察名单",
        "health": "七、健康度", "f_factors": "八、F 因子落盘", "anomaly": "九、突变检测",
        "data": "十、数据源", "io": "十一、产物路径",
        "cost": "十二、执行成本（硬锁·只读）",
    }
    for v in views:
        g = sections.setdefault(v["section"], {
            "key": v["section"], "title": title_map.get(v["section"], v["section"]),
            "items": [],
        })
        g["items"].append(v)

    order = list(title_map.keys())
    ordered = sorted(sections.values(),
                     key=lambda g: order.index(g["key"]) if g["key"] in order else 99)

    # 内部编号：决策依据逐项挂载（为什么这个值/改了影响什么口径）。
    # 无裁定的 status="unrecorded"，rationale 以「未记录决策依据」开头，不编造。
    try:
        from api import param_basis as _pb
    except ImportError:                              # 直接跑脚本时（sys.path 含 ui/）
        import param_basis as _pb                    # type: ignore
    n_rec = 0
    for g in ordered:
        for it in g["items"]:
            it["decision_basis"] = _pb.basis_for(it["path"])
            if it["decision_basis"].get("recorded"):
                n_rec += 1

    try:
        st = CONFIG_YAML.stat()
        cfg_mtime = _iso(st.st_mtime)
        cfg_age = _age_hours(st.st_mtime, datetime.now(CST).timestamp())
    except OSError:
        cfg_mtime, cfg_age = None, None

    locked = sum(1 for v in views if v["locked"])
    return {
        "_source": "empty" if err else "real",    # 真源读不动就标空态，不冒充真数据
        "as_of": _now_iso(),
        "source": {
            "path": "d/config.yaml", "mtime": cfg_mtime, "age_hours": cfg_age,
            "error": err, "warnings": warns[:10], "warning_count": len(warns),
        },
        "sections": ordered,
        "presets": PRESETS,
        # 内部编号：决策依据覆盖统计（与 /api/params/tiers 同一口径）
        "decision_basis_stat": {
            "total": len(views), "recorded": n_rec,
            "unrecorded": len(views) - n_rec,
        },
        "summary": {
            "total": len(views), "locked": locked,
            "editable": sum(1 for v in views if v["editable"]),
            "formula": sum(1 for v in views if v["kind"] == "formula_constant"),
            "unset": sum(1 for v in views if "unset" in v["flags"]),
            "placeholder": sum(1 for v in views if "placeholder" in v["flags"]),
            "verdict": "读自 d/config.yaml（唯一真源）" if not err else "真源读取失败",
        },
        "note": ("参数台的 /api/d/config 已改为读真源（api/config_bridge.py 聚合 "
                 "d/config.yaml + d/f/registry.yaml + e/config.py），与本页同一套口径。"
                 "两处仍可能不同：本页只展示 d/config.yaml 的 50 项，参数台额外含 "
                 "F 因子阈值与成本常量。"),
    }


# ---------------------------------------------------------------------------
# 四、预设落盘（唯一写路径）
# ---------------------------------------------------------------------------
def _rewrite_defaults(text: str, changes: Dict[str, Any]) -> Tuple[str, List[str]]:
    """把 {section.key: 新值} 写回 yaml 文本，保留缩进与行尾注释。"""
    lines = text.splitlines()
    section, cur_key = "", None
    done: List[str] = []
    out: List[str] = []
    for raw in lines:
        body_now = _strip_comment(raw)
        stripped = body_now.strip()
        indent = len(raw) - len(raw.lstrip(" "))
        if stripped and ":" in stripped and indent == 0:
            section = stripped.split(":", 1)[0].strip()
            cur_key = None
        elif stripped and indent == 2 and stripped.endswith(":"):
            cur_key = stripped[:-1].strip()
        elif stripped.startswith("default:") and indent >= 4 and cur_key:
            path = "{0}.{1}".format(section, cur_key)
            if path in changes:
                new = changes[path]
                if isinstance(new, bool):
                    val = "true" if new else "false"
                elif isinstance(new, float):
                    val = repr(new)
                else:
                    val = str(new)
                # 保留行尾注释（形如 `default: 0.26  # 说明`）
                tail = ""
                if " #" in raw:
                    tail = "  #" + raw.split(" #", 1)[1]
                out.append("{0}default: {1}{2}".format(" " * indent, val, tail))
                done.append(path)
                continue
        out.append(raw)
    return "\n".join(out) + "\n", done


def apply_preset(_params: Optional[Dict[str, Any]] = None,
                 payload: Optional[Dict[str, Any]] = None) -> Dict[str, Any]:
    """应用预设。dry_run=True 只算 diff；否则备份 → 改写 → 自校验 → 失败回滚。"""
    payload = payload or {}
    preset_id = str(payload.get("preset") or "")
    dry_run = bool(payload.get("dry_run", True))
    preset = next((p for p in PRESETS if p["id"] == preset_id), None)
    if preset is None:
        raise ValueError("未知预设：{0}".format(preset_id))

    params, _warns, err = _load_params()
    if err:
        raise ValueError("参数真源读取失败：{0}".format(err))
    by_path = {"{0}.{1}".format(p["section"], p["key"]): _param_view(p) for p in params}

    target: Dict[str, Any] = {}
    if preset_id == "reset":
        # 回出厂值：锁定项本来就等于 locked_value，只回可编辑项
        for path, v in by_path.items():
            if v["editable"]:
                target[path] = v["locked_value"] if v["locked_value"] is not None else v["value"]
    else:
        for path, val in (preset.get("values") or {}).items():
            v = by_path.get(path)
            if v is None:
                raise ValueError("预设引用了不存在的参数：{0}".format(path))
            target[path] = val

    changes, rejected = [], []
    for path, val in target.items():
        v = by_path[path]
        if not v["editable"]:
            rejected.append({"path": path, "reason": "锁定 / 公式常数，控制台不允许改（需重走 P0）"})
            continue
        rng = v["range"]
        if isinstance(rng, list) and len(rng) == 2 and not isinstance(val, bool):
            try:
                lo, hi = float(rng[0]), float(rng[1])
                if not (lo <= float(val) <= hi):
                    rejected.append({"path": path, "reason": "越界：{0} 不在 {1}".format(val, rng)})
                    continue
            except (TypeError, ValueError):
                pass
        if isinstance(rng, list) and val not in rng and isinstance(val, bool):
            rejected.append({"path": path, "reason": "允许集合外：{0}".format(val)})
            continue
        if v["value"] == val:
            continue
        changes.append({"path": path, "label": "{0} {1}".format(v["key"], "").strip(),
                        "from": v["value"], "to": val,
                        "from_disp": v["disp"], "to_disp": str(val),
                        "desc": v["desc"][:80]})

    result: Dict[str, Any] = {
        "preset": preset_id, "preset_name": preset["name"],
        "dry_run": dry_run, "changes": changes, "rejected": rejected,
        "changed": 0, "backup": None, "validated": None, "written": False,
    }
    if dry_run or not changes:
        result["changed"] = len(changes)
        return result

    # ---- 落盘 ----
    ts = datetime.now(CST).strftime("%Y%m%d_%H%M%S")
    backup = CONFIG_YAML.with_name("config.yaml.bak-admin-{0}".format(ts))
    try:
        shutil.copy2(str(CONFIG_YAML), str(backup))
    except Exception as exc:
        raise ValueError("备份失败，已中止：{0}".format(exc))

    try:
        # 行尾原样保持：d/config.yaml 是 LF，write_text 在 Windows 上会全转 CRLF，
        # 一次保存就把 350 行全变成 diff 噪音。读写都走 bytes，按原风格写回。
        _raw = CONFIG_YAML.read_bytes()
        _crlf = b"\r\n" in _raw
        text = _raw.decode("utf-8").replace("\r\n", "\n")
        new_text, done = _rewrite_defaults(text, {c["path"]: c["to"] for c in changes})
        if len(done) != len(changes):
            raise ValueError("只改到 {0}/{1} 项，已回滚".format(len(done), len(changes)))
        if _crlf:
            new_text = new_text.replace("\n", "\r\n")
        CONFIG_YAML.write_bytes(new_text.encode("utf-8"))

        # 自校验：重新解析 + 三态规则（与 d/gate/__init__.py::load_config 同一套判据）
        re_params, _w, re_err = _load_params()
        if re_err:
            raise ValueError("回读失败：{0}".format(re_err))
        weights = {p["key"]: p["fields"].get("default") for p in re_params
                   if p["section"] == "levels"}
        seq = [weights.get(k) for k in ("W_L0", "W_L1", "W_L2", "W_L3")]
        if all(isinstance(x, (int, float)) for x in seq):
            for i in range(3):
                if seq[i] < seq[i + 1]:
                    raise ValueError("层级权重倒挂（W_L{0} < W_L{1}），已回滚".format(i, i + 1))
        for p in re_params:
            f = p["fields"]
            if f.get("locked") and f.get("locked_value") is not None \
                    and f.get("default") != f.get("locked_value"):
                raise ValueError("锁定参数被改动：{0}.{1}，已回滚".format(p["section"], p["key"]))
        result["validated"] = True
    except Exception as exc:
        try:
            shutil.copy2(str(backup), str(CONFIG_YAML))
        except Exception:
            pass
        raise ValueError("{0}（已自动回滚到备份 {1}）".format(exc, backup.name))

    result.update({"written": True, "changed": len(changes),
                   "backup": backup.name})
    return result


# ---------------------------------------------------------------------------
# 五、给 server 注入运行期事实（路由表 / adapter 实况 / 页面表）
# ---------------------------------------------------------------------------
# 「部分真」：整块主体仍是 stub，但有一小块接了真数据。
# overview → today 块由 api/overview_today.py 读 T3 产物（其余九字段仍是 stub）
# c/preview → 有 c/packages 时封面用真包信息（无包时等于 stub）
PARTIAL_KEYS = {"overview": "today 块真数据（九字段仍 stub）",
                "c/preview": "有包时封面真，无包等同 stub"}


def attach_runtime(data: Dict[str, Any], routes: Dict[str, Any],
                   adapter_status: List[Dict[str, Any]],
                   pages: Dict[str, str],
                   adapter_keys: Optional[List[str]] = None) -> Dict[str, Any]:
    """把 server 才知道的事实挂进 admin 响应，避免 admin.py 反向 import server（循环依赖）。

    注意：「真数据」只认 **ADAPTERS 里真的注册了** 的 key。
    不能拿 adapters_status 的 available 当判据 —— 那个字段只表示「产物文件在」，
    e/report 就是反例：health_report.json 明明在，接口照样吐 stub。
    """
    out = dict(data or {})
    registered = set(adapter_keys or [])

    eps: List[Dict[str, Any]] = []
    for path in sorted(routes.keys()):
        table = routes[path]
        for method in sorted(table.keys()):
            key, fn = table[method]
            if key in registered:
                state, note = "real", "ADAPTERS 已注册"
            elif key in PARTIAL_KEYS:
                state, note = "partial", PARTIAL_KEYS[key]
            else:
                state, note = "stub", "无 adapter，返回 api/stubs.py 样例数"
            eps.append({
                "path": path, "method": method, "key": key,
                "handler": getattr(fn, "__name__", "?"),
                "state": state, "state_note": note,
            })
    out["endpoints"] = eps
    out["endpoint_summary"] = {
        "total": len(eps),
        "real": sum(1 for e in eps if e["state"] == "real"),
        "partial": sum(1 for e in eps if e["state"] == "partial"),
        "stub": sum(1 for e in eps if e["state"] == "stub"),
    }
    out["pages"] = [{"path": p, "file": f} for p, f in sorted(pages.items())]

    # 「产物已就绪但接口仍是 stub」——补进 gaps
    gaps = list(out.get("gaps") or [])
    for key, rel, stage, note in ARTIFACT_ENDPOINT_HINTS:
        if key in registered:
            continue
        p = QUANT / rel
        if p.exists():
            gaps.append({
                "stage": stage, "level": "P1",
                "title": "产物已落盘但接口仍是 stub：{0}".format(key),
                "detail": note,
                "fix": "给 {0} 补一个 ADAPTER（照 adapt_d_orders 的写法），页面即可切真数据".format(key),
            })
    out["gaps"] = gaps
    out["gap_summary"] = {
        "P0": sum(1 for g in gaps if g.get("level") == "P0"),
        "P1": sum(1 for g in gaps if g.get("level") == "P1"),
        "P2": sum(1 for g in gaps if g.get("level") == "P2"),
    }

    # ---- 内部编号 02：日更九步的「历史缺口 / 当前连续」两个数必须也上墙 ----
    # 为什么（2026-12-03 第 内部轮次实测）：
    #   上面那个 gap_summary 说的是「产物已落盘但接口还是 stub」，与 P06 说的
    #   「日更九步历史缺口几天」**完全是两件事**。于是出现这种局面：
    #     看板 /api/admin/pipeline  → 九步全部就绪 / 缺口 P0=0 P1=0 P2=0
    #     P06 探针                  → 历史缺口 4 天（其中已登记接受 4 天）/ 当前连续 3 天全 ok
    #   老板读看板会得出「历史是干净的」，而实际有 4 天缺口（登记在 state/pipeline/_integrity.json）。
    #   两个视图对同一件事给出相反结论 = 第二次「账本自洽 ≠ 产品可用」。
    # 解：把 P06 的两个数单独挂出来，并说清「已登记接受」不等于「没有缺口」。
    daily = {"historical_gap_days": None, "accepted_days": 0, "current_streak_ok": None,
             "src": "state/pipeline/_integrity.json", "note": ""}
    try:
        integ_p = QUANT / "state" / "pipeline" / "_integrity.json"
        accepted = {}
        if integ_p.is_file():
            _d = json.loads(integ_p.read_text(encoding="utf-8-sig"))
            accepted = _d.get("accepted") or {}
        daily["accepted_days"] = len(accepted)
        daily["accepted_list"] = sorted(accepted)
        # 选日口径必须与 P06 完全一致：只认 `YYYY-MM-DD.json`，
        # 排除 *.acceptD.json 等验收快照。第一版用 stem[:2]=='20' 粗筛，
        # 把非交易日快照也算进来，得出「缺口 12 天 / 连续 0 天」——
        # 与 P06 的「4 天 / 3 天」直接打架。两个数打架比没有这个数更糟，
        # 所以此处逐字对齐 P06 的正则。
        import re as _re
        pdir = QUANT / "state" / "pipeline"
        files = sorted(f for f in pdir.glob("*.json")
                       if _re.match(r"^\d{4}-\d{2}-\d{2}\.json$", f.name))
        # 只认带 reason+evidence 的登记；没证据的当没登记（与 P06 同口径）
        strict = {k: v for k, v in accepted.items()
                  if isinstance(v, dict) and v.get("reason") and v.get("evidence")}
        ok_days, gap_days, unreg = [], [], []
        for f in files:
            day = f.stem
            try:
                doc = json.loads(f.read_text(encoding="utf-8-sig"))
            except Exception:                        # noqa: BLE001
                gap_days.append(day)
                continue
            steps = doc.get("steps")
            if not isinstance(steps, list) or len(steps) < 9:
                gap_days.append(day)
                continue
            okn = sum(1 for s in steps if str(s.get("status")) == "ok")
            if okn == len(steps):
                ok_days.append(day)
            else:
                gap_days.append(day)
                if day not in strict:
                    unreg.append(day)
        streak = 0
        for day in reversed([f.stem for f in files]):
            if day in ok_days:
                streak += 1
            else:
                break
        daily["historical_gap_days"] = len(gap_days)
        daily["current_streak_ok"] = streak
        daily["checked_days"] = len(files)
        daily["gap_day_list"] = gap_days
        daily["unregistered_gap_days"] = unreg
        daily["note"] = (
            "历史缺口 {0} 天（其中已登记接受 {1} 天）/ 当前连续 {2} 天九步全 ok；"
            "检查 {3} 个交易日 state。未登记缺口的 {4} 天{5}。"
            "注意：「已登记接受」表示原因可追溯，**不等于缺口不存在**——"
            "别把这一行读成「历史是干净的」。"
        ).format(len(gap_days), len(strict), streak, len(files), len(unreg),
                 ("（" + "、".join(unreg) + "）") if unreg else "（无）")
    except Exception as exc:                         # noqa: BLE001
        daily["note"] = "读 state/pipeline 失败：{0}: {1}".format(type(exc).__name__, exc)
    out["daily_gaps"] = daily
    return out


if __name__ == "__main__":      # 手工核对：python ui/api/admin.py
    print(json.dumps(adapt_inspect({})["summary"], ensure_ascii=False))
    print(json.dumps(adapt_pipeline({})["summary"], ensure_ascii=False))
    p = adapt_params({})
    print(json.dumps(p["summary"], ensure_ascii=False))
    print("warnings:", p["source"]["warning_count"])
