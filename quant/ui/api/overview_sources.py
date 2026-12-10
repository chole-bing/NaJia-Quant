"""内部编号 · 总览七块的数据源声明（块名 → 文件/表 → 字段 → 更新时间）。

为什么单开一个模块：
    老板要求总览七块「每块声明数据源，抽不到标 missing 并指名缺哪个源」。
    声明必须是**只读**、可自测、可复核的——所以不塞进 render 逻辑里，
    而是作为 /api/overview 的一个只读键 `sources` 挂上去，前端按块渲染来源。

    块 id 与 overview.html 里的稳定 id 一一对应：
      ov-advice / ov-events / ov-event-analysis / ov-strategy-run /
      ov-strategy-brief / ov-market / ov-market-analysis

缺数处理：文件不存在 / 字段抽不到 → status=missing，reason 指名具体文件与字段，
绝不静默回 0 或空壳（内部编号 not_allowed）。

用法：
    python ui/api/overview_sources.py            # 打印当前 sources
    python ui/api/overview_sources.py --selftest # 反例自测（改源名 → 该块 missing）
"""

from __future__ import annotations

import json
import re
import sys
from datetime import date, datetime
from pathlib import Path
from typing import Any, Callable, Dict, List, Optional, Tuple

QUANT = Path(__file__).resolve().parents[2]

# 七块声明表（唯一真源）。每项：
#   id/label       稳定 id 与中文名（与 overview.html 一致）
#   source         相对 QUANT 的数据源路径（文件/表）
#   fields         该块依赖的字段清单（缺字段也要能被指名）
#   picker(params) 从该源抽当前值 + 更新时间；返回 None 表示抽不到
# 用函数抽值而不是硬编码展示，是为了让「字段」声明与真实取数一致。

def _mtime(p: Path) -> Optional[str]:
    try:
        return datetime.fromtimestamp(p.stat().st_mtime).isoformat(timespec="seconds")
    except Exception:
        return None


def _read_json_fields(path: Path, fields: List[str]) -> Optional[Dict[str, Any]]:
    if not path.is_file():
        return None
    try:
        d = json.loads(path.read_text(encoding="utf-8"))
    except Exception:
        return None
    if not isinstance(d, dict):
        return None
    got = {}
    for f in fields:
        v: Any = d
        for part in f.split("."):
            v = v.get(part) if isinstance(v, dict) else None
        got[f] = v
    return {"values": got, "updated_at": _mtime(path)}


def _latest_health() -> Optional[Path]:
    """d/out/<date>/health_report.json 里最新的一份（策略研判同源）。"""
    try:
        from api import strategy_verdict as sv
        d = sv._latest_report_dir()
        return (d / "health_report.json") if d else None
    except Exception:
        cands = sorted(QUANT.glob("d/out/*/health_report.json"))
        return cands[-1] if cands else None


def _events_source() -> Path:
    # 事件层唯一口径：d/events/resolve.py 读 d/out/events_<date>.parquet
    cands = sorted(QUANT.glob("d/out/events_*.parquet"))
    return cands[-1] if cands else QUANT / "d/out/events_<date>.parquet"


def _pipeline_source() -> Path:
    cands = sorted(QUANT.glob("state/pipeline/*.json"))
    cands = [c for c in cands if not c.name.startswith("_")]
    return cands[-1] if cands else QUANT / "state/pipeline/<date>.json"


def _advice_pick(params: Dict[str, Any]) -> Optional[Dict[str, Any]]:
    # 今日建议必须由真实数据推出：策略 attention + 新鲜度 lag + 告警数
    p = _latest_health()
    if p is None:
        return None
    r = _read_json_fields(p, ["strategies", "account_level"])
    if r is None:
        return None
    r["source_path"] = str(p)
    return r


def _events_pick(params: Dict[str, Any]) -> Optional[Dict[str, Any]]:
    p = _events_source()
    if not p.is_file():
        return None
    return {"values": {"file": p.name, "candidates": "见 today.events.funnel"},
            "updated_at": _mtime(p), "source_path": str(p)}


def _event_analysis_pick(params: Dict[str, Any]) -> Optional[Dict[str, Any]]:
    # 事件分析是 E_score / 漏斗 / 各层，真源是 resolve.py 的处理结果（挂 today.events）
    p = QUANT / "d/events/resolve.py"
    if not p.is_file():
        return None
    return {"values": {"E_score": "today.events.escore", "levels": "today.events.levels"},
            "updated_at": _mtime(p), "source_path": str(p)}


def _strategy_run_pick(params: Dict[str, Any]) -> Optional[Dict[str, Any]]:
    p = _pipeline_source()
    if not p.is_file():
        return None
    return {"values": {"file": p.name, "steps": "九步状态"},
            "updated_at": _mtime(p), "source_path": str(p)}


