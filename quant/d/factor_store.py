"""复权因子独立表：把累积复权因子从行情表里剥离出来，做成可审计的独立产物。

## 为什么要独立

此前 `engine/panel.py` 的 `adjust_factor()` 是「从 archive 现读 adj_factor → ffill →
fillna(1.0 → 直接用」这样的**现算**逻辑。问题不在于算错（基期已固定为上市首日，
2026-11-19 实测 `sh510100` 除权漂移 4.48% → 0.000000%），而在于：

1. **不可审计**：想知道「2026-03-15 那只票的复权因子是多少、什么时候变成这样的」，
   只能重跑一遍 panel，且拿不到「这张因子表是哪天生成、覆盖哪些票」的凭据。
2. **不可比对**：两次回测结果不同时，无法判断差异来自因子变了还是策略变了
   —— 因为没有一张带 sha256 的因子快照可比。
3. **每次都全表扫**：archive 有 12 列 153 万行，只为拿 3 列（date/code/adj_factor）。

本模块产出 `data/adj_factor.parquet`，只含 3 列 + 元数据，回测直接从它加载。

## 口径（与 `engine/panel.py` 严格一致，改一边必须改另一边）

archive 里的 `adj_factor` **本身就是「以上市首日为基期的后复权累积因子」**
（实测 1640 只全部：首日 = 1.0、单调不减）。所以：

- **不需要**除以 `f.iloc[-1]` —— 那是把后复权又转成前复权，历史不可复现。
- 中间断档 `ffill` 补齐；整列为 null 的票 `fillna(1.0)`。

## 用法

```python
from d import factor_store
tb = factor_store.load()                 # 读已落盘（无则 build）
f = tb.get("sh510300")                   # Series，index=date
factor_store.build()                     # 重建
factor_store.selftest()                  # 自检（含单调性/首日=1/无缺失）
```

## 自检红线（任一不满足即 FAIL，不放宽）

1. 每只票首日因子 = 1.0（容差 1e-9）
2. 每只票因子单调不减
3. 无 NaN、无 0 或负值
4. `load()` 与 `panel.adjust_factor()` 对同一只票的结果**逐点一致**（这是防口径分裂的硬闸门）
"""

from __future__ import annotations

import hashlib
import json
import os
from dataclasses import dataclass
from datetime import datetime
from pathlib import Path
from typing import Dict, List, Optional, Tuple

import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
STORE_PATH = ROOT / "data" / "adj_factor.parquet"
META_PATH = ROOT / "data" / "adj_factor.meta.json"
ARCHIVE_PATH = ROOT / "data" / "etf_daily_full_archive.parquet"

#: 首日因子判定容差。1e-9 是浮点累积误差量级，再放宽就没有约束力了。
TOL_BASE = 1e-9


@dataclass
class FactorTable:
    """因子表的只读视图：`wide` 是 date × code 的宽表。"""

    wide: pd.DataFrame
    meta: Dict[str, object]

    def get(self, code: str) -> pd.Series:
        """取单只票的因子序列（已 dropna）。"""
        if code not in self.wide.columns:
            raise KeyError(f"{code} 不在因子表内（共 {self.wide.shape[1]} 只）")
        return self.wide[code].dropna()

    def codes(self) -> List[str]:
        return list(self.wide.columns)

    def factor(self, date, code: str) -> Optional[float]:
        """单点查询。date 不在表内或该票当天无值时返回 None（不抛）。"""
        try:
            s = self.wide[code]
        except KeyError:
            return None
        idx = pd.to_datetime(date, errors="coerce")
        if pd.isna(idx) or idx not in s.index:
            return None
        v = s.loc[idx]
        return None if pd.isna(v) else float(v)

    def __len__(self) -> int:
        return self.wide.shape[1]


def _atomic_write(df: pd.DataFrame, meta: Dict[str, object]) -> None:
    STORE_PATH.parent.mkdir(parents=True, exist_ok=True)
    tmp = STORE_PATH.with_suffix(".parquet.tmp")
    df.to_parquet(tmp, index=True)
    os.replace(tmp, STORE_PATH)
    meta["sha256"] = hashlib.sha256(STORE_PATH.read_bytes()).hexdigest()
    meta["rows"] = int(df.shape[0])
    meta["codes"] = int(df.shape[1])
    tmp_meta = META_PATH.with_suffix(".json.tmp")
    tmp_meta.write_text(json.dumps(meta, ensure_ascii=False, indent=2), encoding="utf-8")
    os.replace(tmp_meta, META_PATH)


