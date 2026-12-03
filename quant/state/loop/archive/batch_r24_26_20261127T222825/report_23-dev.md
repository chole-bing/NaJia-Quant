# 第 23 轮 · 开发日报（整改轮）

> 生成：2026-11-26 07:54 +08:00 · 模式 `backbone` · 本轮无新里程碑
> 任务来源：`_AGENT-LOOP/04-回馈与整改单-20261126.md`（优先级高于 `issues_23.json`）
> 注：`issues_23.json` 由审核轮并行产出，本轮按派单执行，未等它。

## 一句话

整改 1（`max_industry_pos` 是空门）已按 **DR23-01=B** 改成全局累计口径并补上**同类/跨桶反例**；整改 2 的 guard 用真实账本做了 dry-run 并改为「paper 硬失败 / csv+ocr 标记告警」；整改 3、4 的台账问题修好且带会红的控制组。**M2 的 `done` 按整改单打回 `partial`**。

---

## 逐条交付（整改单 6 条 + 队列 1 条）

### 整改 1 · `max_industry_pos` 形同虚设 —— 已修（DR23-01=B）

- 改动：`d/gate/limits.py`。`check_intent()` 的 `ind_mv` 从「只累加同桶」改为 `ind_mv = mv`（全部多头市值）；`cap_weight()` 的 `industry_used` 语义改为「全部已用权重」。四道门一道没删，`max_total_pos` 判据没动，参数名没改，`industry_unknown` 拒单保留。
- **配套改动（容易漏）**：`d/gate/__init__.py:838` 是 `cap_weight` 的唯一调用方，原本传的是同桶的 `ind_used.get(ind,0.0)`。只改 `limits.py` 不改这里，D 自己发单仍会按桶各顶 40%。已改为 `industry_used=total_used`，并删掉因此失效的 `ind_used` 记账。
- docstring 与模块头已如实写：**这是总敞口门，不是行业分散门**；按 `index_name` 的真正行业分散仍未实现（1433 行全 NaN）。

```
cmd: cd quant && .venv/Scripts/python.exe -c "...check_intent 两次 39000..."
out: sh510050 放行
     sh510040 拦截max_industry_pos        ← 整改验收：至少一只被拦 ✅
```

三条控制组（全跑）：

```
控制组1 正例  单只 30%              → sh510050 放行                 （门没焊死）
控制组2 同类  39% + 39%             → 第二只 拦截 actual=0.780091    （本轮核心）
控制组3 跨桶  股票30% + 债券30%     → 第二只 拦截 actual=0.600054    （B 不分桶）
```

D 分配门的同输入对照（证明这处改动真会改变结果）：

```
A 空仓买 30% 股票                      → (0.3, None)
B 已有 30% 再买 30% 债券（总敞口口径）  → (0.0, max_industry_pos actual=0.6)   ← 拦
C 同输入按旧同桶口径 industry_used=0    → (0.3, None)                            ← 旧实现会放行
```

回归（如实报告差异）：

| 命令 | exit | 结果 | 标签变化 |
|---|---|---|---|
| `scripts/probe_sim_risk.py` | 0 | `failures=[]`，4 类越界全拦、关闸全放、无旁路 | **0 条** |
| `scripts/replay_risk.py --account sim` | 0 | `suppressed=151 {max_industry_pos:84, oversell:67}` `exposure=0.387048` | 与第 20 轮留档**逐字相同** |
| `d/gate/selftest.py` | 0 | 43 项 PASS 43 FAIL 0 | — |

**为什么没有标签变化（不是掩盖）**：我逐用例把旧公式（同桶累加）和新公式（全部累加）都算了一遍（`evidence_23.json#E14`）：`overrun_total 1.010010/1.010010`、`overrun_industry 0.414162/0.414162`、`cash_short 0.996016/0.996016`、`normal_buy 0.010010/0.010010`、`sell_after_buy 0.008008/0.008008`。这 5 个用例的持仓要么为空、要么全在同一个 category 桶，两种公式数学同值。`replay` 的 sim 成交也全在「股票」桶。**所以旧验收从来没测出缺陷，正是因为它从没构造跨桶持仓** —— 这就是新增控制组 2/3 的意义。**本轮没有改任何断言**。

### 整改 2 · `_guard_new_trades` 爆炸半径 —— 已验并分级

2a dry-run（新脚本 `scripts/dryrun_guard_new_trades.py`，只读 `e/e.db`）：

```
cmd: .venv/Scripts/python.exe scripts/dryrun_guard_new_trades.py
out: 行数=235
     [当前 policy]   checked=0  missing_hard=0  missing_soft=0
     [反事实 1900]   checked=235 missing_hard=223(paper) missing_soft=12(csv 6 / ocr 6)
     [控制组全带 order_id] checked=15 missing=0 ok=true
```

事实校正：`trades` 表**确实没有 `order_id` 列**，但最晚成交是 **2026-11-19**，全部早于 `NEW_TRADE_ORDER_ID_SINCE=2026-11-26`，所以**按当前 policy 历史数据 0 笔被拦**。真正的风险是未来：只要有一笔新成交走 csv/ocr 且没 `order_id`，旧实现就整天不落库。

2b 落地（`e/order_contract.py` + `e/run_daily.py`）：

- `paper`（驱动通道，`order_id` 可由 `order_trace` 派生）→ **硬失败**，整批不落库。
- `csv_export` / `ocr_screenshot`（当前无来源）→ **标记 + 告警**：逐笔 `order_id_source='unavailable'`，写 `guard_new_trades.json` + `audit_log(kind=order_id_guard_warn)`，告警计数进 `health_report.meta.json` 与日更 digest。
- **未知通道** → 硬失败（不许因未登记就静默放行）。
- 升级期限常量：`ORDER_ID_SOFT_DEADLINE = "2026-12-31"`，注释写明到期未补齐来源必须恢复硬失败。

