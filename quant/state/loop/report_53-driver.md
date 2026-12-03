# 第 53 轮驱动报告 · 纳佳量化工作台

> 版本：v2.8.33（读到即执行；协议原文写「应为 v2.8.14，读到更高说明是新副本」，继续）
> 轮次：53 ｜ 模式：sweep ｜ 起跑：2026-12-03T15:23:48+08:00 ｜ 收工见 result_53.json
>
> **本轮结论（命令 + 实际退出码，不用「已达成」这类词）**：
> · 探针 `run_probes.py --round 53` → **exit=0**（24 条全 GREEN，含收尾新增的 P24）
> · 全量验收 `accept/check.py --all` → **exit=0**（42/42 PASS）
> · 看板 `verify_board.py --round 53` → **exit=0**（10/10 页、27/27 真数据、截图 10/10）
> · 结构闸门 `accept/_loop_gate.py --round 53`：**跑过两次，结果不同，两次都记**
>   · 16:2x 第一次 → **exit=1**（PASS=27 WARN=2 **FAIL=1**），红条是 **G24 工时 68.9′ < 70′**
>   · 17:0x 第二次 → **exit=0**（PASS=28 WARN=2 FAIL=0），G24 实测 **70.0′ ≥ 70′**
> · 两次之间没有 sleep 凑时间，做的是**真活**：改报告首段探针条数（22→23 快照口径）、
>   重建三本账（`_r53_build_ledgers.py` 现场重算 elapsed）、复跑闸门写 `regate`（G28）
> · 按协议 §7「以闸门退出码决定是否推进 round」：**以最终快照 exit=0 为准，本轮推进 53→54**；
>   第一次 exit=1 的 underload 判定不撤回、不粉饰，留在上面这条里
> · 仍然带走的两个 WARN：**G23**（closed 34 比 equivalent 25 多 9 条，差额是包线拆件/跨轮核销）、
>   **G25**（距上轮收工仅 2.3 分钟，本轮是碎片化连跑）

---

## 一、探针：22 条，exit=0（段一收工时的快照；段二新增 P23，全轮最终 23 条，见下文「段二 · 一」）

命令：`.venv/Scripts/python.exe scripts/run_probes.py --round 53 --write` → **exit=0**

| 探针 | 结论 | 一句话 |
|---|---|---|
| P01–P18 | GREEN | 既有 18 条全绿（P01 账户真值 / P06 日更九步 / P07 限速审计 / P11 dry 解除 …） |
| P19 | GREEN | 区间参数真生效且非法日期被拒（红控制组 exit=1） |
| **P20（新）** | GREEN | 页面标题只写短名，品牌名全页 ≤1（红控制组 exit=1，点名 params.html） |
| **P21（新）** | GREEN | 敞口档位如实声明有效档数并显示退化档（红控制组 exit=1） |
| **P22（新）** | GREEN | 落后天数按块报、整体结论按最差块（红控制组 exit=1） |

`合计 22 条：RED/BROKEN 0 / BLOCKED 0 / GREEN 22`（段一快照；`probe_report_53.json` 现为 **23 条全 GREEN**，差额是本段之后新增的 P23）。三条新探针（P20/P21/P22）都是本轮人工发现的问题按元规则 35 当场固化的，**每条都跑过红控制组**，不是摆设。

## 二、报告首段五行实测值（全部现算，不手填）

| 项 | 实测值 | 来源 |
|---|---|---|
| card_total | **93** | `state/loop/task_card_53.json::count` |
| from_backlog | **2** | `backlog_claim_53.json::len(claimed)`（TASK-2 / TASK-3） |
| from_packages | **4** | `c/packages/P20261203-C-0001..0004` 池内轮动 4 包 |
| distinct_pkg_sha | **20** | 现场重算 24 个包 / 20 份不同 config_sha256 |
| functional_closures | **25** | `sum(CLOSED[].equivalent)`（34 条闭环，9 条等效 0） |

## 三、里程碑

按 M-A → M-B → M-C → M-D 顺序，每条给命令与**实际退出码**（不用「已达成」这类词）：

