# 第 24 轮 · 驱动报告（backbone · 整改 2 收口 + 队列头部）

> 协议版本：**v2.8.3**（2026-11-26 07:55 · 闭环上限 12 / 里程碑 ≥3 / 积压排队清空）
> 本轮 08:43:40 起跑 → 09:30 收口（实质工作 46 分钟）。`round` 24 → **25**。

## 🔴 首段三件事（不藏）

1. **C 盘 31.34 GB → 26.03 GB（−5.31 GB），超过红线 11 的 500MB 阈值。** 元凶**不是本循环**：`C:\pagefile.sys` 25.33 GB、mtime **09:01:17**（本轮区间内被系统改写）；本循环全部写入落在 E 盘，`E:\_NAJIA_TMP` 合计 96 MB。判为系统页文件增长，重启回收，**未暂停**（与第 20/22 轮同型）。
2. **判 `underload`（部分达成）**：T=46′ ✓、L 七层 ✓、G exit=0 ✓；但 **I 闭环 9/12**、**Q 队列头 5/6**、**M 里程碑 0/3**（M5 在本轮开工时仍被整改 2 锁死，只能先用队列欠账补位）。原因不是没活，是 **Dev B 中途网络 502 丢了一整条并行轨的交付物**，复核方只能自己重跑命令代判。
3. **Dev B 的失败方式值得记**：它在 09:04 已改完 `accept/check.py`、`accept/_loop_gate.py`、`_check_baseline.sha256`、`board_negcontrol.py`，但**没交 `evidence_24b.json` / `result_24b.json`**。若无复核方独立跑命令，这 7 条会被误判成「一条没做」。**并行轨道必须自带交付物原子性**。

## 满载六项

| 项 | 判据 | 实测 |
|---|---|---|
| T 时长 | ≥35′ | **46′**（08:43:40→09:30） ✓ |
| M 里程碑 | ≥3 | **0**（M5 被锁；用队列欠账 5 条补位） ✗ |
| I 闭环 | ≥12 | **9** ✗ |
| Q 队列 | ≥6 条来自头部 + 条数下降 | 头部 5 条闭环；队列 **27→22** ✓（条数降，条数未达 6） |
| L 七层 | L1–L7 齐全 | 审核报告七行齐全 ✓ |
| G 闸门 | 真跑留退出码 | `REAL_EXIT=0` `PASS=17 WARN=1 FAIL=0` ✓ |

## 必读 D · 整改单 6 条（逐条 cmd + out）

| # | 状态 | 证据 |
|---|---|---|
| 1 `max_industry_pos` 形同虚设 | **已闭（r23）** | 本轮复跑 `d/gate/selftest` 与反例（R24-09 的反证反而暴露新问题，见下） |
| 2 `_guard_new_trades` 未验 | **本轮闭环** | 真库 `pragma table_info(trades)` → 21 列含 `order_id_source`；`select order_id_source,count(*)` → `backfill_unavailable=235`；三组控制组：正 5/5 放行·`contract`、负 4 笔→`unavailable` 落库、paper 缺 id → `TraceContractError` 且行数 244→244；迁移幂等 `run1 added=[order_id_source] / run2 added=[]`；备份 `E:\_NAJIA_ARCHIVE\e_before_R24-07_20261126_085813.db` |
| 3 HR-40 boss_words | 已闭 | `HR-40.boss_words="先暂停清扫，完成主干内容，主干完成后继续清扫"`，`applied=True` |
| 4 `updated_at` 不刷 | 已闭 | `scripts/check_rulings_freshness.py` → `mtime 07:50:59 / updated_at 07:50:59 / 相差 1s → OK`，exit=0 |
| 5 `skip_log` 零留痕 | **半闭（本轮又漏一次）** | 本轮 08:43 起跑时**没有先写 `started` 行**，09:20:35 才补写。行为没形成肌肉记忆，建议做成脚本钩子 |
| 6 同一决策点重复提问 | 推进（R24-05 G18 已落地） | `grep -c G18 accept/_loop_gate.py` = **5**；闸门实跑 G18 报 WARN 并列出 6 条主表红条中 5 条无人认领 |

## 必读 A / B / C

- **A 裁定清单**：未 applied **24 条**（开工实测，不抄文档）。本轮能推进的挂靠在本轮 issue 上（HR-12→R24-03、HR-28→R24-02、HR-33→R24-05、HR-35→R24-06），**未逐条回写 `applied=true`**，理由：证据虽绿但审核方复核在闭环之后，按「无 evidence 不许标 true」留到下一轮由复核结论回写。
- **B 看板**：审核方自跑 `verify_board.py --round 24` → **exit=0**，9/9 页可达，截图 9 张；backbone 期不打六维分。
- **C dsh**：我自跑 `verify_dsh_runtime.py` → **7/7 exit=0**（pid 23144、四条路由、心跳 08:45:08、积压 4/4 有回执）。

## 我替你做的决断（1 条）

- **R24-02**：G8 秩相关矩阵**补 106 条还是判 RETIRED**。我选 **A_prime（认 98 为实算上限、把缺 8 条写成 gap 并如实标「无基准放行」）**。理由：实测 `n_trials_available=98 / expected=106 / gap=8`，`gap_note` 自己写着「补齐等于伪造 trial」；而 `spearman_8x8` 49 格里有 **25 格是真数值**，判 RETIRED 会把 25 个可算的相关一起作废。错了怎么退：删 `state/gate_report.json` 的 `g8` 段即可，无源码改动。

## 不信任清单 / 下一轮必做

1. **`WARN G18`**：主表 6 条红（B1 / B7 / C1 / MOD-UI2 / MOD-UI3 / MOD-UI8）只有 1 条被认领。G18 是新门，本轮先让它报警，下一轮必须把 B1/B7 立条。
2. **`R24-09` 是整改 1 的副作用**：行业门改全局累计后，`max_total_pos=1.0` 成了永远打不开的死门，实际可用上限 40%（六成资金闲置）。**待裁**，本轮无 DR 可裁。
3. **队列重生成不稳定**：`build_execution_queue.py` 重跑得 **27** 条（上轮记账 25）。因为合并表依赖头条目存活，`R1-15` 出队后 `R16-05/R16-03` 复位。**下一轮不许直接 `--write` 覆盖**，必须先与上轮 counts 对账。
4. **11 条 open 项未并入 issues_24**（12 条上限用满）：R23-04/07/08/09/10/11/12/13/14/15 + B1/B7，已登记在 `loop_state.round24_handoff.dropped_from_issues`，**不许当已修**。

## 本轮 C 盘可用空间：31.34 GB → 26.03 GB（变化 −5.31 GB，pagefile.sys 增长，非本循环写入）
