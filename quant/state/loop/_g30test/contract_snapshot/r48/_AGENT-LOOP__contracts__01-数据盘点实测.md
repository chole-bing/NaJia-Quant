# 数据盘点实测报告

> 实测时间：2026-11-15
> 数据源：`E:\量化\khQuant\数据`（主库 36G）、`E:\量化\khQuant\数据_1m备份_20261102`（备份 93G）、`E:\tongdaxinglianghuaban\vipdoc`（通达信）
> 方法：直接读 DuckDB 元数据与样本行，不做推断。所有数字均为实测。

---

## 1. 主库结构

`E:\量化\khQuant\数据\`

```
数据/
├─ metadata.db          DuckDB，2 张表：stock_list(7763 行)、sync_log(0 行)
├─ SH/  SZ/  BJ/        每票一个 DuckDB 文件
├─ config.json          data_root / dividend_type=none / batch_size=10000
└─ tencent_imports/     腾讯导入的中间 JSON + checkpoints
```

单票文件内有 4 张表：

| 表 | 行数（以 002812 为例） | 说明 |
|---|---|---|
| `kline_1d` | 2456 | 日线，字段最全 |
| `kline_5m` | 14802 | 5 分钟线 |
| `kline_1m` | **0**（主库）/ 80017（备份库） | 主库已被清空 |
| `stock_info` | 1 | 键值对 |

### 1.1 kline_1d 字段清单（37 列）

```
time  open  high  low  close  volume  amount
settelementPrice  openInterest  preClose  suspendFlag
open_front high_front low_front close_front
open_back  high_back  low_back  close_back
open_front_ratio high_front_ratio low_front_ratio close_front_ratio
open_back_ratio  high_back_ratio  low_back_ratio  close_back_ratio
turn  tradestatus  pctChg  peTTM  psTTM  pcfNcfTTM  pbMRQ  isST
dividend_type  update_time
```

字段名是 Baostock 风格，但**数据来源混合**（腾讯导入 + Baostock），导致部分列建了但没填。

---

## 2. 覆盖率实测

### 2.1 stock_list 品种构成

| market | 数量 |
|---|---|
| SH | 3628 |
| SZ | 4135 |
| **合计** | **7763** |

按代码前缀细分：

| 品种 | 数量 | 可用于因子研究 |
|---|---|---|
| SH 主板（600/601/603/605） | 1709 | 是 |
| SZ 主板（000/001/002/003） | 1503 | 是 |
| SZ 创业板（300/301） | 1408 | 是 |
| SH 科创板（688） | 616 | 是 |
| SH 基金/ETF（51/56/58） | 1109 | 是（ETF 轮动用） |
| 债券/其他（1xx/9xx） | 1419 | 否 |

**股票池有效规模：5236 只**。

### 2.2 周期覆盖

| 字段 | 数量 | 结论 |
|---|---|---|
| `has_1d` | 7762 / 7763 | 日线基本全覆盖 |
| `has_5m` | 7757 | 5 分钟全覆盖 |
| `has_1m` | 主库 **0**；备份库 **7757** | 1 分钟数据在主库被清空，备份里还在 |
| `has_tick` | 0 | 无 tick |

### 2.3 时间跨度（关键）

| 品种 | 实际区间 | 交易日/根数 |
|---|---|---|
| 002812 日线 | 2016-09-20 ~ 2026-11-04 | 2456 |
| 002812 5 分钟 | 2025-07-22 ~ 2026-10-30 | 14802 |
| 002812 1 分钟（备份） | 2025-05-16 ~ 2026-09-22 | 80017 |
| 000001（指数）日线 | 2016-09 ~ 2026-11 | 2431 |
| 600519 日线 | 2016-09 ~ 2026-11 | 2631 |

**日线起点统一是 2016-09-20**，不是 2015。所以训练集最早从 2017 年开始。

---

## 3. 字段可用性矩阵（决定哪些因子能做）

以 002812 的 2456 行日线为样本：

| 字段 | 非空行数 | 首次有值的日期 | 可用范围 | 影响的因子类型 |
|---|---|---|---|---|
| open/high/low/close | 2456 | 2016-09-20 | 全程 | 全部量价因子 |
| volume/amount | 2456 | 全程 | 全程 | 量能、流动性 |
| preClose | 2456 | 全程 | 全程 | 隔夜跳空 |
| `close_front` / `close_back` | 2456 | 全程 | 全程 | **复权因子可用** |
| `*_ratio`（8 列） | **0** | — | 不可用 | 复权比率需自己从前复权价反推 |
| `suspendFlag` | 2434 | 2016-09 | 全程（96 天非 0） | 停牌过滤 |
| `turn`（换手率） | **255** | 约 2025-11 | 仅近 1 年 | 换手率因子、流动性因子 |
| `tradestatus` | **243** | 约 2025-11 | 仅近 1 年 | 交易状态过滤 |
| `pctChg` | 243 | 约 2025-11 | 仅近 1 年 | 可自算，影响小 |
| `peTTM` / `psTTM` / `pbMRQ` / `pcfNcfTTM` | 243 | 约 2025-11 | 仅近 1 年 | 估值因子（首期不做） |
| `isST` | 243 | 约 2025-11 | 仅近 1 年 | ST 过滤（历史段无法过滤） |
| `dividend_type` | 2456 | 全程 | 值恒为 `none` | 无实际信息 |

### 3.1 复权有效性验证

抽样 3 只票，比较 `close` 与 `close_front`：

| 文件 | 总行 | 两者不同的行数 |
|---|---|---|
| SZ/002812 | 2456 | 2348 |
| SH/600519 | 2631 | 2543 |
| SZ/300750 | 2038 | 1981 |

**结论：前复权列真实有效**（95% 以上行与原始价不同）。虽然 `dividend_type` 写着 `none`、`ratio` 列全空，但 `close_front`/`close_back` 是实算出来的。因子研究直接取 `*_front` 即可。

⚠ 待确认：`*_front` 是"以最新日为基准的前复权"还是"以某固定日为基准"。若是前者，每次数据更新后历史值会变，**会导致回测不可复现**。这一条必须在 P0 阶段验证（取两次不同时间快照对比同一历史日期的 `close_front`）。

---

## 4. 退市股核查（关键缺口）

用 6 只已退市/已吸收合并的知名标的逐一查证：

| 代码 | 名称 | 退市情况 | khQuant stock_list | khQuant 文件 | 通达信 .day |
|---|---|---|---|---|---|
| 600001.SH | 邯郸钢铁 | 2010 吸收合并 | 不存在 | 无 | 无 |
| 600005.SH | 武钢股份 | 2016 吸收合并 | 不存在 | 无 | 无 |
| 600087.SH | 退市长油 | 2014 退市 | 不存在 | 无 | 无 |
| 000003.SZ | PT 金田 A | 2002 退市 | 不存在 | 无 | 无 |
| 000024.SZ | 招商地产 | 2015 吸收合并 | 不存在 | 无 | 无 |
| 002680.SZ | 长生生物 | 2019 退市 | 不存在 | 无 | 无 |

**结论：两个数据源都不含退市股。** khQuant 的 7763 只是"当前存续标的"快照，通达信 vipdoc 也只保留当前品种。

### 4.1 通达信 vipdoc 数量对账

| 目录 | .day 文件数 |
|---|---|
| sh/lday | 4842 |
| sz/lday | 4368 |
| bj/lday | 359 |
| **合计** | **9569** |

9569 > 7763，差额来自通达信覆盖的基金、债券、指数等品种，**不是退市股**（已逐一验证）。通达信 `vipdoc/cw`（财务）与 `minline`（分钟）均为空。

---

## 5. 由此确定的补数清单

按优先级排序。P0 阶段必须补齐前三项，否则回测不可用。

| 优先级 | 缺什么 | 影响 | 建议来源 | 工作量 |
|---|---|---|---|---|
| P0 | 前复权基准日一致性验证 | 不解决则回测不可复现 | 自身快照对比 | 0.5 天 |
| P0 | 日线宽表物化（7763 文件 → Parquet） | 横截面计算性能 | 自建 | 1 天 |
| P0 | 历史 ST 标记（2025-11 之前） | 无法剔除 ST，收益虚高 | akshare 股票曾用名 + 名称变更记录反推 | 1 天 |
| P1 | 退市股清单与历史行情 | 幸存者偏差（已决定接受，但需量化影响） | akshare `stock_info_sh_delist` 等接口 | 1 天（只建清单，不补行情） |
| P1 | 换手率 / 流通股本历史 | 换手类因子、成本估算 | akshare / 交易所公开数据 | 1–2 天 |
| P2 | 财务报表（公告日口径） | 基本面因子 | akshare `stock_financial_report_sina` + 公告日表 | 2–3 天 |
| P2 | 5 分钟线补到 3 年 | T+0 因子统计有效性 | 米筐 / 迅投 / 青衫等 | 付费，待评估 |
| P3 | 行业分类（历史版本） | 行业中性化 | 申万 / 中信历史分类 | 1 天 |

---

## 6. 复现脚本

以下脚本均为只读，可直接重跑验证本文档的每个数字。

### 6.1 检查主库元数据

```python
import duckdb
con = duckdb.connect(r"E:\量化\khQuant\数据\metadata.db", read_only=True)
print(con.execute("select market, count(*) from stock_list group by 1").fetchall())
for c in ["has_1d", "has_1m", "has_5m", "has_tick"]:
    print(c, con.execute(f"select count(*) from stock_list where {c}").fetchone())
