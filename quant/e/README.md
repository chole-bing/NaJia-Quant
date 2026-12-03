# E 屏 · 绩效复盘与自动干预（quant/e/）

> 把成交记录变成「策略还行不行」的判断，并**建议**回喂给 D。不改策略逻辑、不下单。
> 卡：`交付包/W6-复盘/02-P-E-绩效复盘.md`；宪法：`交付包/W1-数据/01-P0-公共宪法.md`。

## 一键用法（在 `quant\` 下）

```powershell
# 每日主流程（自动发现 d/out/orders_*.csv；没有就用夹具自测）
python -m e.run_daily --date 2026-11-16 --account sim

# 明确用夹具 / 明确用 D 的真实产物
python -m e.run_daily --date 2026-11-16 --account sim --source fixtures
python -m e.run_daily --date 2024-01-02 --account sim --source d_out

# 四档 verdict 演示（注入 4 个构造策略，产物里会标 constructed_demo）
python -m e.run_daily --date 2026-11-16 --account sim --demo-verdicts

# 全局人工锁（只冻结自动调参，不影响信号与交易）
python -m e.run_daily --lock on  --reason "人工冻结" --operator 用户
python -m e.run_daily --lock status

# 自检（P-E §九 七条 + 真实输入，退出码 0 才算过）
python -m e.selftest
```

## 产物

| 文件 | 谁读 | 说明 |
|---|---|---|
| `e/out/health_report.json` | **D** | 字段严格按 P-E §3.1（`validate_report()` 写盘前拦截任何改名/缺字段） |
| `e/out/health_report_{account}.json` | 人 / 看板 | 每个账户一份，sim 与 live 绝不混算 |
| `e/out/health_report.meta.json` | 人 | 来源、口径、阈值、D 侧读取注意事项（非 D 依赖） |
| `e/out/daily_review.md` | 人 | 固定五节；第 2 节解释「今天为什么买 / 为什么不买」 |
| `e/out/interventions.json` | 人 / 界面 | 待审批清单 + 被护栏拦下的原因 |
| `e/e.db` | — | sqlite：trades / interventions / cooldowns / strategy_state / snapshot_index / audit_log |
| `e/snapshots/*.json` | — | 每次 apply 前的全量配置快照，回滚用（目录在首次 apply 时创建） |

## 硬规则落在哪（违反即返工）

| 规则 | 代码位置 |
|---|---|
| OCR / manual_external **永不驱动干预** | `intervene/queue.py::enqueue` 第一道判断抛 `PermissionError`；`ingest/ocr.py::to_intervention` 再拦一层 |
| `source_channel` 必须一路带到指令表，缺失即报错 | `ingest/dedup.py::_validate`、`queue.enqueue` |
| sim / live 绝不混算 | `metrics/perf.py::_guard` + `store._query`（无 `account` 条件的 SQL 直接拒） |
| 冷启动（<20 交易日）强制 warmup、权重 1.0 | `metrics/health.py::classify` 最先判定，`rolling_ir_*` 写 `null` |
| 降权必须写 reasons | `health.entry` + `health.validate_report` + `queue.enqueue` 三重拦截 |
| broken 只能人工恢复 | `store.mark_broken` / `resume_strategy`（无 `operator` 直接拒） |
| 全局锁只冻结自动调参 | `queue.assert_unlocked`（`apply` 与 `enqueue` 都过这道），`run_daily` 的 health_report 不受影响 |
| 没有快照不许 apply、未验证不算 applied | `intervene/apply.py`（`take_snapshot` → 读回比对 → applied → verified） |
| `t_low ×100` 只允许出现在 `ui/presenter.py` | 本模块内部只用 0–1；E 不写 ×100 |

## 数据来源与降级（不编数据）

| 数据 | 来源 | 缺了怎么办 |
|---|---|---|
| 成交（驱动） | D 的 `d/out/orders_*.csv` → 次日开盘 + 1 tick 模拟 | 没 orders → 用 `ingest/_fixtures/`，并在 review 里注明 |
| 成交价 | `orders.next_open` → TDX 本地盘后包 → `data/etf_daily.parquet` | 都没有 → **不成交**并写 skip 原因（不编价格） |
| 券商成交 | `--csv` 传入（PTrade / 券商导出） | 没传 → csv 通道为空（paper 仍连续，不许断） |
| 截图 | `--ocr`（图片需 tesseract；本机走 `.ocr.txt` 旁路） | 无 OCR 引擎 → 明确 `RuntimeError`，不静默丢数据 |
| F 层 / 宽度 / 突变 | D 的 `f_daily.parquet` / `breadth_daily.parquet` / `alerts_*.json` | 缺失 → 第 3 节标「不可用」，不补 0 |

> ⚠ TDX `.day` 价格单位不统一（2026-11-17 实测）：ETF/LOF 是 0.001 元（raw/1000），
> 指数与个股是 0.01 元（raw/100）。按 /100 解析会把 ETF 价格放大 10 倍。

## 已知缺口

- `d/out/orders_*.csv` 目前只有 2023-12-29 一份，且**没有 `side` / `strategy_id` / `s0` / `s_final`** 列：
  E 按 `buy` 推断并在 `order_trace.side_inferred` 标记，第 2 节降级为 F 层摘要（自检
  `D 真实 orders 列名映射` 已覆盖 437 行 / place 5 / skip 432）。D 补列即自动恢复。
- 本机没有 OCR 引擎（pytesseract / tesseract 未安装），`ocr.py` 只能吃 OCR 旁路文本。
- 每周强制对账（T-17）已实现（`perf.reconcile_rate` + `reconcile_lock` + §5 展示 + 自检），
  但**默认关闭**（`RECONCILE_ENABLED=False`）：现有的 csv 通道只有夹具/零星导入，
  打开会天天触发「对账不通过」。接入稳定交割单后置 True 或加 `--reconcile`。
- `force_liquidate` 一律不进成交（P-E §6.1 只能人工勾），E 没有执行清仓的能力，也不需要。