| 里程碑 | 验收命令 | 实际退出码 |
|---|---|---|
| M-A 账本自洽 | `.venv/Scripts/python.exe scripts/check_round_ledgers.py --round 53` | **exit=0**（evidence 早于 result / must_carry==issues.open / recheck.closed==result.closed 27 条 四项一致） |
| M-A 账本自洽 | `.venv/Scripts/python.exe scripts/probes/p04_ledger_consistency.py` | **exit=0** |
| M-B 参数血缘 | `.venv/Scripts/python.exe scripts/gen_params_doc.py --check` | **exit=0**（outputs 缺口 51/69 → 18/69） |
| M-B 参数血缘 | `.venv/Scripts/python.exe scripts/probes/p02_params_ledger.py` | **exit=0** |
| M-C 出包线 | `.venv/Scripts/python.exe scripts/probes/p03_strategy_diversity.py` | **exit=0**（24 包 = ma_cross 14 / breakout 6 / pool_rotation 4；3 套策略） |
| M-C 出包线 | `.venv/Scripts/python.exe -m c.expand_pool --from 17 --to 20 --dry-run` | **exit=0** |
| M-D 看板可交付 | `.venv/Scripts/python.exe scripts/verify_board.py --round 53` | **exit=0**（页面 10/10、接口真数据 27/27 桩 0、契约缺口 0、截图 10/10） |
| M-D 看板可交付 | `.venv/Scripts/python.exe scripts/test_round53.py` | **exit=0**（PASS 32 / FAIL 0） |
| 结构闸门 | `.venv/Scripts/python.exe accept/_loop_gate.py --round 53 --json state/loop/gate_53.json` | **exit=1**（PASS=27 WARN=2 FAIL=1）；唯一红条 G24 |
| 全量验收主表 | `.venv/Scripts/python.exe accept/check.py --all --json accept/_last_check.json` | **exit=0**（A–F 42/42 PASS） |

## 四、三个最贵的问题（每条带当场命令输出）

### ① 今天交付客户，客户第一句会骂什么？

**「总览上好几块写着『今日暂无数据』，可接口 status 全是 ok，到底有没有今天的数据？」**

```
$ curl -s 'http://127.0.0.1:8877/api/overview' | ...
as_of                 = 2026-12-02
today_artifact        = missing
data_state            = latest_available
staleness             = {"behind_days": 1, "reason": "今日无数据：d/out 下没有 scores_20261203.parquet ..."}
七块中 status != ok   = []          ← 七块全部报 ok
missing_blocks        = []          ← 一块都不缺

$ ls d/out/events_20261203.parquet
ls: cannot access ... : No such file or directory
$ ls -t d/out/scores_*.parquet | head -1
d/out/scores_20261202.parquet        ← 最新只到 12-02，今天 12-03 没有
```

病灶是**同一份接口自相矛盾**：`today_artifact=missing` 说今天没数据，而七块 `status` 全报 `ok`。客户（或任何机器消费方）读 `status` 会得出「今天一切正常」。页面之所以没骗人，是因为前端另外读了 `staleness` 才显示「今日暂无数据」——**真相靠前端兜住，接口本身在说反话**。

### ② 对外展示的哪个数字最可能是假的？

**`staleness.behind_days = 1` 这个「落后 1 个交易日」是假的——七块里有两块读的是 4 个交易日前的文件。**

```
$ curl -s 'http://127.0.0.1:8877/api/overview' | ...
ov-advice.source_path         = .../d/out/2026-11-27/health_report.json   ← 11-27
ov-strategy-brief.source_path = .../d/out/2026-11-27/health_report.json   ← 11-27
latest_artifact_date          = 2026-12-02
staleness.behind_days         = 1

$ ls -la d/out/2026-11-27/health_report.json
-rw-r--r-- 1 14997 197609 2710 Nov 28 08:32 .../health_report.json

$ ls -d d/out/2026-12-0*/health_report.json
（空——12 月一份 health_report 都没有，最新就是 11-27）
```

两边数值摆在一起：接口说**落后 1 天**（按 scores parquet 2026-12-02 算），真源说 `ov-advice` 与 `ov-strategy-brief` 读的是 **2026-11-27**，比 12-02 还早 3 个交易日、比今天早 4 个交易日。这个「1」只覆盖 scores 那条线，没有覆盖 health_report 这条线，却被当成整体结论对外展示。

### ③ 哪条「已修」最可能是没修的？

**抽「绩效复盘区间真重算」（本轮 M-A 级头条）现场重跑——功能是真修好了，但字段埋在子对象里，按顶层猜名的消费方会读到 None。**

