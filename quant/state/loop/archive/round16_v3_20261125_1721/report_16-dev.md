# 第 16 轮（重跑）· 开发方日报

**本趟实际起止：2026-11-25 16:20:27 → 16:26（真实系统时间，`date` 取自本机）。闭环 2 条（R16-01、R15-03），L2 方案 2 条（decision_request_16.json），剩余时间盒约 18 分钟（硬线 16:44，16:38 起只写产物）。** 14:35 那一趟在开发阶段中断、`result_16/evidence_16/report_16-dev` 全缺，本趟即为补出这一趟。

> 一句话：这一趟只做了两件「离钱最近且能当场证明」的事——**日历过期不许再说「可用于当日决策」**、**训练集缺失不许再静默退回旧文件继续跑**。看板那条（R1-15）没动，验收归审核方，我不自评。

---

## 一、闭环了什么（各附可复现验证）

### 1. R16-01 · 交易日历过期现在会报红（HR-14 已回写 applied=true）

改了 `ui/api/freshness.py` 与 `ui/api/overview_today.py`：

| 改前 | 改后 |
|---|---|
| 日历停在 2026-11-19，却返回 `status=ok / lag=0 / 「可用于当日决策」` | `status=stale`、`calendar_expired=true`、`calendar_end=2026-11-19`、`calendar_lag_days=4`，提示语写明「交易日历过期（末日 2026-11-19，今天 2026-11-25，已滞后 4 个交易日）」并给出重建命令 |
| 首屏顶层 `as_of` 取三块里**最新**的（11-24） | 取**最早**的（2026-11-18），并新增 `as_of_range = 2026-11-18 ~ 2026-11-24` |

复现命令与真实输出：

```bash
cd quant
.venv/Scripts/python.exe -c "import sys;sys.path.insert(0,'.');from ui.api import freshness;print(freshness.build())"
# → status: stale, calendar_expired: true, calendar_end: 2026-11-19, calendar_lag_days: 4
.venv/Scripts/python.exe -c "from ui.api import overview_today as o;d=o.build_real();print(d['as_of'],d['as_of_range'])"
# → 2026-11-18 2026-11-18 ~ 2026-11-24
```

另造了两个样本证明**不是把一切都判红**：日历末日=2026-11-05 → stale（滞后 14 个交易日）；日历末日=今天 → `status=ok`、`calendar_expired=false`（不误伤）。日志 `logs/loop/R16-01.log`，证据 `evidence_16.json` 第 1 条。

> 一个坑值得记：一开始我用 `cal.range(日历末日, 今天)` 数滞后，结果永远是 0——**日历自己停在末日，range 之后本来就是空的**。这恰恰是「日历过期却报 ok」的成因，改成按工作日近似数才对。这个坑如果不踩，改了也等于没改。

### 2. R15-03 · 训练集缺失不再静默退回旧文件（HR-09 已回写 applied=true）

`b/batch.py` 的 `_load_bars` 原来在 `bars_train.csv` 缺失时只打一行 `⚠` 就退回 `bars.csv` 继续跑；而那份 `bars.csv` 里含 693 行「日期晚于切分点」的测试段数据。老板原话是「静默使用默认值继续跑是逃避责任」，现在改成抛 `BarsConfigError` 停机：

```bash
# 把 bars_train.csv 临时改名后跑子进程
EXIT_CODE=1
b.batch.BarsConfigError: 基准 K 线训练集缺失，已按 HR-09 A_STRICT 停机（不静默退回 bars.csv）。
  缺失文件：...\b\_ledger\bars_train.csv（exists=False）… 修复：scripts/make_bars_train.py
```

正向不误伤：文件在时仍返回 250 根（`POSITIVE len(CLOSE)= 250`）。测试后文件已恢复（`RESTORED exists= True`）。日志 `logs/loop/R15-03.log`，证据第 4 条。

---

## 二、做了一半的（记 partial，不冒充 closed）

