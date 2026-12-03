# 第 16 轮 · 审核报告（出题轮 · 本趟第 5 次全量）

**协议版本 v2.8.1** ｜ 审核方：只读，未改任何业务代码 ｜ 出具时间：2026-11-25T19:12:28+08:00

## 一句话结论

**REJECT。** 机器可判项全绿（`verify_board.py` 退出码 0，无硬失败），六维无 ≤2 分维度（最低「易用性」「信息清晰度」各 3 分），但 13 个动作仍全为 `NOT_BUILT`、首屏「N 个动作没有 HTTP 执行入口」横幅仍在、线上 8877 仍返旧空态文案 —— 本轮仍有 7 条 blocker 未闭环。

---

## 第 0 步：机器可判表（先跑脚本，后打分）

命令（cwd=`quant`，进程级 TEMP/TMP/TMPDIR=`E:\_NAJIA_TMP`）：
`.venv/Scripts/python.exe scripts/verify_board.py --round 16` → **退出码 0**，`hard_fail=[]`，`checked_at=2026-11-25T19:08:29+08:00`。

| 检查 | 本轮实测 | 判读 |
|---|---|---|
| 页面可达 | 9 / 9（13.3K–67.6K 字节） | 全部 200 |
| 接口真数据 | 24 / 25（stub **0**，empty 1） | 唯一 empty 是 `/api/overview`（当日无产物） |
| 契约缺口 | 0（后端注册 49 / 前端调用 47） | 无 404 按钮 |
| POST 键对账 | 错位 0（适配器 26 / POST 路由 26） | 无静默回退 stub |
| 插件三方对账 | 后端 9 / dsh 浮层 9 / 导航 9 | 集合相等 |
| 身份探活自检 | 通过（端口被占时判否） | 已执行，不是「未执行」 |
| 动作作业 | **13 / 13 NOT_BUILT** | 作业系统未建 |
| 空态词频 | 44 处（overview 一页 19 处） | 见六维第 4 维 |
| 截图 | 9 / 9 → `state/board_shots/round16/`（19:08） | 属本轮，未复用旧图 |

补充脚本：`.venv/Scripts/python.exe scripts/verify_dsh_runtime.py` → **退出码 0**，A–G 七项全过（构建标记 `b20261125-1440-identity-probe`、四条路由、工单消费者、status 8 字段、skills 5、心跳 19:08:48、4/4 回执）。

全量自检：`.venv/Scripts/python.exe -m _selftest_all` → **341/343**，失败组 `W3 端到端`、`UI 端点接线`（与本轮独立重跑同值，未引用开发方数字）。

---

## 覆盖矩阵（L1–L7，七层全部触达）

| 层 | 检查项 | 方法 | 命令（cwd=quant） | 判定 | 实测说明 |
|---|---|---|---|---|---|
| L1 统计正确性 | 今日四指标独立重算 | 以今日产物重算首屏四指标 | `python -c "import glob;print(sorted(glob.glob('d/out/scores_*.parquet'))[-1:])"` | blocked | 最新评分 `scores_20261118.parquet`，无 `scores_20261125.parquet`，e/e.db 无今日成交 → 今日指标无分母 |
| L2 门是否真在拦 | HR-09 A_STRICT 是否真停 | 喂必然失败的输入（缺 `bars_train.csv`）看是否静默回落 | `python -m b._e2e_w3` | pass | 抛 `b.batch.BarsConfigError：已按 HR-09 A_STRICT 停机（不静默退回 bars.csv）`，并打印修复命令 |
| L3 测试集隔离 | 守卫是否真抛错 + 日志单一真源 | 对 `data/_test` 直接调 `guard_path` | `python -c "from d.test_guard import guard_path;guard_path(r'data\\_test\\x.csv')"` | pass（issue_ref=R16-13） | 抛 `TestSetAccessError` 并给完整路径；日志已收敛 `_GUARD_LOG`；但 Q9 对拍窗口仍落在测试段 |
| L4 数据与产物 | 产物日期与两份验收产物同步 | 核对 mtime 与最新评分 | `ls -la accept/last_report.md accept/_last_check.json` | fail | `last_report.md` 09:32 vs `_last_check.json` 16:32，差 7 小时；最新评分停在 20261118 |
| L5 流程 | 13 个动作有无 HTTP 入口/作业回执 | 查目录与路由 | `ls state/jobs; grep -rn "api/job" ui/` | fail | `state/jobs` 不存在、`ui/` 无 `api/job` 路由、13 动作全 `NOT_BUILT` |
| L6 契约一致性 | 参数集项数三方对照 | 两接口项数 + 页面页眉 | `python -c ".../api/admin/params"` / `/api/params/tiers` | fail | 48 项 / 63 项 / 前轮 66·86 项三种数字并存；页面红条自曝 1 项不一致 |
| L7 看板 | 九页可达 + 六维评分 | `verify_board` 新起服务出 9 图后逐张看图 | `python scripts/verify_board.py --round 16` | pass（机器项） | 9/9 页 200、24/25 真数据、桩 0、键错位 0、三页账 9/9/9、探活通过 |

