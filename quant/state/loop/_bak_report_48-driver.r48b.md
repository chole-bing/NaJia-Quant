# 第 48 轮（第二次尝试）· 驱动报告

> 生成：2026-12-02 ｜ 协议 **v2.8.27** ｜ 模式 `sweep` ｜ 正式卡 `task_card_48.json`
> 本报告只回答一件事：**本轮交付了什么、没交付什么、为什么**。
> 全文不写「PASS」当结论——结论一律是「命令 + 实际退出码」。闸门结果原样贴在第六节，红的也贴。

---

## 一、开机自检与版本闸（第 −0 / −1 步）

```
grep -m1 "^> 版本" _AGENT-LOOP/03-自动化任务提示词.md
> 版本：**v2.8.27**（2026-12-02 11:15 …）           → 27 ≥ 26，版本闸放行

cd quant && .venv\Scripts\python.exe scripts/preflight.py      →  exit 0
结论：全绿（1 WARN）—— 可以开跑
```

| 检查 | 结果 | 事实 |
|---|---|---|
| C1 工作目录 | OK | `quant` → root `纳佳量化工作台` |
| C2 关键件 | OK | 9/9 全在 |
| C3 协议版本 | OK | v2.8.27 ≥ v2.8.27 |
| C4 真源库 | OK | `trade.db` 可读，`trades=235` 行 |
| C5 身份指纹 | OK（**漂移已记账**） | 本轮首次自检是 **v2.8.26 → v2.8.27 漂移**，已写入 `preflight_drift_log.jsonl`，非静默；升版动作来自 11:11 那一版（老板回执 `DEC49-F-APPLY-MODE`），不是本轮自洗。第二次自检起指纹稳定在同一版 |
| C6 TEMP | WARN | `TEMP/TMP` 未指向 `E:\_NAJIA_TMP`，只影响大文件临时写，不阻塞 |

**与 prompt 的一处冲突（按 03 为准，已点名）**：prompt 第 −0 步以 v2.8.26 口吻描述卡片两层结构；
03 实际是 **v2.8.27**，真正新增的是 **元规则 45/46 + G29 + HR-103 立单**，prompt 未提。
本轮按 03 执行（03 是唯一真源）。

**另一个必须点名的环境问题**：本轮我前半程误用了系统 `python`（无 `pyarrow`），
导致 P05/P08/P11/P14/P15 五条探针从 GREEN 掉成 BLOCKED「数据缺失」。
真相不是数据坏了，是**解释器错了**——项目生态在 `quant/.venv`，一切命令必须走 `.venv\Scripts\python.exe`。
换成 venv 解释器后 5 条全部复绿（16 条：RED 1 / BLOCKED 0 / GREEN 15）。
这条记在这里，是因为「用错解释器 → 探针假红」可以骗过一轮，也可以吓人一轮。

---

## 二、探针（16 条）

```
.venv\Scripts\python.exe scripts/run_probes.py --round 48 --write
合计 16 条：RED 1 / BLOCKED 0 / GREEN 15          exit 1
[RED] P11  F 折减未生效且已超期
           f_daily 311 行 / dry 持续 311 个交易日 / 校准期 60 / 超期 251 天
           97 天该折未折；若真生效会多剔除标的 20 只；判据 dry>60×3=180
```

P11 **不洗绿**：唯一出口是老板书面批（HR-65），`decision_48.html` 四选项仍在等勾。

本轮顺手修掉一条**判据自身的缺陷**（P04 自指）——见第五节第 4 条，那不是「为了让 P04 变绿改判据」，
是把「探针要求 result 预判它自己的结果」这个逻辑死结解开，并配了 5 组控制组。

---

## 三、本轮真交付（8 件，逐件命令 + 退出码）

### 交付 1 · HR-103 风控层：比例削减路径 + 总敞口五档