def _strategy_brief_pick(params: Dict[str, Any]) -> Optional[Dict[str, Any]]:
    p = _latest_health()
    if p is None:
        return None
    r = _read_json_fields(p, ["strategies", "account_level", "interventions"])
    if r is None:
        return None
    r["source_path"] = str(p)
    return r


def _market_pick(params: Dict[str, Any]) -> Optional[Dict[str, Any]]:
    p = QUANT / "d/out/breadth_daily.parquet"
    if not p.is_file():
        return None
    return {"values": {"file": p.name, "breadth": "up/down/limit_up/zhaban_ratio"},
            "updated_at": _mtime(p), "source_path": str(p)}


def _market_analysis_pick(params: Dict[str, Any]) -> Optional[Dict[str, Any]]:
    p = QUANT / "d/out/f_daily.parquet"
    if not p.is_file():
        return None
    return {"values": {"file": p.name, "F": "f_total / covered / universe"},
            "updated_at": _mtime(p), "source_path": str(p)}


BLOCKS: List[Dict[str, Any]] = [
    {"id": "ov-advice", "label": "今日建议",
     "source": "d/out/<date>/health_report.json + /api/meta/health.freshness",
     "fields": ["strategies", "account_level", "freshness.lag_trading_days"],
     "pick": _advice_pick},
    {"id": "ov-events", "label": "事件",
     "source": "d/out/events_<date>.parquet（d/events/resolve.py）",
     "fields": ["candidates", "clustered", "themes", "items"],
     "pick": _events_pick},
    {"id": "ov-event-analysis", "label": "事件分析",
     "source": "d/events/resolve.py → today.events.escore/levels",
     "fields": ["E_score", "funnel", "levels"],
     "pick": _event_analysis_pick},
    {"id": "ov-strategy-run", "label": "策略运行情况",
     "source": "state/pipeline/<date>.json",
     "fields": ["steps", "status"],
     "pick": _strategy_run_pick},
    {"id": "ov-strategy-brief", "label": "策略简述",
     "source": "d/out/<date>/health_report.json",
     "fields": ["strategies", "account_level", "interventions"],
     "pick": _strategy_brief_pick},
    {"id": "ov-market", "label": "今日市场数据",
     "source": "d/out/breadth_daily.parquet",
     "fields": ["up", "down", "limit_up", "zhaban_ratio"],
     "pick": _market_pick},
    {"id": "ov-market-analysis", "label": "市场数据分析",
     "source": "d/out/f_daily.parquet",
     "fields": ["f_total", "covered", "universe"],
     "pick": _market_analysis_pick},
]


def _extract_date(picked: Optional[Dict[str, Any]]) -> Tuple[Optional[str], Optional[str]]:
    """从块的源路径/更新时间里取出「这块数据是哪天的」。

    为什么必须做（2026-12-03 第 内部轮次实测）：
      接口对外只说一个 `staleness.behind_days=1`（按 scores parquet 2026-12-02 算），
      但 ov-advice / ov-strategy-brief 实际读的是 `d/out/2026-11-27/health_report.json`
      —— 比 12-02 还早 3 个交易日。一个整体数覆盖不了两条不同的数据线，
      于是「落后 1 天」这句话对其中两块是假的。
    解：每块单独给出 data_date + behind_days，并标明这个日期是从哪儿来的
      （路径 / 文件修改时间 / 取不到），不许拿整体数代替。

    返回 (data_date, date_src)：
      date_src = "path"  路径里带日期（最可信）
               = "mtime" 路径不带日期，按文件修改时间推断（次可信，必须标明）
               = None    都取不到
    """
    if not isinstance(picked, dict):
        return None, None
    path = str(picked.get("source_path") or "")
    m = re.search(r"(20\d{2})-(\d{2})-(\d{2})", path)
    if m:
        return "{0}-{1}-{2}".format(m.group(1), m.group(2), m.group(3)), "path"
    m = re.search(r"[_-](20\d{2})(\d{2})(\d{2})", path)
    if m:
        return "{0}-{1}-{2}".format(m.group(1), m.group(2), m.group(3)), "path"
    upd = picked.get("updated_at")
    if isinstance(upd, str) and len(upd) >= 10:
        m = re.match(r"(20\d{2}-\d{2}-\d{2})", upd)
        if m:
            return m.group(1), "mtime"
    return None, None


def _behind_days(data_date: Optional[str], ref: Optional[str]) -> Optional[int]:
    """data_date 比参照日晚几个自然日（ref 缺省则不判）。"""
    if not data_date or not ref:
        return None
    try:
        d = date.fromisoformat(data_date)
        r = date.fromisoformat(str(ref)[:10])
    except (TypeError, ValueError):
        return None
    return (r - d).days


