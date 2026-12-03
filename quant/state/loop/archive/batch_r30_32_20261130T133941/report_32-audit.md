# 第 32 轮审核报告（sweep · 出题轮）

> 环境：C 盘 42.47 GB（全速档）；kh 根/kh.exe 均在；SH 3280 / SZ 3706 / BJ 0；自检 391/391；check.py 哈希 b0210f→fc7ce5、条数未变（不判 blocker，见 baseline）。
> **上线剩余 4 天（12-04 前）。本轮必读 G 判不通过**：客户看板探活 7 次全部 >1.2s，dsh 已把自家看板标成 `foreign:true / foreign-timeout`（R32-01 blocker）。宿主本身活着——`verify_dsh_runtime.py` 七项 7/7、exit=0。

## 一、覆盖矩阵（L1–L7 全触达）

| 层 | 结论 | 关键实测 |
|---|---|---|
| L1 统计 | pass | 盘中应收日=2026-11-27，`latest_available=2026-11-27`，`lag_trading_days=0` 自洽；`behind_days=3` 是自然日且页面明写，非同屏双口径 |
| L2 门 | pass（加深） | 负例控制组会红：`b.check_pkg` 16/16 含 K16 缺包即 FAIL；`c.build` 26/26 含 B17 无此标的被拒 |
| L3 隔离 | pass | `grep data/_test logs` 14 处**全在 logs/loop 工单日志**（守卫拦截记录），主流程日志 0 命中 |
| L4 产物 | fail | `has_today=false / latest_scores=20261127 / e_db_today=false`，闸门未让旧数冒充今日 |
| L5 流程 | fail | pipeline：11-26 `{running:1}`、11-27 `{ok:7,skipped:2}`、11-28 `{ok:1}`、11-30 **无文件**；探活 1.28–2.22s |
| L6 契约 | pass | 缺口 0（后端 50 / 前端 49）、POST 键 0 错位（27/27），`/api/meta/health` 自报 routes=50 endpoints=54 |
| L7 看板 | fail | 机器项全绿（exit=0），但决策级参数溯源仅 2/69、出包红条仍无人认领 |

## 二、L7 三个数字

1. **桩接口 0 个**（25/25 `source=real`，`stub` 零命中）。
2. **未接线按钮 0 个**（动作真接线 8/8）；作业状态：`a/run=stopped`、`b/package=failed`（业务前置缺包，非未接线），其余 11 项 success。
3. **参数可溯源 2/69（2.9%）**：讲解覆盖 69/69（`param_docs` 四字段齐全），但能指到决策出处的只有 `/api/provenance` fresh 2 条（另有 stale 3、missing 1，最旧 313.2h）。

六维评分：**美学 4 / 布局 4 / 易用 3 / 信息清晰 3 / 易学 3 / 参数说明 4**，无 ≤2，不打回。
扣分都能定位：首屏第一张卡把交易日 11-30 标成「非交易日」（信息清晰 −，R32-03）；overview 需滚三屏才到「今日执行」，「今日研判」占掉半屏（布局 −）；review 页 `b/package failed` 直接铺 stderr 无下一步（易用 −）；help 页「七屏管什么」多格写「暂缺/不需要跟进」（易学 −）；参数卡 label 直接等于 path（`chain.t_low`）而非中文名（参数说明 −）。

## 三、HR-20 复议结论：**applied=true 可以给**

独立复跑 `scripts/verify_dsh_runtime.py` → A~G 七项全「通过」、末行「七项全过」、EXIT=0。**保留项只有 D**：它只验 status 返回 8 字段契约、HTTP 200，不验 `foreign` 的值；当前 `foreign:true` 由 R32-01 单独立条，不构成 HR-20 的保留。据此 HR-20 的 applied 可落账。

## 四、逐条 cmd + out（摘要，全文见 issues_32.json）

- **R30-01** blocker/T4：`ls state/pipeline | grep 11-30`→无文件；11-30 无 `scores_20261130.parquet`。
- **R32-01** blocker/T5：`curl -w %{time_total}` ×5 → 1.472/2.134/1.307/1.282/1.686（驱动侧连测 5 次 1.31~1.60）；根因是 `ui/server.py:733 adapters_status()` —— 每次请求无缓存全量跑 32 个适配器，单次 **2.558s**；对照：`fresh.build()` 首次 1.570s / 二次 0.001s（有内部缓存，非瓶颈）、`adapt_meta_health` 0.000s（60s stale-while-revalidate 命中，实现正确无需改）。
- **R32-02** blocker/T2（认领只写 `accept_item`）：12 个包 rank 全 draft、双 sha 0 个。
- **R32-03/04**：见上（口径与参数血缘）。
- **R31-21~26**：六条裁定 `evidence_checked[].out` 与重跑不符，逐条记清哪个 cmd、差在哪（例：DR32-09 记 3/7，实测 7/7；DR32-07 记 pid 42360/11-29T23:18:55，实测 pid 21460/11-30T08:48:34）。

## 五、诚实的边界

我验不了 khQuant 本身算得对不对，只能验"策略信号与公式信号是否一致"（两边都是本项目代码）。R31-07 仍需老板本人核一份成交明细，机器侧判 unverifiable，未假装验过。