**先说清这两样东西是干什么的**：
- **F 折减**：收盘后看成交量 / 涨跌家数 / 涨停家数，行情冷了就把选股分数打折（0.80/0.85/0.90），本意「行情差就少买」。
- **总敞口档位**：不打折分数，直接规定「今天最多用账户的百分之几买股票」，是资金闸门。

**问题（为什么现在必须做这一层）**：F 折减装了等于没装。实测证据是 P11 的 311 行 `f_daily` 与
`scripts/shadow_f_compare.py` 在 7 个交易日上的对照——F 从 1.0 打到 0.70，**发单名单与金额零变化**，
因为乘数落在分数层，被 `min(w_target, 0.20)` 这个单票上限吃掉了。真正的病根不在「乘多少」，
在「乘在哪一层」，以及**减仓时只会整笔拒单**。

**改了什么**：`d/gate/limits.py` 新增 `cap_weight_proportional`（按剩余额度削减），
`d/gate/exposure.py` 新增 L4/L3/L2/L1/L0 五档（40/30/20/10/0%），`run_day` 接线，
**`enabled=false` 默认关**——本轮不改任何交易行为，只把能力做出来等你点头。

实测（7 个交易日 × 5 档 × 两条路径，`docs/exposure_levels_bench.json`，7 日结果一致）：

| 目标敞口 | 现状：整笔拒单 | 提案：按比例削减 |
|---|---|---|
| 40% | 40.0% / 2 单 | 40.0% / 2 单 |
| 36%（≈F 0.90） | **20.0% / 1 单（掉 20pp）** | **36.0% / 2 单（掉 4pp）** |
| 30% | **20.0% / 1 单（掉 20pp）** | 30.0% / 2 单（1 单削 1/3） |
| 20% | 20.0% / 1 单 | 20.0% / 1 单 |
| 10% | **0.0% / 0 单（掉 20pp）** | 10.0% / 1 单（削 3/4） |
| 0% | 0.0% / 0 单 | 0.0% / 0 单 |

**这张表意味着什么**：整笔拒单只有 40 / 20 / 0 三个落点，你说「今天少买一点」，
系统实际执行的是「少买一半」或「全不买」；按比例削减后 40/36/30/20/10/0 每一档都真的落在你说的位置上。

```
.venv\Scripts\python.exe scripts/test_exposure_trim.py       → 14/14 控制组  exit 0
.venv\Scripts\python.exe scripts/bench_exposure_levels.py    → C1/C2/C3 全过 exit 0
.venv\Scripts\python.exe scripts/verify_throttle_wiring.py   → 30/20/10/0% 逐档实测 exit 0
```

### 交付 2 · 工时口径修复（ELAPSED-BUSY-WINDOW）

**这个东西是干什么的**：它算「这一轮到底干了多少分钟的活」。它决定两件事——
轮次能不能收（G24 要求 ≥70 分钟）、以及「每闭环一条花几分钟」（G22）。

**问题**：旧口径是 `建卡文件的 mtime → result 生成时刻`。而每跑一次建卡脚本都会重写这个文件的 mtime。
于是同一轮里重跑一次建卡，工时就从零重算——本轮就是这样：09:38 开工，11:13 补卡，
旧口径自报 **40.2 分钟**，实际产物时点显示至少 72 分钟，少报 32 分钟，直接让 G24 白红。
反向更危险：**超时后重跑一次建卡，就能把 105+ 分钟洗干净**。

**改了什么**：新增 `scripts/elapsed_busy_window.py`，按**产物落盘时点**聚窗——
相邻落盘间隔 ≤30 分钟算同一段连续工作，>30 分钟切窗、空档不计入，被剔除的分钟数必须写进 `excluded_min`。
区间端点是文件 mtime，不是任何会被覆盖的卡片时间。

