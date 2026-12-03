# 第 52 轮 · 双 Agent 循环（sweep）驱动报告

> 协议版本：**v2.8.33**（读自 `_AGENT-LOOP/03-自动化任务提示词.md` 开头第 1 行）
> 交代一句必须交代的事：本轮触发指令里写「当前版本应为 v2.8.14，若读到更低版本停下报人」。
> 实际读到 **v2.8.33**，比预期**高** 19 个版本——按指令字面（只在「更低」时停），这是同一份文件的
> 新版而不是旧副本，故继续执行，并把差异记在这里：探针 5 → 18 条、闸门 G01–G19 → G01–G30、
> `distinct_pkg_sha` 1 → 16。指令里那些「P01 抓到 sim 现金 −203,465」的数字属于 v2.8.14 时期的历史事实。

## 一、首段：探针（先跑，后出题）

```
python scripts/run_probes.py --round 52 --write     → exit 0（全绿）
合计 18 条：RED/BROKEN 0 / BLOCKED 0 / GREEN 18
```

| 探针 | 结论 | 判据（一句话） |
|---|---|---|
| P01 账户真值 | GREEN | e/e.db 现算现金/持仓 vs risk_replay 声明 |
| P02 参数台账 | GREEN | accept/params.yaml 与 registry 逐值对撞 |
| P03 策略同质化 | GREEN | 包的天数/类型分布 |
| P04 四本账 | GREEN | recheck.closed == result.closed_count |
| P05 交易日历 | GREEN | 行情最新日 ∈ trade_cal |
| P06 日更九步 | GREEN | 缺口 4 / 连续 3（两数都给） |
| P07 采集限速 | GREEN | 实际间隔 ≥ min_interval |
| P08 f_daily | GREEN | 覆盖最新已收盘交易日 |
| P09 emit_kh | GREEN | 8 键 G 门块齐 |
| P10 裁定诚实 | GREEN | 待老板却 applied=true |
| P11 F 折减 | GREEN | 已按 HR-111 解除 dry + 替代敞口在位 |
| P12 must_carry | GREEN | str 形态不被静默忽略 |
| P13 decision_ref | GREEN | 可回搜 |
| P14 今日盈亏 | GREEN | 看板 vs 真账 |
| P15 F 因子 | GREEN | 当日因子已产出 |
| P16 研发隔离 | GREEN | 切分点隔离 |
| P17 交易通道 | GREEN | 通道声明/快照/派生上限 |
| **P18 草稿隔离（本轮新增）** | **GREEN** | 未校验产物不许进 `c/work`（红绿控制组实测 RED→GREEN） |

> G20 判的是「红有没有被立账」，本轮零红，故无需 PROBE-* 条目；但**新探针本身**是本轮交付物。

**五行实测值**

| card_total | from_backlog | from_packages | distinct_pkg_sha | functional_closures |
|---|---|---|---|---|
| **100** | **26** | **16** | **16** | **8** |

**Milestone（元规则 33：按序不跳）**

| 里程碑 | 本轮结论 | 命令 + 实际 exit code |
|---|---|---|
| M-A 账本自洽 | 未推进（本轮不改账本口径） | `python scripts/check_lost_issues.py` → **exit 0** |
| M-B 参数血缘最小闭环 | **推进**：六段 + 依赖图两条链路落地 | `python scripts/test_param_six.py` → **exit 0**；`python scripts/test_param_graph.py` → **exit 0** |
| M-C 出包线真实化 | 未推进（20 包仍只用 2 种策略） | 见第三问 Q1 |
| M-D 客户看板可交付 | **推进**：A/C/参数三屏各上一块可交付件 | `python scripts/verify_board.py --round 52` → **exit 0**（10/10 页、27/27 真数据、契约缺口 0） |

## 二、本轮真交付（每条都带「入口 → 落盘 → 回读」与反例）

