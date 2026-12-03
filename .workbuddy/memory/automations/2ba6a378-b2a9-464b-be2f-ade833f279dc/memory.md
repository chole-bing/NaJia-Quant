# 自动化任务记忆 · 纳佳量化双 Agent 循环

> 任务 ID：`2ba6a378-b2a9-464b-be2f-ade833f279dc`
> 协议：`_AGENT-LOOP/00-循环协议.md` v2.7.4；驱动：`03-自动化任务提示词.md` v2.8.1

## 执行历史（只记高层结论，不存全文）

- **2026-11-25 22:42–23:00 · 第 18 轮第二趟（17′，闸门 17/17 绿，六维三维≤2 仍打回）**
  - 距上趟收工仅 1′、`status=continue` → 全量重跑，上一趟 12 份产物 Copy 到 `archive/round18_pass1_20261125_2242/`。
  - **三项前置全实做**：A = 39 条裁定 / **25 条未闭环**（3 条有推进、22 条有 blocked_reason）；B = `verify_board --round 18` **exit=0 hard_fail=[]**（驱动+审核各跑一次，9 张截图 22:43）；C = `verify_dsh_runtime` **7/7 exit=0**（pid 23144、积压 4/4）。
  - **审核**：33 条（blocker 12/major 17/minor 4），七层 15 项（fail 13/pass 2）；L7 = 桩 0/25、未接线 13、参数溯源 11/66。六维 **3/2/2/3/2/3** → 布局/易用/易学三维 ≤2 → **看板不通过**（与上趟 3/2/2/3/3/3 相比「易学」由 3 掉 2）。
  - **开发（10′）**：闭环 **R17-05**（前沿闸改读 TDX 日线，实测前沿 11-25、11-26 仍挡）、**R17-04**（账本加 status 列、2 行标 voided、append_row 拒写旧表头）；R15-02 **partial 80%**（e/out 五交易日齐、d/out 仍 0 目录）；**DR18-01=A 已补执行并回写 executed=true**（另补 11-20，实测此前无产物、不造重复行）。
  - **复核 32/32（MISSING=[]）**：closed 5（R17-02/R17-05/R17-04/R16-13/R18-10）、still_open 27。**R18-10（指控上趟假闭环）被判「指控不成立」**——默认分支 16:23 已改读 bars_train.csv；两方结论相反，按「重跑为准」采信复核，矛盾已入报告。
  - **闸门首跑 exit=1 唯一红 G14**：6 条 21:06 立的历史豁免被拿**当期 escalate（已改判 L1）**回判 + R16-13 已 closed 记录残留。处置：按 HR-21「裁完即解封」把 15 条整体移入 `frozen_disposition_history`（逐字保留）→ 复跑 **exit=0 PASS=17**。**未改闸门、未改 escalate。此结构病第 2 次复发（第 16 轮 G11 同族），待人裁。**
  - **round 不推进**：闸门绿但六维三维 ≤2（HR-19/红线28）。`round=18`、`status=continue`、`verdict=REJECT`、co 38 条、`frozen_disposition` 清空、无新冻（R18-07 minor 达阈值入 frozen.json 共 18 条）、未熔断。
  - **下一跳（NN 仍 18）**：① 看板三维打回（首屏空态卡、13 按钮、黑话）——不解决 round 永不动；② R15-02 d/out 34 源；③ R16-10 两失败组；④ R17-01 佣金 0.00025 已蔓延 15–20 处；⑤ 复验 R16-13（复核方自跑绿、开发未动）。

