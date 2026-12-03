# 第 32 轮驱动报告（sweep · 客户看板修复轮）

> 协议版本：**v2.8.6**（`03-自动化任务提示词.md` 第 3 行）。上线剩余 **4 天**（12-04 前）。
> **必读 G 本轮由红转绿**：进入时 health 1.31~1.60s → dsh 判 `foreign:true / foreign-timeout`；出口时 **0.0083~0.0101s**、`foreign:false running:true reason:ok`、CLOSE_WAIT=0、四卡 163.08 / 5384:181 / 3:16 / 5、研判卡 `status=ok as_of=2026-11-27` 7 策略、截图 `state/board_shots/round_32/overview.png`（已肉眼确认渲染）。
> 闸门：**REAL_EXIT=1 / PASS=18 WARN=0 FAIL=1**（仅 **G18**）。按退出码 **`round` 保持 32 不推进**，`last_round_verdict=REJECT`。未熔断（本轮无新增冻结）。
> ⚠ **红线 11 标红**：C 盘 42.46 → **40.84 GB（−1.62 GB）**。`C:\pagefile.sys` **不存在**（页文件 17.5 GB 已移出 C 盘），可解释部分仅 Edge headless 缓存 0.56 GB + Temp 0.75 GB，**差额未定位**；未停轮（客户交付正在收尾），下轮先看 Temp/Edge 再看系统占用。

## 一、七节必读前置

**必读 G（最高优先 · 已达成）**：`verify_dsh_runtime.py` 7/7 exit=0（pid 10760）；health 5 次 0.0083/0.0086/0.0083/0.0101/0.0084s（阈值 1.2s）；`/api/njquant/status` foreign:false reason:ok；CLOSE_WAIT=0；`/api/overview` source=real 四卡 disp 非空；`strategy_verdict` ok / 2026-11-27 / 7；headline 明写「今日 20261130 无产物，以下为策略日 2026-11-27（落后 0 个交易日）」，未拿旧数冒充今日。

**必读 A**：`applied=false` 实测 **18 条**（HR-02/04/10/12/13b/16/17/23/24/25/27/28/29/30/31/34/35/39），已逐条写 `issues_32.human_rulings_progress[].blocked_reason`；**HR-20 由审核方复议 `applied=true` 可落账**（七项 7/7 实跑），驱动不自行标。

**必读 B**：审核方独立跑 `verify_board.py --round 32` **exit=0**，hard_fail=[]，9/9 页可达；六维 **4/4/3/3/3/4**，无 ≤2 不打回；L7 三数：桩 0、未接线 0、参数可溯源 **2/69**。

**必读 C**：DSH_HOME 由进程命令行定位（`...\eac-beta\dsh-home`），未改插件，`_bak` 无残留。

**必读 D（整改 6 条）**：① `check_intent` callable=True；② `trades` 末列 `order_id_source`；③ HR-40 `boss_words_len=22 applied=True`；④ `updated_at=2026-11-29T19:58:37+08:00` 未再复发；⑤ `skip_log` 53 行→本轮追加后 54 行；⑥ `decision_request_*` 的 R21-01 重复出题历史仍在归档（0 次复发，**但无销项记录**，不许当已闭）。

**必读 E**：`execution_queue` `total_after_merge=3`（R3-04 / R15-07 / R15-02，全 needs_boss/blocked_external），**无 executable 头部可吃**，队列未降——本轮靠主表红条（R32-02）+ 新发现补量。

**必读 F**：自动化 `status=ACTIVE`、`FREQ=HOURLY;INTERVAL=1`、prompt 一行指针（红线 17 合规）；未发现 `SCHEDULER_DEAD`。

## 二、我替你做的决断（9 条，`fallback_used=false`）

| issue | 岔路口 | 我选了 | 错了怎么退 |
|---|---|---|---|
| R30-01 | skipped 算不算「全终态」 | `nine_steps_all_ok`（严格） | 撤回裁定 |
| R32-01 | 缓存加在哪层 | `server_side_ttl_cache`（只动 server.py） | 删装饰器即回原行为 |
| R32-02 | 先出包还是先补门 | `one_official_package` | rank 改回 draft |
| R32-04 | 血缘补 69 还是 hard 18 | `hard_18_only` | 只影响 done_when |
| R31-21..25 | 证据过期如何补救 | `snapshot_with_ts` / `resnapshot_keep_ruling` / `grep_key_lines` / `keep_state_change_aware` / `caliber_fields_only` | 各条 rollback 已写进 ruling |

`DRQ32-04` / `DRQ32-09` 的证据命令**跑不动**（返回体非 JSON），已在 `why` 与 `evidence_checked` 里如实记为失败，未当成"已验证"。

## 三、本轮实质产出

- **R32-01 修复上线**：`ui/server.py` 给 `adapters_status()` 加 60s TTL + 后台刷新 + **预热前移到 bind 之前**；冷启动首请求 **78ms**；5 次复验 0.011~0.028s（驱动侧独立复验 0.0083~0.0101s）；服务 pid 37640。**未动** `adapt_meta_health` 的 stale-while-revalidate。
- **R31-21..25 五条**证据口径统一为「快照 + 时点」；**R31-26 / R32-03** 真闭 → recheck 判 closed 共 **6** 条。
- **R32-02 被门正确拦下**：promote 负例 `缺 sha_b → ContractGap`、控制组 PASS；但 12 个包 `b.check_pkg` 全 FAIL(7)，升 official 不该放行 → 记 `blocked`，红条仍在。
- **新发现 R32-91**（复核方单提）：双 sha 真实字段是 `gate_extra.Q11.sha_a/sha_b`，**不是**顶层 `sha256/sha256_b`——历史「0 双 sha」结论是取错字段得来的，下轮必须正式立条。

## 四、G18 为什么还是红（下一轮的唯一动作）

主表 5 条红（B1/B4/B5/MOD-E0/MOD-UI3）只认领 1 条；且闸门判 **B5 换号**：第 29 轮 `accept_item=B1`、第 30 轮 `B7`，本轮 `B5`，而旧条（R31-13/R31-14）仍 open。**这不是新条写错，是旧条正文里仍带着别的红条编号**。按纪律**驱动不许改 issues 正文**，只能留给审核方：把 5 条红条拆成 5 条独立 issue（或把 R31-13/R31-14 合并进 R32-02 并留合并记录）。

## 五、下一轮第一动作

1. **G18 收口**（审核方拆条/合并，见上）。
2. `R32-91` 正式立条；`R32-04` hard 18 血缘；`R32-02` 让某包过 11 项校验。
3. `must_carry=['R30-01']` 原样带回（consecutive_open 已到 **5**，再挂一轮将触冻结阈值 6）。

**本轮 C 盘：42.46 GB → 40.84 GB（−1.62 GB，差额未定位，已标红）**
