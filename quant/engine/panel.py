"""P-A · 面板构建：长表 → 宽表 + 乘法复权。

复权公式（**2026-11-18 稽核修订：基期固定为上市首日，不再除以末日期因子**）：
    f = adj_factor.ffill().fillna(1.0)     # 后复权累积因子，基期=上市日
    price_adj = price * f                  # 后复权价，历史值恒定

修订依据（实测，非推断）：
  archive 里 1640 只 ETF 的 adj_factor **首日 100% 等于 1.0、100% 单调不减**，
  即它本身就是「以上市日为基准的后复权累积量」，历史值不随新分红改变。

  原公式 `price * f / f.iloc[-1]` 把后复权又转成了前复权：分母 f.iloc[-1] 是
  **面板最后一天**的因子，一旦有新分红，分母上移 → 整条历史价格被重新缩放 →
  同一段数据今天跑和明天跑，ts_delta / ts_std 类因子值会变。回测结论不可复现，
  这是量化的大忌。基期改成「上市日（f≡1.0）」后，f 本身即最终因子，无需再除。

  原始不复权价另存 `Panel.raw`（不进 data、不进 DSL 白名单），供回测撮合层
  计算滑点/资金用——这是「因子层用后复权、撮合层用原始价」的架构要求。

两类缺失必须区分（P-A 卡 §三 P-A.4）：
  ① 整列 null（新 ETF / 债券 ETF）→ fillna(1.0) 后全 1，不缩放；*
    不做这一步会得整只 NaN → 被静默剔除 → 池子莫名变小且无报错
  ② 中间断若干日 → 必须 ffill（复权因子是累积量，直接 fillna(1.0)
     会在随机日期造出一次假跳变，等同除权日 ±100% 假信号）

复权只作用于价格类列；volume / amount / turn / pct_chg 不复权。
adj_factor 本身在复权后从可引用列中移除（dsl 白名单不含它）。
"""
from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
DATA = ROOT / "data"

PRICE_COLS = ("open", "high", "low", "close", "preclose")
RAW_COLS = ("open", "high", "low", "close", "preclose", "volume", "amount", "turn", "pct_chg")
ALL_COLS = RAW_COLS + ("adj_factor",)

def _cutover_ts() -> pd.Timestamp:
    """测试集硬边界 = `data/_split.yaml` 的 cutover_date（唯一真源）。

    R47（2026-12-01）修复：原写死 `pd.Timestamp("2023-12-31")`，于是项目里
    存在**两个切分点真源** —— `d/data_root.cutover_date()` 是 2023-12-29（周五），
    这里写 2023-12-31（周日）。当前数据下两天都是周末、无交易日，**没造成实际泄漏**；
    但改 yaml 把切分点前移（例如 2023-12-15）时，engine 不会跟着动 → 静默泄漏。
    可调而无痕等于没有阈值，所以改为派生，不保留常量兜底。
    """
    from d import data_root

    return pd.Timestamp(data_root.cutover_date())


TRAIN_END = _cutover_ts()  # 测试集硬边界：切分点之后一行不读