- **2026-11-25 21:58–22:41 · 第 18 轮（43′，闸门 exit=1 FAIL=2，round 卡在 18）**
  - 触发时 `status=continue`（heartbeat 21:42，距上轮收工仅 16′）、NN=18 全量。C 盘 43.92GB、kh 双 True。
  - **三项前置全实做**：A = `human_rulings` 实测 39 条 / **25 条未闭环**；B = `verify_board --round 18` **exit=0 hard_fail=[]**、9 张截图（22:00）；C = `verify_dsh_runtime` **7/7 exit=0**（pid 23144 同构建标记、积压 4/4）。
  - **审核（22:00–22:30）**：30 条 issue（blocker 12 / major 15 / minor 3），七层覆盖 15 行全触达，L7 三数 = 桩 0 / 未接线 13 / 参数溯源 11/66。六维 **3/2/2/3/3/3** → **布局 2、易用 2 ≤2 → 看板不通过**（第 17 轮这两维是 3/3，属**尺子变严**而非新缺陷：首屏被约 300px 对话面板占住 + 13 动作全不可点，我亲看 `overview.png` 抽验）。审核方自报 `baseline` 342+2≠343 → 已立 R18-07。
  - **开发（约 8′ 硬盒）**：闭环 **R17-02**（0 条组/完整性告警→总判定改 🔴 不可采信）、R15-02 partial 50%；产出 **DR18-01**（补跑区间 A/B）。
  - **决断 1 条**：DR18-01 选 **A**（只补 11-21~11-25，不重跑 11-19）。实测 `e/out` 仅 11-19/11-25、`d/out` 0 目录、`runs.csv` 14 行末行 daily-2026-11-19 → B 会在账本造同日行（R17-04 同类病）且前置 R17-05 未修。剩 <8′ → 按 §5.6 不唤第二趟，`executed=false` 跨轮存活。
  - **复核（30/30 全覆盖，集合比对 MISSING=[]）**：**closed 3**（R17-02 + 复核方自己跑出的 **R15-13 / R16-13**，我抽验命令输出后采信）、still_open 27；裁定合规 3/3；新发现 **R18-08/R18-09**（均非 L3）。
  - **闸门两次**：首跑 exit=1 FAIL=3（G12/G14/G07）→ 按 verdict 重算 `consecutive_open`（27×+1、3×删）→ **G12 转绿**；终态 **exit=1 PASS=14 WARN=1 FAIL=2**。两条红**都不是开发方欠账**：**G07** 审核方基线自算错（不替它改数字）；**G14** 7 条 `frozen_disposition`（21:06 按 L2+Q10 立）被本轮改判 L1 → 逐条判红。
  - **G14 属新发现的结构病（待人裁）**：拿**当期 escalate** 回判**历史豁免**，审核方每轮可重分级 → 任何一次重分级都会把历史豁免变红，round 从此推不动。与第 16 轮 G11 假红同族（用当期变量验历史记录）。
  - **§6.5.1 又漏一项合法归宿**：`R3-04` 是 `L3+deferred+Q03`，但 `result.deferred` 为空（开发方未重登记）→ 会被判「静默丢弃」。已按「在 Q03」处理，未新增 Q 号，记入报告第六节。
  - **冻结/熔断**：新冻 **R16-07 / R16-10**（frozen.json 共 17 条），**未触发**全局熔断（2<3）。`status=continue`、`verdict=REJECT`、`round=18`、`last_full_check_round=18`、`empty_rounds=0`。
  - **归档**：第 16–18 轮批次 27 份 Copy 到 `archive/batch_r16_r18_20261125/`。
  - **下一跳**：NN 仍 18 同名覆盖。① 5.0 补执行 DR18-01=A → ② R15-02 记账/日期目录 → ③ R17-04 账本禁删行 → ④ R17-05 行情前沿闸 → ⑤ **R18-01（敞口 299%、组合限额门 0 命中）别再被 T1 挤到 rank 13**。

- **2026-11-25 21:19–21:42 · 第 17 轮（23′，闸门 17/17 全绿，round 17→18）**
  - 触发时 `status=continue`（熔断已于 21:06:23 按 HR-21 选项 C 解除）、heartbeat 19:32。NN=17 全量。
  - **审核（5′）**：`verify_board --round 17` exit=0、9 张截图；六维 **4/3/3/3/3/4**（无 ≤2）；21 条 issue（沿用 16 + 新立 R17-01/02/03）；七层矩阵 7 行；must_carry（R1-15）与 9 条解冻项 escalate 均合规。
  - **开发（8′）**：0 条闭环。R15-02 partial 55%（`e/out/2026-11-19/` 日期分目录 + 账本新增 1 行 `DJ-20261125-212815-sim` exit 0）、R1-15 partial 5%（HR-23 选 RQ/Celery 但本机无 redis）。无 decision_request → 5.5/5.6 未启。
  - **复核（9′）**：20/20 全覆盖、**closed 0 / still_open 20**；两条硬发现——**R17-04** 开发方选择性删账（runs.csv 20→13 行，却保留自己 11:06 写的两条无效 daily-2026-11-23/24）、**R17-05** 「行情前沿」闸把日历生成日当行情末日，误拦 11-20/11-23（实测行情到 11-23、fixtures 齐全）。
  - **闸门**：`--round 17` **exit=0，PASS=17 / WARN=0 / FAIL=0** 一次过 → round 17→18。
  - **关键判断（可复议）**：15 条达阈值，其中 7 条本轮新撞线（R1-15/R15-02/R15-07/R16-05/R1-07/R16-13/R16-14，全为 L2 且属「已裁未执行/环境阻塞」）→ 按 `00 §六` 全转 `frozen_disposition` + 新问题单 **Q11**，**未触发 circuit_breaker**。理由：老板 20:59 刚选「裁完即解封」，40 分钟内二次停机会把 18 条裁定继续挡在门外。计数原值全保留。
  - **必读 A**：HR-21、HR-22 回写 applied（带证据），未闭环 27→**25**；HR-23/24/39 补实测 blocked_reason。
  - **钱**：`e/config.py:34 COMMISSION_RATE=0.0003` vs `c/` 8 处硬编码 0.00025（差 20%）本轮未改，记为 R17-01。
  - **下一跳**：NN=18。先修 R17-05（补跑 11-20/11-23，R15-02 可收口）→ 修 R17-04（账本禁删行，改 `status=voided`）→ 按 HR-22 顺序 R15-13→R15-06→R15-05→R16-07→R16-02→R16-03→R16-04。Q11 未回则 R1-15/R16-05 保持 0%。