| # | 交付 | 入口 | 反例（真红过） | 复现命令 |
|---|---|---|---|---|
| 1 | **HR-70 工具目录**：`/api/mining/tools` 由 ast 扫 `engine/`+`d/f/` 出 **104 个工具 / 18 个文件**，用途取 docstring、输入取签名、失败后果取真实 `raise` | A 屏「可用工具目录」卡片 | 45 个无 docstring → 显式 `doc_missing`，不手补；`gen_mining_tools.py --check` 手改 json 即 exit 1 | `python scripts/test_mining_and_methods.py`（C1-C3） |
| 2 | **HR-70 链路可视化**：`/api/mining/pipeline` 读 `state/pipeline/<date>.json`，9 步给 status/耗时/行数/产物 mtime/上次成功/上次失败 | A 屏「日更链路」表格 | **移走 `f_daily.parquet` → factors 立刻 `failed` 且点名缺文件**；还原回 ok | 同上（D1-D3） |
| 3 | **HR-71 方法论库**：`/api/c/methods` 出 5 种（原本 404，数据在但没出口=元规则 47 同款） | C 屏方法论库卡片 | 加 `_test_method.yaml` → 6 种；删回 5 种 | 同上（A1-A3） |
| 4 | **HR-71 自由文本兜底**：draft(未校验) → confirm(人工确认) → materialize(落 config 回读一致) | C 屏「用大白话描述」卡片 | 未确认落 config → **409 CONFIRM_REQUIRED**；仓位 150% → **422 SLOT_OUT_OF_RANGE**；<6 字 → 400 | 同上（B0-B4） |
| 5 | **HR-119 参数六段**：`/api/params/six` 六段 + 依赖箭头，抽不到写「缺」 | 参数台「参数说明书」卡片 | `chain.min_order_amount` → ④ 段 `missing=true`、覆盖 4/6 | `python scripts/test_param_six.py`（S1-S4，exit 0） |
| 6 | **NF72 参数依赖图**：`/api/params/graph` 69 节点 / 98 边（实线 declared 92、虚线 co_site 6），可点节点下钻 1 跳 | 参数台 SVG 依赖图 | `?path=zzz` → 400；整句不许混进 dangling（走 `prose_skipped`） | `python scripts/test_param_graph.py`（T1-T5，exit 0） |
| 7 | **P18 探针**（元规则 35 固化）：未校验产物不许占 `c/work` 正式预览位 | `scripts/probes/p18_draft_isolation.py` | 造一份 `unverified=true` 的 config → **RED(exit 1)**；删除 → GREEN(exit 0) | 见 `evidence_r52.json#p18` |
| 8 | **错误体可分支**：`error.error_code` 与 `detail` 同时给业务码 | 所有 4xx | B1/B3 两组用新字段断言 409/422 | `curl '/api/params/six?path=nope.xx'` |

**顺带修掉的两个真 bug（都不是新增功能，是本轮踩出来的）**

1. **未校验 config 抢 C 屏预览**：materialize 原本写 `c/work/<draft_id>/`，而 `adapt_c_preview` 默认取
   `c/work/*/config.json` 里 **mtime 最新**一份 → 老板随口一句描述会把正在问答的预览顶掉，且渲染代码为空。
   已改落 `c/drafts/<id>/config.json`，并固化 P18。
2. **`pairs_with` 是字符串被按字符遍历**：首版依赖图把 `"chain.max_symbol_pos（单票上限）"` 拆成
   `c/h/a/i/n/./…`，凭空生成 **232 条假悬空边**，页面会画出一团噪音。已按「像参数路径才算边」重写，
   实测 dangling 232 → **2**（真缺 2 条：`signal.exclude_cross_border`、`signal.exclude_qdii_name`），
   `prose_skipped=10` 单独计数，T5 锁死。

## 三、三个最贵的问题（每个都带当场命令输出）

**Q1 今天交付客户，客户第一句会骂什么？**

> 「说好的策略库呢？」

```
$ python -c "统计 c/packages/P*/package.json"
strategy_type {'ma_cross': 14, 'breakout': 6}       ← 20 个包只用了 2 种策略
rank/purpose {'official': 15, 'draft': 5}
$ python -c "读 c/templates/registry.yaml"
strategies ['ma_cross', 'breakout', 'pool_rotation']  ← 登记 3 种，pool_rotation 出 0 个包
```

14 个 `ma_cross` 包是同一份配置的复制品（`distinct_pkg_sha=16` 说明配置有 16 种，但**策略**只有 2 种）。
客户第一眼看到的不是「策略工厂」，是「一个策略的 14 个变体」。

**Q2 对外展示的哪个数字最可能是假的？**

> 参数台上「六段覆盖 6/6」这个数。

```
$ curl '/api/params/six?path=chain.max_symbol_pos'   → coverage=6/6
$ python scripts/test_param_six.py
[S3] chain.min_order_amount：output.missing=True coverage=4/6
     全库缺 outputs 的参数 51 条 / 69 条
```

页面选的样例（`max_symbol_pos`）恰好是 18 条有 `outputs` 的之一；真源 `d/param_docs.json` 里
**51/69 条没有输出契约**，④ 段恒为「缺」。抽查样本好看不等于整体达标——这正是「假绿」的经典形态。

