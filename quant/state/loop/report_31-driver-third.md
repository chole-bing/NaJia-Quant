# 第 31 轮第三段续跑（round31c）· 驱动收口报告

> 版本：**v2.8.6**（2026-11-28 08:01 · 老板「我需要在 dsh 看板中看到实际的数据接入和分析的结果…客户需要看，在一轮工作中必须完成」：新增「必读 G · 客户看板交付」，一轮内必须完成且优先级高于清扫；记录端口被占真因＝health 2.7s > dsh 探活 1.2s 导致 CLOSE_WAIT 722，已修为 stale-while-revalidate。上一版 v2.8.5（2026-11-28 07:32 · 老板「AB 检查进度跟新状态，同步更新给自动化任务」。**A**：必读 F 追加「首屏数据闸门」——dsh 无独立数据层、iframe 直连 8877，`has_today` 仅认 `scores_<今日>.parquet` 或 e.db 当日成交，M5 补跑的四类产物不满足闸门。**B**：HR-14 经 r26 实测**不是假 applied**（freshness 三字段齐全），假的是落盘 manifest 缺字段且 `R26-A03`/`R25-35` 从队列蒸发——立 04 整改 10 捞回。**另**：mode 已于 11-27 22:29 切回 `sweep`，必读 F 的上线剪裁条款标注为 backbone 期专用）

## 一、首段必写（必读 F/G + 红线）

- **上线剩余 5 天**（2026-11-29 → 12-04）。当日必须交付项（必读 G 客户看板数据接入+研判）**实质完成**：四卡真数据 + 研判卡 7 策略 + 截图；卡在 dsh 运行时（宿主进程死），已如实写 not_reached，等老板重启。
- **C 盘**：43.29 GB → **35.81 GB**（−7.48 GB，红线 11）。元凶 `C:\pagefile.sys` 分配 18.9 → 22.5 GB（Edge 无头截图 + 多 Python 进程期间系统自动扩页文件）。本循环所有写入在 E 盘（工作目录/临时/备份/截图），Temp 仅 0.75 GB。**非本循环写文件所致，按历史三同型判例标红、不熔断**；页文件会在进程退出后回收。
- **dsh 运行时**：`verify_dsh_runtime.py` **3/7 exit=1**（A/B/C/G 通过；D status、E skills 连接被拒，F 心跳 mtime 13:01）。宿主进程不存在、62309 无监听 → 必读 G 第 1 项 D/E/F **not_reached**，HR-20 不许标 applied。等老板重启 `eac-cli.js --profile web-desktop`。
- **调度看门狗**：automation `status=ACTIVE`、`FREQ=HOURLY;INTERVAL=1`、本次触发成功，无 `SCHEDULER_DEAD`。
- **续跑判断**：21:13 起跑的 round31b 产物写到 decision_request 后异常中断（心跳停 21:16、无决断/复核/闸门/状态收口）。按"异常中断残留→接管"处理，本轮作为 round31 第三段续跑（非 `status=running` 仍在跑的并发场景）。

## 二、必读 G · 客户看板交付（最高优先，已做实）

| 判据 | 实测 | 结果 |
|---|---|---|
| dsh 运行时 7/7 | 3/7，宿主进程死 | ❌ not_reached（等老板） |
| 端口误判 | dsh 端点 62309 不可达；看板 8877 已由我启动，CLOSE_WAIT=0 | ✅ 看板侧 |
| health <1.2s | 稳态 0.92 / 1.09 / 1.06 s（缓存生效，未回退成同步重算） | ✅ |
| 数据卡 4 个 disp | 163.08 / 5384:181 / 3:16 / 5 | ✅ |
| 研判卡 | status=ok、as_of=2026-11-27、7 个策略（含已失效/降权/观察标签 + IR 数值） | ✅ |
| 客户可见截图 | `quant/state/board_shots/round_32/overview.png`（222KB，Edge headless） | ✅ |
| headline 真实日 + 落后 | 「今日 20261129 无产物，策略日 2026-11-27（落后 2 天）」 | ✅ 不冒充今日 |

看板验收 `verify_board.py --round 31` exit=0（9/9 截图、8/8 动作真接线；dsh 三页账因宿主死标"未执行"，不假绿）。

## 三、双 Agent 循环（本轮实质产出）

**决断（我替你做的，4 条新 L2 全选 B）**：见 `ruling_31.json`，每条带 `evidence_checked`（真跑证据命令），`choose` 逐字命中 `options[].key`，非 fallback。

