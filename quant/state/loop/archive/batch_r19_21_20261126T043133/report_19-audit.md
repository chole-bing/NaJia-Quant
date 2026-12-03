# 第 19 轮 · 审核报告（backbone / M1）

**一句话结论：M1 未完成，四条验收命令只过 1 条（audit=0，gen_params_doc 缺失，0.00025=105，1M=75），判定 REJECT；看板与 dsh 运行时本身全绿，但 13 个动作仍全 NOT_BUILT。**

## 一、M1 四条验收命令（我亲手跑）

| # | 命令 | 实测 |
|---|---|---|
| 1 | `audit_consistency.py` | **exit=0**，63 条（48/12/3），四条判据全过 |
| 2 | `gen_params_doc.py --check` | **exit=2**，文件不存在 |
| 3 | `grep 0.00025 c/ e/ d/ \| grep -v params.yaml \| wc -l` | **105**（要求 0）；剔历史包后 75；真代码 7 文件：build:715、kh_plan:50/120/130、render:458、slots/{extract:202,gap:402,schema:121} |
| 4 | `grep '1000000\|1_000_000' c/ \| wc -l` | **75**（要求 0）；kh_plan:87 默认 1M，templates 2 份、w4 9 份 |
| 附 | `state/gate_report.json` | **不存在**，65/65 覆盖率无凭证 |

额外发现（R19-01）：`audit_consistency.py` 是自证式——只比对生成它的同一组 locator，path 集合还以二手产物 `state/params_six_fields.json` 为准，不扫 c/，所以「审计 rc=0」与「105 处错值」能同时成立。清单说「真代码 4 处」也少报：实为 6 文件 7 处（render 1 + slots 3 未计入）。

## 二、看板（自跑，不引开发方自评）

`verify_board.py --round 19` → **exit=0，无硬失败**。9/9 页可达；真数据 **24/25**（桩 0，唯一 empty 是 /api/overview）；契约缺口 0（49 注册/47 调用）；POST 键对账错位 **0**（26/26）；插件三页 9/9/9；探活通过；**13/13 动作 NOT_BUILT**；空态词频 **44**。截图目录 `state\board_shots\round19\` **存在，9 张**。参数说明四字段 65/65，但 basis 挂上游条款 0/65。按 backbone 规则六维不打分。

## 三、dsh 运行时

`verify_dsh_runtime.py` → **exit=0**，七项全过：A 启动标记/路径、B 四路由、C 工单消费者、D status 8 字段、E skills 5 个、F 心跳新鲜（23:24:45）、G 积压 4/4 已回执。

## 四、老板裁定 25 条 applied=false 的归宿

- **属 M1（1）**：HR-39（三真源唯一权威/删幽灵/source_sha256）。
- **被 M1 解锁（5）**：HR-15 五个真开关、HR-16 参数台 22 项、HR-17 双维度分级、HR-29 basis 65/65、HR-31 第 7 组——都等 params.yaml 成为唯一真源后才能落地。
- **与 M1 无关（19）**：M4 看板 HR-18/23；M5 日更 HR-02/24/25；M6 验收 HR-10/19/26/35/37；T1 契约留痕 HR-12/27/36；T3 HR-34；T4 HR-30；T6 HR-28；G18 HR-33；人工核验 HR-04；协议/看板 HR-13。全部已在问题单或 backlog 有账，无静默略过。

## 五、七层覆盖

| 层 | 判定 | 关键实测 |
|---|---|---|
| L1 参数 | fail | 5/5 结构参数独立重算一致；但真源链缺件、审计自证 |
| L2 风控门 | fail | max_total_pos/max_industry_pos 0 命中（M2） |
| L3 测试集 | pass | 主流程日志 0 条 data/_test 命中 |
| L4 产物 | fail | e/out 5 个日期目录，d/out 0 个，账本路径口径不一致（M5） |
| L5 流程 | fail | runs.csv 18 行，daily-11-2x 6 条；无 status/append-only 断言（M5） |
| L6 契约 | fail | e/e.db 无 orders 表，trades 缺 5 契约字段（M3） |
| L7 看板 | fail | 真数据 24/25、缺口 0，但 13 动作全 NOT_BUILT |

## 六、台账

issues_19 共 **7 条：blocker 3 / major 4 / minor 0**。R1-15 原样保留（id、queue_item=T5、status=open）。新增仅 1 条（R19-01，M1 内）。non-M1 的 major/minor 一条未进 issues_19；backlog_frozen 仍 21 条，**本轮追加 0 条**。注意：R16-04/R18-05/R15-12 三条本属 M1 却被冻结在 backlog，本轮按 M1 复审，建议 M1 关闭后去重。

## 七、诚实边界（§12）

khQuant 自身算得对不对，我仍无法独立验证；R3-04（L3，需人眼对一份成交明细）仍在 backlog，未被本轮掩盖。环境无阻塞：C 盘 44.5GB，kh 根与 kh.exe 均在，TEMP=E:\_NAJIA_TMP。