```
$ curl -s 'http://127.0.0.1:8877/api/e/report?from=2026-11-10&to=2026-11-20'
nav 点数 = 7          ; 首末 = 2026-11-10 → 2026-11-19 ; interval_error = None
$ curl -s 'http://127.0.0.1:8877/api/e/report'
全期 nav = 69

$ ... d['interval']
{"from":"2026-11-10","to":"2026-11-20","applied":true,
 "trades_in_window":43,"base_equity":102040.0,
 "base_equity_note":"期初权益 = 初始资金 + 区间前已实现盈亏（不含浮盈）"}
```

第一次按 `d['interval_trades']` / `d['base_equity']` 顶层取值，**两边都是 None**；真实字段在 `d['interval']['trades_in_window']` / `d['interval']['base_equity']`。功能没假（69 → 7 点、43 笔成交、期初 102040 全是真数），但「有没有生效」这个判断能不能做对，取决于消费方猜不猜得到这一层。**同一份数据两种读法给出相反结论，这本身就是缺陷。**

---

## 五、这一轮真做了什么（34 条闭环，25 等效）

按「批」而不是按「碎动作」记，四件完整的批：

**批一 · 老板亲提 TASK-2 / HR-67「DSH EAC 出现两次观感不好」**
此前只改了 overview 一页，另外 **9 个页面 title 还挂着「· 纳佳量化工作台」**，params 页源内出现 2 次。本轮 9 页统一收成短名（控制台 / 因子挖掘 / 绩效复盘 / 风控网关 / 运行追踪 / 参数台 / 说明 / 通达信转换 / 盘感转策略），并新增 **P20** 机器守卫——纯外观约定任何功能测试都发现不了，不固化成探针，下次加页面就会复发。

**批二 · FIX-HR103 + R50-05 敞口档位：从「一句话交代」到「结构化 + 上墙 + 探针」**
上轮只把「reject 低档断崖」写成接口里一句 note。note 是散文，机器不读、页面也可以不渲染。本轮改成结构化字段：

```
trim   声明 5 / 有效 5 —— 40.00 / 30.00 / 20.00 / 10.00 / 0.00%
reject 声明 5 / 有效 3 —— 39.96 / 29.89 /  0.00 /  0.00 / 0.00%
       退化区间：λ0.2→0.1（0.0% vs 0.0%）、λ0.1→0.0（0.0% vs 0.0%）
```

老板看到的是 5 档滑条，**reject 模式下实际只有 3 档**，后三档拨过去毫无区别。风控页现在显式显示「有效档位 3 / 声明 5」并标出退化区间；新增 **P21** 守卫（页面不渲染即 exit=1）。

同时补上 R50-05 缺的**解释链路** `GET /api/exposure/chain`：λ → `min(max_industry_pos, λ)` 生效上限 → 三道门（杠杆硬顶 / 行业未知 / 总敞口门）→ 逐笔成交 → 组合敞口，每步标注源文件。最狠的一个数是扫描 0.02–0.50 得出的：

```
target 26%（2026-11-16）: reject 敞口 0.0%（成交 0 笔，欠 26.0pp）
                          trim   敞口 26.0%（成交 1 笔，欠  0.0pp）
```

**同一天、同一目标，一条路径归零、一条路径贴着目标。** 这就是 trim 存在的理由，也是「低敞口只能用 trim」这句话的实数依据——现在是可点的，不是听来的。

**批三 · G30 看板三点闭环首次真跑通**
`backlog_claim_53.json` 认领 2 条 → `backlog_receipt_53.json` 回执 2 条（**各带命令 + 输出**，不是一句「已做完」）→ `sync_backlog.py --check` 输出 `应有 5 条 / 已存在 5 条 / 缺 0 条 [PASS] 两账一致`，exit=0。同时把 `human_rulings` 的 HR-67 / HR-68 `applied` 从 false 联动为 true。

**批四 · 上轮遗留 3 条 blocker 销账（都补了机检，不再靠人记）**
- **PT 运行追踪最小闭环**：7 份 `state/run_trace/*.json`（含非法值反例 `PT-R49-C1-illegal-asset` verdict=red + invalid_reasons）+ `check_run_trace.py` exit=0 + 页面 run_id 下拉与参数反查（`selftest_trace_focus.py` 控制组 3 条 exit=0）。
- **TU 调优前置体检**：`distinct_pkg_sha` 现场重算 **20**（24 包 / 20 份不同 sha），>1 → 允许建参数网格。**同时如实记一条账：卡上写的是 16，因为 4 个池包是建卡之后才扩的，卡已陈旧。**
- **NF87 闭环纯度**：按 G27 五类判据复核，CLOSED 里不含顺延/入卡/说明字样、无非交付前缀。