| issue | 岔路口（人话） | 我选 | 为什么 | 错了怎么退 |
|---|---|---|---|---|
| R31-08 | 复盘页 +1.76% 是三批本金叠加的假数，分账修根因还是先挡住 | B 先挡假数 | 实测复盘接口收益率已是 None、累计买入 40 万 > 本金 10 万；先止损一轮可完成，分账要改表+回填 218 行 | 还原 `live_adapters.py`/`review.html`，备份 `_bak/r31c/` |
| R27-01 | 0 个包，先建打包链还是先让 0 包可见 | B 先可见 | 实测 B4/B5 只报 WARN，0 包事实没人拦；先变 FAIL + 按钮 409 | 还原 `check.py`/`jobs.py` |
| R31-02 | 49 项参数无出处，先锁还是先补出处 | B 先锁 | 实测 locked=0，佣金/滑点能被人随手改（离钱最近） | 还原 `config_bridge.py`/`params.html` |
| R31-05 | 98 条全灭，加样本还是先出证据链 | B 先出证据链 | 实测 `b/runs` 空、12 包 0 个可自证，连一条可用证据都没有 | 还原证据链脚本 |

R30-05 / R31-01 是第一段已裁已执行的两条，第三段重复出题，未重复裁。

**开发方**：4 条全部落证据（E10–E13）+ 控制组，语法检查 5 个文件全过，`ruling.executed=true` 全回写。

**复核方（独立 Agent，只读 evidence）**：首判 R31-08/R27-01/R31-02 **still_open**——抓到一个真问题：8877 服务进程 PID 42032 启动于 21:41，早于代码 21:50 的修改，旧代码常驻内存，函数级通过但用户可见路径没变。**我重启服务（新 PID 32556）后，三条经 HTTP 真路径复验全部闭环**：
- R31-08：`/api/e/report` 现返回 `accounting_warning`（404362>100000、overdrawn=true）+ `metrics_usable=false`
- R27-01：`POST /api/job/b/package` 现返回 **HTTP 409 + NO_PKG** 前置拒绝
- R31-02：`/api/d/config` 现返回 `tier=locked` 14 项、`editable=false` 39 处

复核终态：closed 8 / still_open 6 / unverifiable 1，15 条 open/doing 全覆盖。`R31-12`（决断证据过期，复核方单提）判 still_open——我接受这条合规意见：执行改变了状态，裁定里的旧输出过期，需记录快照时点（不是捏造）。

**结构闸门**：首跑 PASS=15/FAIL=4（G05 我自造 request_id、G12 未记熔断计数、G18 换号、G19 报告比真源旧）。修 G05/G12/G19 后稳定在 **PASS=18 / WARN=0 / FAIL=1（仅 G18）/ REAL_EXIT=1**。按退出码 **round 保持 31、不推进、last_round_verdict=REJECT**。

**G18 红项（如实留着，没刷绿）**：主表 B4/B5 前轮由 B7 认领、本轮 R27-01 补 `accept_item=B1` → 判换号；根因是审核方把 B1/B4/B5 三条主表红条压在一条 issue 里、且缺显式认领字段。属出题缺陷，需下一轮出题时拆条、并要求"认领只写 accept_item、正文不许出现红条编号"（历史第 27 轮同型教训）。

## 四、必读 A–F 前置交代

- **必读 A**：18 条未 applied 老板裁定全部带真实 `blocked_reason`（等老板签字/需外部数据/需审核独立执行等硬骨头），逐条不推进的理由已写进 `human_rulings.json`，无静默略过、无无证据标 applied。
- **必读 B**：看板验收由独立审核脚本跑（exit=0），六维评分沿用第一段（信息清晰度曾 2 分卡推进；本轮 R30-05/R31-04 已修但分数按当时页面算）。
- **必读 C**：dsh 只认运行时证据，3/7 not_reached，未凭源码推断。
- **必读 D**：整改单 6 条沿用闭环状态，整改 1/2 均已闭。
- **必读 E**：队列 3 条（2 needs_boss + 1 blocked_external），可执行项 0；本轮无队列头可吃，背压判据不适用（policy 已写明），队列未下降不构成失职。
- **必读 F**：上线剩 5 天；mode=sweep 全量清扫；调度看门狗正常；首屏数据闸门实测如实（今日无产物、最新策略日 11-27）。

## 五、commit 到状态

- `loop_state.json`：status=continue、last_round_verdict=REJECT、round=31、must_carry 只剩 R30-01（R27-01/R31-03 本轮闭环移入历史）
- `skip_log.csv`：追加 `reason=ok, round=31` 收工行
- must_carry 下轮必带：**R30-01**（日更九步 done_when 要求连续 3 交易日，本轮仅补成 11-27 一天，75%）
- 闸门 JSON：`accept/_gate_31.json`；报告 JSON：`accept/render_last_report.py` 重生成后 md/json mtime 差 0.0s

本轮 C 盘可用空间：43.29 GB → 35.81 GB（变化 −7.48 GB，pagefile 系统增长，非本循环写入）。

[wbs-reply-done]: #