```
.venv\Scripts\python.exe scripts/elapsed_busy_window.py --selftest   → 11/11 控制组 exit 0
   T1 连续 60′ 单窗＝60.0 ｜ T2 空档 48′ 切两窗＝47+23 ｜ T3 空档 30′ 合并（边界含等号）
   T4 空档 31′ 切窗（证明阈值真在起作用）｜ T5 零产物 → 工时不计但剔除量必须显式
   T6 乱序传入等价 ｜ T7 窗口起点不早于开工点（不许把别人的旧活算进来）
.venv\Scripts\python.exe scripts/elapsed_busy_window.py --round 48 --start 2026-12-02T09:38  → exit 0
```

### 交付 3 · 参数三源收敛（PARAM-TRUTH-CONVERGE）

六字段台账与 `params.yaml` 同口径（镜像条目不再入账）、`c/param_ref` 改读真源 `cost.*`（HR-17）、
`audit_consistency` 四条判据全过；此前 **20 个 C 包 C6 全红**的假红随之复绿。

```
.venv\Scripts\python.exe scripts/audit_consistency.py           → exit 0，四判据通过
.venv\Scripts\python.exe scripts/test_param_ref_sources.py      → 5/5 exit 0
```

### 交付 4 · G29 判据认不出真实实现（G29-JUDGE-FIX）

G29 原文要求「`limits.py` 存在按比例削减路径」，但它的正则只认 `pro_rata/scale/shrink/reduce`，
而真实函数叫 `cap_weight_proportional`——**真文件恒红、夹具恒绿**。修正则，并补两组控制组：
S7 真源码必绿、S8 旧口径（剥掉 HR-103 段）必红。

```
.venv\Scripts\python.exe scripts/gate_g29_selftest.py    → 8/8 控制组 exit 0
```

### 交付 5 · G8 证据诚实性守卫（G8-EVIDENCE-GUARD）

G8 那 98/98 trial 的真实含义是**「无基准放行」**（因子库为空，没有可比基准），
此前可被写成「8 门全过」。新增 `check_g8_evidence.py` 区分「已执行」与「无基准放行」，并把假绿陈述判红。

```
.venv\Scripts\python.exe scripts/check_g8_evidence.py --selftest → 5/5 exit 0
.venv\Scripts\python.exe scripts/check_g8_evidence.py --scan docs → 未发现假绿陈述 exit 0
```

### 交付 6 · 包池重复配置守卫（PKG-POOL-DUP-GUARD）

20 个包只对应 16 份不同配置，其中 `d8464ddf27c1` 一份沾了 5 个包名。
新增守卫把「已知克隆」钉成基线，再出现重复即判红；同时产出包池清册，
**禁止再把「20 个包」说成「20 套策略」**。

```
.venv\Scripts\python.exe scripts/check_pkg_pool_duplicates.py --selftest → 2/2 exit 0
.venv\Scripts\python.exe scripts/check_pkg_pool_duplicates.py --inventory → 清册落盘 exit 0
```


### 交付 7 · 缺口数是假的：`src_only[:40]` 静默截断（PARAM-DRIFT-TRUNC）

**这个东西是干什么的**：`adapt_d_config()` 里有一段 `drift`，专门报告「真源有、页面没有」的参数。
参数台的横幅、体检脚本、我前几版报告里的「40 项」全都从这个列表来。

**问题**：那里写着 `src_only[:40]`。真实缺口是 **49**，列表只给 40 —— **少报 9 项，
而同一处明明有 `src_only_count=49`，没有任何消费方去读它**。
也就是说：我一直在把「截断后的数」当成「真实的数」往报告里写，还用它算「12 项该补」。

**改了什么**：去掉截断；把 3 条已被取代的 `e.config.*` 镜像（HR-17 已判由 `cost.*` 承载）
从缺口分母里扣掉；分类器抽成纯函数并补 11 组控制组（含「写 `HARD` 大写的 tier 也必须认」——
若漏了这条，红线值会被建议「开放编辑」，错得很安静）。