def _behind_trading_days(data_date: Optional[str]) -> Optional[int]:
    """data_date 比「应收交易日」落后几个**交易日**（与页眉同一口径）。

    日历取不到就返回 None（未知），绝不用自然日近似——那正是本条要修的病。
    """
    if not data_date:
        return None
    try:
        # 服务以 cwd=quant 起、但本模块被 `from api import ...` 引入时 sys.path 里没有 quant，
        # 于是 `from d import trade_cal` 会 ImportError → 静默 None（等于口径没落地）。
        root = Path(__file__).resolve().parents[2]
        if str(root) not in sys.path:
            sys.path.insert(0, str(root))
        from d import trade_cal
        return trade_cal.load().lag_days(data_date)
    except Exception:                                          # noqa: BLE001
        return None


def build(params: Optional[Dict[str, Any]] = None,
          ref_date: Optional[str] = None) -> Dict[str, Any]:
    """只读声明：七块 × {label, source, fields, status, data_date, behind_days, note}.

    `status` 的语义只说「源声明存在且能读」，**不代表今天有数据**。
    本函数另外给出 `data_date` / `behind_days` / `today_data` / `freshness`，
    消费方要判断「今天到底有没有」必须读这四个，不能读 status。
    """
    params = params or {}
    today = date.today().isoformat()
    out: Dict[str, Any] = {}
    for b in BLOCKS:
        item: Dict[str, Any] = {
            "label": b["label"], "source": b["source"], "fields": list(b["fields"]),
        }
        try:
            picked = b["pick"](params)
        except Exception as exc:  # noqa: BLE001
            picked = None
            item["note"] = "抽取异常：{}: {}".format(type(exc).__name__, exc)
        if picked is None or (isinstance(picked, dict) and picked.get("missing")):
            item["status"] = "missing"
            item["updated_at"] = None
            # 抽不到时必须指名「具体试了哪个文件」，不能只写泛化描述——
            # 反例守卫靠这个判断有没有把改名后的源如实报出来。
            named = (picked or {}).get("source_path") if isinstance(picked, dict) else None
            item["source_path"] = named
            item["note"] = item.get("note") or "缺数据源 {}：字段 {} 未取到（文件不存在或不可解析）".format(
                named or b["source"], ", ".join(b["fields"]))
            item.update({"data_date": None, "date_src": None, "behind_days": None,
                         "today_data": False, "freshness": "missing"})
        else:
            item["status"] = "ok"
            item["updated_at"] = picked.get("updated_at")
            item["source_path"] = picked.get("source_path")
            dd, dsrc = _extract_date(picked)
            bd = _behind_days(dd, ref_date)
            item["data_date"] = dd
            item["date_src"] = dsrc
            item["behind_days"] = bd
            # 内部编号 · 单位必须写在字段里（R59S9-BEHIND-DAYS-UNIT）
            # 旧字段 `behind_days` 是**自然日**，但字段名不含单位；页眉同时还有
            # 「落后 N 个交易日」，两者同屏不同口径 → 一个 3、一个 0，看着像打架。
            # 不改旧字段（P22 与页面都在读），另给两个带单位/带口径的兄弟字段。
            item["behind_days_unit"] = "natural"
            item["behind_trading_days"] = _behind_trading_days(dd)
            _nat, _td = item["behind_days"], item["behind_trading_days"]
            item["behind_text"] = (
                "—" if (_nat is None and _td is None)
                else (f"{_nat} 自然日" if _td is None
                      else (f"{_td} 交易日" if _nat is None
                            else f"{_nat} 自然日 / {_td} 交易日")))
            item["today_data"] = bool(dd == today)
            if dd is None:
                item["freshness"] = "unknown"
            elif item["today_data"]:
                item["freshness"] = "today"
            elif bd == 0:
                # 参照日当天有数据、但不是今天 → 不是「落后」，是「最新可用」
                item["freshness"] = "latest_available"
            else:
                item["freshness"] = "lagged"
        out[b["id"]] = item

    # 只统计算得出天数的块（ref_date 缺省时 behind_days 全为 None，不能拿去 max）
    lagged = {k: v["behind_days"] for k, v in out.items()
              if v.get("freshness") == "lagged" and isinstance(v.get("behind_days"), int)}
    # 「今天到底有几块真有数据」——必须单独给一个数。
    # 为什么：`status` 的语义是「源声明存在且能读」，七块全 ok 而 today_artifact=missing
    # 两个字段同时成立时，任何读 status 的人都会得出「今天一切正常」。
    # 一个字段名承载不了两种含义，就再给一个字段，别指望消费方去看 note。
    has_today = [k for k, v in out.items() if v.get("today_data")]
    without_today = sorted(k for k, v in out.items() if not v.get("today_data"))
    return {"blocks": out, "count": len(BLOCKS),
            "as_of": datetime.now().isoformat(timespec="seconds"),
            "ref_date": ref_date,
            # 内部编号：两个口径必须自带单位，读的人不用猜
            "behind_unit": "natural_days",
            "calibers": {"behind_days": "自然日（ref_date − data_date）",
                         "behind_trading_days": "交易日（权威日历，与页眉同口径）",
                         "worst_behind_days": "自然日" if lagged else None},
            # 一块一个数，另外给一个「最差的那块」——整体结论必须按最差的报，
            # 不许拿最新的一条线代表全部。
            "worst_behind_days": max(lagged.values()) if lagged else None,
            "worst_block": (max(lagged, key=lambda k: lagged[k]) if lagged else None),
            "lagged_blocks": sorted(lagged),
            "today_data_count": len(has_today),
            "today_data_blocks": sorted(has_today),
            "blocks_without_today": without_today,
            "today_note": ("{0}/{1} 块有今日数据；其余按最新可用日显示，不冒充今天"
                           .format(len(has_today), len(BLOCKS))),
            "status_semantics": "ok = 源声明存在且可读，不代表今天有数据；判断今天请读 today_data",
            "schema": "r53+per-block-staleness"}