- **R16-02（60%）**：5 个孤参数落地 3 个，每个都做成对断言——
  · `blacklist_block_buy` / `blacklist_force_liquidate`：由写死 `False` 改成读配置，设 `true` → `{True, True}`，设 `false` → `{False, False}`，两者不同；
  · `levels.enforce_monotone`：改为「True 才校验」，四组实跑——`enforce=True` + 倒挂 → 报 `W_Lx 倒挂：L1=0.4 < L2=0.95`；`enforce=False` + 倒挂 → 放行（默认仍 True，不放松现有保护）。

  没做成的：`events.w_min` 需要人裁（见第三节）；`anomaly.sources_registry` 在 `d/f/anomaly.py:39` 仍硬编码 `d/sources/registry.yaml`，而这个模块根本不加载配置，接进去要新开一条读取链路，本轮时间盒不够。另外**「设 true 后黑名单标的真的进清仓清单」没验成**——当天观察名单来源为 `none`，没有可拦的标的，造不出清仓清单。所以 HR-15 回写到 60%，**没有**标 `applied=true`。
- **R15-06（20%）**：`_AGENT-LOOP/00-循环协议.md` 首行确实是 v2.8.1、`accept/_loop_gate.py` 有 5 处 G16 引用，但 `scripts/g16_selftest.py` 实跑**用例 B 失败**（「闸门输出里没有 G16」「用例B 样本构造失败：L7 行没删掉」）。有红就不许回写 `applied=true`，所以 HR-13 仍是 `applied=false`，只把真实原因写进了 `blocked_reason`。

## 三、需要拍板的两件事（`decision_request_16.json`，2 条）

| 编号 | 问题 | 两个选项的姿态 | 不裁时的默认（我按这个继续） |
|---|---|---|---|
| DR16-01 | 日历过期时提示语写不写可执行命令 | A 写项目内既有入口命令（已实现） / B 只写「请重建日历」 / C 贴外部脚本 | A |
| DR16-02 | `events.w_min` 这个全项目 0 处读取的参数 | A 加下限钳制（默认 0.0，行为不变） / B 删参数并写明已并入归一化 | A |

没拆完的 L2（R1-15 首屏留哪条结论、R15-04、R15-08、R15-09、R15-07、R16-03、R16-04、R16-05、R16-07）本轮时间盒不足，已在 `result_16.json` 记 `partial + pending_ruling=true`，**没有**混进 `deferred`。

## 四、我替你做的决定

本轮**没有**收到 `ruling_16.json`（14:35 那趟中断时没产生裁定），所以没有「主 Agent 裁给我」的条目可列。我自己判为 L1 的两条，理由与回滚方式都写在 `result_16.json` 的 `decision` 里（R16-01：HR-14 已逐条写死做法，属照做；R15-03：HR-09 已裁定 A_STRICT）。

## 五、没做的 / 明确没验的

- **看板一个字没改**，也没跑 `scripts/verify_board.py`——按 v2.8.1 与 HR-19，看板验收归审核方。**本报告不构成「看板已通过」的声明。**
- `_selftest_all` 与 `accept/check.py --all` 本轮**没跑**：时间盒不够，跑了也来不及处理结果，所以不在报告里声称全量绿。R16-10（六块缺失导致 369/370）预期仍红。
- 没碰：`_AGENT-LOOP/` 任何文件、`accept/_loop_gate.py`、测试集目录、测试集切分、任何检查逻辑、任何阈值。
- 工作树：三个改动文件 + 两处台账更新，全部 `compileall` 通过，**没有改到一半的文件**（无 stash、无半成品）。

## 六、磁盘

C 盘可用 **46G（85% 已用）**，本趟开始与结束读数相同（299G 总量、254G 已用）。临时目录三个变量全程指向 `E:/_NAJIA_TMP`，日志 `quant/logs/loop/` 共 214K，无 C 盘写入。

## 七、产物清单

| 文件 | 说明 |
|---|---|
| `state/loop/result_16.json` | closed 2 / partial 19（含 pending_ruling 10 条）/ deferred 0 / decision 3 / automation_plan 空 |
| `state/loop/evidence_16.json` | 4 条，每条带 cmd 与真跑输出 |
| `state/loop/decision_request_16.json` | 2 条 L2，各 2–3 方案，带 cost/risk/rollback/evidence |
| `logs/loop/R16-01.log`、`R15-03.log`、`R16-02.log`、`R15-06.log` | 跑批日志 |
| `state/loop/human_rulings.json` | HR-14、HR-09 回写 `applied=true` + `applied_at`；HR-15/13 写真实 `blocked_reason` |