@dataclass
class Panel:
    """宽表面板：data[列名] = DataFrame(index=日期, columns=代码)。

    data 放的是**后复权**价格（因子层用）；raw 放**原始不复权**价格（撮合层用）。
    raw 不进 data、不进 dsl 白名单，DSL 表达式无法引用到它。
    """

    dates: pd.DatetimeIndex
    codes: list[str]
    data: dict[str, pd.DataFrame]
    raw: dict[str, pd.DataFrame] | None = None

    # -------------------------------------------------- 构造
    @classmethod
    def from_long(cls, long: pd.DataFrame, apply_adj: bool = True) -> "Panel":
        """长表 (date, code, ...) → 宽表。按需乘法复权。"""
        long = long.copy()
        long["date"] = pd.to_datetime(long["date"])
        codes = sorted(long["code"].unique())
        dates = pd.DatetimeIndex(sorted(long["date"].unique()))
        wide = long.pivot(index="date", columns="code")
        data: dict[str, pd.DataFrame] = {}
        for col in ALL_COLS:
            if col in wide.columns.get_level_values(0):
                block = wide[col].reindex(index=dates, columns=codes)
            else:
                block = pd.DataFrame(np.nan, index=dates, columns=codes)
            data[col] = block.astype("float64")

        # 撮合层基座：复权前先留一份原始价（深拷贝，避免被后面的乘法原地污染）
        raw = {c: data[c].copy() for c in PRICE_COLS if c in data}
        if apply_adj:
            data = apply_adjust(data)
        data.pop("adj_factor", None)  # 复权后不可再引用
        return cls(dates=dates, codes=codes, data=data, raw=raw)

    @classmethod
    def from_wide(cls, data: dict[str, pd.DataFrame]) -> "Panel":
        """自检用：直接给宽表。不自动复权。"""
        ref = next(iter(data.values()))
        return cls(dates=pd.DatetimeIndex(ref.index), codes=list(ref.columns), data=dict(data))

    # -------------------------------------------------- 工具
    def __getitem__(self, name: str) -> pd.DataFrame:
        return self.data[name]

    def raw_price(self, name: str = "open") -> pd.DataFrame:
        """撮合层价格：优先原始不复权价，缺失时退回复权价（老调用方兼容）。"""
        if self.raw and name in self.raw:
            return self.raw[name]
        return self.data[name]

    def subset(self, start: pd.Timestamp | None = None, end: pd.Timestamp | None = None) -> "Panel":
        idx = pd.DatetimeIndex(self.dates)
        if start is not None:
            idx = idx[idx >= start]
        if end is not None:
            idx = idx[idx <= end]
        return Panel(dates=idx, codes=list(self.codes),
                     data={k: v.reindex(index=idx) for k, v in self.data.items()},
                     raw=None if self.raw is None else
                     {k: v.reindex(index=idx) for k, v in self.raw.items()})

    def slice_codes(self, codes: list[str]) -> "Panel":
        return Panel(dates=self.dates, codes=list(codes),
                     data={k: v.reindex(columns=codes) for k, v in self.data.items()},
                     raw=None if self.raw is None else
                     {k: v.reindex(columns=codes) for k, v in self.raw.items()})

    def coverage(self) -> pd.DataFrame:
        """每只票的非空 close 数量，用于检查「整列 NaN 被静默剔除」。"""
        c = self.data["close"]
        return pd.DataFrame({"non_null_close": c.notna().sum().values,
                             "first_date": [c[col].first_valid_index() for col in c.columns],
                             "last_date": [c[col].last_valid_index() for col in c.columns]},
                            index=c.columns)


def adjust_factor(adj: pd.DataFrame) -> pd.DataFrame:
    """乘法复权因子（后复权）：ffill 补中间断档 → fillna(1.0) 补整列 null。

    **基期 = 上市首日**：archive / 正式集的 adj_factor 实测首日 100% 等于 1.0、
    100% 单调不减，本身就是后复权累积因子。因此这里直接返回，**不除以 f.iloc[-1]**。
    除以末日期因子 = 把后复权转成前复权，而末日期因子会随新分红上移 →
    整条历史被重新缩放 → 历史因子不可复现。
    """
    return adj.ffill().fillna(1.0)


def apply_adjust(data: dict[str, pd.DataFrame]) -> dict[str, pd.DataFrame]:
    """对价格类列做强制的乘法复权，原地返回新 dict。"""
    adj = data.get("adj_factor")
    out = dict(data)
    if adj is None:
        return out
    f = adjust_factor(adj)
    for col in PRICE_COLS:
        if col in out:
            out[col] = out[col] * f
    return out


def load_panel(
    codes: list[str] | None = None,
    start: pd.Timestamp | str | None = None,
    end: pd.Timestamp | str = TRAIN_END,
    apply_adj: bool = True,
    data_dir: Path = DATA,
) -> Panel:
    """从磁盘加载面板。

    测试集隔离：filters 只放行 date <= end，2024+ 的行不进内存。
    """
    end_ts = pd.Timestamp(end)
    dly = pd.read_parquet(
        data_dir / "etf_daily.parquet",
        columns=["date", "code", *ALL_COLS],
        filters=[("date", "<=", end_ts.to_datetime64())],
    )
    dly["date"] = pd.to_datetime(dly["date"])
    if codes is not None:
        dly = dly[dly["code"].isin(set(codes))]
    if start is not None:
        dly = dly[dly["date"] >= pd.Timestamp(start)]
    panel = Panel.from_long(dly, apply_adj=apply_adj)
    return panel