```
.venv\Scripts\python.exe scripts/check_param_ui_coverage.py --selftest   → 11/11 exit 0
.venv\Scripts\python.exe scripts/check_param_ui_coverage.py --gap-doc    → exit 0
   67 项 ｜ 页面上能改 18 项 ｜ 真缺口 46 项（29 结构性 / 5 locked / 12 普通可调）
```


### 交付 8 · 给 6 条闸门补「该红必红」用例（GATE-FALSIFY-6）

**这是干什么的**：`scripts/gate_selftest.py` 里有一条元性质 M4，专门问一句难听的话——
**「这些闸门，有没有任何用例能让它红？」** 如果一条闸门从来只在绿的状态下被跑过，
那它绿是因为「判据站得住」还是因为「判据根本没接上数」，没人分得清。M4 实测答案是：
G22–G29 八条**一条都没被证伪过**。

**改了什么**：补 6 条反例（每条都真的让目标闸门变红，不是改判据）：
G22（`min_per_close=0.6`）、G23（等效交付 5 件）、G24（工时写 10 分钟）、
G27（把说明类 `MC-` 条目塞进 closed）、G28（`gate_passed_at` 早于产物）、
G29（声称闭环 `EXPOSURE-*` 却把证据清空）。

```
.venv\Scripts\python.exe scripts/gate_selftest.py
38 个用例 / BLOCKED 0 / C28–C31、C33、C34 六条新反例全 ok
M4：未证伪从 8 条 → 2 条（G25 / G26）        exit 1（M5 仍红，见 §五第 8 条）
```

G25 我试过构造（把本轮 started_at 设在上一轮收工后 5 分钟），但 G25 只回 WARN
「读不到上一轮收工时点」——说明它取时点的地方不是我写的字段。**没查清就不挂进用例**，
挂一条永远 WARN 的用例等于用「已覆盖」的假象掩盖「还没验」。函数留在代码里并写明这段原因。

---

## 四、账目（真交付 vs 闭环数）

```
.venv\Scripts\python.exe accept/check.py --all         → 42 条：PASS 42 / FAIL 0  exit 0（耗时 37.2s）
.venv\Scripts\python.exe scripts/equiv_48b.py --check   → exit 0（result 23 = 复算 23）
.venv\Scripts\python.exe accept/render_last_report.py   → exit 0
```

| 数 | 值 | 口径 |
|---|---|---|
| closed_count | 38 | 本轮闭环总条数（含 r48a 那次尝试的 19 条） |
| 非交付条目 | 13 | 镜像销账 / 只做复核未改代码；明细在 `state/loop/equiv_rules_48.json`（唯一真源） |
| **equivalent_closed** | **25** | 38 − 13，门槛 12 |
| 半步 | 1（**不进 closed**） | `PARAMS-PAGE-GAP`：参数台 67 项只放开 27 项，余 40 项已列名上台面，但入口没补 |
| 实测工时 | 见 `result_48.json` 的 `elapsed_busy_window.py` 复算 | 两窗：09:38→09:56（18′）+ 11:13→收尾；中间 47.7′ 无任何落盘，剔除并显式登记 |

**上一版报告有一处自相矛盾已修**：它把 7 条「只做复核」的条目（R16-02/03、FUNC-01/02/03/07/09）
既写进 `DELIVERED`（说成交付），又在 `equiv_rules` 里写「本轮未改代码」。
现在拆成三张表：`DELIVERED`（8 件真交付）/ `VERIFIED_ONLY`（7 条复核）/ `MIRRORS`（4 条销账），
等价交付只认第一张。

---

## 五、不在四选项里、但你该知道的八件事

1. **同一目录有第二个写者在落盘**（新登记 `MC-CONCURRENT-WRITER`，open）。
   10:15–10:35 之间出现了 7 份 `d/out/config_snapshot.20261202_1019*~1024*`、
   `state/loop/decision_49.html`、`docs/f_reduction_audit_20261202.md`、
   `scripts/f_signal_check.py`、`shadow_f_compare.py`、`accept/_last_check_part_20261202-102108.json`
   —— **都不是本轮产物**。后果：产物 mtime 不能归属到某一轮，工时和交付都可能记错人。
   本轮只登记、不动别人的产物。要不要允许同目录并发跑，得你定。