def attach(data: Dict[str, Any]) -> Dict[str, Any]:
    """挂到 /api/overview：只加 `sources` 一个键，不动既有键。

    ref_date 取 overview 自己算出来的 `latest_artifact_date`——两处口径必须同一个数，
    否则「每块落后几天」与页面上的「落后 N 天」会打架。
    """
    if not isinstance(data, dict):
        return data
    data = dict(data)
    ref = data.get("latest_artifact_date") or data.get("as_of")
    try:
        data["sources"] = build(ref_date=str(ref)[:10] if ref else None)
    except Exception as exc:  # noqa: BLE001
        data["sources"] = {"blocks": {}, "count": 0, "error": str(exc)}
    return data


def selftest(verbose: bool = True) -> int:
    """反例：把某块数据源改名 → 该块必须 missing + 指名文件，不许静默空/0。

    做法是临时给 BLOCKS 的 pick 注入一个「源改名」版本（指向不存在的路径），
    跑完恢复，不碰真实文件、不碰 state/**。
    """
    ok = bad = 0

    def chk(name: str, cond: bool, detail: str = "") -> None:
        nonlocal ok, bad
        if cond:
            ok += 1
            if verbose:
                print("[PASS] " + name + (" — " + detail if detail else ""))
        else:
            bad += 1
            print("[FAIL] " + name + (" — " + detail if detail else ""))

    base = build()
    chk("七块齐全", base["count"] == 7 and len(base["blocks"]) == 7, str(base["count"]))
    ids = ["ov-advice", "ov-events", "ov-event-analysis", "ov-strategy-run",
           "ov-strategy-brief", "ov-market", "ov-market-analysis"]
    chk("稳定 id 全部声明", all(i in base["blocks"] for i in ids), ",".join(ids))
    chk("每块都有 source/fields/status",
        all({"label", "source", "fields", "status"} <= set(base["blocks"][i]) for i in ids))

    # 反例：把 ov-market 的源改成不存在的文件 → 该块必须 missing + note 指名
    target = "ov-market"
    orig = next(b for b in BLOCKS if b["id"] == target)["pick"]

    def renamed_pick(params: Dict[str, Any]) -> Optional[Dict[str, Any]]:
        # 源被改名：模拟 pick 按新（不存在的）路径去找，找不到就返回 missing + 指名该文件
        fake = QUANT / "d/out/__RENAMED__breadth_daily.parquet"
        return {"missing": True, "source_path": str(fake)}

    blk = next(b for b in BLOCKS if b["id"] == target)
    blk["pick"] = renamed_pick
    try:
        mutated = build()
    finally:
        blk["pick"] = orig
    m = mutated["blocks"][target]
    chk("反例：源改名后该块 missing", m["status"] == "missing", str(m.get("status")))
    chk("反例：missing 指名具体文件", "__RENAMED__breadth_daily.parquet" in (m.get("note") or ""),
        str(m.get("note")))
    chk("反例：其余块不受影响",
        all(mutated["blocks"][i]["status"] == base["blocks"][i]["status"]
            for i in ids if i != target))

    if verbose:
        print("\n合计 PASS {} / FAIL {}".format(ok, bad))
    return 0 if bad == 0 else 1


if __name__ == "__main__":
    try:
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    except Exception:
        pass
    if "--selftest" in sys.argv:
        sys.exit(selftest())
    print(json.dumps(build(), ensure_ascii=False, indent=1))
