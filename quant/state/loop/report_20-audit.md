# 第 20 轮审核报告（同号重跑 · M2 第 2 次）

**出题结论 REJECT。** 出题时四道检查只接在重放器；开发方接线后复核轮判 `R18-01` / `R20-03` **closed**，M2 达成。
**本轮只审一件事**：组合限额与持仓风控能不能在**生产撮合**里拦住单。

## 一、本轮定位

- `mode=backbone`，`NN=20`。上一轮 M2 判 partial，按规则不推进轮次，本轮是**同号重跑**，也是 M2 的**最后一次机会**：同一里程碑连续 2 轮 partial 会触发 `backbone_milestone_stuck` 熔断。
- backbone 期不打六维、不跑看板验收、不做七层全量清扫（历史缺陷一律留在 `backlog_frozen`，仍 21 条未动）。
- 本轮**新增缺陷 0 条**，`issues` 收敛为 4 条：`R18-01`、`R20-03`（本轮要修）、`R1-15`、`R16-04`（只记录，不要求修）。

## 二、上一轮为什么 partial（复述事实，不重新论证）

四道检查（总仓 / 行业 / 现金 / 持仓）已经写进 `d/gate/limits.py:108 check_intent`，实现完整，重放器全绿：

```
scripts/replay_risk.py --account sim
→ 218 笔 executed=67 suppressed=151 {'max_industry_pos':84,'oversell':67}
  cash=61688.0 exposure=0.387048 negative_positions={} EXIT=0     （本轮重跑，仍绿）
```

问题在**这些检查只被重放器调用**。本轮实测：

```
grep -rn 'check_intent' --include=*.py .
→ 定义 limits.py:108；import d/gate/__init__.py:33；
  调用仅 scripts/replay_risk.py:75/129/134/139；e/ 下 0 命中

grep -n 'check_intent|positions|qty_sell|oversell|cash_after|limits' e/ingest/paper.py
→ 0 行

paper.py:291  simulate(orders, account, book, slippage_ticks, limit_pct)
              —— 没有 cash / positions / limits 入参
paper.py:402-420  价格校验通过即无条件 append 成交，无状态扣减
两个生产调用点：e/run_daily.py:117、e/ingest/paper.py:443，都只传 (orders, account)
```

按红线 31「文件改了 ≠ 事实发生」：**重放器绿不等于生产撮合会拦单**。所以 `R18-01`、`R20-03` 判 `still_open`。

## 三、本轮验收命令（开发方照跑，缺一条不算过）

```bash
cd quant
# ① 检查在生产路径真被调用（不是 import）
grep -n "check_intent" e/ingest/paper.py          # ≥1，且必须是调用行

# ② 探针：直接调生产函数，不是调重放器
.venv/Scripts/python.exe scripts/probe_sim_risk.py                 # exit=0，3 类越界全拦
.venv/Scripts/python.exe scripts/probe_sim_risk.py --control-off   # 3 笔必须全成交
# ②b 探针自带控制组：把 e/ingest/paper 模块里的 check_intent 换成恒放行的桩（不改生产代码），
#     3 笔必须全部成交。只有「开门全拦 + 关闸全放」同时成立才 exit=0。
#     关闸仍全拦 = 探针恒绿，判不通过。

# ③ 重放器与生产共用同一个函数
.venv/Scripts/python.exe -c "import d.gate.limits as L, e.ingest.paper as P; print(P.check_intent is L.check_intent)"   # True

# ④ 回归（不单独作为依据）
.venv/Scripts/python.exe scripts/replay_risk.py --account sim
```

**写进判据的一句话**：只跑 `replay_risk.py` 全绿 —— 上一轮就是这样判 partial 的，本轮不再接受。

## 四、必读 A 的 25 条（摘要）

`human_rulings.json` 共 40 条，`applied=false` 实测 **25 条**（本轮自数，未引用文档数字），与上一版逐条对齐、未缩减。关键几条：

- `HR-19` 看板元验收：推进发生在本轮首趟（`verify_board.py --round 20` exit=0，9/9 页、24/25 真数据）；本趟按 backbone 规则不重跑、不打分。
- `HR-04` 成交明细人眼核对：**只能老板本人做**，系统侧只保证核验台可用，不假装已验。
- `HR-18` / `HR-23` 作业模型与真队列：属 M4，且本机无 redis，仍阻塞。
- `HR-39` 出包链副本收敛：M1 收尾遗留，对应 `R16-04`，本轮只记录。
- 其余 21 条：均非 M2 范围，主干期挂起，原因逐条写在 `issues_20.json` 的 `human_rulings_progress`，不合并成一句。

## 五、我不信任的清单

1. **不信任重放器绿**：它是本轮唯一"看起来通过"的东西，而它不碰生产路径。
2. **不信任探针只会红**：探针若关闸也全拦，等于恒红无信息量，必须带控制组。
3. **不信任"改了文件"**：`limits.py` 写得再对，`paper.py` 不调用就等于没有。
4. **不信任重跑幂等**：同一日期重复跑会二次累计现金与持仓，接线时必须定义续算口径，否则重跑会误杀正常单（已记入 `backlog_note`，不进 issues）。
5. **不信任顺序无关**：`simulate` 按次日开盘成交、成交日可跨日，卖出能否看到同批次更早的买入取决于处理顺序，探针必须覆盖"同批次先买后卖"。

## 六、诚实边界

我无法独立验证 khQuant 本身算得对不对；我只能验本项目的代码有没有按契约拦单。这一条仍挂在 `backlog`（`R3-04`，需老板本人对着行情图核对一次成交明细）。

## 七、七层覆盖矩阵（backbone 期口径）

层名按 01 §4.2 原文，不另起名。未触达就是未触达，不写成通过。

| 层 | 本轮结论 |
|---|---|
| L1 统计正确性 | 未触达（暂停清扫，本轮不动任何统计口径） |
| L2 门是否真在拦 | 触达：出题时判 fail（四道门只接重放器）→ 接线后复核判 closed（生产 simulate:426 共用 check_intent，关闸反证有效；本趟补验 probe exit=0、--control-off 3/3 放行、同一函数=True） |
| L3 测试集隔离 | 未触达（R1-07 冻结在 backlog） |
| L4 数据与产物 | 触达（单点）：只读重放 e/e.db 218 笔，自建现金/持仓复核 cash=61688.0、exposure=0.387048、neg={} |
| L5 流程 | 触达：读 simulate 与两个生产调用点（run_daily:117 / paper:443），撮合链上无风控环节 |
| L6 契约一致性 | 未触达（本轮未逐条比对契约验收条目） |
| L7 看板 | 未触达（backbone 不打六维、本趟不跑 verify_board；首趟产物仅作事实记录） |