- **2026-11-25 19:08–19:33 · 第 16 轮「第 6 趟」（25′，闸门绿 + 六维翻分 + 熔断停机）**
  - 触发时 `status=continue`、heartbeat 18:04 → 不跳过。开跑前 8 份产物 Copy 到 `archive/round16_v4_20261125_190756/`；本趟 14 份 Copy 到 `archive/round16_v5_20261125_1933/`。
  - **审核（5′）**：`verify_board` exit=0、`verify_dsh_runtime` exit=0。25 条 issue，沿用原 id。六维 **4/4/3/3/4/4**——上趟唯一 2 分的「信息清晰度」翻 3 分；但另立 R16-17 复发（8877 进程 15:58 启动早于 17:42 修复，线上四卡仍同一句）。
  - **开发第一趟（5′）**：闭环 **R16-17**（重启 8877，pid 15012→2232@19:15:23；health 新增 build_id/build_stale/pid；线上四卡 distinct_subs=4/4、snapshot_id=None）+ **R15-04**（DR16-05=A，A9/A10/A11 红线断言进主表，`--all` 41 条）。**可复用新法：把「文件已改」升级为「进程在跑当前代码」——health 里加 build_id + build_stale。**
  - **决断 1 条**：DR16-06（R15-13）选 A（以 json 为准重渲染），实跑两条证据核 sha/mtime。执行后仍 **partial 70%**（md 头 sha 6c7e3155 ≠ json 9315aa31，因 DR16-05 刚改 check.py）。**未洗绿**。
  - **复核（7′）**：24 条全覆盖（19 open/doing + 5 closed_by_dev 专供 G11 史证）→ **closed 8 / still_open 16 / unverifiable 0**；裁定合规 6/6（DR16-02、DR16-05 属「执行后漂移」）。
  - **闸门**：`--round 16` **exit=0，PASS=16 / WARN=1 / FAIL=0**，一次过，上趟 G11 假红未复发。WARN 仅 G09（DR16-03/04 已裁未执行）。
  - **熔断（本轮关键）**：9 条达阈值（R15-09 9 / R15-05·06·12·13 各 5 / R16-02·03·04·07 各 4）→ 00 §六「连续 3 条冻结 → 全局 paused」，**status=paused、stop_reason=circuit_breaker、paused_since=19:32:39（真实时刻）**。
  - **口径如实留痕**：R16-02/03/04/07 是同一 NN=16 内新立的，「4 轮」含同号重跑抬高 → 写入 `frozen.json.count_inflation_note`，**未当作豁免**。
  - **round 16→17**（闸门 exit=0，推进会保护本趟产物）；`last_round_verdict=REJECT`。
  - **下一跳**：恢复三选一（等 24h 自动降级 / 改 loop_state 三行 / 答 Q09）。恢复后第一优先仍 **R1-15**（13 动作 NOT_BUILT，未被冻结，blocker 5<6）。

- **2026-11-25 17:22–18:09 · 第 16 轮「第 4 趟全量重跑」（47′，闸门首次全绿，round 仍卡在六维 2 分）**
  - 触发时 `status=continue`、heartbeat 17:10 → 不跳过。开跑前把上一趟 11 份产物 Copy 到 `archive/round16_v3_20261125_1721/`。
  - **审核（17:23-17:29，6′）**：`verify_board.py` **exit=0**（页面 9/9、真数据 24/25、POST 键错位 0、动作 13/13 NOT_BUILT、空态词频 44）。六维 **3/3/3/2/3/3**，唯一 2 分=信息清晰度，硬证据=首屏四卡空态逐字同一句（`adapt_overview.py:188-214` 共用 `gate.reason`）。新立 **R16-17** 承载它（上一趟只活在判词里、无 id）。共 25 条，沿用原 id；terminal 5 条（R15-10/11、R16-11/12/15）。
  - **开发（17:41-17:47，6′）**：只闭环 **R16-17**（四卡分支化，`distinct_subs=4/4`，各含 source 文件名+缺失日期+next_cmd）。R1-15/R15-02/R15-04 按既有裁定 A 待执行未起跑。本趟 0 条 L2 → 5.5/5.6 未启。
  - **复核（17:50-17:57）**：25/25 全覆盖，**closed 7**（R16-17/R15-10/R15-11/R16-11/R16-12/R16-15/R16-01）、still_open 18、unverifiable 0。裁定合规 4/5：**DR16-02 的 evidence 过期**（count 2→16，因裁定已执行），按规则相关 issue 仍判 open 并单列 coverage。新发现 2 条：DR16-02 证据过期、`issues_16` 把服务端写成 `ui/api/server.py`（实为 `ui/server.py`）。
  - **闸门**：`--round 16` **exit=0，`GATE RESULT: PASS (PASS=16 WARN=1 FAIL=0)`**，一次过。上一趟的 G11 假红不再复发——**关键修法：复核轮把 5 条 terminal 全部独立重跑并写进 `recheck_16`**（G11 的史证集合包含当轮 recheck 的 closed），这是可复用的解法。
  - **round 不推进**：闸门绿，但六维信息清晰度 2 分（HR-19 老板裁定）。**唯一卡点已闭环**，下一轮重评应能翻分。`round=16`、`status=continue`、`verdict=REJECT`、`co=31`。
  - **问题单**：R16-06（HR-20 运行时残项）命中 6.5.1「A 有、B/C/D 都没有」→ 按 L3 写 **Q09**（浮窗 9 页面按钮 / 端口被占三态要不要就这样算过），文首总览改 7 件。**未洗绿**。
  - **遗留**：`consecutive_open` 13 条 stale id（不在 issues_16 也不在 recheck），保留原值并记 `round16_v4_step7.stale_not_in_issues`；`ruling_16` 5 条仍 executed=false（成本 2–3h/半天/半天）。
  - **下一跳**：NN 仍 16 全量重跑；先重评信息清晰度，再按 DR16-05 → DR16-03 → DR16-04 顺序补执行；`R16-06` 须以 `deferred`+`issue_ref=Q09` 留档。