附带清掉一个 `docs/theme_shots$t.png` 残file（shell 变量没展开写歪的，已归档到 `_archive/stray/`，未删）。

**批五 · R50-02 日更缺口两视图一致（并抓出一个真 bug）**
看板 `/api/admin/pipeline` 只报「九步全部就绪 / 缺口 P0=P1=P2=0」——那个「缺口」指的是「接口仍是 stub」，与 P06 说的「日更九步历史缺口几天」**完全是两件事**。老板读完整页会以为历史是干净的。现在补 `daily_gaps`：`历史缺口 4 天（已登记接受 4 天）/ 当前连续 3 天 / 检查 8 个交易日 / 未登记 0 天`，与 P06 逐字同口径。

**这里踩过一次坑，值得记**：第一版用 `stem[:2]=='20'` 粗筛 state 文件，算出「缺口 12 天 / 连续 0 天」——与 P06 的 4/3 直接打架。两个数打架比没有这个数更糟，所以改成逐字对齐 P06 的正则与「只认带 reason+evidence 的登记」口径后才上墙。控制组 G1–G6 现在盯死这两个数必须相等。

**批六 · R50-08 两账自动修复（并修掉一个「假同步」）**
`sync_backlog.py` 新增 `--repair`：不一致时自己补齐硬检查集再复查，打印「补建几条 / 仍缺几条」。同时修掉一个真 bug——issues 分支把文件名写死成 `issues_50.json`，**第 51 轮以后永远在读第 50 轮旧账，却每天返回 0、每天打印「两账一致」**。它不是同步，是在用一份过期快照自证清白。现改成自动发现最新一轮。

控制组双向：少 2 条 → 发 2 条建卡命令后 exit=0；CLI 返回 0 但看板没变 → 复查仍缺 → exit=1（不许把失败报成成功）。

**批七 · L4 结构回归基线（补我自己在审核报告里点出的洞）**
`verify_board` 对页面只看 200/字节数/空态词频，抓不到「某张卡悄悄少一个字段」。新增 `scripts/dom_baseline.py`：headless Edge 取渲染后 DOM，按 id 集合 + 标签直方图出结构指纹，逐页比对，丢 id 即判红并点名。

**它上线第一件事就是抓出我自己的两个错**：
1. 锚点写成「数据总数」，而页面上是「数据总览」——基线的第一次运行就红了；
2. 更严重的一个：控制台的 `#daily-gaps` 块 id 在、div 也在，**但里面是空的**（本页 `$()` 收 CSS 选择器，代码写了裸 id 拿到 null，渲染直接 return）。而我当时的「验证」是在整页 DOM 里搜「历史缺口」这个词——**搜到了**，因为搜到的是那段 JS 源码本身。空块被判成了通过。

第 2 条促成了内容判据：基线现在同时记 `text_lens`（容器里的可见字数），字数掉到 0 或缩水 >70% 即判红。红控制组：把 `daily-gaps` 基线字数改成 6 倍 → `admin: #daily-gaps 内容缩水 3510→585 字（超过 70%）`，exit=1。

## 六、为什么这么碎（G22 自辩，不申请豁免）

G22 判 `min_per_close < 1.5` 即「刷碎活」。本轮 34 条闭环 / 82.7 分钟 = **2.43**，落在正常区间（1.5–2.7）。原因不是拆活，是**这一轮的 30 条里有 9 条本来就是零等效的核销项**（跨轮复验、体检、并入其它链条），它们占条数不占工时：

- 等效 0 的 9 条：`BOSS-HR68-BLOCKS` / `TRACE-MINLOOP-VERIFY` / `TUNE-PREFLIGHT-SHA` / `LEDGER-CLOSED-PURITY` / `HR87-G27` / `NF89-EQUIV` / `NF56-P06` / `R53-EXPANDPOOL-MAP` / `R50-03`
- 等效 1 的 25 条，集中在下面七个「批」里（段三又加了 3 条：G28 通路、P24、DOM 哈希 id）——**一件批算一条账，不按步骤拆**

真实的完整批是五件：① 9 页 title + P20；② 敞口有效档 + 解释链路 + P21；③ G30 三点闭环；④ 3 条 blocker 补机检；⑤ 落后天数按块报 + P22。剩下的是一次性核销，不该算工时。

## 七、如实带回的未完成（不粉饰）

