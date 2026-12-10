# -*- coding: utf-8 -*-
"""
数据溯源（S0 阶段第一块）
=========================
位置：quant/ui/api/provenance.py

它回答的是一个此前页面完全没有回答的问题：
    「我现在看的这些数，到底是哪天的？」

设计约束（写代码前先定死，防止它长成一个"估算器"）：
    1. 纯读 —— 只做 stat() 与 CSV 行数统计，绝不解析业务语义、绝不计算指标
    2. 不许猜 —— 文件不存在就是 missing，不写"约"、不填 0 冒充有数据
    3. 不吞异常 —— 单个源读失败只影响该源，其它源照常返回，失败原因写进 note
    4. 阈值显式 —— 每个源自带 fresh_hours，超过即 stale，不搞全局魔法数
    5. 无第三方依赖 —— 只用标准库（parquet 只取 mtime + 字节数，不读内容）

为什么这块优先做（对应 69 号 S0 判断）：
    它零依赖、零业务计算，却能把"数据断更"这种最致命也最容易被忽略的问题
    直接显示在脸上。图漂亮但数据停在三天前，是量化工作台最典型的假象。
"""
from __future__ import annotations

import csv
import os
from datetime import datetime, timezone, timedelta
from pathlib import Path
from typing import Any, Dict, List, Optional

QUANT = Path(__file__).resolve().parents[2]        # quant/
CST = timezone(timedelta(hours=8))

# 每个源：id / 中文名 / 相对 quant 的路径 / 类型 / 新鲜阈值(小时) / 说明
# 阈值不是拍脑袋：台账 24h（每天跑）、包与策略工作区 168h（按周迭代）、
# 行情产物 48h（隔一个周末仍算可接受，但再久就该报警）
SOURCES: List[Dict[str, Any]] = [
    {
        "id": "b.inbox", "label": "B·指令台账", "rel": "b/_ledger/INBOX.csv",
        "kind": "csv", "fresh_hours": 24,
        "desc": "每条 batch ingest 的幂等账本，缺它就无法追溯公式来源",
    },
    {
        "id": "b.packages", "label": "B·交付包", "rel": "b/packages",
        "kind": "glob_dir", "pattern": "*/package.json", "fresh_hours": 168,
        "desc": "通达信转换产物；目录不存在说明还没有包通过 check_pkg",
    },
    {
        "id": "c.work", "label": "C·策略工作区", "rel": "c/work",
        "kind": "glob_dir", "pattern": "*/config.json", "fresh_hours": 168,
        "desc": "盘感转策略的 config 真源，cfg_id = config 内容 sha 前 12 位",
    },
    {
        "id": "d.orders", "label": "D·委托单", "rel": "d/out",
        "kind": "glob_file", "pattern": "orders_*.csv", "fresh_hours": 24,
        "desc": "风控网关输出；文件名带日期，页面显示的持仓/委托来自这里",
    },
    {
        "id": "d.f_daily", "label": "D·因子日频", "rel": "d/out/f_daily.parquet",
        "kind": "opaque", "fresh_hours": 48,
        "desc": "因子落地文件（只读 mtime，不解析内容）",
    },
    {
        "id": "data.snapshot", "label": "数据快照", "rel": "data",
        "kind": "newest_under", "fresh_hours": 48,
        "desc": "取目录下最新文件的 mtime 作为快照新鲜度",
    },
]


def _iso(ts: float) -> str:
    return datetime.fromtimestamp(ts, CST).isoformat(timespec="seconds")


def _age_hours(ts: float, now: float) -> float:
    return round((now - ts) / 3600.0, 1)


def _csv_rows(path: Path) -> Optional[int]:
    """CSV 数据行数（不含表头）。读失败返回 None，由调用方标 note。"""
    try:
        with path.open("r", encoding="utf-8", newline="") as f:
            n = sum(1 for _ in csv.reader(f))
        return max(0, n - 1)
    except Exception:
        return None