- **2026-11-25 16:47–17:12 · 第 16 轮「第三次全量重跑」（25′，闸门单红 G11）**
  - 触发时 `status=continue`（上一趟 16:34 已收口），故不跳过、直接全量重跑；NN 仍 16。开跑前把上一趟 11 个产物 Copy 到 `archive/round16_v2_20261125_1647/`。
  - **审核（16:48-16:53，仅 5 分钟）**：24 条 issue；`verify_board.py` exit=0；六维 **易用性 2→3、信息清晰度仍 2**。上轮两条低分理由（绿框假话、可用于当日决策）经独立复核**已修**；判 2 分换成三条新证据：黄条动作数写死 14（实测 13）、页眉三套日期口径（20261125/20261118/SN20261116-07）、三块空态共用一句话。
  - **开发（16:57-17:00 第一段，抓到 driver 纠正令后转向）**：闭环 **R16-11**（动作数改 `items.length`，渲染实测 13，与 verify_board.ACTIONS 集合相等）、**R16-12**（页眉只留 as_of + 产物日，`grep empty-2026`/`SN2026` 均 0）、**R16-15**（check.py 头 36/38 双数删除）；并补出 **DR16-03/04/05**（作业模型 / 逐日补跑 / 红线断言进主表）。**driver 中途发指令覆盖 task_card 排序**（卡 1 是 R1-15 大工程，会把时间吃光），这是本轮最关键的一次干预。
  - **决断（17:08）**：三条各实跑一条证据（`api/job` grep=0、`state/jobs` 不存在、`e/out` 日期目录=0、`零校验`/`PBO` grep=0），**全选 A**；成本 2-3h/半天/半天，未启第二趟，`executed=false` 跨轮存活。
  - **复核（17:07）**：22 条（21 覆盖 + 新提 R16-16），**closed 3 / still_open 19 / unverifiable 0**；R16-16 判「三张方案单无裁定」——17:08 已裁，判词早于裁定落盘，下轮可关。
  - **闸门两次**：首跑 `exit=1 PASS=14 WARN=1 FAIL=2`（G03 幽灵 R15-03/R15-08 + G11 R16-01）；缺口逐条打印后：G03 = 开发方把上趟闭环抄进本趟 result，两条不在本轮 issues 快照 → 移入 `closed_prior_pass`/`prior_pass_records`（内容未改），复跑转绿；**G11 保留红** —— R16-01 是第 16 轮新 id，`result_1..15` 不可能有史证，结构性假红，不洗绿。终态 **`GATE RESULT: FAIL (PASS=15 WARN=1 FAIL=1)`, REALEXIT=1**。
  - **round 不推进**（两条独立理由：闸门 exit=1 + 信息清晰度 2 分）；`status=continue`、`verdict=REJECT`、`consecutive_open` 31 项、`skip_log` 补 `ok`。
  - **新发现**：① 审核方第 6 次写未来时间戳（baseline ts=17:12、报告抬头 17:15，实际落盘 16:52，超前 19-22′），G13 管不到子 Agent 产物；② 信息清晰度第三条（空态共用一句）**没有 issue id**，躲在判词里永远不成为题 → 下轮必须单独立条；③ `03` 仍写「十四项 G01-G14」而脚本 17 项，且必读 A 写「未闭环 13 条」实测 11 条。
  - **下一跳**：NN 仍 16 全量重跑。**唯一门槛 = 审核重打分让信息清晰度 ≥3**（R16-11/12 已复核 closed）。第一优先执行 DR16-05 → DR16-03 → DR16-04（不重拆）。G11 假红待人裁（给 G11 加「同轮上趟归档」史证源，或规定 closed_by_dev 下一轮才许消失），改闸门属 L4 不许自改。