---

## 八、第二趟（16:25 起 · 按 `ruling_16.json` 执行）

**起止：2026-11-25 16:25:53 → 见文末「收工时间」。** 这一趟不重做上一趟，只在盘上产物上追加：两条裁定都是 A，一条只补证据、一条真动代码。

| 裁定 | 我做了什么 | 结果 |
|---|---|---|
| **DR16-01 = A**（日历过期提示带重建命令） | 没有重复改代码（上一趟已落地）。实跑 `freshness.build()['message']`，逐字确认末尾带 `.venv\Scripts\python.exe -m d.trade_cal --build`，并把输出写进 evidence 第 5 条 | 复核通过。命令是相对路径，只有在 `quant/` 下执行才有效——这个风险裁定里已认了 |
| **DR16-02 = A**（`events.w_min` 变真开关） | 在逐事件权重 `wᵢ = w_base × 0.8^(n−1) × 0.9^days` 算出之后加 `wᵢ = max(wᵢ, w_min)`，`w_min` 从 `config.events.w_min` 读（读不到才回 0.0） | **成对断言过**：`w_min=0.0` → E_score **0.98819**；`w_min=0.5` → **0.808**（同一份造的事件表）。缺省（走配置）与显式 0.0 的输出**逐字段相同**，所以今天的行为一位没变 |
| **DR16-02 = A（同条第二半）** | `anomaly.sources_registry` 原来是 `d/f/anomaly.py:39` 的模块级硬编码，现在改成 `_sources_reg_path(cfg)` 读配置；`gate.build_alerts` 顺手把已加载的 cfg 传进去，不重复读盘 | **成对断言过**：默认配置读到 **34 源**；把该参数指到一个探测文件 → 读到 **1 源**（`probe_src=60`）。探测文件用完即删（`probe_removed=True`） |

**回归（真实跑过的）**：`compileall` 三文件 exit 0；`d.events.selftest` 通过；`d.f.selftest` 通过；`d.gate.selftest` **43 项 PASS 43 / FAIL 0**。一个都没跳过。

**为什么 R16-02 只记 90%、不记 closed**：5 个孤参数现在全是真开关（5/5），但 HR-15 的 acceptance 最后一句是「`blacklist_force_liquidate` 设 True 后，黑名单标的**真的进清仓清单**」。这一句我验不了——`_watch_state()` 在 `watchlist.source` 不等于 `none` 时直接 `NotImplementedError`，一期根本没有观察名单产物。**没有可拦的标的，就造不出清仓清单**；拿「开关返回了 True」冒充「标的进了清单」就是铁律 7 里那种把材料缺失算通过。所以 90%。

**没做的**：第三条 L1（`R1-15` 首屏矛盾结论 / `R16-05` 作业模型）按时间盒与「本轮不新增 L2 方案」的要求没碰，仍是 0%。`automation`、`_AGENT-LOOP/`、`accept/_loop_gate.py`、测试集切分、检查逻辑——一律没动。

**回滚**：本轮无需回滚，三处改动全部改完并通过编译与自检，无 stash、无半成品。真要退，删 `_w_min()`/`w_min` 参数/`max(...)` 那一行、删 `_sources_reg_path()` 并把 `load_source_tiers` 的 path 默认值换回 `SOURCES_REG` 即可。

**收工时间：2026-11-25 16:30:14（真实系统时间，`date` 读取；`ruling_16.executed=true` 同一时刻回写）。**

---

## 第三趟（2026-11-25 16:47–17:05）· 只做「信息清晰度 2 分」点名的两条 + 一条 5 分钟项

审核方 16:53 给的分是：易用性 2→3（绿框假话、可用于当日决策都已修好），但**信息清晰度仍是 2 分 → 本轮不得推进 round**。它给的两条直接证据都在首屏，所以这一趟只做这两条，外加 R16-15。

### 闭掉 3 条

