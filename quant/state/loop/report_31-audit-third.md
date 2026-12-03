# 第 31 轮复核（第三段）审核说明

时间：2026-11-29 22:02 +08:00 · 审核方 audit-r31c · 只读 evidence/issues/ruling_31.json，未读 result_31.json。cmd 均真跑，out 为实测原文。

## 一、4 条新裁定：22:12 服务重启后 4 条全闭环

新 PID 32556。首次判 still_open 的根因：旧服务进程 21:41 启动，早于 21:50~21:55 代码修改，旧代码常驻；重启后三条 HTTP 真实路径复验全通过，详见 recheck。

**R31-08/B → closed（重启后复验）**
- 直调 → `cum_buy 404362.2>capital 100000`、`overdrawn True`、`metrics_usable sim/live=False`；HTML 7 处；e.db `(218,506347.9)` 未变。
- 重启后 `curl /api/e/report` → 同值 `accounting_warning` + `metrics_usable False/False`，前端红字横幅与置灰可渲染。控制组：旧进程无字段→新进程有字段，判 closed。

**R27-01/B → closed（重启后复验）**
- `accept/check.py` 三条 B1/B4/B5 全 FAIL（旧 WARN→真红）；直调 `build_argv` 抛 NO_PKG/409。
- 旧进程 HTTP POST 曾返 200 并起作业（failed/exit_code=3）；重启后复验 → **HTTP=409, error_code=NO_PKG**，前置拒绝在真实路径生效。判 closed。（探测作业如实记录，未改业务代码。）

**R31-02/B → closed（重启后复验）**
- 直调：`TIERS {'suggest':41,'fixed':15,'locked':14}`，14 项 editable=False、无解锁（fixed 21→15 是 6 项升级）；后端拒写、JS 六处守卫、JS_OK。
- 旧进程 HTTP 曾 locked=0、apply 放行；重启后复验：`/api/d/config` → locked=14/LOCKED_EDITABLE_FALSE=14（守卫触发）；`POST /api/params/apply` → data.ok=false/error_code=PRECHECK_FAILED（后端拒写）。双拒在真实路径生效，判 closed。

**R31-05/B → closed**
- 重跑脚本 → `WROTE … lines=52 / PKG 12 MISSING_Q11_PAIR 12`；报告四节：§1 逐 RUN（5 个列缺三产物）、§2 12 包逐字段（sha_a/sha_b/rank/run_id）、§3 trials 106 条缺 p_value/t_stat、§4 下一步；`grep -c 'sha_a\|缺哪些字段'=13`；b/runs 仍不存在（旧无清单、新有具体缺口，控制组成立）。脚本 `lines=52` 为列表长度，文件实测 62 行。判 closed。

## 二、第一趟已做项（覆盖）

- **R30-01 → still_open**：11-27 九步终态实存（7 ok+2 skipped，scores/orders 53104/132590 B），`_reap_stale`/`_on_timeout`/atexit/SIGBREAK 代码均在；但 done_when 要连续 3 交易日——11-26 仍 running、11-28 仅 1 步、11-29 无文件。75% 部分达成。
- **R31-03 → closed**：`grep -rn "'/api/job'" ui/static/ | wc -l` 由 0 变 2；nav_common.js:700 fetch + 625 paintJobHistory + 692 log_tail，JS_OK；/api/job 实返 13 动作，失败作业仍在。
- **R31-09 → still_open**：实跑 `results 41 Counter({'A':11,'B':8,'C':5,'D':6,'E':6,'F':5})`，契约目录「38」清零、分组写清；但「41」仍出现在 4 处（P-Z:21/30/236、00-索引:22），00-索引自称「条数只写在 P-Z §三」与自身矛盾，未满足「只写一处」。
- **R31-10 → still_open**：health 三次 0.664/0.596/0.631s <1.2s、service=`纳佳量化工作台 · UI`、source=real（开发方只写这三项属实）；但 verify_board 运行时前置仍「未执行」、七项 4/7，dsh 未启动，expected 未达。
- **R31-07 → unverifiable**：需人工拿 kh 成交明细与通达信同一买点比日期，本轮未做，按 §12 进问题单。
- **closed_by_dev 留档三项**：R30-04 closed（`_fails` 并集 RESULTS+MODULES，当前 5 FAIL → EXIT=1）、R31-04 closed（latest_available=11-27 已有真 scores 产物，非冒充）、R31-06 closed（三种分母说明仍在接口与页面 2 处）。

## 三、ruling 合规裁定

六份裁定逐条查三样：
1. `choose` 逐字 ∈ `options_seen`：R30-05/R31-01=A，R31-08/R27-01/R31-02/R31-05=B —— **全部合规**。
2. `evidence_checked` 非空 —— **全部合规**。
3. 字面 cmd 重跑对账 —— **4 条 out 不符（过期/不自洽）**：
   - R30-05 ev1 记 `['20261116','20261118']`，重跑 `['20261118','20261127']`（11-27 真跑后变化）；
   - R30-05 ev2 记 `2026-11-19.verify.json / 0`，重跑 `2026-11-27.verify.json / 1`；
   - R31-01 ev1 记 `FAIL / RC=1`，重跑 `PASS / RC=0`（门修复后变化）；
   - R27-01 ev1 记三条 WARN，重跑三条 FAIL；且其 cmd 写 `grep B1/B4/B5`，按字面执行匹配不到三行，实际用的是 `-E 'B1|B4|B5'`，cmd 与 out 不自洽。
   - 其余：R31-01 ev2=0、R31-02 ev2=18、R31-05 ev1 目录缺失、R27-01 ev2 tasks=5、R31-08 ev2 -302376.5/404362.2 —— 相符。R31-08/R31-02 部分 evidence 为描述性伪命令，不可逐字重跑。
- 依 01 §10.1 第 3 条，命中即判对应 issue 为 still_open，并**新提违规 issue R31-12**（T1/major）。过期源于裁定执行改变状态，非捏造，但协议将「过期」明列为违规，须记录命令真实写法与快照时点。

## 四、覆盖与计数

issues_31.json 中 status=open/doing 的 11 个 id（R31-08、R30-01、R27-01、R31-03、R30-05、R31-02、R31-05、R31-07、R31-10、R31-09、R31-01）全部进入 recheck.items；另覆盖 3 个 closed_by_dev（R30-04、R31-04、R31-06）与 1 条新提（R31-12），共 15 项。逐 id 集合比对无遗漏。

verdict 统计（以 recheck_31.json 为准，含 22:12 重启复验）：closed 8（R31-08、R27-01、R31-02、R31-03、R31-05、R30-04、R31-04、R31-06）、still_open 6（R30-01、R30-05、R31-10、R31-09、R31-01、R31-12）、unverifiable 1（R31-07）。4 条新裁定全部闭环。R31-12 保留原判（裁定证据过期）。
