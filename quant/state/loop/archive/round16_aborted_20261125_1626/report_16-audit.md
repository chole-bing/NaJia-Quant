# 第 16 轮 · 审核报告（出题轮）

**协议版本 v2.8.1** ｜ 审核方：audit16（只读）｜ 出具时间：2026-11-25 14:47（系统时间 `Get-Date -Format o`）
**一句话结论：REJECT。** 看板机器项全绿，但页面在替你撒谎——它写着「可用于当日决策」，而它用的数据是四个交易日前的；同一屏还同时挂着「14 个动作没有 HTTP 入口」和「已打通 13 个可点击动作」两个相反的结论。六维里「易用性」「信息清晰度」各 2 分，按老板 14:0x 的裁定，本轮不得推进 round，看板条目保持 open。

---

## 0. 第 0 步：机器可判（不通过就不许打分）

**命令**：`cd quant; .venv\Scripts\python.exe scripts\verify_board.py --round 16`
**退出码：0**（`hard_fail = []`，`ok = true`，`checked_at = 2026-11-25T14:35:53+08:00`）

| # | 机器可判项 | 实测数字 | 判读 |
|---|---|---|---|
| 1 | 页面可达 | 9 / 9（全部 200，正文 13,155–67,589 B） | 通 |
| 2 | 接口真数据 | **24 / 25 `source=real`，桩 0**，唯一 `empty` 是 `/api/overview` | 通（空的那条是当日无 scores 产物，属数据缺失，见 §3 第 4 维） |
| 3 | 契约缺口（前端调用 vs 后端 ROUTES） | **0**（注册 49 / 调用 47） | 通 |
| 4 | POST 键对账 | **错位 0**（适配器键 26 / POST 路由 26） | 通 |
| 5 | 插件三页账 | 后端 9 / dsh 浮层 9 / 看板导航 9 | 通（源码侧；运行时未验，见 §5） |
| 6 | 身份探活自检 | 通过（端口被占时判否） | 通，**属已执行态**，不是「未执行」 |
| 7 | 动作作业 | **13 / 13 全 `NOT_BUILT`** | 红 → 见 R16-05 |
| 8 | 空态词频 | 44 处（overview 单页 19 处） | 红 → 见 §3 第 4 维 |
| 9 | 截图 | 9 / 9 → `quant/state/board_shots/round16/` | 齐 |

**追加自检（审核方独立跑）**：`.venv\Scripts\python.exe -m _selftest_all` → **合计 369/370，失败组 `['UI 端点接线']`，EXIT=1**（上一轮基线是 370/370）。单独复现 `-m accept.endpoints_selftest` → `FAIL | 总览四指标为真数据（不填空值） | 缺块：['pnl','breadth','factors','alerts','pipeline','market(资金流)']`。**项目自己的自检已经在报红了**，与我从截图看到的「首屏一片今日无数据」是同一件事。已记为 R16-10（blocker），并写进 `baseline.json` 的 `baseline_shift`（分母未变、pass 下降、check.py 哈希由 DB3A92D5 变为 9315AA31）。

---

## 1. L1–L7 七层覆盖矩阵（每层本轮至少开一次）

| L1 统计正确性 | 自己重算日期口径：读 `data/trade_cal.parquet` 末行 + 文件 mtime，再与 `freshness.build()` 的返回值对撞 | **fail** — 日历末日 2026-11-19、mtime 2026-11-19T14:56:33，今天 2026-11-25，交易日缺口 4 天（11-20/23/24/25）；接口却返回 lag_trading_days=0 |
| L1 成本口径 | 读 `engine/backtest.py:94` 核对是否仍有 ×2 | **pass** — `u*(commission + slippage/px)`，u 是单边换手，无 ×2 残留（HR-08 口径仍在） |
| L2 门是否真在拦（风控） | 读 `d/gate/__init__.py:737` 的返回字面量，与 `d/config.yaml:201/206` 的同名参数取值做对撞 | **fail** — 写死 `block_buy: False, force_liquidate: False`，参数值改了不生效（R16-02） |
| L2 门是否真在拦（测试集） | 设 `NAJIA_TESTSET_ALLOW=1` 后直接调 `read_test_parquet` | **fail** — 返回行数、只记一条 authorized=false，不抛错（R15-11 延续） |
| L3 测试集隔离 | 比对两个守卫写日志的常量 + C1 读哪一份 | **fail** — 守卫写 `logs/loop/test_access.jsonl`（3 条 authorized=false），C1 读 `data/_test/_access_log.jsonl`（不存在）→ 判空 PASS（R15-10） |
| L4 数据与产物 | 比对日历产物 mtime vs `freshness.py` mtime；比对 `accept/last_report.md` vs `_last_check_*.json` | **fail** — 日历产物停在 11-19；报告 11-25 09:32 而检查结果停在 11-20 16:49 |
| L5 流程 | 读 `b/_ledger/runs.csv` 日更行，看 result_dir 是否按日期分开；读 `b/batch.py` 异常分支 | **fail** — 11-23/11-24 两行同为 `e/out`、相隔 21 秒；`batch.py` except 仍退回 bars.csv 继续跑（R15-02 / R15-03） |
| L6 契约一致性 | 实跑 `accept.check --all`；数 `param_docs.json` 的 impact/tier 字段；查 `server.py` 的 `/api/job` 路由 | **fail** — 主表 38 条（要求 41）；impact 覆盖 0/65；`/api/job` 0 命中、`state/jobs` 不存在 |
| L7 看板 | 跑 verify_board 9 项 + 看 overview.png / params.png + 六维打分 | **fail** — 13 动作全 NOT_BUILT；首屏两个相反结论同屏；六维两维 2 分 |

