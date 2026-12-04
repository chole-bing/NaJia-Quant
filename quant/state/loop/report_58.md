# r58 驱动报告（sweep · 约 70 分钟 · 单 Agent 实跑）

## 结论先行
- 卡 141 条，blocker 7 条：**6 条闭环带可复跑证据**，NF56-HR-56 结构性未达（需 ≥3 个未来交易日全 9/9）。
- closed=11 / equivalent_closed=11（按 G11 本轮不自封闭环：HR-78/119/95/111/112 记 delivered_pending_review 等独立复核）。
- 探针收口 37/37 全绿；P26 中途因 HR-78 被 receipt 自动置 applied=true 转 RED，按宪法回退 partial_progress 后复绿。
- **顺手抓出并修复 2 个真 bug**（详见「真 bug」节）；立 2 条新 issue（R58-NF56-CONSECUTIVE-0 / R58-PAGE-ROUTE-404 / R58-EVIDENCE-MISMATCH-5，共 5 条在 issues_58）。

## 开机（第 −1/0 步）
- 版本闸：v2.8.33 ≥ 2.8.30 ✓；preflight --write exit=0（C1–C5 全绿，C6 WARN 不阻塞，C5 指纹无漂移）。
- 探针开跑 37/37 GREEN；失联检测 exit=1（175 条旧账在册，p35 确认检测本身可信）。
- 卡：build_task_card --round 58 --write → --promote（141 条，7 blocker，boss 配额空转批次）；认领 TASK-6/TASK-8。

## 六条 blocker 闭环（全部有 cmd+exit）
1. **TU-调优前置体检 / FIX-R57-TU-PKG-SHA**：`tu_precheck.py` exit=0，distinct_pkg_sha=20>1 → 允许建参数网格。
2. **FIX-R56-P11-F-DRY-HIST**：P11 GREEN + 三侧直读一致（config dry.f_dry_run={default:False,locked} / registry False / parquet 301 False+12 校准期）——301 天「配置说 dry 数据说 live」的打架已按 HR-111 消除。
3. **FIX-R57-G28-REGATE-OVERWRITE**：`selftest_regate.py` 3/3 PASS（覆盖组 A 证明重跑闸门 regate 不丢）；gate_57.json regate=5 条在多次重写下存活（对照 gate_56=None 的历史病灶）。
4. **PT-运行追踪最小闭环 / FIX-R57-PT-TRACE-E2E**：`check_run_trace.py` exit=0（8 trace/0 问题，4 个反例 run verdict=red）；HTTP `/api/trace?run_id=PT-R45-001-override-total-asset` 回读 recorded=true、5 步 5 参数、chain.total_asset=5000(override) 与默认值差异如实标注；截图 docs/shots/r58_trace.png（页面全渲染）。

## 真 bug 两个（都是「存在≠能用」）
1. **R58-FACTOR-SERIES-500**：`/api/factor/series` 上线以来从未成功过一次——server 统一 `fn(params,payload)` 约定，series 旧签名把 params dict 当 factor → `TypeError: unhashable type: 'dict'`（HTTP 500）。修复为 analyze 同款拆参；实测三态（正常 5 行真值+双真源 provenance / NO_SUCH_FACTOR 诚实报错 / 缺参给示例 URL）；固化 `selftest_factor_series.py` 8/8 exit=0。
2. **R58-ACTIONS-DRIFT**：13 动作「能不能点」两套判据打架——CLI 判 b/package 前置不满足（ALL_OFFICIAL），API 只查锁判 free，控制台显示可点、点下去 409。修复：`jobs.preflight_all` 复用 `check_actions.probe`（导入失败显式 ok=false 不静默降级）；HTTP 实测 b/package 行带前置原因、与 CLI 逐字一致；截图 r58_admin.png 可见。

## TASK-8 / HR-78 四页（老板亲提）
- 自检命令：`check_pages_usable.py` exit=0（五页通 5/0，含 4 条反例）。
- /a 因子分析：页面真渲染 IC 表（f_total 0.0969 pass…115 工具目录）；/e 绩效复盘：净值+指标+红色混合账本警告如实；/admin：13 动作表带前置原因；/trace：运行追踪 E2E。
- 区间切换真重算实测：from/to 2026-09-01~10-31 → interval applied=True、trades 98→60、胜率 71.43%→88.33%、基准 sh000300 同窗 −13.57%。
- 启动按钮实弹：POST /api/job/a/task → job_id → success/exit=0 + 日志回执带 argv。**未验**：a/stop 实弹、物理改名数据源级反例 → HR-78 记 partial_progress 不进 closed。

## 其他验收
- **HR-95 四项全过**：打印含「单轮闭环上限 12 / expected_deferred 129」；close_cap/expected_deferred 两字段在卡；141 条无重复 id；删正式卡后 `--check-formal` exit=1 + stop_reason=missing_card（恢复 exit=0）。
- **HR-112 复验**：`selftest_tunable_e2e.py` RESULT=PASS（11 条可定位/落盘/回读，越界拒，未 verified 不落盘）；`accept/check.py --all` 42 PASS。
- **HR-111/112 evidence 回写** implemented（旧 by_status=not_implemented_yet 与事实矛盾）；**5 条中文伪命令换成可执行等价命令全部 exit=0**（HR-107/108/110/111/112，_r58_runtime_equiv.json）。
- **HR-119**：gen --check 真红（9 处漂移）→重生成复绿 exit=0；页面级六段+箭头全通（含运行证据段）；文档层 51 条 name_cn/runtime 待写 → partial_progress。
- **证据面**：verify_applied_runtime 实跑 81 条 → reproduced 36 / mismatch 10（5 条伪命令已修，5 条状态漂移立账）；P26 欠账 0 全在册。

## 已知不足（诚实声明）
- 工时约 70 分钟（时间盒 105）；等效 11 < 12 门槛差 1 条，G23/G24 以闸门实跑为准，不硬凑。
- NF56-HR-56：连续 3 交易日 9/9 结构上造不出来（12-04 factors rc=4 是源侧无当日数据的正确拒绝）。
- /mining /review /risk /pitch 老路由名 404（立账 R58-PAGE-ROUTE-404）。
