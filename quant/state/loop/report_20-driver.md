# 第 20 轮（同号重跑 · A1 驱动报告）

> 版本：**v2.8.1**｜`mode=backbone`｜`NN=20`｜M2 第 2 次（最后一次机会）｜03:02:35→03:16｜未熔断

## 一、结论

**M2 达成，`round` 20→21，`backbone.next`→M3。** 闸门 **exit=0 / PASS=17 WARN=0 FAIL=0**。
上一轮 partial 的唯一原因已消除：四道检查原本只接重放器 `scripts/replay_risk.py`，生产撮合 `e/ingest/paper.py:simulate` 零校验；本趟接进生产（`enforce_risk=True` 默认），两者**共用同一个** `check_intent`。

## 二、验收（驱动自跑，非转述开发）

| 命令 | 真实结果 |
|---|---|
| `grep max_total_pos / max_industry_pos d/gate/` | 10 / 9 |
| `probe_sim_risk.py` 全量 | **exit=0**：4 类越界全拦；`--control-off` 3/3 放行；旁路守卫 ok；`cash_negative` 分支可独立触发 |
| `--case oversell` | **exit=0**：`suppressed_oversell` expected=0.0 actual=800.0 |
| `--case sell_after_buy` | **exit=0**：成交 2 笔（不误杀合法卖） |
| `P.check_intent is L.check_intent` | **True** |
| `replay_risk.py --account sim` | **exit=0**：cash=61688.0 exposure=0.387048 neg=[] |
| `replay_risk.py --inject-overrun` | **exit=0**：3/3 suppressed |
| `d/gate/selftest.py` / `e/selftest.py` | PASS / 11-11 PASS |

**复核反证**：注释掉 `paper.py` 的 `check_intent` 调用 → 探针 exit=1；还原 → exit=0 且 sha256 逐字节一致。拦单确实来自风控。

## 三、三节前置

- **A 裁定清单**：实测 `applied=false` **25 条**（自数），逐条交代在 `issues_20.json.human_rulings_progress`（25 条齐全）。本轮无新 applied。
- **B 看板**：backbone 不打六维、不跑 `verify_board.py`；**无截图无打分，不声称通过**。
- **C dsh**：pid 23144 在跑，`verify_dsh_runtime.py` **7/7 exit=0**。

## 四、闸门

首跑 exit=1，唯一红 G16（审核报告缺 L1–L7 矩阵）→ 退回审核方补 7 行「未触达」→ 复跑 17-0-0。按 `03 §〇.1`，backbone 期 round 由里程碑验收决定，闸门只记账；本趟两者同绿。

## 五、偏离与不信任

1. 探针名以任务单 `scripts/probe_sim_risk.py` 为准；驱动提议的 `verify_risk_production.py` 作废，无双份。
2. `e/selftest.py` 两处传 `enforce_risk=False`（只验列名/成交价），**断言未改**；生产点仍强制，旁路守卫实测注入→exit=1。复核判：显式声明语义，非后门。
3. **现金门被组合门支配**：权益=现金+多头、上限 1.0 时 `cash_after<0 ⇒ 权重>1`，故该用例标签是 `max_industry_pos`；现金分支由 `cash_branch_probe` 单独断言。
4. sim 账本现金 −197,804，接风控后生产 ingest 大面积拒单属必然，非 bug。
5. 新增 `R20-05`（跨文件 ingest 续算口径）、`R20-06`（控制组桩签名）→ backlog，不进 issues。
6. 上一趟 `report_20-recheck.md` 被同名覆盖，已由本轮 `recheck_20.json` 取代。
7. **路径更正**：`b/paper.py` 不存在，生产撮合是 `e/ingest/paper.py`（已修 `backbone` 字段）。

## 六、计数

`R18-01`/`R20-03` closed；`R1-15`(11)/`R16-04`(10) still_open，均已在 frozen.json，**新增冻结 0** → 未熔断。`must_carry` 仍为 R1-15（M4）。C 盘 26.39→26.36 GB（−30 MB）。
