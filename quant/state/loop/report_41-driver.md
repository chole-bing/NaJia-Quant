# report_41-driver · 第 41 轮（协议 v2.8.21）

## 首段实测值

- preflight：exit=0（C1–C4 OK / C5 WARN=合法升版认账 v2.8.20→v2.8.21 入 drift log / C6 WARN=TEMP 指向）· C3 v2.8.21 OK
- 探针：exit=1 首跑 3 RED（P04/P06/P11）→ 修账+两连跑收敛后 **2 RED / 0 BLOCKED / 9 GREEN**（P06/P11 如实红，G20 已立账）
- 五行：card_total=82（草稿 80+插入 NF76/NF77）/ from_backlog=0 / from_packages=48 / **distinct_pkg_sha=12** / functional_closures=9（P4）
- 收轮：closed_count=27（recheck 机械汇总，含 2 条镜像口径按 G15 记 closed_by_dev）/ min_per_close 与 active_minutes 见 result_41.json 机械字段

## 开机自检六项表

C1 cwd OK / C2 关键件 9/9 / C3 v2.8.21 OK / C4 e.db 235 行 OK / C5 WARN 认账（升版非洗白）/ C6 WARN（TEMP）

## 探针表（终态）

P01 GREEN / P02 GREEN / P03 GREEN（16 包=2 套 test_scaffold / 生产 0）/ P04 GREEN（修账后）/ P05 GREEN / P06 RED / P07 GREEN / P08 GREEN / P09 GREEN / P10 GREEN / P11 RED

## 里程碑 M-KEEP41

- verify_pkg 1..4（1 号包）exit=0 ×4（A 路 REG-KEEP41）
- verify_board --round 41 exit=0，无硬失败，9 截图
- check_run_trace.py exit=0（2 trace 0 问题，PT 血缘回归）
- 全量 accept/check.py --all：PASS 41 / WARN 1（C3 数据泄漏嫌疑，历史已知）/ FAIL 0

## 四路交付

- A：PKG-SHA8/9/10 步级 9 条 closed（步级独立验收命令）+ TU 前置体检（distinct_pkg_sha=12）+ NF76 M-E 选型材料（docs/）+ REG-KEEP41
- B：NF64 反例 4/4（豁免齐全/缺项判红/未来日期判红/当日违规计红）+ NF65 红灯（p11 exit=1 + 反例 2 条）+ PROBE-P06/MC-R30-01 如实 blocked（盘后包未产生）
- C：NF77 三数上墙（//c 页 curl 实测）+ NF65 上墙（/d 页红灯）+ NF67 五端点实测已生效（重启发生在本轮开始前外部窗口）+ REG-BOARD41
- D：P04 修账（recheck_40 重复登记 PT 条目去除，19=19）+ HR-43 销账 42 条（26 partial/12 not_done/4 done+终判附注）+ issues_41 机械生成器 + 失联基线
- 编排方：changelog v2.8.21（HR-64 升版程序补齐）+ C3 升版 + applied 回写 5 条（HR-64/65/75/76/77，P10 GREEN）+ 账目修账 v3（G01 短号/G12 熔断计数+19/G15 枚举/G21 唯一命令）

## 元规则 36 三问

1. **客户第一句骂什么**：会指着 /d 页红色警示条问「F 折减为什么 300 个交易日没生效」（curl 实测「F 折减超期」上墙）；看到策略页「可交付生产 0 套」会追问交付计划（HR-77 口径如此，如实展示）。
2. **哪个对外数字最可能是假的**：抽查 sim.json cash=61698.0 对回 e.db（235 笔，buy 460200/417853.6，sell 98200/108241.4）——P01 GREEN 口径一致；策略供给三数（2/test_scaffold/0）对回 c/packages 16 个 package.json logic_class 全 test_scaffold——两边一致，**本轮未发现假对外数**。
3. **哪条已修最可能没修**：抽 NF64-HR-64 真重跑 d/tests_r41/nf64_waiver_counterexamples.py → 4/4 PASS exit=0，豁免/判红/未来日期/当日违规四场景全部符合期望——**真修**。

## 自问自答记录

self_inquiry=sufficient（三问均带当场命令输出）。

## must_carry（下一轮）

- MC-R30-01-POST：15:30 盘后包发布后重跑当日九步（P06 预期回 GREEN）
- MC-P11-OBS：F 折减观察期持续（HR-75，第 1 天），转正判断待观察期满请示老板
- MC-P06-HIST：九步历史缺失日如实保留（历史不可回填），只续当日
- MC-PKG-POOL：PKG-SHA11/12 步级池待排
- MC-C3-LEAK：check.py C3 WARN（b/_ledger/bars.csv 吃测试段行情）泄漏嫌疑排查

## 熔断/异常

无熔断。子 Agent 本轮 5/5 无卡死（先落盘初稿方案生效）。无 sleep 空耗（time_farmed=false 机械判定）。