未触达：见 §5。

---

## 2. 六维评分卡（审核方看图打分；每维须能定位到页面位置）

截图目录：`E:\Deepseek Harness Project\纳佳量化工作台\quant\state\board_shots\round16\`

| # | 维度 | 分 | 定位到页面位置的理由 | 截图 |
|---|---|---|---|---|
| 1 | 美学风格 | **3** | 深色底＋橙/绿点缀，克制、像正经交易工具；但正文字号偏小（params 页每行「说明」约 10px 级），信息密度压到眼睛累。3 分及格，记一条待改 | `overview.png` / `params.png` |
| 2 | 布局合理性 | **3** | 左侧导航 + 主区 4 列卡片，栅格与间距对齐干净；问题是首屏黄金位置（第 2 屏整片）被 6 个「今日无数据」空态卡占满，而真正该抢眼的「产物日期 2026-11-18 / 账本 11-13」被压在标题下一行小字里 | `overview.png` |
| 3 | 易用性 | **2** | **同一屏两个相反结论**：顶部黄条写「14 个动作没有 HTTP 入口」，同屏最下方绿底框写「本轮已打通 13 个可点击动作」。用户点按钮前无法判断它会不会动；实测 13 个动作全 `NOT_BUILT`，即绿框是假话。≤2 → 本轮不得推进 round | `overview.png`（顶部黄条 + 页尾绿框） |
| 4 | 信息清晰度 | **2** | 标题下一行徽标「产物日期 2026-11-18 ｜ 账本 2026-11-13 ｜ 策略 11-24」，紧挨着橙色徽标写「**可用于当日决策**」。今天是 11-25、日历末日 11-19。三个日期互相打架，且结论方向一律朝「更新」报。这既是设计缺陷（结论与数字矛盾），也叠加数据缺失（当日无 scores 产物）——按 §4.1 硬规则 1，数据缺失单记一条（R16-01 指向缺 11-25 产物），但**「日期不一致却宣称可决策」是设计缺陷，不能豁免**。≤2 → 本轮不得推进 round | `overview.png`（首屏徽标行） |
| 5 | 简单易学 | **3** | 空态都给了下一步入口（「请输入」「前往…」），这点比上轮好；但 params 页的「长按 4 秒解锁」「双击编辑」属口口相传的隐式规则，只在页脚一行小字提示，新人第一次进来会以为字段是只读的 | `params.png` |
| 6 | 参数介绍/标识/解析 | **4** | 每个参数都有：一句大白话「说明」、当前值、范围、单位、`fixed/suggest/free` 徽标、配对参数提示（如 lot 与 min_order_amount 的隐式耦合）。扣 1 分的原因：没有「依据哪条规定定的这个值」（basis），也没有「改了会影响什么面」（impact）——只能答「是什么」，答不了「为什么」 | `params.png` |

**结论：两维 ≤2（易用性 2、信息清晰度 2）→ 按 HR-19 打回重做，R1-15 保持 open，本轮不推进 round。**
**纪律声明**：以上分数由审核方独立看图给出，未引用开发方任何自评；params 页分数从上一轮的「悬停全缺」升到 4 分，是因为 `d/param_docs.json` 现在真的存在且 65/65 有条目——这是我自己 `Test-Path` + 读 JSON + 看图三重确认过的，不是采信报告。

---

## 3. 本轮 issues 清单（23 条：blocker 8 / major 12 / minor 3）

| id | 严重度 | 一句话 | queue_item |
|---|---|---|---|
| **R16-01** | blocker | 日历末日 11-19、今天 11-25（缺 4 个交易日），健康度仍返回 ok / lag=0 /「可用于当日决策」；HR-14 的 3 个新字段一个都没有；overview as_of 仍取最新 | T5 |
| **R1-15** | blocker | 看板第 16 轮验收不通过：13 动作全 NOT_BUILT、首屏「没入口」横幅与「已打通 13 个」绿框同屏、六维两维 2 分 | T5 |
| **R16-05** | blocker | HR-18 全未落地：`/api/job` 0 路由、`state/jobs` 不存在、单飞锁/白名单/超时/清仓清单四项无实现 | T5 |
| **R16-10** | blocker | 项目自带自检转红：总览四指标缺 6 块（pnl/breadth/factors/alerts/pipeline/market），全量 370→369 | T5 |
| **R15-02** | blocker | 11-23/11-24 两条日更账共用同一个 `e/out`，后跑覆盖前跑，11-25 无记录 | T1 |
| **R15-04** | blocker | 主验收表仍 38 条（要 41），三条红线断言未进；报告与检查结果差 5 天 | T1 |
| **R15-07** | blocker | HR-04 核验台 HTML 不存在，老板想点也没得点 | T5 |
| **R15-10** | blocker | C1「测试集没被读过」是假绿：两个守卫各写各的日志，C1 读的那份永远不存在 | T3 |
| **R16-02** | major | HR-15 五个孤参数一个没改：黑名单「强制清仓」在 `gate/__init__.py:737` 写死 False，参数台却显示可调 | T5 |
| **R16-03** | major | HR-16：e/config.yaml 22 项只进了 3 项（分子/分母 3/22），参数台 65 项而非 86；INIT_CAPITAL 不在 | T5 |
| **R16-04** | major | HR-17：impact 字段覆盖 0/65，第三套口径根本不存在，chain.lot 那类三处打架无断言兜住 | T5 |
| **R16-06** | major | HR-20 四项运行时验证 0/4 发生（dsh 未重启，boot log 末条仍是 14:22 自检进程）——不许记通过 | T5 |
| **R16-07** | major | D15-01：同一缺陷每轮换号（R14-04→R15-04、R11-02→R15-09），熔断计数每轮归 1，6 轮阈值结构上达不到 | T1 |
| **R16-08** | major | D15-02：`recheck_15.json` 的 coverage 为空数组、缺 new_findings_count，闸门不查 recheck 所以不红 | T1 |
| **R15-03** | major | HR-09：bars_train.csv 缺失仍只打一行 warning 就退回旧数据继续跑，进程不退出 | T2 |
| **R15-05** | major | HR-12 契约留痕双轨未建（无 sha256 清单、无 diff 存档） | T1 |
| **R15-08** | major | A5 的 SQL 不过滤 RETIRED，2 条退役行把 A 组判死（signoff_15 本轮已 approve） | T1 |
| **R15-09** | major | G8 覆盖 98 条 vs 账本 106 条，缺口 8 条无判定也无说明 | T2 |
| **R15-11** | major | 测试集守卫在显式放行后 fail-open：记一行日志然后照读 | T3 |
| **R15-12** | major | 白话说明已修一半（65/65 有 meaning），仍缺「依据哪条规定」；status 由 open 改 **doing** | T5 |
| **R16-09** | minor | D15-03：子 Agent 第 5 次写未来时间戳，G13 只校验 loop_state 管不到 | T1 |
| **R15-06** | minor | HR-13 协议升级已完成但台账仍 applied=false/0% | T1 |
| **R15-13** | minor | 验收产物两份不同步（报告 11-25 09:32 / 检查结果 11-20 16:49） | T1 |

> 机读总数以 `issues_16.json` 为准：**23 条**（blocker 8 / major 12 / minor 3），id 唯一、无斜杠拼接、每条都带 queue_item（已用脚本自校）。
> `signoff_15.json` 已由本轮判 **approve**（只改了 `auditor_decision` 与配套说明），理由与三条附加条件写在文件里。

---

## 4. 老板要看的四条裁定，逐条实测结论（不采信自述）

**HR-14「日历过期就报红」——没做。**
原来是干什么的：这一块叫「数据新鲜度」，负责回答「你现在看的这些数字是哪天的、老了没有」，是防止人拿旧数做新决定的唯一一道闸。
现在错在哪：`freshness.build()` 在算滞后之前**不检查日历本身有没有过期**。日历停在 11-19，于是它算出「你该收到 11-19、实际也到 11-19、滞后 0 天」，逻辑自洽地得出「可用于当日决策」。真实缺口是 4 个交易日。同时 `overview_today.py:505` 用 `max()` 取三块里**最新**的日期当页头，导致页头写「策略 11-24」，而账本其实停在 11-13。
改了会怎样：不改，你 11-25 打开首页看到的是 11-18 的持仓和盈亏，却盖着「可用于当日决策」的章——照着它下单就是拿四天前的价格信息做今天的决定。改完你会看到一行红字「交易日历过期（末日 2026-11-19，今天 2026-11-25）」＋一条重建命令，一眼知道该先补什么。

**HR-15「五个孤参数改真开关」——没做。**
原来是干什么的：`blacklist_force_liquidate` 是「黑名单里的票要不要强制卖掉」这个开关，属于止损链路最后一环；`blacklist_block_buy` 是「黑名单里的票还让不让买」。
现在错在哪：这两个开关在 `d/gate/__init__.py:737` 被写成死的 `False`，不管参数台设什么都是不清仓、不拦买。另外三个（`events.w_min`、`levels.enforce_monotone`、`anomaly.sources_registry`）在全仓 `.py` 里 0 处读取。五个参数在参数台上都有值、都能点、都能改，改完一点反应都没有，也没有任何提示。
改了会怎样：不改，你以为设了「强制清仓」，真出事时系统一张票都不卖。这是本项目最贵的一类故障——**开关坏了，但长得跟好的一样**。

**HR-16「e/config.yaml 22 项全进参数台」——做了 3/22。**
原来是干什么的：这 22 项是执行成本与策略健康度：佣金、滑点、最低佣金、初始资金，以及连亏几笔算「观察/降级/坏掉」。
现在错在哪：`d/param_docs.json` 只有 65 项，E 侧只命中 `SLIPPAGE_TICKS / COMMISSION_RATE / MIN_COMMISSION` 三项，`INIT_CAPITAL`、`CONSEC_WATCH`、`MDD_WATCH` 等 19 项不在。参数台总数 65，不是承诺的 86。
改了会怎样：不改，把佣金从万三改成万一点五这件最能左右回测收益的事，在界面上根本看不见——只能去改代码，或者压根不知道有这个旋钮。

**HR-17「参数双维度分级」——没做。**
原来是干什么的：分级是告诉你「这个参数能不能改」（fixed/suggest/free）。
现在错在哪：老板要的第二个维度「改了会动到什么面」（global/strategy/execution/ops）覆盖 **0/65**。也就是说现在只能答「能不能改」，答不了「改完会不会让历史结论作废」。`chain.lot` 那种「接口说 free、界面说 fixed、真源 kind=structural」的三处打架，至今没有一条机器断言兜住。
改了会怎样：不改，你改一个参数时无法预知它只动成交摩擦、还是把全部历史横评作废。

**HR-18「13 个动作真接线」——没做（0/13）。**
原来是干什么的：A 屏建任务/跑批/停止/终审出包，B 屏解析/转代码/校验/出包，C 屏切模式/回答/草稿/终审，D 屏清仓——这些按钮本该让看板从「只看」变成「能干活」。
现在错在哪：`server.py` 里 `/api/job` 一次都没出现，`state/jobs` 目录不存在，13 个动作全部 `NOT_BUILT`；单飞锁、命令白名单、日期校验、900s/120s 超时、清仓只生成 `orders_*.csv`，五项都没有实现可验。首屏那条「14 个动作没有 HTTP 入口」横幅还在，而且和「已打通 13 个动作」的绿框同屏。
改了会怎样：不改，这台机器只能看不能动；更糟的是它有块绿框告诉你它能动。

**HR-20「dsh 两处隐患」——代码改完了，运行时一次都没验。**
源码侧（`_selftest_probe.js` 8/8、插件三页账 9/9/9、POST 键错位 0）确实绿，但 dsh 本轮**没有重启**：boot log 最后一条是 14:22 的自检进程，没有 apply 后该出现的四条路由行、也没有「工单消费者已启动」；`state/ask` 下 4 个积压工单仍然 0 个 `.answer.json`。所以四项运行时验收（浮层 9 按钮含控制台 / 端口被占显示看板✖ / 工单 30 秒内出答案 / boot log 四路由）**全部未发生**。已立 R16-06 记「等老板重启」，**不写通过**。这个项目已经因为「源码更新了、dsh 还加载旧副本、跑了 6 天没人发现」栽过一次，不能用源码侧结论替代运行时证据。

---

## 5. 未触达（not_reached）

| 层 | 项 | 为什么没到 |
|---|---|---|
| L6 | 「现有验收条目里有没有一条能抓出 B-1/B-2/B-5」的逐条枚举（A5 缺陷） | 时间盒到点，只跑到「主表 38 条、差 3 条」这一层，没做逐条对撞。**下一轮排 L6 第一项** |
| L2 | 显著性门（G4/G5）塞一个必然失败的输入看是否真红 | 同层内按离钱近先做了「黑名单风控」与「测试集硬拦」两个，这两个就红了两条；G4 的负向注入没轮到。**下一轮排 L2 第二项** |
| L7 | 其余 7 张截图（mining / convert / pitch / risk / review / admin / help）的逐页看图和打分 | 六维评分卡是按 overview + params 两页（首屏与参数页，权重最高）出的；其余 7 页只看了机器项（空态 1–6 处、正文体积正常），没逐页看图。若下轮这两维仍 ≤2，须逐页补看 |

以上三项**不是 deferred，是没轮到**，按 §4.1 铁律 ③ 自动进下一轮 carryover 并排最前。

---

## 6. 我独立跑过的关键命令与输出摘要

```powershell
# 1 第 0 步（门槛）
cd quant; .venv\Scripts\python.exe scripts\verify_board.py --round 16
→ EXIT=0；页面 9/9；接口 24/25 real（桩 0）；契约缺口 0（49/47）；POST 键错位 0（26/26）；
  插件三页账 9/9/9；探活自检通过；动作作业 13/13 NOT_BUILT；空态 44 处；截图 9/9