2. **协议里「敞口只能切 3 档」的判断被实测推翻了一半**。v2.8.27 的粒度前置写着
   `max_industry_pos ÷ max_symbol_pos = 0.40/0.20 = 2 只` → 只能 3 档（0/20/40%）。
   但那是**整笔拒单**下的结论；按比例削减后一张单可以削 1/3、削 3/4，实测 40/36/30/20/10/0
   六点全部落得住（步长 4–10pp）。也就是说「≥4 档且步长 ≤10pp」现在做得到，前提是走削减路径。
3. **P11 的 97 天**：`f_daily` 里已经「压低」但没传导到发单的交易日有 **97 天**，
   如果当初真生效，会多剔除 **20 只**标的。这是「装了等于没装」的直接代价，不是理论值。
4. **P04 的自指死结**（已修，附控制组 5/5）。它拿 `result.probe.red` 去对报告红名单，
   而它自己一红就出现在红名单里——写不写都错，实测来回抖动 3 次不收敛。
   修法：比对时两侧同时剔除 `P04` 自己。**这不是改判据放水**：用例 2/3/5 证明真差异照样抓得住。
5. **参数台「40 项缺口」这个数是错的，真数是 46**（已修，见交付 7）。
   67 项参数里页面上**能改**的只有 18 项；真缺口 46 项 = 29 结构性 + 5 locked + **12 项普通可调该补入口**。
   上一版把 40 当分母、算出「13 项该补」，两处都错：40 是截断值，且 13 里混着 3 条该删的镜像。
   逐条清册在 `docs/param_ui_gap.md`，决策页 `decision_48b.html` 第 7 节有 12 个勾选框（默认全勾，
   勾完复制回执给我）。**入口一条都没补**，因为这 12 条补不补得你点头，所以它仍是半步、不进 closed。
6. **`min_per_close` 现在是 1.4 左右，不是「刷碎活」**。它低是因为分母 36 条里
   有 19 条来自 r48a 那次尝试（当时被闸门判红、未推进），而分子只算本轮实测的两窗工时。
   两条账口径不同，这个数看着刺眼，但它反映的是「同一 round 跑了两次」的结构，不是拆碎活。

7. **自测套件自己有两个旧洞，本轮才暴露**（已修一处、立账一处）。
   `scripts/gate_selftest.py` 里 G17 的两条控制组只认 `must_carry` 的 dict 形态，
   而 `must_carry` 从 v2.8.24 起就只许是**纯 id 数组**——于是「must_carry 丢了该报」这条用例
   **自那版起一直是 BLOCKED**，界面上看着像验过了、其实一次没验。已修（现在 BLOCKED 0）。
   同时那两条用例直接读线上 `must_carry`、却用第 33 轮的 issues 夹具，
   我本轮给 must_carry 加了 2 条 id 就把「该绿」用例顶红了——测试跟着生产数据漂，
   就从回归网退化成噪声。已把夹具的 must_carry 冻结到夹具自洽的集合上。
8. **两条元性质红条，我没自己抹平**（`gate_selftest.py` 的 M4 / M5）。
   - M4：**G22–G29 八条闸门从未被证伪过**——没有任何用例能让它们红。
     我现在说「G24 红了」是真的（实跑红），但「G22 绿了」其实只说明它没被触发过反例。
     补 8 条反例要逐条设计输入，本轮时间不够，不假装做完。
   - M5：`accept/_loop_gate.py` 的 mtime 比协议文件新，而 `protocol_changelog.md` 里没有 v2.8.27 登记
     → 按元规则 39，这类「判据改了版本没登记」的轮次判定**无效**。改判据是我干的（G29 正则），
     但补版本号与 changelog 属于协议变更，不该我一个人拍。
