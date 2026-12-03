# unresolved · 第 16 轮（circuit_breaker 熔断停机）

> 2026-11-25T19:32:39+08:00 · round 16→17 · status=**paused** · stop_reason=**circuit_breaker** · last_round_verdict=REJECT

## 一、为什么停：9 条问题到了刹车线（不是跑挂了）

本轮闸门 `exit=0`（PASS 16 / WARN 1 / FAIL 0），六维 **4/4/3/3/4/4** 全部 ≥3（上一趟唯一的 2 分「信息清晰度」本轮翻 3）。停机原因只有一个：**积压本身**——按 00 §六，达到阈值的条目要冻结，**连续 3 条被冻结 → 全局 paused**，本轮达到阈值的不是 3 条，是 9 条。

| id | 严重度 | 连开轮数 | 阈值 | 一句话 |
|---|---|---|---|---|
| R15-09 | major | 9 | 4 | G8 覆盖/分母：106 个 trial 只有 2 行有真实秩相关 |
| R15-05 | major | 5 | 4 | 契约留痕只落一半（diff 存档与闸门接线未做） |
| R15-06 | minor | 5 | 2 | 契约/文档细节项连续 5 轮未闭环 |
| R15-12 | major | 5 | 4 | T5 看板同族项，连续 5 轮未闭环 |
| R15-13 | minor | 5 | 2 | 验收产物两份不同步（本轮已执行 A，仍 partial 70%） |
| R16-02 | major | 4 | 4 | w_min 钳制 + sources_registry 成对断言只到 90% |
| R16-03 | major | 4 | 4 | R1-15 作业模型（DR16-03=A，2–3h，两趟都没起跑） |
| R16-04 | major | 4 | 4 | R15-02 逐日补跑（DR16-04=A，半天，未起跑） |
| R16-07 | major | 4 | 4 | 主表 FAIL 必须映射 issue id —— 需改闸门规则（L4），开发方无权动 |

**计数口径要说清（不掩盖）**：R16-02/03/04/07 是**今天 17:08 同一个轮号 NN=16 里新立的**，它们能到 4 轮，是因为 round 一整天没推进、同号重跑了 5 趟——这个「4 轮」不等于 4 个自然轮次。该说明已写进 `frozen.json` 的 `count_inflation_note`。**没有拿它当豁免理由**：协议写的是「每趟复核都算」，就按每趟算。

## 二、不冻结、也不计熔断的三条

- **R16-06**（major，L3）→ 已进问题单 **Q09**，`deferred`。§六「deferred 不计熔断」。
- **R1-07**（blocker，9 轮，L3）→ Q08，等老板签测试集隔离。
- **R3-04**（major，8 轮，L3）→ Q03，等老板在终端前核 10 笔成交。

## 三、怎么恢复（三选一）

1. **什么都不做**：`paused_since = 2026-11-25T19:32:39+08:00`，满 24 小时后第 0 步第 4 条自动降级——`frozen.json` 内条目标 `needs_human`，其余恢复，`stop_reason=auto_degraded`。
2. **立刻恢复**（若你觉得不该停）：改 `quant\state\loop\loop_state.json`：
   `status: "paused" -> "continue"`；`stop_reason: "circuit_breaker" -> null`；`paused_since: -> null`。
   下一趟从 **round=17** 开始，不会覆盖本趟产物（本趟 11 份产物已 Copy 到 `archive/round16_v5_20261125_1933/`）。
3. **答 Q09**：浮窗剩下两个「验不了」的隐患要不要就这样算过。答了之后 R16-06 可解除 deferred。

## 四、恢复后第一优先（不变）

`R1-15`：看板 13 个动作全部 `NOT_BUILT`（服务端无 `POST /api/job/*`、`state/jobs` 不存在、首屏横幅未删）。老板 13:19 亲口置顶，也是本趟 `must_carry` 唯一一条。它**没有**被冻结（blocker 5 轮 < 6），恢复后仍归自动循环做。

## 五、不要这样做

- 不要为了「让系统继续跑」去删 `frozen.json` 里的条目 —— 那是抹掉审计痕迹。
- 不要把 R16-02/03/04/07 的 `count_inflation_note` 删掉，改成「正常 4 轮」。
- 不要重做本轮已闭环的 3 条（R16-17 / R15-04 / R16-01）。
- 不要重跑 `DR16-06`（已执行，`executed=true`，`executed_at=19:21:08`）。

---

# 历史 · 第 6 轮（闸门 G14 红 → round 未推进）

> 2026-11-24T23:16:40+08:00 · round 保持 6 · status=continue · last_round_verdict=REJECT

## 一、当前唯一未解项：G14 假红把 round 卡在 6

| 项 | 事实 |
|---|---|
| 闸门 | `accept/_loop_gate.py --round 6` → **exit=1，PASS=13 / WARN=0 / FAIL=1** |
| 红项 | `G14 熔断豁免只给已达阈值的 L2`，报 `R1-08 / R1-10 / R1-18（escalate=空）` |
| 逐条核查 | 三条**整条不在 `issues_6` 里**；在 `issues_5` 里 escalate=L2、status=open；`consecutive_open` 均为 4；`frozen_disposition.issue_ref` 均为 Q06 |
| 结论 | **3/3 假红**。G14 从当轮快照查 escalate，而审核方把这三条（连同另 6 条已进问题单的 deferred）从快照里删了，未按 `01 §9.2.3` 以 `status=deferred` 留档 |
| 为什么不改闸门 | 改判定逻辑属 `02 §3.1` 的会签类；且 `R5-01` 正盯着「闸门第三次无见证改动」（16058→22568 字节），此刻再改就是第四次 |
| 为什么不补记 | 补记语义是伪造一个不存在的下落，等于洗绿 |

**默认动作（不需要人定，已写进 `loop_state.round6_handoff`）**：下一轮（仍编号 6）由审核方把 `R1-08/R1-10/R1-18` 以 `status=deferred + escalate=L2 + issue_ref=Q06` 列进 `issues_<NN>`，`G14` 即可自证合规、gate 转绿、`round` 推进到 7。

## 二、如要人裁，只有一件事

> 若你不接受「靠审核方补记 deferred 来消解」这条路径，可选：给 `G14` 加一条「历史快照回退」——当 `issue_id` 不在当轮 issues 时，回退读 `issues_<NN-1>` 的 escalate。**但这是改判定逻辑，要走 signoff，且与 R5-01 同批处理更合适。**

## 三、除闸门外，本轮无阻塞

- 未触发任何冻结：本轮达阈值 0 条（`R1-05`=5 但它是 blocker，阈值 6；`R1-07`=4 但也是 blocker）。
- 未熔断、未 paused。
- 5 条闭环（`R1-03/R1-04/R1-06/R6-02/R6-03`）证据齐全，复核方逐条重跑确认。
