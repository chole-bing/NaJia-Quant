# 第 21 轮 · 开发日报（M3 · 指令表契约字段与审计链）

时间：2026-11-26 04:28（+08:00）　模式：backbone　本轮只做 M3，未碰 M1/M2/M4/M5/M6

## 一句话结论

指令表六个契约字段补齐了，**并且落库前缺一个字段就整批抛错、库里也有触发器兜底**；1342 条历史指令全部回填，没有一条留空。剩下 190 笔成交查不到决策来源——这不是回填能修的（源头就没有），已按规矩出方案单等裁。

## 做了什么

1. **六个字段**：真表是 `order_trace`（清单里写的 `orders` 表不存在，属文档口径错误，我没有为了迁就文档去造一张业务表）。新增 `order_id`（唯一索引）、`valid_until`、`audit_id`、`reason_trace`，加上原有的 `side`、`created_at`，六项齐全。迁移用「原地加列 + 回填」，**没有删表重建**。
2. **reason_trace**：每笔指令落库时生成结构化 JSON `{factor_id, factor_value, rule_id, params_hash, decided_at}`；`params_hash` 是 `accept/params.yaml` 的 sha256（实测 `e1123ce9…3081`），能对上参数真源。
3. **缺字段必抛**：写入函数先把整批字段补齐、再逐行校验，缺一即抛 `TraceContractError`，整批回滚；数据库层另加触发器，绕过程序直插 NULL 也会被拒。**控制组实测**：缺 `reason_trace` → 抛错且 0 行落库；缺 `audit_id` → 抛错且 0 行落库；正常记录 → 1 行落库。
4. **历史回填**：1342 行全部拿到 `order_id` / `valid_until` / `audit_id` / `reason_trace`；15 条「已发单（人工执行）」补了 `operator='manual'`；`audit_log` 新增 1342 条订单关联（幂等，不重复写）。连跑两次迁移，行数仍是 1342 / audit_log 1409，数字不变。

## 五个数（回填）

| 口径 | 总数 | 可回填 | 不可回填 | 可派生新字段 | 仍为空 |
|---|---|---|---|---|---|
| `order_trace` 行级 | 1342 | 28 | 1314 | 1342 | **0** |
| `trades` 成交级（kept） | 227 | 37（16.3%） | **190** | — | — |

- 「可回填 28」= 有因子名的行，写成降级结构（有 factor_id，没有权重和因子值，如实标 `degraded=true`）。
- 「不可回填 1314」= 连因子名都没有的历史行，写 `{"backfill_unavailable": true, "why": ...}`，**没有编任何值**。
- 「190 笔」是成交表里找不到 place 决策行的成交（模拟盘老流水），这不是本次回填写坏的，是当初就没记。

## 四个验收数字

| 验收 | 结果 |
|---|---|
| 六字段是否齐 | ✅ 齐（缺失集 `[]`） |
| `reason_trace` 空值数 | ✅ `(0,)`；五字段空值、`order_id`/`audit_id` 唯一缺口也都是 0 |
| 缺字段是否真抛 | ✅ 真抛（缺 reason、缺 audit 各一次，落库 0 行）+ 库触发器拒 NULL |
| 迁移是否幂等 | ✅ 连跑两次：1342 行 / audit_log 1409 行不变，回填数字一致 |

回归：`e/selftest` 11/11 PASS，`d/gate/selftest` PASS，`_selftest_all` 351/352（新增 e 组 9/9 PASS；失败的两组是基线里本来就红的 W3 端到端、UI 端点接线，见 `baseline.json`，本轮没碰）。

## 我替你做的决定

本轮没有收到主 Agent 的 `ruling`（没有可转述的裁决）。所有 L1 判断都写在 `result_21.json` 的 `decision` 里，其中最关键的一条：

- **表名用 `order_trace`，不新建 `orders`** —— 依据是实测库里只有 `order_trace`（1342 行），且它是唯一写入点 `e/run_daily.py:_write_traces` 的目标；清单里的 `describe orders` 是文档写错，不是代码缺表。

## 需要你/主 Agent 定的一件事（L2）

190 笔成交没有决策来源，两个做法都说得通：
- **A（我倾向）**：如实标「不可归因」，报告里写 16.3% 可反查，不补建；
- **B**：按成交补建 190 条合成指令，让可反查率变 100%。

B 的问题是：合成行没有真实因子，等于把「查不到」包装成「查得到」，审计上好看、实际上是假合规。详见 `decision_request_21.json`（DR21-01）。你裁完我下一轮照做；不裁就按 A 走。

## 备份与磁盘

- 改动前备份：`quant/_bak/m3_round21_20261126_042457/`（含 `e/_db/e.db` 原件）
- 临时文件全部写 `E:\_NAJIA_TMP`，本轮未新增任何 C 盘文件
- C 盘可用：**26.3GB**（本轮开始时基线记录 159.2GB，下降发生在两次测量之间，本轮代码只写 E 盘，未产生该变化；如实记录，供下一轮核查）

## 产物

`quant/state/loop/`：`result_21.json`、`evidence_21.json`、`report_21-dev.md`、`decision_request_21.json`
新增代码：`e/order_contract.py`、`e/m3_selftest.py`、`scripts/probe_m3_trace.py`、`scripts/backfill_m3_trace.py`
数据：`quant/state/order_trace_backfill.json`

---

## 不可归因成交（DR21-01 裁定 A 执行 · 2026-11-26 第二趟补记）

主 Agent 裁定 `DR21-01 choose=A`：**只标记、不补建**。以下数字全部来自本次实跑，没有估算。

| 口径 | 笔数 | 占比 |
|---|---|---|
| `trades` 去重后保留（`dedup_status='kept'`） | 227 | 100% |
| 能反查到真实 `decision='place'` 指令行 | 37 | **16.3%** |
| **不可归因（无任何决策来源）** | **190** | **83.7%** |

实测命令（`quant/` 下执行）与输出：

```
.venv/Scripts/python.exe -c "import sqlite3;c=sqlite3.connect('e/e.db');print(c.execute(\"select count(*), count(*) filter (where exists(select 1 from order_trace t where t.symbol=tr.symbol and t.side=tr.side and t.decision='place' and (t.fill_date=tr.trade_date or t.trade_date=tr.trade_date))) from trades tr where tr.dedup_status='kept'\").fetchone())"
(227, 37)
```

**这 190 笔的定性：不可归因，不是"已回填"。**

- 它们来自模拟盘早期流水，下单当时就没有写决策记录；库里 `order_trace` 的真实 `decision='place'` 行只有 37 条，与可反查数逐位相等。
- **本轮不补建任何合成指令行**。`order_trace` 里 `json_extract(reason_trace,'$.why')='synthetic_from_trade'` 的行数为 **0**（已实测），没有删除动作，因为没有可删的行。
- 处置：在 `state/order_trace_backfill.json` 的 `trades_level` 段落盘 `{kept:227, linked:37, no_source:190}` + `as_of`，作为长期挂账。**等原始委托流水到位再补**；在此之前任何统计都应按 16.3% 的可反查率打折理解。
- 明确不接受的替代方案（裁定 B）：补 190 行 `decision='place'` 把可反查率抬到 100%——那是把人造记录当历史事实，属铁律 6 与红线 31 禁止的合规假象。