| id | 一句话证据 |
|---|---|
| **R16-11** 黄条动作数 | 渲染后实测「⚠ **13** 个动作没有 HTTP 执行入口」。数字现在从清单本身数（`items.length`），后端把通道级 `/api/e/import` 从 `count` 里拆出去（`channels`/`channels_count`）。实测 `catalog` 的 13 个 key 与 `scripts/verify_board.py::ACTIONS` **集合完全相等**（对称差为空）——这才叫「与动作表同源」。修复前同一命令是 14。 |
| **R16-12** 页眉三个日期 | 页眉现在只有两个日期，各一个语义：**数据日 暂无 · 今日产物缺失**（`as_of`，口径是 pnl/market/strategy 三块最早，代码一行未动）＋ **最近一次产物 20261118（产物日期，非决策数据日）**。假快照号 `empty-20261125` 已删除（渲染后 `grep empty-2026` = 0），改成「快照 未构建（今日无产物）」；说明页那个硬编码的 `SN20261116-07` 也删了（渲染后 `grep SN2026` = 0）。 |
| **R16-15** 36/38 并存 | `accept/check.py` 文件头改成「检查条数不在此处写死，一律以 `--all` 实跑枚举为准」，两个数都删；`grep '36 条\|38 条'` 0 命中。 |

### 怎么证明的（不是只改代码）

真起了一次 UI（`127.0.0.1:8899`，**没用 8877**，那是老板的实例），用 Edge headless `--dump-dom` 取**渲染后**的 DOM 再抓文本，不是 grep 源码。命令与真实输出在 `evidence_16.json` 的 E1/E2/E3，日志在 `logs/loop/R16-11.log`、`R16-12.log`、`R16-15.log`。验完已关掉进程。

### 新加的一条断言（能在坏实现上红）

`accept/endpoints_selftest.py::_t_not_wired_honest` 增补三条：
1. `count == len(items)`
2. `len(items) == len(_NOT_WIRED_FNS)`（清单不许漏动作、也不许多进非动作）
3. 动作清单里不许出现 `/api/e/import`

修复前 `count=14 ≠ 13` 必红；现在实跑 `PASS | 黄条计数 13 = 动作 13 条`。

### 时间与工作树

- `compileall` 通过（ui/ 全目录 + accept/check.py + accept/endpoints_selftest.py 实跑 True）
- 本仓库不是 git 仓库，无 `git diff --stat`；改动文件清单见 `result_16.json.tree_state`
- C 盘可用 45G（`df -h /c`：299G 总 / 254G 已用 / 45G 可用 / 85%），本轮未往 C 盘写临时文件
- 没碰 `_AGENT-LOOP/`、`quant/data/_test/`、`_LOCK.json`、automation；没改任何阈值/断言集/测试集切分

### 没做的（如实）

R1-15 / R16-05（作业模型）、R15-04（分母 38→41，属改判定集合需会签）、R16-10（自检两失败组）等 18 条本轮未动，原样留在 `partial`。R16-12 的岔路口（A 三字段 / B 只留数据日）已由主 Agent 在任务单里直接裁定，故本趟**不出 decision_request**。

### L2 三张方案单（只出方案，没动手）

按驱动 17:05 的纠正命令，对下面三条只出方案：

- **DR16-03 → R1-15（关联 R16-05，同一件事的两面）**：3 个方案——A 只接 `a/run` 做纵向样板；B 13 个动作一次全接（含线程池 + 单飞锁 + 中断）；C 不建执行器，只读作业回执文件。
- **DR16-04 → R15-02**：A 先改 `e/out/<trade_date>/` 再逐日补跑；B 先按平铺目录补跑，分目录留到下一轮。
- **DR16-05 → R15-04**：A 三条红线断言直接进主表、分母随实跑变 41；B 先独立脚本两步走。

**为什么 R1-15 是 L2 不是 L1**：它有三处必须选口径——先接哪个动作、单飞锁是全局还是按动作、清仓（`d/liquidate`）是只出 CSV 还是真下发。第一处决定后面 12 个动作怎么复制，第二处决定「一个动作卡住会不会全站点不动」，第三处直接贴铁律 1 的边界。按 00 §2.6「两个方案都说得通 / 要定先后 / 要选口径」就是 L2，判 L1 反而是在伪造留痕。**task_card 的顺序是「离钱近」排序，不等于一趟 50 分钟能做完**。

**为什么 R15-04 也是 L2**：分母 38→41 意味着改判定集合（`accept/check.py` 的枚举），属 §3.1 会签类的邻域；先补断言还是先改分母会让「表里 38、实际 41」的中间态存在多久，需要主 Agent 定。
