# 数据初始化说明

## 这份文档解决什么问题

代码可以从 GitHub 下载，但**行情数据不在仓库里**。原因是数据体积大（训练段日线 71 万行、全量归档 44 MB），且会随着交易日不断更新——放进版本库既臃肿又会立刻过期。

所以本仓库采用"代码进仓库、数据本地生成"的方式。本文说明两条路：
1. **快速体验**：用仓库自带的最小样本，几分钟跑通一个最小闭环；
2. **完整运行**：从外部数据源采集全量数据，复原项目完整能力。

## 前置条件

- Python 3.10+（推荐 3.11）
- Windows / Linux / macOS 均可
- 完整运行需要联网访问行情数据源

安装依赖：

```bash
python -m venv .venv
# Windows
.venv\Scripts\activate
# Linux / macOS
source .venv/bin/activate

pip install -r requirements.txt
```

> 若 `requirements.txt` 中的某个包在你的平台上编译失败，先确认 Python 版本为 3.11，再按报错包名单独安装。

**一个容易踩的坑：`khQuantImport` 不在依赖清单里。** 项目生成的策略文件（如 `b/packages/*/04_strategy.py`）里有一行 `from khQuantImport import *`，这是**券商/通达信 kh 平台侧**的运行依赖——策略被提交到该平台时由平台提供，本地回测和自检不需要它。因此本地 `pip install -r requirements.txt` 不会装它，也不该尝试从 PyPI 安装。如果你的目标是"在本地复现策略信号"，用项目自带的回测入口（`engine/`），不要直接执行 `04_strategy.py`。

## 路线 A：最小样本快速体验（不需要外部数据源）

仓库自带 `quant/data_sample/` 目录：

| 文件 | 内容 | 行数 |
|---|---|---|
| `sh510300.csv` | 沪深300ETF 日线 | 60 |
| `sh512880.csv` | 证券ETF 日线 | 60 |
| `sz159915.csv` | 创业板ETF 日线 | 60 |
| `etf_list_sample.csv` | 这 3 只 ETF 的清单 | 3 |
| `trade_cal_sample.csv` | 同区间交易日历 | 60 |

样本区间为 2023-10-09 至 2023-12-29，共 180 行日线。字段与正式数据一致：`date, code, open, high, low, close, preclose, volume, amount, turn, pct_chg, adj_factor`。

**术语说明**：`adj_factor`（复权因子）是把历史价格折算成可比口径的乘数。分红送股后价格会跳变，乘上复权因子才能把前后价格放在同一把尺子上比较。样本中该列来自真实数据，可直接用于计算。

把样本放到程序预期的路径：

```bash
# Windows
mkdir quant\data
copy quant\data_sample\*.csv quant\data\

# Linux / macOS
mkdir -p quant/data
cp quant/data_sample/*.csv quant/data/
```

然后运行静态自检（不需要行情数据，纯代码逻辑）：

```bash
cd quant
python -m e.selftest
```

**预期结果要照实说**：在纯净的公开版环境（只有自带样本、无真实行情源与 orders 文件）实测为 **6/11 PASS，退出码 1**。失败的 5 项均为"需要真实输入"的自证（真实 orders 列名映射、真实行情源语义校验等），属预期，不代表代码逻辑有错。只有在按路线 B 配齐完整本地数据后，同一命令才会是 `11/11 PASS`。

> 注意：最小样本**只够演示数据格式和跑静态自检**，不足以跑完整回测或生成实盘信号。完整回测需要全量历史数据。

## 路线 B：完整数据（需要联网）

### B1. 数据从哪来

项目的数据层（`quant/d/`）从 36 个外部数据源采集 ETF 行情、指数成分、复权因子和交易日历，落到 `quant/data/` 下的 parquet 文件：

| 文件 | 内容 | 说明 |
|---|---|---|
| `etf_list.parquet` | ETF 清单 | 代码、名称、上市日、类别、交易所等 |
| `etf_daily.parquet` | 训练段日线 | 71 万行，供策略研究与回测 |
| `etf_daily_full_archive.parquet` | 全量归档 | 44 MB，完整历史 |
| `adj_factor.parquet` | 复权因子 | 按标的代码分列，3608 行 |
| `trade_cal.parquet` | 交易日历 | 3627 行，含是否交易日标记 |
| `index_map.parquet` | 指数映射 | 1640 行，ETF 对应的指数 |

### B2. 采集入口

主入口是 `quant/d/pipeline.py`，它提供命令行参数：

```bash
cd quant
python -m d.pipeline --help     # 查看所有参数
```

资金流向采集另有独立入口 `quant/d/collect/flow.py`。具体参数以 `--help` 输出为准——数据源和调度参数会随市场变化调整，写死在文档里反而容易误导。

### B3. 数据口径的两个坑（必读）

**坑一：复权口径必须一致。** 本项目 kh 数据源的基准是 `dividend_type: "front"`（前复权）。验证价格时，必须用同一复权口径的价格去比。曾经出现过拿"不复权"的区间去核验"前复权"的成交价，三笔全部落空，看起来像数据造假，实际是尺子拿错了。**规则：验证口径必须与被验证数据的复权口径一致。**

**坑二：不同数据源的基准日不同。** 比较两组数据前，先统一基准日，否则必然出现假差异。

### B4. 数据产物做哪些校验

```bash
cd quant
python scripts/run_probes.py --no-write   # 48 项自动化核验
```

当前状态：`run_probes.py` 为 **44 通过 / 4 未通过，整体退出码 1**。这不是命令写错，是项目当前真实状态——4 项未通过涉及核验结论与报告不同步、最新交易日因子缺行、待办卡片与实测集合不同步、成交记录存在负持仓和缺失编号。详见 README 的"已知问题"章节。

> 原项目还有一个 `preflight.py`（开机自检"调度器是否站在正确目录"），它依赖内部调度账本，属于内部运维工具，**不在公开发布范围内**，因此本文不列出该命令。

## 最小闭环验证清单

按顺序执行，全部通过才算环境就绪：

| 步骤 | 命令 | 预期 |
|---|---|---|
| 1 | `python -m e.selftest` | 纯净环境 6/11 PASS（退出码 1，5 项需真实数据源，属预期）；配齐数据后 11/11 |
| 2 | `python scripts/check_css_vars.py` | 退出码 0（无幽灵 CSS 变量） |
| 3 | `python scripts/check_help_svg.py` | 退出码 0（图示几何校验） |
| 4 | `python scripts/run_probes.py --no-write` | 当前为 44/48，退出码 1（已知问题，非环境错误） |

第 4 步退出码 1 是**已知状态**，不要为了让绿灯去改判据或改历史记录。项目约定：红灯要原样带回，不允许"改报告消红"。

## 数据不进仓库带来的后果

- clone 后直接跑回测会因缺数据报错，这是**预期行为**，不是 bug。按本文路线 A 或 B 初始化后再跑。
- 数据文件由脚本再生，因此仓库里的代码与数据版本可能不同步。核对时以 parquet 文件的实际内容为准，不要以本文的数字为准。
- 若你只需要验证代码逻辑（不需要真实行情），路线 A 的最小样本足够。