# 2 日历真实末日与滞后（HR-14）
.venv\Scripts\python.exe -c "import pandas as pd;print(pd.read_parquet('data/trade_cal.parquet').tail(1))"
→ date=2026-11-19 is_trade=True；文件 mtime 2026-11-19T14:56:33
.venv\Scripts\python.exe -c "from ui.api import freshness;print(freshness.build())"
→ status=ok / last_trade_date=2026-11-19 / lag_trading_days=0 / message=可用于当日决策
→ 新增字段 calendar_expired·calendar_end·calendar_lag_days：**一个都没有**

# 3 五个孤参数（HR-15）
Select-String d/gate/__init__.py -Pattern 'block_buy|force_liquidate'
→ 737: return {"watch": 1.0, "block_buy": False, "force_liquidate": False, ...}   ← 写死
全仓 grep *.py：blacklist_force_liquidate 0 命中 / enforce_monotone 0 / sources_registry 0
                blacklist_block_buy 仅 1 命中（config_bridge.py:55 显示名映射，不读值）

# 4 参数台项数与分级（HR-16 / HR-17）
e/config.yaml 叶子 = 22 项；d/param_docs.json = 66 键（65 条）
65 项里 e.config.* 只命中 3 项：SLIPPAGE_TICKS / COMMISSION_RATE / MIN_COMMISSION
含 impact 字段的：0 / 65 ；含 tier/kind/locked 的：0（分级由接口现算，文档侧为空）

