# 第 18 轮 · REJECT：钱没守住（敞口 299%、佣金两套口径、指令无 trace），账本可改写，看板布局/易用两项 2 分

> 🔴 **基线自算错误**：`selftest.pass(342) + len(failed)[2] = 344 ≠ total(343)`。原因是 `W3 端到端` 报 `ERROR 0/0`——它被 `_selftest_all` 计为一个失败组，却没有任何用例进分母。上一轮 baseline 靠「不把这一组写进 failed」凑平恒等式，本轮按实跑原样抄 2 组，故不成立。已单列 R18-07，不许再用「少写一组」的方式凑平。
>
> 结论：`verify_board.py --round 18` **退出码 0、hard_fail 空**，但六维里**布局合理性 2 分、易用性 2 分**（任一维 ≤2 即不得推进 round）→ **看板不通过，R1-15 保持 open**。全轮判定 **REJECT**。

---

## 我这轮查了什么（覆盖矩阵摘要）

七层全触达，L1–L7 各占一行；层内按「离钱近」排序，42 分钟收工线前已走完，无 `not_reached`。

| 层 | 检查项 | 方法 / 命令 | 判定 | 结果 |
|---|---|---|---|---|
| **L1** | IC 序列独立重算 t | 直接读 `runs/RUN-003/ic/T-0a769c1f3d93.parquet` 的 rank_ic，自己算 mean/std/√n | pass | n=1024，mean=0.016611475… 与 repro_check 逐位一致；t=2.5787 < 3.5 |
| **L1** | 账户权益/敞口从流水重建 | 读 `e/e.db` sim 218 笔逐笔重放，不从 e/metrics 取数 | fail | 现金 **-203,465.8**、市值 305,786.1、权益 102,320.2、**敞口 2.989** |
| **L2** | 行情前沿闸四个日期探针 | `assert_trading_day` 喂 11-19/20/23/25；kh `kline_1d` 读末日对照 | fail | frontier=11-19；11-20、11-23 被拒，而三票 kh 末日都是 11-23 |
| **L2** | promote 缺门草稿 | `scripts/t2_r103_promote_gate.py` | pass | 抛 ContractGap、rank 仍 draft、退出码 3，0 断言未过 |
| **L2** | 组合限额门是否存在 | `grep max_total_pos / max_industry_pos d/` | fail | 两个字段各 **0 命中**；单票门 `max_symbol_pos` 有 28 处 |
| **L3** | 测试集指纹 + 越界行 | `-m accept._test_manifest_check --check`；数 bars.csv 越界行 | fail | 指纹 GREEN（2 文件一致）；bars **693 行**越 2023-12-29，末条 11-13 |
| **L4** | 指令表列 vs 06 §6.3 | 读 `d/out/orders_20261118.csv` 表头；`grep reason_trace` | fail | 缺 5 字段；reason_trace **0 命中**；suppressed_log 无文件 |
| **L4** | 两份健康报告的日期与数据截止 | `diff e/out/health_report.json e/out/2026-11-19/health_report.json` | fail | 只有 date/since 不同；输入流水末日 **11-19**，顶栏写 **11-25** |
| **L5** | 日更补跑与产物分目录 | 读 runs.csv 全部 daily 行；`ls -d d/out/*/` | fail | daily 只有 11-19；d/out **0 个**日期目录 |
| **L5** | 复盘是否吃真实流水 | daily_review 头部渠道统计 vs e.db 渠道分布 | pass | 声明 paper=15、ocr 不参与指标；与库内分布一致 |
| **L6** | 验收条数文档 vs 实跑 | 枚举 check.py 的 rec id；读 `_last_check.json` 41 条 | fail | 文档 **38**（3 处），实跑 **41**（A11 B8 C5 D6 E6 F5） |
| **L6** | 契约引用路径是否存在 | 逐个 `ls` 39 号头部声明的真源/生成器/校验器 | fail | `accept/params.yaml`、`scripts/gen_params_doc.py`、`scripts/audit_consistency.py` **全不存在** |
| **L7** | 看板机器判项 | `verify_board.py --round 18`；退出码实数 | pass | 退出码 **0**、hard_fail=[]、页 9/9、GET 真数据 24/25、桩 0、缺口 0、POST 错位 0、插件 9/9/9、探活自检 8/8 绿、空态 44 处、截图 9/9 |
| **L7** | 三个数字 + 六维评分 | 机器数 + 逐张看 `state/board_shots/round18/*.png` | fail | 桩 0、未接线 **13**、参数溯源 **11/66**；六维 3/2/2/3/3/3 |
| **L7** | 服务常驻与端口探活 | socket 连 8877/8890/8888，0.6s 超时 | fail | 三个端口全 TimeoutError；`/api/overview` 仍 empty |