**Q3 哪条「已修」最可能是没修的？**

> 本轮我自己判 closed 的 `NF56-HR-56`（日更九步）。

```
$ python scripts/probes/p06_pipeline_state_integrity.py
历史缺口 4 天（其中已登记接受 4 天）/ 当前连续 3 天九步全 ok
已登记接受 4 天：… accept 因 D1 读取全部历史限流登记（含 2026-11-30 修复前 6 条真实违规）无法通过
```

「缺口已接受」≠「缺口已修」。4 天里 `flow/ingest` 是实时步无历史快照（设计如此）、
`accept` 是被历史限流记录卡死——**limiter 修了，但 D1 无豁免机制**，所以这 4 天永远不会变绿。
严格说 HR-56 只满足了「两个数都要给」，不满足「连续 3 日全 ok 然后收口」。已在 `not_reached` 里写明。

## 四、收轮门槛（机械汇总，禁止手填）

| 字段 | 值 | 来源 |
|---|---|---|
| round_elapsed_min | 见 `result_52.json` | `started_at`（14:48:24）至写账时刻，单段连续作业 |
| active_minutes | 同上 | 无排除段、无 sleep（`time_farmed=false`） |
| closed_count | 10 | `len(result.closed)` |
| equivalent_closed | **8** | 2(HR-70)+2(HR-71)+1(HR-119)+1(NF72)+1(P18)+1(错误体) |
| min_per_close | 见 `result_52.json` | active_minutes ÷ closed_count |
| half_step_count | 0 | 无半步混入 |

**门槛判定：`equivalent_closed=8 < 12`，`round_elapsed_min < 70` → 本轮判 `underload` 且 G23 红。**
不申请豁免（三个数里 backlog 未解冻 26、HR 未 applied 50 都不是 0，队列不真空）。

## 五、下轮必须接着做的（已写进 must_carry）

1. `NF89-HR-89`：result_42/43 历史等效数回填（改历史账先备份）。
2. `HR103-HR-103`：四档 λ → 组合敞口**实数**上台面。本轮已实测到关键事实：
   `scripts/bench_exposure_levels.py` 在 7 个交易日上，**reject 路径在 target 0.26 时敞口 0.0%（欠 26pp）**，
   trim 路径贴住 26.0% —— 现行 `mode=trim` 是对的，但这个对比必须进看板，否则没人知道旧路径会一分钱不建仓。
3. `PARAMS-PAGE-GAP`：补 `d/param_docs.json` 的 `outputs`（51 条）。
4. `MC-PKG-POOL`：策略注册表扩到 >2 种，否则 20 个包仍是同一策略的复制品。

## 六、结构闸门（第 7 步，含 G20/G30）

```
.venv/Scripts/python.exe accept/_loop_gate.py --round 52 --json state/loop/gate_52.json
GATE RESULT: FAIL  (PASS=26 WARN=2 FAIL=2)  round=52      → exit 1
```

| 判据 | 结论 | 说明 |
|---|---|---|
| G23 等效交付 ≥12 | **FAIL** | `equivalent_closed=8`（10 条 closed 里 4 条是前轮交付的本轮复验，不计等效） |
| G24 工时 ≥70 分钟 | **FAIL** | `round_elapsed_min=33.1`；闸门实测 backlog 未解冻 26 / HR 未 applied 48 / 探针红 0，队列不真空 |
| G22 单位工时 | WARN | 3.31 分钟/条，高于 2.7（条数少、单条重，不是刷碎活） |
| G26 卡上 blocker | WARN | 剩 `NF89-HR-89` 未闭环；根因同 G24 |
| 其余 26 条 | PASS | 含 G30（两账一致 exit 0）、G27（10 条 closed 全为交付）、G20（探针零红） |

**`round` 不推进（仍记 52），`loop_state.status=gate_failed_wait_next`。**
按协议「闸门 exit=0 才允许 round += 1」，本轮 FAIL 就是 FAIL，不靠改判据转绿。

## 七、看板闭环三步（v2.8.33 · G30）

```
python scripts/backlog_claim.py --round 52      → 认领 TASK-1 / TASK-10，剩 8 条老板亲提待办
python scripts/backlog_receipt.py --round 52 --task TASK-1  --hr HR-70 --status 已完成
python scripts/backlog_receipt.py --round 52 --task TASK-10 --hr HR-71 --status 已完成
python scripts/sync_backlog.py --check          → 应有 7 / 已存在 7 / 缺 0，exit 0
```

[wbs-reply-done]: #