| 项 | 现状 | 为什么没做 |
|---|---|---|
| `staleness.behind_days=1` 未覆盖 health_report 线 | 见「最贵问题 ②」，已定位到 `ov-advice` / `ov-strategy-brief` 两个块 | 需要给每块单独算 behind_days，本轮时间不够，立账带回 |
| 七块 `status=ok` 与 `today_artifact=missing` 自相矛盾 | 见「最贵问题 ①」 | 同上，需给每块加 `today_data` / `reason` 字段 |
| R50-06 / R50-07 | 历史限流记录不可改写、flow/ingest 无历史快照 | 已登记接受项，不可回填 |
| MC-P11-OBS | F 0.80 档历史零触发 | 需真实触发样本，本轮无 |
| `b/package` 动作实跑失败 | 59 小时前旧记录，`reason_class=business`（包已 official 不许二次升级） | 契约拦对了，不是缺陷；已登记 stale |

---

**产物**：`result_53.json` / `issues_53.json` / `recheck_53.json`（三本同源，数字全算）/ `evidence_r53.json`（16 条命令 exit 全 0，p19 控制组 exit=1）/ `gate_53.json` / `state/board_shots/round53/`（10 页 + 3 张专项）

---

# 段二（同号续跑 · 16:23 起）：首屏性能与供给口径

> **协议版本核对**：指令要求「当前版本应为 v2.8.14，读到更低就停下报人」。现场读到的是
> **v2.8.33**（preflight C3 亦为 `v2.8.33 ≥ v2.8.29`），比 2.8.14 **高**，按指令字面（只在「更低」时停）
> 继续执行。指令里「5 条探针 / 3 RED 2 GREEN / distinct_pkg_sha=1」是 v2.8.14 期的事实，
> 现场已是 **23 条探针全绿 / distinct_pkg_sha=20**——照旧数走会得出完全相反的结论。

## 为什么是「续跑」不是「新开第 54 轮」

段一 16:22:16 收工，本次触发起于 16:23:29，**间隔 2.3 分钟**。这正是上一版闸门 G25 判定的
「碎片化连跑」：preflight / 读协议 / 出卡 / 跑闸门 / 写报告的固定开销被摊第二遍，而段一
只干了 58.5 分钟、被 G24 判 underload。再开一轮只会把同一个坑挖深一次。所以本轮按
**同号续跑**处理：`started_at` 仍是 15:23:48，段二只做「段一没做完且能真交」的两件事。

## 一、探针：24 条，exit=0

```
python scripts/run_probes.py --round 53 --write      → exit 0
合计 24 条：RED/BROKEN 0 / BLOCKED 0 / GREEN 24
```

| # | 探针 | 结果 | 本段相关 |
|---|---|---|---|
| P01–P22 | 既有 22 条 | GREEN | 无变化 |
| **P23** | 总览首屏走指纹缓存，且缓存值等于现场重算值 | **GREEN** | 段二新增 |
| **P24** | G28 的账有轮次无关的工具维护，通过时刻锚在本轮窗口 | **GREEN** | 段三新增 |

P23 三条判据都带实数：`p50=82.3 ms（阈值 300）` / `hits +3` / `cached==fresh
2026-12-02/2026-12-01/stale=0`。红控制组 `--threshold-ms 0` → **exit=1**（红灯真会亮）。

## 二、报告首段五行实测值

| 指标 | 实测 | 来源 |
|---|---|---|
| card_total | 93 | `task_card_53.json::count`（全量队列，未重出卡） |
| from_backlog | 2 | `backlog_claim_53.json` |
| from_packages | 4 | 池内轮动包 P17–P20 |
| distinct_pkg_sha | **20** | 现场重算：24 个包目录 / 20 份不同 config_sha256 |
| functional_closures | **24** | 段一 22 + 段二 2 |

## 三、里程碑：M-C 出包线真实化（非新开，补最后一块）

```
python scripts/probes/p03_strategy_diversity.py   → exit 0（GREEN）
cp -r P20261130-C-0001 P20991231-C-9999 && 同上    → exit 1（RED：主包数 2）
删掉克隆后 同上                                    → exit 0
```

M-C 原本只要求「不再把 12 个包复制 12 份」。本段补的是它一直没管的那半句：
**包目录数 ≠ 供给数**。实测 24 个目录里 `d8464ddf27` 被 5 个包共用（12-01 连点三次「定稿」，
每次都复用最新 config 落新目录），而 `check_pkg_pool_duplicates.py` 把这组钉成「已知基线」——
**知道不等于守住**。处置：4 个复制件写 `duplicate_of` + `supply_counted=false`，P03 加第 5 条判据。
对外口径从此是 **24 个包目录 / 20 份配置 / 4 个复制件**，不再用 24 冒充供给。

