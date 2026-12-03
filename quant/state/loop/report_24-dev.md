# 第 24 轮 · 开发子 Agent A（账本/契约域）日报

只做 4 条：R24-07 / R24-08 / R24-10 / R24-02。另一个子 Agent 并行改 `accept/**`、`b/**`、`d/gate/**`，我一处没碰。

## 一、逐条结论

**R24-07（blocker，M5 前置）→ closed**
`order_id_source` 真进 `trades` 表了：`SCHEMA`（新库）、`TRADE_COLS`（写入）、`ensure_trades_schema`（老库 ALTER，幂等）三处同步。历史 235 行标 `backfill_unavailable`（加列前确实无来源，不编 `contract`，也不留 NULL）。
三组控制实跑：正 → paper 全带 order_id 5/5 放行、落库 `contract` 5 行；负 → csv_export 缺 order_id 不抛、落库 `unavailable` 4 行、`guard_new_trades.json` warnings=4；硬失败 → paper 缺 order_id 抛 `TraceContractError`，行数 244→244。原 dryrun 控制组仍 15/15 `ok=true`，guard 自检四条不变。
真库改前已备份 `E:/_NAJIA_ARCHIVE/e_before_R24-07_20261126_085813.db`，**没跑日更**。

**R24-08（D→E 断链）→ closed**
清算表 9 列无 `trade_date`，以前整份拒收。现按文件名取日期（→2026-11-26），每行带 `date_source`（column/filename）并进 trace；既无列又无文件名日期就抛，**不猜日期**。`e.selftest` 11/11（原 10/11）。D 侧补列做不到：`d/**` 不在可写域。

**R24-10（kh 窗口吃测试段）→ closed**
9 份 `kh_plan.json` 的 `end_time` 20241231→20231229（再跑改动 0 份），旧值/新值/出处写进 `window_clamped`。源头 `from_slots` 按 `data/_split.yaml` 截断，`c/build` 出包前与 `run_kh_c` 起跑前都过 `validate_window`。负向实测：改回 20241231 → `KhWindowError` 且 kh 未启动。C2：越界 0 处（扫 59 文件）。

**R24-02（G8 覆盖）→ partial 80%**
- 分母已闭：stat `63/63` → `65/65`（旧文件是上版脚本产物，重跑生成器即对齐，判据没动）。
- G8 段已写进 `state/gate_report.json`：98 trial × 8 门 = 784 行、8×8 秩相关、每个 null 格写明原因。
- 卡两条事实：① 仓库最多 98 个 trial（`runs/RUN-001/ic` 98 个 parquet），issue 的 106 找不到产出方；② G8 的 98 条 value 全 0.0、reason 全「无已有因子可比对」→ 零方差，秩相关算不出。
- 补到 106 还是判 G8 RETIRED 属路线取舍，已拆 DR24-A02，未自拍。

## 二、关键数字

| 项 | 数 |
|---|---|
| trades | 20→21 列；235 行不变，NULL=0 |
| 三组控制 | 正 5/5、负 4/4（warnings=4）、硬失败 2/2 抛错且 0 行入库 |
| e.selftest | 11/11（原 10/11） |
| kh_plan 越界 | 9 → 0；C2 PASS |
| 参数表分母 | 63 → 65 |
| g8 段 | 784 行；`no_baseline_released=98` |

## 三、谁裁的

- R24-07 选主表加列：task card 已裁 A，不是我自决。
- R24-08 选 E 侧、R24-10 选 c 侧：另一侧（`d/**`、`b/**`）不可写，唯一路径，非岔路口。
- R24-02 现场重算为 task card 要求；106 vs 98 是新缺口，已上交。

## 四、改动文件

改：`e/store.py`、`e/order_contract.py`(注释)、`e/ingest/paper.py`、`e/selftest.py`、`c/kh_plan.py`、`c/build.py`、`c/w4/run_kh_c.py`、`scripts/dryrun_guard_new_trades.py`、`c/packages/P20261126-C-000{1..9}/kh_plan.json`、`state/params_six_fields.json|.md`、`state/gate_report.json`
新增：`scripts/verify_R24-07_order_id_source.py`、`scripts/fix_kh_plan_window.py`、`scripts/append_g8_coverage.py`
归档：`E:/_NAJIA_ARCHIVE/e_before_R24-07_20261126_085813.db`、`src_before_R24_20261126_085813.tgz`
日志：`logs/loop/R24-07|08|10|02.log`、`DR24-A02.log`

## 五、遗留

1. 6 个包 `c.build --check` FAIL 1 项＝C13（assumed 未核对），与四处改动无关（C2/C12 PASS），属别人域。
2. G8 零方差＝因子去重本季没拦过任何东西，与 R24-09 同一种病。
3. 没跑日更、没碰券商接口、没改阈值与断言。