**L7 三个具体数字（先给数，再给分）**
1. `source=stub` 接口：**0 / 25**（`verify_board` stats.stub_count=0，24 real + 1 empty）。
2. 界面上未接线/置灰的按钮：**13 个**（a/task、a/run、a/stop、a/finalize、b/parse、b/translate、b/verify、b/package、c/mode、c/answer、c/draft、c/finalize、d/liquidate，全部 `NOT_BUILT`，`job_system_built=false`）。
3. 参数可溯源占比：**11 / 66 = 16.7%**（params.png 页头「有出处 11 项 / 无出处 39 项 / 覆盖 27」）。另一套 `state/params_six_fields.json` 自报 `basis 65/65 = 100%`、但 total=65——**两套口径差 54 项**，见 R15-12。

---

## 六维评分（每维附页面位置 + 截图）

| # | 维度 | 分 | 页面位置理由 | 截图 |
|---|---|---|---|---|
| 1 | 美学风格 | **3** | 深底 + 琥珀强调色克制，主按钮统一绿色；但 9 页正文普遍 11–12px（overview 顶部红条与四卡说明几乎贴在一起），`mining/convert` 页下半 55–65% 是纯空底，视觉重心全压在首屏上半 | overview.png / mining.png / convert.png |
| 2 | 布局合理性 | **2** | 9 页顶部都插同一块约 300px 高的「自然语言→全站通用对话」面板，把真正要看的数据挤到折叠线下；`risk.png` 第 3/4/5 节左文右空、`convert.png` 第 2–7 步每行只有左半列有内容；首屏黄金位置（overview 第一屏）被黄条+对话面板占掉 | risk.png / convert.png / overview.png |
| 3 | 易用性 | **2** | `admin.png` 底部「动作控制台」13 项全部写「浏览器里不能执行」，主要任务在界面里一步都走不完；`pitch.png` 只「开始拆解草稿策略」可点，后续 6 步全落到 CLI；`risk.png` 改完阈值要先「保存阈值」再「恢复默认」，两步之间无二次确认 | admin.png / pitch.png / risk.png |
| 4 | 信息清晰度 | **3** | 好的一面：`review.png` 账户表带「元 / % / 笔」单位，`risk.png` 最小下单金额写着「2000 元，10 万本金→单只最多 2 万」；差的一面：overview 四卡四个「今日无数据」只写缺产物、不给补跑入口，params 页同时出现 13,568 与 13,588 两个数 | review.png / risk.png / params.png |
| 5 | 简单易学 | **3** | `help.png` 有 9 页职责表 + 16 条术语 + 颜色/单位规则，新人能自查；但每页顶部黄条与对话面板先出现「HTTP 入口、CLI、dsh 浮层」这类内部词，第一眼劝退 | help.png / overview.png |
| 6 | 参数介绍/标识/解析 | **3** | `params.png` 每行有「特殊档/普通档」徽标与「取了会怎样」，65/65 有 impact、65/65 有 tier；但 66 行里仅 11 行有出处、39 行标「无出处」，佣金/滑点四项在 D 台根本找不到（R16-03），等于关键成本参数无标识 | params.png |

> 判定规则：任一维 ≤2 → 本轮不得推进 round，看板条目保持 open。**布局 2、易用 2** → 看板不通过，R1-15 open。

**看板验收的机器结论**：`verify_board.py --round 18` 退出码 **0**，`hard_fail=[]`。硬要求 1 的机器判项全部达标，但六维人判未达 3 分线——两者不矛盾：机器判「页面能开、接口有真数据」，人判「打开之后能不能干活」。本轮不引用任何开发方自评。

---

## 修好/发现的问题（按离钱远近排序）

### 钱（本节 7 条，其中 T2 5 条；R1-15/R16-05 归 T5 但直接决定钱能否落地）

