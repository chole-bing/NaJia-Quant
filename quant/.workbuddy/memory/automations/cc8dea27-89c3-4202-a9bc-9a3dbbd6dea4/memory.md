# 数据链路日常体检（只读简报）

## 执行历史

### 2026-11-18 18:00
- 结果：**数据滞后 2 个交易日**（最新 2026-11-16，应收 2026-11-18），freshness.status=warn。
- 关键异常：
  1. `state/pipeline/` 目录存在但**完全为空**，当天的 `2026-11-18.json` 不存在 → 九步 pipeline 当天未跑（写入方为 `d/pipeline.py`）。
  2. `d/data/daily_ext/` 仅 1 个文件 `2026-11-16.parquet`，11-17、11-18 缺口。
  3. `rejects_*.json` 台账在整个 `d/` 下不存在；health 接口的 `rejects_available` 实为 `SCORES_DIR.is_dir()`（`ui/api/freshness.py:171`），恒为 true，**不可当作「0 剔除」**。这是容易误判的坑。
- 旁证：`d/out/events_20261118.parquet`、`flow_20261118.parquet` 当日 17:20 有更新 → 部分下游/旁路仍在跑，但行情主表未推进。
- 候选池：`d/out/scores_20261116.parquet` = 437 行。

## 复用要点
- 看板服务 8877 本次**正常运行**（stub_mode=true，version ui-0.1.0-w7），无需启动。
- 校验口径：`calendar_source=weekday_approx`，滞后天数按工作日近似算，遇到节假日需人工修正。
- 只读原则：本次未重跑 pipeline、未重启服务、未改任何文件。