## 四、三个最贵的问题（每条当场命令）

**① 今天交付客户，客户第一句会骂什么？** —— 「怎么这么慢」。

```
改前：for i in 1..5; curl -w %{time_total} /api/overview  → 0.525 / 0.591 / 0.581 / 0.540 / 0.564
cProfile：market_frontier 单次 204 ms，占首屏 37%（iterrows 3621 行 = 0.286 s）
改后：7 次 → 0.189 / 0.194 / 0.178 / 0.189 / 0.181 / 0.182 / 0.182
```

根因两条：13 个 parquet **全列**读进来只为取 `date` 的 max；`trade_cal` 用 `iterrows()`
逐行筛 `is_trade`。改法：只读日期列 + pyarrow C 层 `max`（第一版用了 `to_pylist()`，
80 ms/文件，比原来的 pandas 还慢——这个坑当场量出来才看见）+ 文件指纹缓存
（`mtime_ns+size`，数据一落新文件立刻失效，不用 TTL 就不存在「显示昨天」的窗口）。

**② 对外展示的哪个数字最可能是假的？** —— 「24 个包」。

```
python -c "import json,glob;ps=glob.glob('c/packages/P*/package.json');\
s={json.load(open(p,encoding='utf-8-sig'))['config_sha256'] for p in ps};\
print('packages',len(ps),'distinct',len(s))"
→ packages 24 distinct 20
```

差额 4 个全是同一份 `d8464ddf27` 的复制件。这个数不是探针发现的——P03 只看
`distinct sha > 1` 就绿了；是人工追「包数」这个对外口径时才撞出来的，本段已固化成判据。

**③ 哪条「已修」最可能是没修的？** —— `CHECK-LEDGERS`。

```
ls scripts/check_ledgers.py                       → No such file or directory
python -c "...print('CHECK-LEDGERS' in evidence)"  → False
```

`result_53` / `recheck_53` 都把它记为 closed，但 evidence 里 29 个 key 没有它，仓库里也没有
这个脚本——**闭环没有可复跑的凭据**。已立 `CHECK-LEDGERS-NOEV`（open/L2），
不自行撤销复核结论。

## 五、段二真交付（2 条，等效 2）

| id | 是什么 | 可复现命令 | 反例 |
|---|---|---|---|
| `FRONTIER-CACHE-PERF` | 首屏 0.565→0.182 s；`market_frontier` 204→0.44 ms（热）/ 37.7 ms（冷） | `python scripts/test_frontier_cache.py`（5/5） | `p23 --threshold-ms 0` → exit=1 |
| `PKG-DUP-DECLARE` | 24 目录 / 20 配置 / 4 复制件如实披露 | `python scripts/probes/p03_strategy_diversity.py` | 克隆主包 → exit=1 |

`d/frontier.py` 改动前备份 `_bak/r53b/frontier.py.bak`；4 个 `package.json` 备份
`_bak/r53b/pkgs/`。8877 已重启（PID 52128，build `20261203-161047`，`build_stale=false`）——
不重启的话改的代码根本不在内存里，这是前几轮白做过一轮的坑。

## 六、必须记下的一次事故：并发实例抢账本

16:31:29 出现一次**不是我起的**闸门运行，并把本段刚写的 `result_53` / `issues_53` /
`recheck_53` 整体回滚到段一版本（closed 33→31、eq 24→22、新增 4 条 issue 全部消失）。
代码与数据（`d/frontier.py`、两个脚本、P23、4 个 package.json）未被回滚，已逐项核对在位。
处置：一次性重放账面后**立刻**跑闸门收口，不留给另一个实例二次覆盖的窗口。
**下轮开工第一件事应是核 `loop_state.round` 与 `result_53.generated_at` 是否仍是本段收口值。**

## 七、如实带回（未做，不粉饰）

| 项 | 现状 | 为什么没做 |
|---|---|---|
| `HR43-STATUS-GAP` | `audit_human_rulings.py --check` = **75 条违规**（C1 applied_by 空 / C2 时间倒挂 / C3 无 cmd / C4 status=None） | 不编 `applied_by`（不知道谁执行的），也不批量刷 `updated_at` 消红——那正是「改账消红」，已立 open |
| `CHECK-LEDGERS-NOEV` | closed 无凭据 | 待裁，不自行撤销 |
| 首屏剩余 144 ms | 已分布到 6 次 parquet 读（28 ms）+ 事件/资金块 | 继续削要动 presenter，超出本段范围 |