**R18-01 · blocker · 组合限额两道门根本不存在，账户已透支 20 万、敞口 299%**
`max_total_pos`、`max_industry_pos` 在 `d/` 全仓 **0 命中**（只有单票门 `max_symbol_pos` 28 处）。从 `e/e.db` 的 sim 218 笔独立重放：现金 **-203,465.8**、持仓市值 305,786.1、权益 102,320.2、**敞口 2.989**（健康报告自报 2.9514，量级一致）。11-19 单日 6 笔各约 2 万、合计 99,784，在 10 万本金上仍全部成交；sim 账户 `sh512880` 卖出 800 份而该账户从未买入 → 持仓 **-800**，卖出也没有持仓校验。这不是「门是装饰」，是门没建。

**R17-01 · blocker · 佣金两套口径（0.0003 vs 0.00025）**
`e/config.py:34 COMMISSION_RATE = 0.0003`；C 层生产代码 7 处写死 `0.00025`（`c/kh_plan.py:50/120/130`、`c/build.py:715`、`c/render/render.py:458`、`c/w4/run_kh_c.py:370-371`），其中 `kh_plan.py:130` 还把 `abs(...-0.00025)<1e-12` 写成断言，等于把错值锁死。差 16.7%，直接改所有 kh 回测净收益。

**R18-03 · blocker · 指令表缺 5 个契约字段、reason_trace 全仓 0 实现**
`d/out/orders_20261118.csv` 只有 15 列：`date,code,name,price,w_target,w_capped,amount_target,qty,amount,emitted,suppressed_reason,block_buy,force_liquidate,cap_reason,note`。06 §6.3 要求 `order_id/side/valid_until/audit_id/created_at + reason_trace[]`，缺 5 项；`grep -rn reason_trace d/ ui/` → **0 命中**；`suppressed_log` 也没有文件。按契约原文「缺 reason_trace 的指令视为非法」，现在每一条都是非法指令。

**R18-05 · major · kh 回测本金 1,000,000，与「10 万本金」差 10 倍**
`c/kh_plan.py:87` 默认 `1_000_000.0`，`c/w4/run_kh_c.py:220/277` 同；`e/config.py INIT_CAPITAL=100_000`；`b/_ledger/runs.csv` 每条 KH 记录 note 里都是 `'cash': 1000000.0`。参数主表 #9 写「10 万本金 → 单只最多 2 万」——分母不同，碎单过滤与整手取整全不一样。

**R15-09 · major**：`state/gate_report.json` 不存在，106×8 覆盖矩阵没生成。
**R1-15 / R16-05（T5，但直接影响钱能不能落地）**：13 个动作全 NOT_BUILT，`state/jobs` 不存在。

### 账本、验收与日更（T1，11 条）

**R17-04 · blocker · append-only 账本没有作废机制，也没有「行数只能增」的断言**
`runs.csv` 现 13 条数据行（14 行含表头），表头 8 列**无 status**；`grep runs_voided|voided b/ accept/ scripts/` → **0**；`b/daily.py:87-99 append_row` 只 `open('a')` 追加，写前不记行数、写后不校验。两条 11-06 写入的无效日更（`daily-2026-11-23`、`daily-2026-11-24`，`result_dir=e/out`）仍以 `exit_code=0` 留着；上一轮被删的 7 行在文件里没有任何痕迹。**现在的账本无法区分「没跑过」和「跑坏了被删掉」。**

**R17-05 · blocker · 行情前沿取的是日历生成日**
`_market_frontier()` 返回 `2026-11-19`（`data/trade_cal.meta.json` 的 `end`/`generated_at` 都是 11-19）；kh `kline_1d` 三票 max(time) 都是 **2026-11-23**（510300/510500/159915，1669/1669/1668 行）。`assert_trading_day` 对 11-20、11-23、11-25 全抛 `NotTradingDay`，**两个有数据的交易日被永久挡在门外**。

**R15-02 · blocker**：日更只补了 11-19 一天（21:28 写入，`e/out/2026-11-19` 有 5 个文件）；11-20/11-23 被 R17-05 挡，11-24/11-25 无记录；`d/out` **0 个日期目录**，最新产物仍是 11-18。
**R17-02 · blocker**：6 组里 5 组 0 条，报告头两行 sha256 不一致并写明「本次结果不可采信」，总判定仍 `🟢 通过`。
**R15-05 · major**：契约 sha256 清单 0、diff 备份 0；`_check_baseline.sha256` 仍是 11-17 的 `db3a92…`，当前 check.py 是 `6c7e31…`。
**R18-06 · blocker**：39-参数主表声明的真源 `accept/params.yaml`、生成器 `scripts/gen_params_doc.py`、校验器 `scripts/audit_consistency.py` **三个全不存在** → 该表不可重生成、C13 无比对对象。
**R18-04 · major**：验数条数文档 38（3 处），实跑 41。
**R16-07 / R15-13 / R15-06 / R18-07 · major/minor**：G18 0 实现；报告三处时间互不同；25 条 HR 未标；自检恒等式差 1。