> 无 `not_reached`：七层均在时间盒内触达；L1 为 blocked（今日无产物），不是跳过。

---

## 看板六维评分（依据 `state/board_shots/round16/` 9 张截图，本人看图打分）

| # | 维度 | 分数 | 定位到页面位置的理由 | 引用截图 |
|---|---|---|---|---|
| 1 | 美学风格 | **4** | 深色底 + 单一暖黄强调色，无花哨渐变；字号三级清楚（overview「总览」> 卡标题「今日盈亏（sim）」> 卡内说明小字）；params 页页眉状态条 / 参数列表 / 底部来源三段重心稳 | `overview.png`、`params.png` |
| 2 | 布局合理性 | **4** | 左栏 8 项固定导航 + 主区栅格；overview 的账本行、四指标卡、七步状态对齐一致、间距统一；扣 1 分：首屏黄金位被黄色「13 个动作的 HTTP 执行入口」通告条占据，而它是产品缺陷不是业务重点 | `overview.png`、`risk.png` |
| 3 | 易用性 | **3** | 导航→页→参数→保存草稿路径清楚，失败有 toast「该动作未接线 + 命令行」（`nav_common.js:151`）；但 13 个动作按钮点下去只能拿命令行替代，须再到终端跑一次，两步变四步 | `convert.png`、`pitch.png` |
| 4 | 信息清晰度 | **3** | 四卡空态已各自不同：分别指 `scores_20261125.parquet`、`breadth_20261125.json`、F 因子、`state/alerts_20261125.json`，并带「最近一次产物 20261118」与 next_cmd（overview.png 中部四卡）；页眉标「数据源: 本地只读 / 下载 / 快照 未构建」。扣 2 分：① 8877 常驻进程仍返旧文案，真实用户看到的四卡还是同一句（R16-17 复发）；② params 页顶部红条「参数值在页面/接口上不一致」等于承认同一参数两个真值（R16-04） | `overview.png`、`params.png`、`admin.png` |
| 5 | 简单易学 | **4** | help 页「七层是啥 → 术语表 → 颜色/数字约定 → 页面目录 → API 清单」自解释；术语表覆盖 t_low / 五刀门 / dty / PBO 等 11 词；扣 1 分：「哪个动作必须去命令行」仍靠 nav 提示才知道 | `help.png` |
| 6 | 参数介绍/标识/解析 | **4** | params 每项有「管什么 / 和谁配对 / 改了会怎样」+ 取值范围 + 「d/config.yaml 共 48 项（14 项锁定）」，锁定/可编辑标识清楚；扣 1 分：basis/unit 仍 0/48，「为什么是这个值」只有行内跳转无正文 | `params.png` |

- 无维度 ≤2 分 → 不触发「打回重做」；3 分维度对应待改项 R16-17 / R16-04。

---

## L7 三个数字（本轮实测）

1. **`source=stub` 接口数：0 个**（25 个 GET：real 24 / empty 1 / stub 0）。
2. **未接线按钮数：13 个**（全 `NOT_BUILT`：a/task、a/run、a/stop、a/finalize、b/parse、b/translate、b/verify、b/package、c/mode、c/answer、c/draft、c/finalize、d/liquidate）。
3. **参数可溯源占比：严格 0/48 = 0%；宽松 48/48 = 100%**。分子=有 basis 决策出处的项；range/desc/impact/tier/kind 均 48/48，`unit=0 / basis=0 / default=0`。

