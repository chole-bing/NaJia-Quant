# 第 24 轮审核报告（backbone · M5 前置）

**判定：REJECT** — 12 条 issue 全部 open（blocker 3 / major 9），无一条可标闭环。

- 看板第 0 步（我自己跑）：`scripts/verify_board.py --round 24` → **exit=0**，9/9 页可达，无硬失败，截图 9 张在 `state/board_shots/round24/`。backbone 期按协议不打六维分，只记证据。
- dsh 运行时：`scripts/verify_dsh_runtime.py` → **exit=0，7/7 通过**（工单消费者心跳 08:45:08 新鲜，积压 4/4 已回执）。
- 自检：`-m _selftest_all` → **350/352**，失败组 `W3 端到端`（ERROR 0/0）、`UI 端点接线`（5/7）。baseline 自洽（350+2=352）。
- 环境：C 31.34GB、E 112.03GB、kh 根/kh.exe 均在、SH 3280/SZ 3706/BJ 0、KH_* 三级全空、temp=E:/_NAJIA_TMP。无 env_blocker。

## 覆盖矩阵（L1–L7 全触达）

| 层 | 检查了什么 | 结论 | 对应 issue |
|---|---|---|---|
| **L1 统计正确性** | 自建 SQL 从 e/e.db 重算金额/费用/笔数（不 import 被测模块）；把 `daily_review.md` 的 198 笔·990.00 元与 params_six_fields 的分母逐项对账 | 账本算术自洽（amount−qty×price 偏差 0 笔；kept 227 笔/费 1139.35）；但复盘数字在账本任何子集都对不上（最接近 204 笔/1019.54）→ 复盘与账本不同源；参数表 total=65 而 stat 分母写 63 | R24-02、R24-01 |
| **L2 门是否真在拦** | 直接调 `d.gate.limits.cap_weight` 塞 3 组必然越界输入；另跑 order_id 分级 guard 的控制组 | 0.35+0.10 就被 industry 门以 0.45 拒 → max_total_pos=1.0 成死门、实际可用 40%；guard 控制组 15/15 全放行（这一条对） | R24-09、R24-07 |
| **L3 测试集隔离** | 跑 C 组验收集看 `logs/loop/test_access.jsonl`；读 `_LOCK.json`；grep 谁在读 etf_daily_test | 11 条读取日志 9 条未登记，首条 d/test_guard.py；锁 unlock_count=0 但读取仍发生 → 换链路即绕过 | R24-11 |
| **L4 数据与产物** | 读顶层 `e/out/health_report.meta.json`、`daily_review.md` 的 constructed_demo 与时间戳 | 顶层镜像是 2026-11-16 的 fixtures 复盘（constructed_demo=true，08:02 生成），正文只有一行小字，看不出构造数据 | 进 carryover（R23-10） |
| **L5 流程** | dsh 7 项 + `state/jobs` 最近作业 + `-m e.selftest` | 队列/工单链正常；日更链两处断：D 清算表缺 trade_date 进不了 E（e.selftest 10/11），b/package argv 指向包根 → exit=3 | R24-08、（carry R23-09） |
| **L6 契约一致性** | 自己枚举 `accept/check.py`（29 处 mod()、23 个唯一 id），再查关键断言存在性 | 现有条目抓不到本轮两类真缺陷：order_id_source、max_total_pos 各 0 条断言；G18 在闸门里 0 处 | R24-05、R24-12 |
| **L7 看板** | verify_board 第 0 步 + 三个客观数字 + 反向自检 `verify_board_selftest` | 页面/接口/契约/插件四类机器项全绿，自检 6/6（人为改坏会红）；一位 GET 为空、一个动作作业失败，见下 | R24-01、（carry R23-09） |

三个看板数字：**① `source=stub` 接口 0 个**（25 个 GET，24 真数据，唯一 empty 是 `/api/overview`，对应“总览四指标缺 6 块”）；**② 未接线动作 0 个**（`/api/meta/not_wired` items=0；另有 1 条通道级 e/import csv_export/ocr/manual 未接；13 个动作里 b/package 最近一次 failed exit=3）；**③ 参数可溯源 65/65 = 100%**（basis 全有值；我按 rows 数 unit 52/65、range 62/65，而文件自报 `stat` 用分母 63 写 50/63——两套分母打架，见 R24-02）。

## 队列头 6 条：逐条真伪

1. **R16-10（→R24-01）真红**：自检两组红；W3 端到端仍 ERROR 0/0（27 项一条没跑却占分母），UI 端点接线由 6/7 退到 5/7。
2. **R15-09（→R24-02）部分变化但未闭**：`gate_report.json` 从“不存在”变成“存在”，但只有 M1 参数覆盖 65/65，仍无 106×8 秩相关矩阵。
3. **R15-05（→R24-03）仍开**：基线指纹 db3a92d5…≠当前 check.py 6c7e3155…；无 diff 存档、无逐文件清单。
4. **R16-02（→R24-04）仍开**：三个参数的成对断言在 accept/ 下 0 命中，“做到 90%”没有机器证据。
5. **R16-07（→R24-05）仍开**：`grep -c G18 accept/_loop_gate.py` = 0。
6. **R16-14（→R24-06）仍开**：`accept/_drills` 只有 11-17 的 tamper 文字记录，无反向控制组脚本。

## 本轮新发现（3 条）

- **R24-10（blocker）**：9 处 kh_plan `end_time=20241231` 越过切分点 2023-12-29，含今天新建的 C-0001/0002/0003 — B-4 复发在新包上。
- **R24-09（major）**：整改 1 改成全局累计后，总敞口门与行业门判同一件事，max_total_pos 失效、实际可用 40%。
- **R24-11（major）**：测试集 9 条未登记读取，锁只挡“登记过的读”。

## M5 为什么还不能开

`04-回馈与整改单` 要求整改 1、2 闭环。整改 1 已闭；**整改 2（R24-07）仍红**：`pragma table_info(trades)` 20 列无 `order_id_source`，`TRADE_COLS` 也没有，代码注释自己写着“不会被写进 trades 表”。guard 的分级逻辑是对的（控制组全放行），缺的是落库这一跳。故任务单把它排在第 7 位、blocker 优先级，其余 11 条不得插队到它前面。

## 诚实边界（必须写进报告）

khQuant 本身的复权与成交明细我无法独立验证：所谓“信号与公式一致”两边都是本项目代码，同错也会显示一致（R23-15，L2 需老板或指定人抽验一次，本轮不重复深挖）。另外 B1（package.json gates 10≠8）、B7（golden_case_ext 缺失）两处验收集红本轮已观测，受 12 条上限未立条，已列入下一轮队列。

## 本轮没做的事（如实登记）

- 六维评分：backbone 期按协议不打分（仅记 9 张截图与三位数字）。
- B1/B7 的现场复现：只读了验收集输出，没有单独重跑 b.batch 的 promote 链。