### 测试集与产物（T3/T4）

**R16-13 · major**：`b/batch.py` 仍用 `tail(250)` 当判定窗口，bars.csv 1225 行里 **693 行**越过 2023-12-29，末条 2026-11-13。
**R1-07 · major**：前半已闭环——`accept/_test_manifest.json` 有 2 个文件 sha256，`--check` 输出 `GREEN`；后半仍开：693 行越界。**这是本轮唯一一条被实测推进到「一半闭环」的老账。**
**R18-02 · major**：`e/out/health_report.json`（date=11-25）与 `e/out/2026-11-19/health_report.json` 除 date/since 外**逐位相同**；输入流水 `max(trade_date)=2026-11-19`。同一份计算被盖了两个日期戳。

### 看板（T5）

R1-15（13 动作）、R16-05（作业模型）、R15-07（核验台 1 票 36 行 + **36/36 MISMATCH** + reviewer 全空）、R16-03（成本四项不在台面）、R16-04（13,588 处口径不一致）、R15-12（65/66/234 三分母）、R17-03（overview empty、三端口无监听）、R16-14（反向控制组未执行）、R16-02（开关文字已改对，断言仍 0）。

---

## 我替你做的判断（L2，你随时可以推翻）

1. **看板布局 2 分、易用 2 分**——不是「风格不喜欢」，是 13 个动作在界面里一步都走不完，且每页顶部 300px 给了同一个对话面板。这两项不到 3 分，按 v2.8.1 就是打回重做。
2. **R18-01 判 blocker 而不是「数据脏」**——敞口 299% 是「门没建」，不是缺数据；同一个账户的负持仓也证明卖出链没有校验。
3. **R3-04 仍是 deferred（L3）**——kh 成交价与本地 raw/复权价三套口径互斥（3.497 vs 3.998 vs 4.5233），36/36 MISMATCH 到底算谁错，必须人看一份通达信图才能定。

## 需要你拍板的事（L3，只有 1 条）

**Q03 / R3-04**：khQuant 的成交价基准到底以哪套为准？
- 现在：`reports/kh_fills_check.csv` 36 笔全是 510300.SH，`reviewer/verdict` 三列 36/36 空；`q02_kh_vs_local.csv` 36/36 `MISMATCH`，kh 价 3.497、原始开盘 3.998、复权开盘 4.5233。
- 不管会怎样：所有「kh 与本地一致」的结论都没有人证；一旦上真实资金，无法判断回测收益是策略的还是复权口径的。
- 两个选项：A 由你手动看一份 kh 成交明细 + 通达信图，逐笔核对日期与价格并签字；B 先声明「以 kh 内部复权为准」并把本地对拍改成同口径（但这等于用被测方口径验被测方）。
- 我的建议：A。B 是自己跟自己握手，§7.2 明令禁止。
- 不回复会怎样：R3-04 继续 deferred，下一轮复核仍判 unverifiable，不会自己变绿。

---

## 老板裁定清单执行情况（25 条 applied=false，逐条有落点）