def _probe(src: Dict[str, Any], now: float) -> Dict[str, Any]:
    rel = src["rel"]
    p = QUANT / rel
    out: Dict[str, Any] = {
        "id": src["id"],
        "label": src["label"],
        "path": rel,
        "kind": src["kind"],
        "fresh_hours": src["fresh_hours"],
        "desc": src.get("desc", ""),
        "exists": False,
        "mtime": None,
        "age_hours": None,
        "state": "missing",
        "count": None,
        "count_unit": "",
        "note": "",
    }

    try:
        if not p.exists():
            out["note"] = "路径不存在"
            return out

        kind = src["kind"]

        if kind == "csv":
            out["exists"] = True
            st = p.stat()
            out["mtime"] = _iso(st.st_mtime)
            out["age_hours"] = _age_hours(st.st_mtime, now)
            n = _csv_rows(p)
            if n is None:
                out["note"] = "行数读取失败（编码或格式异常）"
            else:
                out["count"], out["count_unit"] = n, "行"

        elif kind in ("glob_file", "glob_dir"):
            pat = src["pattern"]
            hits = sorted(p.glob(pat), key=lambda x: x.stat().st_mtime, reverse=True)
            if not hits:
                out["exists"] = True
                out["note"] = "路径存在但匹配 {0} 为空".format(pat)
                out["count"], out["count_unit"] = 0, "项"
                return out
            out["exists"] = True
            st = hits[0].stat()
            out["mtime"] = _iso(st.st_mtime)
            out["age_hours"] = _age_hours(st.st_mtime, now)
            out["count"], out["count_unit"] = len(hits), "项"
            out["note"] = "最新: {0}".format(hits[0].name)

        elif kind == "opaque":
            out["exists"] = True
            st = p.stat()
            out["mtime"] = _iso(st.st_mtime)
            out["age_hours"] = _age_hours(st.st_mtime, now)
            out["count"], out["count_unit"] = round(st.st_size / 1024.0, 1), "KB"

        elif kind == "newest_under":
            newest: Optional[Path] = None
            newest_ts = 0.0
            n = 0
            for root, _dirs, files in os.walk(p):
                for fn in files:
                    fp = Path(root) / fn
                    try:
                        ts = fp.stat().st_mtime
                    except OSError:
                        continue
                    n += 1
                    if ts > newest_ts:
                        newest_ts, newest = ts, fp
            out["exists"] = True
            if newest is None:
                out["note"] = "目录为空"
                out["count"], out["count_unit"] = 0, "文件"
            else:
                out["mtime"] = _iso(newest_ts)
                out["age_hours"] = _age_hours(newest_ts, now)
                out["count"], out["count_unit"] = n, "文件"
                try:
                    out["note"] = "最新: {0}".format(newest.relative_to(p))
                except ValueError:
                    out["note"] = "最新: {0}".format(newest.name)

        # 判活：只有存在且有 mtime 才谈 fresh/stale
        if out["exists"] and out["age_hours"] is not None:
            out["state"] = "fresh" if out["age_hours"] <= src["fresh_hours"] else "stale"

    except PermissionError as exc:
        out["note"] = "权限不足: {0}".format(exc)
    except Exception as exc:                     # 单源失败不拖垮整块
        out["note"] = "{0}: {1}".format(type(exc).__name__, exc)

    return out


def adapt_provenance(_params: Dict[str, Any]) -> Dict[str, Any]:
    """给 ui/server.py 的 ADAPTERS 直接挂：返回 None 会被判成 stub，所以永远返回 dict。"""
    now = datetime.now(CST).timestamp()
    items = [_probe(s, now) for s in SOURCES]

    fresh = sum(1 for i in items if i["state"] == "fresh")
    stale = sum(1 for i in items if i["state"] == "stale")
    missing = sum(1 for i in items if i["state"] == "missing")
    ages = [i["age_hours"] for i in items if i["age_hours"] is not None]

    return {
        "as_of": _iso(now),
        "items": items,
        "summary": {
            "total": len(items),
            "fresh": fresh,
            "stale": stale,
            "missing": missing,
            "worst_age_hours": max(ages) if ages else None,
            # 一句话结论，前端直接用，不在页面里算
            "verdict": (
                "全部新鲜" if stale == 0 and missing == 0
                else "{0} 项过期 · {1} 项缺失".format(stale, missing)
            ),
        },
    }


if __name__ == "__main__":
    import json
    print(json.dumps(adapt_provenance({}), ensure_ascii=False, indent=2))