# 5 13 个动作与横幅（HR-18）
Select-String ui/server.py -Pattern '/api/job'      → 0 行
Test-Path state/jobs                                 → False
Select-String ui/api/adapt_actions.py -Pattern 'CHANNEL_NOT_WIRED' → 407 行仍在

# 6 自检（本轮的意外收获）
.venv\Scripts\python.exe -m _selftest_all
→ 合计 369/370　失败组：['UI 端点接线']　EXIT=1     （上一轮 370/370）
.venv\Scripts\python.exe -m accept.endpoints_selftest
→ FAIL | 总览四指标为真数据（不填空值）| 缺块：['pnl','breadth','factors','alerts','pipeline','market(资金流)']
→ 其余 6 条 PASS（49/49 路径有适配器、presenter 不覆盖 disp、动作端点如实报未接线、a/form 读真参数表…）
```

**磁盘与时间**：C 盘 29.1GB → 28.92GB（-0.18GB，未达 500MB 停查线）；临时目录 `E:\_NAJIA_TMP`（TEMP/TMP/TMPDIR 三设）；所有时间戳取自 `Get-Date -Format o`，未手写。

---

## 7. 一个诚实的边界（每轮都要写）

我**无法**独立验证 khQuant 本身算得对不对——我能验的只是「策略信号与公式信号是否一致」，两边都是本项目的代码。如果 kh 的复权处理与本地 bars 不同源，两边的「一致」可能建立在同一个错误上。这条只能靠人手动比对一份 kh 成交明细与通达信看图的日期（HR-04 正是为此而设，而它的核验台 HTML 到现在还不存在，见 R15-07）。**在老板点完 3 只票之前，任何「回测可信」的说法都缺一块地基。**
