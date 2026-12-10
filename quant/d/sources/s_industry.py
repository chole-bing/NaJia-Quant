#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""内部编号 A 案 · 行业分类数据源（同花顺主源 + 东财交叉校验，weekly，只做展示层）。

人工确认（内部编号 / 内部编号④）：
  · 行业集中度**只作健康度观察指标，永不做硬性限制门**（max_industry_pos 维持 1.0 不启用）；
  · 数据源走 **A 案**：同花顺为主源，东方财富做交叉校验；频率 **weekly 周更**；
  · 只做展示层。

本模块只负责「合同层」，不负责联网抓数：
  · 抓数由 ``fetch_ths()`` / ``fetch_em()`` 两个函数承担，**未配置就抛 IndustrySourceUnavailable**；
    绝不返回空 dict 冒充「今天没有行业数据」——那会让看板显示成「全行业都健康」。
  · 拿到两份快照后 ``cross_check``：一致率 < 95% 或覆盖 < 95% → 拒绝发布，写 BLOCKED。
  · ``weekly_due`` 判定是否该更新（同一天多次调用不重复抓）。

产物：``d/out/industry_map.json``
  ``{"status":"OK"|"BLOCKED_NO_FETCH"|"BLOCKED_MISMATCH", "asof":..., "source":...,
     "coverage":..., "agreement":..., "map":{code:industry}, "why":...}``

自测：``python scripts/test_industry_source.py``（7 组控制组，含「无源必须 BLOCKED 不许成功」）。
"""
from __future__ import annotations

import json
from datetime import date, datetime
from pathlib import Path

Q = Path(__file__).resolve().parents[1]
OUT = Q / "d" / "out" / "industry_map.json"
SNAPSHOT_DIR = Q / "d" / "data" / "industry"

MIN_COVERAGE = 0.95
MIN_AGREEMENT = 0.95
WEEKLY_DAYS = 7


class IndustrySourceUnavailable(RuntimeError):
    """抓数未配置 / 网络不可用。调用方必须如实标 BLOCKED，不许降级成空数据。"""


def fetch_ths(asof: date | None = None) -> dict:
    """同花顺主源。离线环境没有配置 ⇒ 抛错（不是返回 {}）。"""
    p = SNAPSHOT_DIR / f"ths_{asof or date.today():%Y%m%d}.json"
    if not p.is_file():
        raise IndustrySourceUnavailable(
            f"同花顺行业快照缺失：{p.name}；weekly 更新需联网抓取，当前离线 ⇒ BLOCKED")
    return json.loads(p.read_text(encoding="utf-8-sig"))


def fetch_em(asof: date | None = None) -> dict:
    """东方财富交叉源。缺配置同样抛错。"""
    p = SNAPSHOT_DIR / f"em_{asof or date.today():%Y%m%d}.json"
    if not p.is_file():
        raise IndustrySourceUnavailable(
            f"东财行业快照缺失：{p.name}；交叉校验不可用 ⇒ BLOCKED")
    return json.loads(p.read_text(encoding="utf-8-sig"))


def _validate(doc: dict, name: str) -> dict:
    """合同校验：必须 {asof, source, map:{code:industry}}，任一缺失即报错。"""
    if not isinstance(doc, dict):
        raise ValueError(f"{name} 不是对象")
    for k in ("asof", "source", "map"):
        if k not in doc:
            raise ValueError(f"{name} 缺字段 {k}")
    if not isinstance(doc["map"], dict) or not doc["map"]:
        raise ValueError(f"{name}.map 为空——空表不许当成功")
    bad = [c for c, v in doc["map"].items() if not isinstance(v, str) or not v.strip()]
    if bad:
        raise ValueError(f"{name}.map 有 {len(bad)} 条行业名为空：{bad[:3]}")
    return doc


def cross_check(primary: dict, secondary: dict) -> dict:
    """主源 vs 交叉源：覆盖率与一致率都要过线，否则不许发布。"""
    p = _validate(primary, "primary")["map"]
    s = _validate(secondary, "secondary")["map"]
    common = set(p) & set(s)
    if not common:
        return {"ok": False, "coverage": 0.0, "agreement": 0.0,
                "why": "两源标的无交集（代码口径可能不同）"}
    agree = sum(1 for c in common if p[c].strip() == s[c].strip())
    coverage = len(common) / max(len(p), len(s), 1)
    agreement = agree / len(common)
    ok = coverage >= MIN_COVERAGE and agreement >= MIN_AGREEMENT
    return {"ok": ok, "coverage": round(coverage, 4), "agreement": round(agreement, 4),
            "n": len(common), "why": "" if ok else
            f"覆盖率 {coverage:.1%} / 一致率 {agreement:.1%}，门槛 {MIN_COVERAGE:.0%}/{MIN_AGREEMENT:.0%}"}


def weekly_due(last_asof: str | None, today: date | None = None) -> bool:
    """周更判定：距上次快照 ≥7 天，或从未更新过。"""
    if not last_asof:
        return True
    try:
        d0 = datetime.strptime(last_asof[:10], "%Y-%m-%d").date()
    except ValueError:
        raise ValueError(f"last_asof 不可解析：{last_asof!r}（不许当『刚更新过』跳过）")
    return ((today or date.today()) - d0).days >= WEEKLY_DAYS


def build(asof: date | None = None, write: bool = True) -> dict:
    """组装展示层产物。任一环节不可用 → status=BLOCKED_*，且 map 为空、why 写明缺什么。"""
    asof = asof or date.today()
    out = {"schema": "industry_map/v1", "asof": asof.isoformat(),
           "source": "同花顺(主) + 东方财富(交叉)", "frequency": "weekly",
           "usage": "仅展示层：持仓健康度参考，永不作硬限制门（内部编号）",
           "status": "OK", "map": {}, "why": ""}
    try:
        ths, em = fetch_ths(asof), fetch_em(asof)
    except IndustrySourceUnavailable as exc:
        out.update(status="BLOCKED_NO_FETCH", why=str(exc))
    else:
        chk = cross_check(ths, em)
        out.update(coverage=chk["coverage"], agreement=chk["agreement"])
        if chk["ok"]:
            out["map"] = ths["map"]
        else:
            out.update(status="BLOCKED_MISMATCH", why=chk["why"])
    if write:
        OUT.parent.mkdir(parents=True, exist_ok=True)
        OUT.write_text(json.dumps(out, ensure_ascii=False, indent=1), encoding="utf-8")
    return out


if __name__ == "__main__":
    r = build()
    print(f"[{r['status']}] asof={r['asof']} 标的={len(r['map'])} {r['why']}")
    raise SystemExit(0 if r["status"] == "OK" else 1)