def build(save: bool = True, archive: Optional[Path] = None) -> Tuple[FactorTable, Dict[str, object]]:
    """从 archive 重建因子表。返回 (表, 报告)。"""
    src = archive or ARCHIVE_PATH
    if not src.exists():
        raise FileNotFoundError(f"archive 不存在：{src}")

    raw = pd.read_parquet(src, columns=["date", "code", "adj_factor"])
    raw["date"] = pd.to_datetime(raw["date"], errors="coerce")
    raw = raw.dropna(subset=["date", "code"])
    raw["adj_factor"] = pd.to_numeric(raw["adj_factor"], errors="coerce")

    # 长 → 宽。重复 (date, code) 取最后一条（archive 若追加过同日数据，以最新为准）
    wide = raw.pivot_table(index="date", columns="code", values="adj_factor", aggfunc="last")
    wide = wide.sort_index()

    # 口径：ffill 补中间断档 → fillna(1.0) 补整列 null。**不除以末值**。
    wide = wide.ffill().fillna(1.0)

    report: Dict[str, object] = {
        "generated_at": datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
        "source": str(src.relative_to(ROOT)) if src.is_relative_to(ROOT) else str(src),
        "base_rule": "以上市首日为基期的后复权累积因子（不除以末值）",
        "date_range": [wide.index.min().strftime("%Y-%m-%d"), wide.index.max().strftime("%Y-%m-%d")],
        "fill_rule": "ffill（断档）→ fillna(1.0)（整列 null）",
        "anomalies": [],
    }

    # 构建期就把三件异常查出来记进 meta，别等到 selftest 才发现
    nonmono = []
    bad_base = []
    for code in wide.columns:
        s = wide[code]
        if (s.diff().dropna() < -1e-12).any():
            nonmono.append(code)
        if abs(float(s.iloc[0]) - 1.0) > TOL_BASE:
            bad_base.append((code, float(s.iloc[0])))
    if nonmono:
        report["anomalies"].append({"kind": "non_monotonic", "n": len(nonmono), "sample": nonmono[:10]})
    if bad_base:
        report["anomalies"].append({"kind": "base_not_one", "n": len(bad_base),
                                    "sample": [f"{c}={v}" for c, v in bad_base[:10]]})

    if save:
        _atomic_write(wide, report)

    return FactorTable(wide=wide, meta=report), report


_CACHE: Dict[str, object] = {}


def load(rebuild: bool = False) -> FactorTable:
    if not rebuild and "tb" in _CACHE and STORE_PATH.exists():
        cached = _CACHE["tb"]
        assert isinstance(cached, FactorTable)
        return cached
    if not STORE_PATH.exists() or rebuild:
        tb, _ = build()
        _CACHE["tb"] = tb
        return tb
    wide = pd.read_parquet(STORE_PATH)
    meta: Dict[str, object] = {}
    if META_PATH.exists():
        try:
            meta = json.loads(META_PATH.read_text(encoding="utf-8"))
        except Exception:
            meta = {}
    tb = FactorTable(wide=wide, meta=meta)
    _CACHE["tb"] = tb
    return tb