| HR | 本轮处置 | 落点 / 为什么动不了 |
|---|---|---|
| HR-02 | 实测未推进 | R15-02（上游被前沿闸挡）+ R17-04（账本无作废机制，选 A/B 前不能动历史行） |
| HR-04 | 实测未推进 | R15-07：需先定价格基准，reviewer 必须人填 |
| HR-10 | 实测未推进 | R17-02：5 组 0 条仍判绿 |
| HR-12 | 实测未推进 | R15-05：契约指纹清单 0、备份 diff 0 |
| HR-13 | 实测未推进 | R15-06：HR-13a/13b 未拆，仍单条 applied=false |
| HR-15 | **部分推进** | R16-02：文字已改对（`默认 false=永不清仓；true 属人工极端操作`），grep check.py 断言仍 0 条 |
| HR-16 | 实测未推进 | R16-03：D 台 0 个成本键，18/11/66/65 四套分母 |
| HR-17 | 实测未推进 | R16-04：params.png 自报 13,588 处不一致 |
| HR-18 | 实测未推进 | R16-05/R1-15：`/api/job` 0 命中、`state/jobs` 不存在 |
| HR-19 | 实测未推进 | R16-14：反向控制组 0 条；审核方只读，不能自己改页面 |
| HR-23 | 实测未推进 | R1-15：真 job 队列未装，需外部依赖 |
| HR-24 | 实测未推进 | R15-02/R17-05：11-20~11-25 无一条 daily 记录 |
| HR-25 | **部分推进** | `runs.csv` 11-25 12:05 有 Q02 三票回测（510300/510500/159915 各 1 条）；但核验台仍 1 票 → 未闭环 |
| HR-26 | 实测未推进 | R17-02：0 条组仍 🟢 |
| HR-27 | 实测未推进 | R15-05：基线停在 11-17 |
| HR-28 | 实测未推进 | R15-09：gate_report 缺；`retired_trials` 只有 2/8 |
| HR-29 | 实测未推进 | R18-06：basis 虽 65/65，但它要指向的 39 号真源链三个文件全缺 |
| HR-30 | **无法动** | watchlist 真源未接入，补验无对象（R16-03 同源问题） |
| HR-31 | 实测未推进 | `_last_check.json` 只有 A–F 六组，第 7 组「执行成本与健康度」不存在 |
| HR-33 | 实测未推进 | R16-07：G18 实现 0 处 |
| HR-34 | 实测未推进 | R16-13：窗口仍 2026-11-13 |
| HR-35 | 实测未推进 | R16-14/R17-03：未做改坏—还原 |
| HR-36 | 实测未推进 | R15-06：台账无 13a/13b |
| HR-37 | 实测未推进 | R15-13：报告 16:32 / 文件 19:20 / 结果 19:23 |
| HR-39 | 实测未推进 | R17-01：0.0003 与 0.00025 并存 |

> 25 条没有一条被静默略过：要么有本轮实测输出（表内写「实测未推进/部分推进」），要么写清动不了的原因。

---

## 现在的真实状态

- **能跑**：`verify_board.py` 退出码 0；9 页全 200；25 个 GET 里 24 个真数据、0 个桩；promote 缺门会被 ContractGap 拦；测试集指纹 GREEN；复盘吃的是 e.db 真实 paper 流水。
- **不能信**：验收总判定（5 组 0 条仍绿）、账本（可删可改、无作废标记）、日更（只有 11-19，且 11-20/11-23 被错误前沿挡）、指令表（缺 trace，按契约全非法）、参数主表（真源链缺失）。
- **最危险的一条**：sim 账户现金 **-20.35 万**、敞口 **299%**，而 `max_total_pos` 这道门在代码里根本不存在。这不是回测数字，是账户数字。

## 技术明细（可折叠）

- 环境：C 盘 **43.78 GB**（≥5GB 全速）；kh 数据根 present，SH 3280 / SZ 3686 / BJ 0；`kh.exe` present；`d.kh_paths` 输出 `True True`；旧根 grep **0 命中**（T0 本轮无待办）。
- 自检：`-m _selftest_all` → 342/343，失败组 `['W3 端到端','UI 端点接线']`；恒等式差 1（R18-07）。
- 哈希：check.py `6c7e3155b3be`、_selftest_all.py `33fe5dbf9beb`、verify_board.py `c1625631b3cc`。
- 看板探活：`probe_selftest` **已执行**，8/8 绿（"端口被别的程序占着"时能给出否定答案），不是"未执行"。
- 截图：`state/board_shots/round18/` 9 张，全部 22:00 生成；六维评分只用了这 9 张。
- 诚实边界：我无法独立验证 khQuant 本身算得对不对；我能验的只是「策略信号与公式信号是否一致」。这一条已作为 R3-04 挂在 deferred（L3），没有假装验过。

## 本轮 issue 统计

30 条：blocker 12 / major 15 / minor 3（含 deferred 1 条 R3-04）；新发现 7 条（R18-01~07）；carryover 29 条（deferred 不入）。`R1-15`、`R17-04`、`R17-05` 三条按原 id、原 queue_item 原样在册。