- **2026-11-25 16:20–16:34 · 第 16 轮「接管重跑并跑完」（首次成功接管一个中断轮，14′21″）**
  - **触发时是第 4 次 `reason=running`**（16:18:49，heartbeat 14:35:06，差 103.7′ <125′）。按 03 第 0 步第 2 条字面应再 skip → 但那样会连续第 4 次、且 §10.4「3 次→paused」会把 21 分钟后就能自愈的局面钉成永久 paused。**按老板硬约束 4「不留 running」+ §10.4 的 65′ 异常判据提前接管**，证据：无 loop python 存活、末份 loop 产物 14:48:23 后 88′ 零写入、skip_log 末三行全 running。偏离已写入 `loop_state.round16_takeover`（含 deviation 字段），报告首段自陈。
  - **不重出题**：沿用 14:45 的 23 条 `issues_16`。中断前 4 份产物 Copy 到 `archive/round16_aborted_20261125_1626/`。
  - 开发第一趟 5′：闭环 **R16-01**（日历过期→stale + `calendar_expired` + `as_of` 取三块最早 + `as_of_range`）、**R15-03**（bars_train 缺失抛 BarsConfigError）。5.5 裁 **DR16-01=A / DR16-02=A**（驱动自跑 `-m d.trade_cal --info` exit=0；grep 证 w_min 全仓 2 处命中全在 admin 元数据、业务 0 读取）。第二趟执行两条并回写 `executed=true`（16:30:14），R16-02 → **partial 90%**。
  - 复核 **23/23 全覆盖**：closed 5（R15-03/08/10/11/R16-01）/ still_open 18 / unverifiable 0；裁定合规 2/2。
  - **闸门两次跑**：首跑 **exit=1，唯一红项 G05**（`R16-01/R16-02 request_id= 不存在`）。缺口逐条打印后归因=我的 `ruling_16.json` 缺 `request_id`（决策请求 id 是 DR16-01/02），补字段重跑 → **exit=0 PASS=17/17**。未改闸门、未洗绿。
  - **round 不推进**：闸门绿，但六维「易用性 2 / 信息清晰度 2」→ 按老板 14:0x 打回重做，`round=16`、`verdict=REJECT`、`status=continue`。
  - **新发现（下轮必处理）**：① 03 §7 文字写「十四项 G01–G14」，脚本实跑 **17 项**（G15/G16/G17）→ 文档未同步，本轮按脚本 17 报数；② `consecutive_open` 挂着 10 条 issues_16 里已不存在的幽灵 id（R1-07:9 / R3-04:8 / HR-02:2 等），未补记也未删，需下轮审核方交代；③ 复核方报 `_selftest_all` 分母 **370→343**、失败组新增「W3 端到端」，未定位。
  - 冻结 2 条（R15-09 major 6、R13-03 minor 2），无新增、未熔断。13 条 HR 全部有交代（HR-14 实质推进但无独立证据不标 applied）。C 盘 46.0→46.0GB。
  - **下一轮 NN 仍 16**，全量重跑并同名覆盖；覆盖前先 Copy 到 `archive/round16_v2_*`。第一优先是把看板两维打到 ≥3（首屏黄条 vs 绿框、`as_of` 徽标 vs「可用于当日决策」）——闸门已全绿，卡 round 的只剩这一件。