```

### 6.2 检查单票覆盖与字段可用性

```python
import duckdb
con = duckdb.connect(r"E:\量化\khQuant\数据\SZ\002812.db", read_only=True)
for t in ["kline_1d", "kline_5m", "kline_1m"]:
    print(t, con.execute(f"select count(*), min(time), max(time) from {t}").fetchone())
print(con.execute("""
    select count(*),
           count(turn), count(isST), count(tradestatus), count(peTTM),
           count(suspendFlag), count(close_front_ratio)
    from kline_1d
""").fetchone())
```

### 6.3 验证复权是否生效

```python
import duckdb
for f in ["SZ/002812.db", "SH/600519.db", "SZ/300750.db"]:
    con = duckdb.connect(rf"E:\量化\khQuant\数据\{f}", read_only=True)
    r = con.execute("""
        select count(*) n,
               sum(case when abs(close - close_front) > 0.005 then 1 else 0 end) diff
        from kline_1d
    """).fetchone()
    print(f, "总行", r[0], "复权差异行", r[1])
```

### 6.4 查退市股是否存在

```python
import duckdb
con = duckdb.connect(r"E:\量化\khQuant\数据\metadata.db", read_only=True)
for c in ["600001.SH", "600005.SH", "600087.SH",
          "000003.SZ", "000024.SZ", "002680.SZ"]:
    r = con.execute("select stock_code from stock_list where stock_code = ?", [c]).fetchall()
    print(c, "存在" if r else "不存在")
```

---

## 7. 一句话总结

> 你的数据**够跑日频量价因子研究**（9 年、5236 只、复权有效），
> **不够跑 T+0 分钟因子研究**（16 个月），
> **不够做基本面因子**（无财务），
> **无法消除幸存者偏差**（无退市股）。
>
> 这三条不是"以后补"的问题，是"现在就限制结论强度"的问题。