def selftest(verbose: bool = True, check_panel: bool = True) -> Tuple[int, int]:
    """自检。第 4 项（与 panel 逐点一致）是防口径分裂的硬闸门。"""
    passed = failed = 0

    def chk(name: str, cond: bool, detail: str = "") -> None:
        nonlocal passed, failed
        if cond:
            passed += 1
            if verbose:
                print(f"  PASS {name}" + (f"  [{detail}]" if detail else ""))
        else:
            failed += 1
            if verbose:
                print(f"  FAIL {name}" + (f"  [{detail}]" if detail else ""))

    if not STORE_PATH.exists():
        if verbose:
            print(f"  SKIP 因子表不存在（{STORE_PATH.relative_to(ROOT)}），先跑 build()")
        return 0, 0

    tb = load()
    w = tb.wide
    chk("表非空", w.shape[0] > 0 and w.shape[1] > 0, f"{w.shape[0]} 日 × {w.shape[1]} 只")
    chk("索引是日期且严格递增", isinstance(w.index, pd.DatetimeIndex) and w.index.is_monotonic_increasing)
    chk("无 NaN", not w.isna().any().any(), f"NaN 数 {int(w.isna().sum().sum())}")
    chk("无 0 或负值", (w > 0).all().all(), f"非正数 {int((w <= 0).sum().sum())}")

    # 1. 首日 = 1.0
    bases = w.iloc[0]
    bad = bases[(bases - 1.0).abs() > TOL_BASE]
    chk("每只首日因子 = 1.0", len(bad) == 0,
        f"越界 {len(bad)} 只" + (f"，样本 {list(bad.index[:3])}" if len(bad) else ""))

    # 2. 单调不减
    diffs = w.diff().iloc[1:]
    viol = (diffs < -1e-12).any()
    n_viol = int((diffs < -1e-12).sum().sum())
    chk("每只单调不减", not viol.any(), f"下降点数 {n_viol}")

    # 3. 覆盖范围与 meta 一致
    if tb.meta.get("date_range"):
        a, b = tb.meta["date_range"]
        chk("覆盖范围与 meta 一致",
            w.index.min().strftime("%Y-%m-%d") == a and w.index.max().strftime("%Y-%m-%d") == b,
            f"{w.index.min().date()} → {w.index.max().date()}")

    # 4. 与 panel.adjust_factor 逐点一致（防口径分裂）
    #
    # 关键：不是「把本表的输出再喂给 panel」（那恒等，测不出东西），
    # 而是**从原始 archive 长表独立复算一遍 panel 路径**，再与本表比对。
    # 这样如果哪天有人给 panel 加回 `/ f.iloc[-1]`，这里会立刻炸。
    if check_panel:
        try:
            from engine.panel import adjust_factor as panel_adj  # type: ignore

            sample_codes = list(w.columns)[:5]
            raw = pd.read_parquet(ARCHIVE_PATH, columns=["date", "code", "adj_factor"])
            raw = raw[raw["code"].isin(sample_codes)].copy()
            raw["date"] = pd.to_datetime(raw["date"], errors="coerce")
            wide_raw = (raw.pivot_table(index="date", columns="code", values="adj_factor", aggfunc="last")
                        .sort_index())
            panel_out = panel_adj(wide_raw)

            mismatch: List[str] = []
            for code in sample_codes:
                if code not in panel_out.columns:
                    continue
                a = panel_out[code].dropna()
                b = w[code].dropna()
                common = a.index.intersection(b.index)
                if len(common) == 0:
                    mismatch.append(f"{code}:无公共索引")
                    continue
                if not a.loc[common].round(12).equals(b.loc[common].round(12)):
                    mismatch.append(code)
            chk("与 panel 独立复算逐点一致", not mismatch,
                f"从 archive 抽 {len(sample_codes)} 只比对" if not mismatch
                else f"不一致：{mismatch[:3]}")
        except Exception as exc:
            chk("与 panel 独立复算逐点一致", False, f"无法调用 panel：{type(exc).__name__}: {exc}")

    # 5. 单点查询
    if w.shape[1]:
        c0 = w.columns[0]
        d0 = w.index[-1]
        chk("factor() 单点查询", tb.factor(d0, c0) is not None, f"{c0} @ {d0.date()}")
        chk("factor() 未知代码返回 None", tb.factor(d0, "__NOT_A_CODE__") is None)
        chk("get() 未知代码抛 KeyError",
            _raises_keyerror(lambda: tb.get("__NOT_A_CODE__")))

    return passed, failed


def _raises_keyerror(fn) -> bool:
    try:
        fn()
        return False
    except KeyError:
        return True
    except Exception:
        return False


if __name__ == "__main__":
    import argparse

    ap = argparse.ArgumentParser(description="复权因子独立表")
    ap.add_argument("--build", action="store_true", help="从 archive 重建并落盘")
    ap.add_argument("--selftest", action="store_true", help="自检")
    ap.add_argument("--info", action="store_true", help="概况")
    args = ap.parse_args()

    if args.build:
        tb, rep = build()
        print(f"已落盘 {STORE_PATH.relative_to(ROOT)}：{tb.wide.shape[0]} 日 × {tb.wide.shape[1]} 只")
        print(f"  范围：{rep['date_range'][0]} → {rep['date_range'][1]}")
        print(f"  口径：{rep['base_rule']}")
        print(f"  sha256：{rep.get('sha256', '')[:16]}…")
        if rep["anomalies"]:
            for a in rep["anomalies"]:
                print(f"  ⚠ {a['kind']}：{a['n']} 只  样本={a['sample']}")
        else:
            print("  ✓ 无异常（首日全 1.0 / 全单调不减）")
    if args.selftest:
        print("== factor_store 自检 ==")
        p, f = selftest()
        print(f"== {p} PASS / {f} FAIL ==")
        raise SystemExit(0 if f == 0 else 1)
    if args.info:
        tb = load()
        print(f"因子表 {tb.wide.shape[0]} 日 × {tb.wide.shape[1]} 只")
        print(f"范围 {tb.wide.index.min().date()} → {tb.wide.index.max().date()}")
        print(f"meta：{json.dumps({k: v for k, v in tb.meta.items() if k != 'anomalies'}, ensure_ascii=False)}")