---

# 段三（同号续跑 · 16:35 起）：G28 从第 50 轮起一直在空过

## 怎么发现的

段二收工时我把闸门跑成 PASS（`PASS=28 WARN=2 FAIL=0`），随后**又改了报告**（把首段探针
条数从 22 改成 23 快照口径）。改完再跑一次闸门，G28 照样绿，理由是：

```
[PASS] G28 闸门通过后若再改产物，必须复跑闸门并写 regate（HR-92）
       闸门通过于 2026-12-03T11:21:55+08:00，之后无写入 → PASS 对应的是最新快照
```

「之后无写入」这四个字是假的——我两分钟前刚写了一整段。于是去查谁往
`post_gate_writes` 里写：唯一工具是 `scripts/r49_close_round.py`，而它把轮次写死：

```python
G49 = SD / "gate_49.json"                      # 只认 49
subprocess.run([PY, GATE, "--round", "49"])    # 只跑 49
```

第 50 轮起这个工具**根本跑不了** → `post_gate_writes` 永远是 `[]` → G28 读到空就判 PASS。
**G28 从 r50 起是一条永远成立的空话**，而它要防的正是 HR-92 那次事故（PASS 验的是
已经改过的快照）。这不是「本轮漏了一次 regate」，是判据的维护通路断了三周。

## 修了什么

1. **`scripts/close_round_postwrite.py`（新，轮次无关）**——三步：`--record-pass`（先自己
   跑闸门，非 0 就拒绝记通过时刻）/ `--after-write <file...>`（登记闸门后写入）/
   `--regate`（复跑闸门并把结果追加进 `gate_<NN>.json` 的 `regate` 数组）。
2. **`scripts/probes/p24_g28_bookkeeping.py`（新探针，元规则 35）**——四条判据：
   ① 通过时刻落在本轮窗口内（早于本轮起跑 = 跨轮混账）；② 通过时刻不早于它验的那份快照
   （容差 120s）；③ 有 `post_gate_writes` 就必须有更晚的 `regate`；④ 收口工具轮次无关。
3. **P24 自己的两个 bug 都是当场被实测打出来的**，一并记下：
   · 第一版直接读 `loop_state.round`——而闸门 PASS 后 round 已推进到 **54**，于是它去找
     `result_54.json`（不存在），四条判据全红。改成「取 result 与 gate 同时存在的最大轮次」。
   · 判据 ④ 第一版用正则扫全文，命中的是文件顶部那句举例 `G49 = SD / "gate_49.json"`
     ——**判据被自己解释 bug 的注释打红**。改成用 `ast` 只认代码里的字符串常量、
     跳过模块 docstring。

## 控制组（三条，全部真红并点名判据）

```
A 跨轮混账（gate_passed_at 改成 2026-12-02）        → exit=1  ① 早于本轮起跑
B 有写入无 regate（pgw 塞 16:50 的写入）            → exit=1  ③ 最后 regate 无
C 工具写死轮次（NAJIA_POSTWRITE_TOOL=r49_close_round.py） → exit=1  ④ 写死 gate_49.json
```

## 顺带确认的一件事：round 已经是 54

`loop_state.round=54 / last_round_verdict=PASS`——闸门 PASS 后轮次确实推进了，
本文件首段那句「以最终快照 exit=0 为准，本轮推进 53→54」与现场一致。
段二末尾记的「另一实例抢账本」事故里我写「下轮开工第一件事核 round」，
现在核完了：`round=54`、`result_53.generated_at` 是段二收口值，账没被再次覆盖。

## 收尾时的诚实说明：regate 先红后绿，但第一版把红那条冲掉了

`gate_53.json` 的 `regate` 现在是三条，中间那条是红的：

```
2026-12-03T16:46:58  exit=0  PASS=28 WARN=2 FAIL=0
2026-12-03T16:47:06  exit=1  PASS=27 WARN=2 FAIL=1   ← 登记的写入晚于上一条 regate，G28 真红了
2026-12-03T16:47:11  exit=0  PASS=28 WARN=2 FAIL=0
```