- **2026-11-25 16:07 · 第 16 轮「跳过」（reason=running，连续第 3 次，未唤任何子 Agent）**
  - 读 `loop_state`：`round=16 / status=running / heartbeat_at=14:35:06`，差 **91′29″ < 125′** → 第 0 步第 2 条跳过。`skip_log` 追加 `running`@16:07:46（第 20 行，无空行）；末两行均 `running`（在跑类，非异常类）→ 不触发 skip_twice。
  - **闸门按要求跑完了，两次**：`--round 16` → **exit=2 [FATAL] 缺 result_16.json**；`--round 15`（上一完成轮对照）→ **exit=0 GATE RESULT: PASS（PASS=17 WARN=0 FAIL=0，G01–G17 全绿）**。按退出码 → **round 不推进，保持 16**。未加 `--json`，不留误导性闸门文件；诊断存 `E:\_NAJIA_TMP\skip16_1607_diag.txt`。
  - **关键判断**：`--round 16` 的 exit=2 **不按 `agent_failed` 收口** —— 03 第 7 步 v2.7.5 补充明确「不许对着尚未产出产物的本轮跑，那必然 exit=2，会把一次正常开跑误判成 agent_failed」。本轮是「跳过」，不是「跑完收口」，故只作诊断。
  - **第 3 次连续 running 的口径冲突（新发现，需人裁）**：`00 §10.4` 写「`reason=running` 连续 3 次 → `paused`」，而 `03` 第 0 步第 2 条的**动作列**只把 `paused` 绑给「末两行都是异常类」，`running` 属在跑类、永不触发。**本次按 03 动作列判：不 paused，只输出醒目块。** 理由：接管 ETA=14:35:06+125′=**16:40:06**，提前 34 分钟 pause 会把一个 34 分钟后自愈的问题变成「必须人改 JSON 才能恢复」的永久停摆。此为驱动判断，已在报告首段写明，可复议。
  - 现场复核：第 16 轮产物仍是 4 在 5 缺（`issues_16`14:45 / `task_card_16`14:43 / `report_16-audit`14:48 / `baseline`14:46；`result/evidence/recheck/ruling/decision_request_16` 全缺）；无 round16 相关 python 存活；备份 `archive\round16_aborted_20261125_1554\` 在位。
  - **必读 A/B/C 三项前置都过了**：A = `human_rulings.json` 20 条、**applied=false 仍 13 条**（HR-02/04/09/10/12/13/14/15/16/17/18/19/20，与 03 表逐条一致，`updated_at` 仍 14:57:02）；B = 本轮不唤审核 Agent 故 `verify_board` 未跑，**沿用第 16 轮审核结论：REJECT，六维「易用性 2 / 信息清晰度 2」→ 即使跑完也不得推进 round**；C = `verify_dsh_runtime.py` **本次实跑 exit=0 七项全过**（pid 23144、构建标记 `27488B b20261125-1440-identity-probe+ticket-worker+3state`、四路由、工单消费者、status 8 字段、skills 5、心跳 16:07:44、积压 4/4 已回执）→ HR-20 运行时证据齐，`applied` 仍须审核 Agent 判。
  - 体检：C 盘 **45.24GB**（>5GB 全速）、kh 双 True。顺手看到 **两个 `-m ui.server --port 8877` 进程**（PID 29088 用 quant\.venv、15012 用 E:\python\3.12.10，同 15:58:24 启动）—— 同端口双实例，属 HR-20「端口被占」族的现实样本，未处置。
  - **下一跳**：16:40:06 之后任何触发走第 0 步第 3 条（疑似异常中断 → `continue`）接管，NN 仍 16、同名覆盖；**直接复用已出的 23 条 issue，不要重新出题**；`must_carry` 仍 `R1-15`（G17 会查）。接管前先确认备份仍在。

- **2026-11-25 15:54 · 第 16 轮「跳过」（reason=running，连续第 2 次，未唤任何子 Agent）**
  - 03 v2.8.1。读 `loop_state`：`round=16 / status=running / heartbeat_at=14:35:06`，差 78′<125′ → 第 0 步第 2 条**跳过**。`skip_log` 追加 `running`@15:53:54；末两行均 `running` → 不满足 skip_twice。连续 running=2（§10.4 阈值 3），**未 paused**。顺手清掉了上轮 AppendAllText 留下的 1 行空行（现 19 行）。
  - **在本轮首次把闸门真跑了**（用户强制要求「第 7 步闸门必须跑完、以退出码定 round」）：`--round 16` → **exit=2 [FATAL] 缺 result_16.json**；`--round 15`（上一完成轮）→ **exit=0 PASS=17 WARN=0 FAIL=0**，G01–G17 全绿 → 证明**闸门没坏**，红的是本轮产物不全。两份均未加 `--json`，不留误导性闸门文件；16 的输出存 `E:\_NAJIA_TMP\gate16_diag.txt`。
  - 现场确认第 16 轮**死于开发阶段**：仅有 `issues_16`(14:45)+`task_card_16`(14:43)+`report_16-audit`(14:48)+`baseline`(14:46)；`result_16/evidence_16/recheck_16/ruling_16/decision_request_16` 全缺；无 `_final_check.py`/`check.py` 存活进程。
  - **主动保护**：上述 4 份 Copy 到 `archive\round16_aborted_20261125_1554\`（含 `_README.txt` 写明来由）→ 下轮同名覆盖不丢审核方的 23 条问题。
  - **故意不改 `loop_state`**（不刷 `heartbeat_at`）——刷了会把 125′ 接管计时器每小时重置，永远接管不了。故 `status` 仍 `running`。
  - **下一跳自动接管**：心跳 14:35:06 + 125′ = **16:40:06** 之后任何触发走第 0 步第 3 条（疑似异常中断 → `continue`），NN 仍 16，同名覆盖。**直接复用已出的 23 条 issue，不要重新出题**；`must_carry` 仍为 `R1-15`（G17 会查）。
  - 顺手核了两笔：`human_rulings.json` 未闭环 **13 条**（HR-02/04/09/10/12/13/14/15/16/17/18/19/20，与 03 必读 A 表逐条一致）；该文件 15:19:21 被重写过一次，但 `applied` 状态零变化、`updated_at` 仍是 14:57:02 → **来源不明，未下结论**。C 盘 33.73GB。

- **2026-11-25 15:41 · 第 16 轮「跳过」（reason=running，未唤任何子 Agent）**
  - 读 `loop_state`：`round=16 / status=running / heartbeat_at=14:35:06`，与此刻差 67 分钟 < 125 分钟锁窗口 → 按 03 第 0 步第 2 条**跳过**：只往 `skip_log.csv` 追加 `running` 行（15:43:09），未改 `loop_state`、未调第 0.5 步（该两条不满足 skip_twice：末两行为 `ok@14:02` + `running@15:43`）。连续 `running` 计数=1（§10.4 阈值 3），不触发 paused。
  - 现场：第 16 轮**审核已完成**（task_card 14:43 / issues_16 23 条 14:45 / baseline 14:46 / report_16-audit 14:48），判 **REJECT**；看板六维「易用性」「信息清晰度」各 2 分 → 按老板 14:0x 裁定**不得推进 round**；R16-10（blocker）369/370，`UI 端点接线` 组红。
  - 开发方产物 **0 份**（`result_16` / `evidence_16` / `decision_request_16` 全缺），`E:\_NAJIA_TMP\_final_check.py` 停在 14:59、之后无 python 进程 → 第 16 轮在**开发阶段中断**，不是跑到一半还在跑。
  - `human_rulings.json` 于 15:19:21 被写过一次，但 `rulings[].applied` 状态未变（HR-14~HR-20 仍全 false）→ 来源不明，需人确认是否本人操作。
  - **下一轮注意**：16:41 之后的触发将因心跳 ≥125 分钟走第 0 步第 3 条（疑似异常中断→`continue` 接管），NN 仍为 16，会**同名覆盖** `issues_16` / `task_card_16` / `report_16-audit` → 接管前先 Copy 到 `archive\round16_aborted_*`；并直接复用已出的 23 条 issue，不要重新出题。

- **2026-11-24 20:54–20:58 · 第 4 轮「未跑就停」（距上轮收工仅 3′12″）**
  - 体检 C 23.69GB / kh 双 True。NN=4（慢轮），但**未唤任何子 Agent**。
  - 先复跑闸门 `--round 4` → **exit=1**，红项与上轮逐字相同（G02 缺 R1-11/R1-12/R2-01），确认 **G02 未修**。
  - 实测三条归属：`issues_4` 里均为 `status=closed_by_dev`，不在 `open/doing` 集合（G08 已 PASS 覆盖 19 条）→ 确认是分类缺归宿的假警报。闸门 `ids_of` 同时认 `id`/`issue_id`，非键名 bug。
  - **判定：硬跑会覆盖 issues_4 / recheck_4 / result_4 / evidence_4 / ruling_4（5 条已裁未执行 DR4-01…05）与全部 report_4-\***，且 5.0 会再次补执行 ruling_3 的 DR3-01/DR3-02（DR3-02 已 partial 30%，会重复改）。
  - **按第 0.5 步停下**：`status=paused`、`stop_reason=agent_failed`、`paused_since=20:56:32`，`round` 保持 4、`last_round_verdict` 保留 REJECT（未伪造新 verdict）。拒绝写 `round4_silent_dropped` 洗绿。
  - 产出：`report_4-pause.md`（醒目块+证据链+G02 补丁草案+恢复步骤）；`问题单` 新增 **Q04**（3→4 件），二选一 A 改 3 行判据 / B 禁审核方写回老问题；`skip_log` 记 `agent_failed`；`loop_state` 加 `pause_note`。
  - 未改任何代码、未动编号型产物（终验 mtime 全部 ≤20:52:28）。

- **2026-11-24 20:21–20:52 · 第 4 轮（慢轮，首次全量七层 + 首次闸门判红）**
  - 慢轮判定 4%3==1 且 4−1>=3；`last_full_check_round` 写 4。体检 C 23.75GB / kh 双 True。
  - 审核出题：`issues_4.json` 22 条（blocker 6 / major 16，新增 1 条 R4-01 检查器哈希漂移）、`baseline.json`（本机实跑 356/356，首次非引用开发方数字）、coverage 30（11 pass / 19 fail）。
  - 开发第一趟：5.0 补执行 `ruling_3`（DR3-01 出 automation_plan 标 blocked_by_permission；DR3-02 被裁定自带前置条件阻塞，记 partial 30%，未动 check.py）。声称闭环 R1-16、R1-13；驳回 R1-17；2 条 L3 记 deferred；拆 5 条 L2。
  - **决断**：实跑 8 条证据（哈希对比 / 包键集合 / kh_plan end_time / G8 计数 / 登记行 / results=38）后逐条裁 A/A/A/A/A，写 `ruling_4.json`，`executed=false`。0 条 fallback。
  - **5.6 未执行（有意）**：5.5 到 20:50，若再唤第二趟会挤掉复核轮 → 按红线 9 保复核，裁定跨轮存活。
  - 复核轮：`recheck_4.json` 19 条全覆盖，**closed 0 / still_open 19**（开发方自称闭环的 R1-16、R1-13 均被打回）；裁定合规 5/5；新发现 3 条（日历断裂、新注数字即刻过期、QDII 实为 5 只）。
  - **闸门 exit=1（G02）**：判「静默丢弃 R1-11/R1-12/R2-01」。实为假警报——三条在 issues 快照里本就是 `closed_by_dev` 且本轮审核已复验，G02 的 handled 集合只取 result，故结构性判红。**未补记洗绿，round 保持 4 未推进**，交人裁。
  - 收口：`round=4`、`status=continue`、`last_round_verdict=REJECT`；`consecutive_open` 19 条（最高 3，未达 6/4/2）；R1-11/R1-12 已闭环删除；queue_state T0–T5=doing、T6=todo；skip_log 补本轮 ok；archive 批次快照 r1–r3 共 26 文件。

## 本轮查出的协议/执行问题（下一轮要盯）

- **G02 缺一条合法归宿 → round 结构上无法推进**：`closed_by_dev` 且当轮审核已复验的条目不在 closed/partial/deferred/rejected 任何一类。不修则每小时重跑第 4 轮并覆盖同名产物。属 `00 §十五-7` 同族病，需人裁二选一（改 G02 判据 / 禁止审核方重复列入已闭环条目）。
- **`ruling` 连续两轮 `executed=false`**（ruling_3、ruling_4）→ 03 §5.0 要求标红「时间盒不足或第二轮唤起被系统性跳过」。根因是慢轮里审核+开发已吃掉 ~21 分钟，决断后只剩 11 分钟，不足以既执行 5 条又跑复核。要么把快/慢轮盒子再放宽，要么把 5.6 拆成独立轮。
- **第 3 轮漏写 `skip_log.csv` 的 `ok` 行**（本轮未替它补，补写等于伪造时间戳）。
- **审核方时间戳仍会漂**：baseline.ts 20:29:39 与文件落盘 20:31:39 差 2 分钟，尚可接受但需继续盯。

## 下一轮起步注意

- **当前是 paused（agent_failed），自动化再触发会走第 0 步第 5 条直接退出**，不会烧轮。恢复需人把 `loop_state.json` 的 `status` 改 `continue`、`stop_reason`/`paused_since` 置 null。
- **恢复前必须确认 G02 已修**（判据：`accept\_loop_gate.py --round 4` 是否 exit=0）。未修就放行 = 立刻回到「每小时覆盖一次」的循环。修法二选一见 `问题单 Q04`，补丁草案在 `report_4-pause.md` 第四节。
- 放行后第 5 步第一优先仍是：`ruling_4.json` 的 `executed=false` → 5.0 补执行 5 条（DR4-01…05）。DR4-01 只写 pending signoff、**不许更新 `_check_baseline.sha256`**。
- `DR3-01`（日更 automation）仍未建：`blocked_on_env`（会话带角色设定会写入错误 expertId），须在无专家会话里建。
- `frozen.json` 仍不存在，不是缺件（无 issue 达阈值）。
- 触发异常待查：20:51:24 收工、20:54:36 又触发（间隔 3 分钟），不符合 1 小时单触发器。恢复前建议先看自动化面板是否有多余触发器。

- **2026-11-24 17:33–18:01 · 第 2 轮（快轮，首次跑通 v2.7 决断链）**
  - 读状态 `round=2 / last_full_check_round=1` → 快轮。审核出 19 条（17 carryover + R2-01/R2-02），开发只闭环 R1-02，出 1 条决策请求；裁 `choose=A`（基线分母 330→356 认作合法增长）+ 3 条 constraints；`executed=false`，5.6 未执行。
  - 问题单首次产生 Q01、Q02；复核 19 项 → closed 2 / still_open 17。
  - 收口 `round=3`、`last_round_verdict=REJECT`、`consecutive_open` 16 条各 1。

- **2026-11-24 16:05–16:41 · 第 1 轮（慢轮）**
  - 状态文件不存在 → 初始化 round=1；审核 18 条（6 blocker + 12 major）；开发只闭环 R1-01（新建 `d/kh_paths.py`，6 处硬编码清零）；复核 18 项 → 1 closed / 17 still_open。
  - 收口 `round=2`、`last_full_check_round=1`、`queue_state` T0–T5=doing / T6=todo。

- **2026-11-25 23:23–23:46 · 第 19 轮（backbone 首轮，M1 完成，round 19→20）**
  - 换挡生效：读 `loop_state.mode=backbone`（HR-40），只做 M1、六维不打分、闸门仅记账体检；推进按里程碑验收命令退出码（§〇.1 覆盖 prompt 里「闸门退出码定 round」那句）。
  - 三项前置全实做：A=40 条/25 未闭环（逐条归宿写入 issues_19.human_rulings_accounted）；B=verify_board --round 19 exit=0、9 截图、13/13 NOT_BUILT；C=verify_dsh_runtime 7/7 exit=0。
  - M1 四验收全绿：audit=0（新增第 5 判据，控制组红→还原绿）、gen_params_doc --check=0（65/65）、真代码 0.00025=0 / 1000000=0（全量 90/67 为历史留档）、gate_report=65/65；实跑佣金 0.0003、本金 100000.0。
  - 决断 DR19-01=A_extend_audit_scan_c（三条实测证据），第二趟执行+回写 executed=true。复核 7/7：closed 5 / still_open 2（R1-15 属 M4；R16-04 三份历史包 sha 待 M6）。闸门终态 PASS=17/FAIL=0/exit=0。
  - **可复用修法**：闸门读 `decision_request.requests[].id` 与 `ruling.rulings`+顶层 `executed`；两份产物原写扁平结构导致 G05/G09 空跑，按 00 §2.9 包好后才真正生效。历史 ruling_18 同病未动，待人裁。
  - 下一跳 NN=20、backbone.next=M2（组合限额与持仓风控）；R16-04 历史包 sha 留到 M6。备份 `E://_NAJIA_TMP//audit_consistency.py.bak_r19_20261125-233743`；C 盘 44.50→44.26GB。