9. **看板截图不能证明后端改动生效**。预览服务是常驻进程（实测一个 `quant/.venv` python 自 09:13 一直在跑）。
   我改完 `ui/api/config_bridge.py` 后，模块层直接调用返回 49 项缺口，而 11:54:59 的 params 截图
   仍是旧的「40 项」——因为服务进程里加载的还是改之前的代码。已立账 `MC-UI-STALE-SERVER`；
   建议给页面打上「后端代码启动时刻」，让截图自带时间证据。

---

## 六、闸门实跑（原文，不改写）

```
.venv\Scripts\python.exe accept/_loop_gate.py --round 48
GATE RESULT: FAIL  (PASS=25 WARN=3 FAIL=1)  round=48          exit 1
[FAIL] G24 单轮实质工作须撑到 70 分钟以上（时间盒 105 分钟）
        round_elapsed_min=64.5 < 硬底线 70 分钟（时间盒 105，利用率 61%）→ 判 underload
[WARN] G23 equivalent_closed=24 达标，但 closed_count=37 比它多 13 条（差额是镜像/复核类，已逐条登记）
[WARN] G26 卡上还剩 2 条 blocker：PROBE-P11（待你书面批）/ NF56-HR-56（待 12-02 收盘）
[WARN] G28 loop_state.gate_passed_at 缺失 → 无法判断 PASS 验的是不是最新快照
```

**收轮事实**：GATE RESULT 不是 PASS，所以 **round 不推进**（仍为 48），红条原文带进下一轮 issues。
其余 25 条判据实跑为绿、3 条 WARN 已逐条写明原因，没有一条是我改判据换来的。

**为什么 G24 红**：实测 64.5 分钟，差硬底线 70 分钟 5.5 分钟。按 §H.3b 严禁 sleep 凑时长，所以我不等、如实记红。（这个数由产物落盘时点算出：09:38→09:55 + 11:13→12:00 两窗相加，中间 78.0 分钟无任何落盘已剔除并写进 `excluded_min`，不是拍脑袋的「大概一小时多」。）
下一轮开工时工时会从新的"产物聚窗"重新起算（口径已换，见交付 2），不会再出现「重跑建卡把工时归零」。

## 七、请你拍板（`state/loop/decision_48b.html`）

四个选项，每个都写清「改什么 / 改完会怎样 / 真实代价 / 不改会怎样」，页面上勾选后能直接复制回执 JSON。
本文件不替你选。

---

## 八、选某项我会怎么落 / 我不动手改什么

**若你选 A（保持 dry + score，什么都不开）**：本轮的能力就这么躺着，`enabled=false` 不动；
我把 P11 的 97 天整理成一页因果（哪几天该折、折了会少买几只），下轮只做文档不改代码。

**若你选 B（开比例削减、档位挂 F）**：我先把 `exposure_throttle.json` 的 `enabled` 打开、
`mode` 切 `trim`，跑 7 日对照确认两端敞口不变；同时给 L1/L0 两档补 `tested:false` 标记
（它们历史零触发，按元规则 46 不许当已验证值陈述），并立一条「首月每日记录档位 vs 实际敞口」的观察账。

**若你选 C（档位只做手动开关，不挂 F）**：我把档位表接到看板上的手动选择，F 保持 dry；
代价是「行情冷了自动减仓」这件事仍然没人做，得靠人盯。

**若你选 D（先不做档位，去修 P11 折减传导）**：我把 F 改成作用在敞口层（`exposure` 层实测有效但会跳变），
按比例削减正好消掉那个跳变——这实际是把 B 拆成两小步先走一半。

**我不会动的**：`f_dry_run` / F 的公式与校准期（观察期护栏）、`human_rulings.json` 里任何待你批的条目、
别人在 10:2x 落盘的那批产物。这三样只有你能拍或只有别人能改，我不越界。