---

## 老板裁定 11 条逐条落位

| 裁定 | 承载 issue | 状态 | 进展 / 卡点 |
|---|---|---|---|
| HR-02 | R15-02 | open/blocker | runs.csv 仍未补跑 daily-2 |
| HR-04 | R15-07 | open/blocker | 核验台仍单票样本，未达 3 票各 ≥30 笔 |
| HR-10 | R15-04 | open/blocker | 三条红线断言仍未进主验收表 |
| HR-12 | R15-05 | open/major | 无逐文件 sha256 清单与 diff 备份盘 |
| HR-13 | R15-06 | open/minor | 台账 applied=false 与 v2.8.1/G16 已生效脱节 |
| HR-15 | R16-02 | open/major | 5 孤参数已成开关，`blacklist_force_liquidate` 端到端验收句仍无证据 |
| HR-16 | R16-03 | open/major | 参数台 48 项（目标 86），e/config 22 项只进 3 项 |
| HR-17 | R16-04 | open/major | impact/tier 48/48，但两接口 48≠63、页面自曝 1 项不一致 |
| HR-18 | R16-05（+R1-15） | open/blocker | 0 个 `/api/job`、`state/jobs` 不存在、横幅未删 → 五项验收一项未达成 |
| HR-19 | R16-14 | doing/major | 六维与「数据缺失/设计缺陷」分离已产出；「故意改坏页面」控制组仍缺 |
| HR-20 | R16-06 + Q09 | deferred/L3 | `verify_dsh_runtime` exit=0 七项全过；applied 待人确认，留档 Q09 |

### HR-18 四项数字
- 13 个动作**真接线数 = 0**：`POST /api/job/<action>` 0 条、`state/jobs/` 不存在、409 单飞 / 900s 超时 / 清仓只出 `orders_*.csv` 无对象可验。
- 首屏横幅**仍在**：`ui/static/nav_common.js:106` 渲染，`overview.png` 顶部黄条可见 → 「必须已删」未达成。

### HR-20
- 浮层九页 9/9/9；`/api/meta/health` 返回 `service=纳佳量化工作台 · UI`、`stub_mode=false`；探活自检「通过（端口被占时判否）」；`verify_dsh_runtime` exit=0。

### HR-16 / HR-17
- 参数台 48 项、locked=14；`/api/params/tiers` free 34 / soft 15 / hard 14 = 63，与 48 差 15 → 三套口径不一致项 ≥1。

---

## 新增与闭环

- **R16-17 本轮判 open（同一缺陷在服务进程上复发，沿用原 id）**：代码层证据 = 19:08 新起服务的 `overview.png` 四卡说明逐字不同（4/4 distinct，各含源文件名 + 缺失日期 + next_cmd）；但 8877 常驻进程 15:58 启动早于 `adapt_overview.py` 17:42 的修复，线上 `/api/overview` 四卡仍同一句、`snapshot_id=empty-20261125`。修复只在文件里、不在被服务的进程里。
- 另 5 条 closed_by_dev（R15-10 / R15-11 / R16-11 / R16-12 / R16-15）保留留档，证据见 `issues_16.json`；R16-01（日历过期仍报 ok）功能已修，但闭环手续属复核轮，本轮保持 open。

## 遗留手续
- 服务端路径统一写 `ui/server.py`（不再写 `ui/api/server.py`，后者会 404）。
- DR16-02 证据已过期（count 2→16，裁定已执行），本轮不再引用旧值。

## 需要你拍板的事
1. **Q09（HR-20）**：运行时七项全过，只差点 `applied=true`。
2. **R16-05 / R1-15（HR-18）**：13 个动作要不要统一作业模型（决定看板「能干活」还是「只能看」）。
3. **R16-17**：8877 是否允许立即重启（秒级中断）让新文案上线。

## 诚实边界
我无法独立验证 khQuant 本身的复权/成交明细是否正确；能验的只是本项目信号与公式信号是否同源。该条按 `escalate=L3` 留在问题单，不假装验过。