控制组（`scripts/selftest_guard_new_trades.py`）：

```
A paper 缺 order_id      : 抛 TraceContractError      （会红 ✅）
B csv_export 缺 order_id : warnings=2 marks=unavailable（不中断、逐笔标记 ✅）
C 全带 order_id          : warnings=0 checked=3         （不误杀 ✅）
D 未知通道缺 order_id    : 抛 TraceContractError      （不静默 ✅）
```

`python -m compileall -q e/` → `COMPILEOK`。

### 整改 3 · `HR-40.boss_words` —— 已补

`state/loop/human_rulings.json`：`HR-40.boss_words = "先暂停清扫，完成主干内容，主干完成后继续清扫"`，并加 `boss_words_source` 指向老板 2026-11-25 22:50 会话与整改单。全表 40 条未增补，`boss_words` 再无 null。

### 整改 4 · `updated_at` 不随内容刷新 —— 已加自检

- 本轮写 `human_rulings.json` 时**同刷** `updated_at = 2026-11-26T07:50:59+08:00`。
- 新脚本 `scripts/check_rulings_freshness.py`：`mtime` 与 `updated_at` 相差 >5 分钟 → `exit=1` 并打印两者；`--selftest` 用临时副本证明会红也会绿；`--stamp` 供写方单点刷新。

```
修前（已知）：mtime=2026-11-26T05:53:19 / updated_at=2026-11-25T21:06:23 → 相差 8h47m（红）
修后实跑：   mtime=2026-11-26T07:50:59 / updated_at=2026-11-26T07:50:59 → 相差 1s（绿）
--selftest：-30min → 1801s → STALE（红）；还原 → 1s → OK；[OK] 控制组通过
```

### 整改 5 · `skip_log.csv` 欠 `started` 行 —— 未做（不属本轮派单）

这是**驱动侧**改动（在写第一个状态字段前落 `started`），本轮派单未包含，且我不被允许动驱动/automation。已记入 `result_23.json` 的 `deferred`，建议驱动方下一轮执行。

### 整改 6 · 同一 L2 重复提问 —— 未做（无代码可改）

本轮没有新 DR，也没重复提问。这是流程约束，需固化在 `00/01` 协议文档里，开发方无权单方面改协议。已记 `deferred`。

### 队列 · R15-13 验收两份产物不同步 —— 已修

```
修前：_last_check.json 2026-11-26 04:21:54 / last_report.md 2026-11-25 22:55:04（差 5h26m）
修后：_last_check.json 2026-11-26 07:52:17 / last_report.md 2026-11-26 07:52:20（差 3s）
```

如实备注：`accept/check.py --all` 仍 `EXIT=1`，41 条里 4 条 FAIL（B1 包 gates 键数 10 应 8、B7 `golden_case_ext` 缺失、C1 未登记读取测试集 9 条、C2 越界 `end_date`）。这些都在 B/C 组，与本轮改动的文件无关，属既有打包 / 测试集隔离缺口，**没有掩盖**。

### 队列 · R15-06（HR-13 拆 a/b）—— 未做

优先级 5 是二选一，已选 R15-13。HR-13 拆分涉及裁定台账重编号与历史引用，成本高于 R15-13，本轮未动。

---

## 我替你做的决定（主 Agent 裁给我的）

| 条目 | 裁定 | 我怎么执行 |
|---|---|---|
| 整改 1 · `max_industry_pos` 三选一 | **DR23-01 = B**（派单已定） | 全局累计口径，保留 category 代理，报告写「总敞口门」。未改名、未删门 |
| 整改 2 · guard 处置 | 派单已定：真实成交缺 `order_id` → 先降为「标记 + 告警」并写升级日期 | paper 保持硬失败；csv/ocr 软告警；deadline=2026-12-31 |

## 我自己定的（L1，理由已写进 `result_23.json.decision`）

1. 软通道的标记落点：不新增 `trades` 列（要迁移账本），改逐笔 `order_id_source` + 边车 JSON + `audit_log` + 计数。
2. 未知通道一律硬失败（宁可红，不许静默）。
3. 新鲜度容差 5 分钟、独立脚本形态。
4. R15-13 用重跑同步，不删历史快照。

## 需要审核方注意的两点

1. **`csv_export` 的身份冲突**：它在 `CFG.DRIVING_CHANNELS` 里，但整改单把它列进「无 `order_id` 来源」名单。我按整改单显式点名按**软告警**处理。若审核方认为应硬失败，改 `order_contract.HARD_ORDER_ID_CHANNELS` 一个常量即可。
2. **`human_rulings.json` 行尾由 CRLF 变 LF**（重写所致），内容与 40 条裁定一条未变，体积 78376→77474 字节。如需逐字节回滚，用备份盘历史快照。

## 磁盘

- C 盘可用 **32G / 299G**（90% 已用）；E 盘可用 125G。
- 本轮全部临时文件落 `E:\_NAJIA_TMP`，未写 C 盘、未碰 `ui/**`、`loop_state.json`、`accept/_loop_gate.py`、`issues_23.json`、任何 automation。

## 下一轮建议

1. 审核方按 E01/E02 重判 M2（当前应 `partial`）。
2. 驱动方补 `skip_log.csv` 的 `started` 行（整改 5）。
3. 2026-12-31 前给 csv/ocr 补 `order_id` 来源，否则恢复硬失败。