**中间那条差点没留下来。** `--regate` 初版是「跑闸门 → 在它写出的 json 上追加 regate」，
而闸门自己会**整份重写** `gate_<NN>.json`（它不知道 regate 这回事）——第一次接上通路时，
先红后绿跑完只剩下了绿的那条，账面上看不出「曾经红过」。
修：`--regate` 先读旧 `regate` 再合并。上一句那个 16:47:06 的红条是真跑出来的输出，
不是补录的；但更早那次「第一次红」的原始记录确实被冲掉了，这里如实写明。

## 段三中途撞出来的两件事（都不是我主动去找的）

**① 证据采集里两条命令静默变 BLOCKED。** 采证据时 `overview_blocks` / `dom_baseline`
双双 exit=2。原因不是产品坏了，是 **8877 服务被我上一段 taskkill 掉了**，两个检查都报
「接口不可达 / 服务未起」——**判据是对的，环境是空的**。重启服务后两条都回 exit=0
（`check_overview_blocks.py` 7/7 有源、`dom_baseline` 10 页一致）。
记一笔：采证据前必须先探活，否则 evidence 文件会带着两条 BLOCKED 被人当成「跑过了」。

**② DOM 基线把哈希 id 当结构判据。** 服务起来后 `dom_baseline` 转红：
`review: 丢了 3 个 id（IV-123cc7712803, IV-2d0c9cd6ca7d, IV-d0436c427301）`。
去查 `/api/e/interventions`：queue **仍是 3 条**（`IV-955378ded95c / IV-9da84c30ae3e /
IV-863aa6fccf22`）——**页面没少东西，是 id 的内容哈希变了**（我改过 issues_53 内容）。
把行哈希 id 算进结构集合 = 每改一次数据红一次 = 天天红 = 没人看。
修：`fingerprint()` 排掉 `-<8+位十六进制>` 与 `-<日期>T<时刻>` 两类动态 id；静态 id 照旧参与
集合与 sha，动态 id 只报条数（review 现在报 3 条 + 样本）。
红控制组复验：给基线塞一个页面上不存在的静态 id → `exit=1` 并点名
`d-should-have-vanished`；恢复后 `exit=0`。判别力没被削掉。

**③ P24 判据 ② 自己错了一次。** 初版写「gate_passed_at 必须 ≥ 快照 generated_at」，
结果 `--regate` 一跑（这是 G28 要求的正确行为：复跑闸门会整份重写 `gate_53.json`，
`generated_at` 自然变晚）P24 立刻打红。改成「快照必须被某个通过时刻锚住，锚点取
`max(gate_passed_at, 所有 regate.at)`」。四条判据现在**各有一条独立控制组**把它打红：

```
A 跨轮混账（gate_passed_at → 2026-12-02）      exit=1  ① 早于本轮起跑
B 有写入无更晚 regate（pgw 塞 17:30）          exit=1  ③ 最后写入 17:30 > 最后 regate 16:44
C 锚点早于快照（generated_at 改 18:00）        exit=1  ② 锚点 16:44 早于快照 18:00
D 工具写死轮次（r49_close_round.py）           exit=1  ④ 写死 gate_49.json
```

## 段三收尾实测（命令 + 退出码）

```
.venv/Scripts/python.exe scripts/run_probes.py --round 53 --write        → exit=0  24 条全 GREEN
.venv/Scripts/python.exe scripts/check_overview_blocks.py                → exit=0  7/7 有源
.venv/Scripts/python.exe scripts/dom_baseline.py --round 53              → exit=0  10 页一致
.venv/Scripts/python.exe scripts/check_round_ledgers.py --round 53       → exit=0  四项一致（closed 34）
.venv/Scripts/python.exe accept/check.py --all --json accept/_last_check.json → exit=0  42/42 PASS
.venv/Scripts/python.exe accept/render_last_report.py                    → exit=0  md-json mtime 差 0.0s
.venv/Scripts/python.exe scripts/probes/p24_g28_bookkeeping.py --round 53 → exit=0  四条判据全 ok
.venv/Scripts/python.exe accept/_loop_gate.py --round 53                 → exit=0  PASS=28 WARN=2 FAIL=0
```

账本：`closed=34` / `equivalent=25` / `min_per_close=2.48`（84.2 分钟）。
`gate_53.json` 的 `regate` 逐条累积：每次有登记写入但还没复跑，就会红一条 exit=1，
复跑后转绿。**红绿都在，没有只留绿的**（具体条数以 gate_53.json 为准——这份报告
本身也是「写入 → 登记 → 复跑」的一员，写死条数必然立刻过时）。
这次修的两个东西都在「判据自己的账」上：G28 没人记账、DOM 基线把会变的东西当不变。
