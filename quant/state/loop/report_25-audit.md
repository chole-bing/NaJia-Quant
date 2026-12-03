# 第 25 轮（同号续跑第 2 趟）· 审核报告 · 2026-11-27 20:58

**结论：REJECT。** 上线剩余 **7 天**（2026-12-04 截止）。当日必交项：看板机器项 ✅ 全绿；M5 日更账本链 ❌ 仍 partial（前沿停 2026-11-19，缺 6 个交易日）；调度器可观测性 ❌ 仓内无 `state/sched*`，`next_run_at` 不可查 → 本轮不写「进度正常」（R25-25 open）。dsh 运行时 3/7 未通。

## 一、七层覆盖矩阵（G16 · 7 行齐全）

| 层 | 检查项 | 实测 | 判定 | 结果 |
|---|---|---|---|---|
| L1 | 自检分母、账本 daily 行数 | `-m _selftest_all`；csv 计数 | fail | 386/387，失败组「UI 端点接线 7/8」；daily 10 行（1 ok / 7 partial / 2 voided），11-25 一日 4 行 |
| L2 | 账本「只追加」门能否被反例打红 | `check_ledger_append_only.py` | fail | 第 [3] 条只筛 `status=ok` 且不比对 result_dir；唯一 ok 行指 e/out，对 d/out 零依赖 → 移走 d/out 仍 exit=0（R25-38） |
| L3 | 测试集访问闸 C1 | R25-20 / R18-09 现场 | fail | 11 条访问记录全 authorized=false；本轮未重跑细节，维持 open |
| L4 | 账本表头 / 主键 / 落盘路径 | 读 `b/_ledger/runs.csv`、`d/out/*/manifest.json` | fail | 表头带 BOM；`DJ-20261125-225137-sim` 撞两行；5 行 result_dir 指 e/out 而产物在 d/out；manifest `stale_days=0` 但 calendar_end=11-19（R25-32/33/35） |
| L5 | 日更幂等 / 自动跑 | 按 item_id 计数 | fail | daily-2026-11-25 计 4 行、无 voided（R25-34） |
| L6 | 契约与文档数字自洽 | `execution_queue.json` counts | fail | by_class 合计 27 vs total_after_merge 18 vs items 18；verify_first 称 7 实为 0（R25-39）；B1/B7 仓内无定义（R25-37） |
| L7 | 看板脚本 + 九图 + 六维 | `verify_board.py --round 25` | pass | 见第三节。stub 接口 0 / 未接线动作 0（1 条非 paper 通道 CHANNEL_NOT_WIRED）/ 参数可溯源 65/65（gate_report 口径） |

L1–L7 全部触达，无 `not_reached`；B-1、B-5 本轮未加深，沿用 open，不假装复核。

## 二、环境体检（baseline）

`_selftest_all` 386/387（`386 + 1 == 387` 已自校再写盘）；`checklist_hash` 6e2e70cf8b20/50cc9d06f762 未变、pass 未降 → 无 baseline_shift。kh 根在位（SH 3280 / SZ 3706 / BJ 0），kh.exe 在位，C 盘 44.22GB，py 3.12.10，TEMP/TMP/TMPDIR 内联到 `E:/_NAJIA_TMP`。历史 343→387 差额仍无解释（R25-07 open）。

## 三、看板验收（我自己跑，不引用开发方自评）

`verify_board.py --round 25` → **exit=0，硬失败 0**：9/9 页可达；真数据 24/25（唯一 empty=`/api/overview`）；契约缺口 0；POST 键错位 0（27/27）；插件三页账 9/9/9；探活通过；作业系统已建，13 动作 11 success + `b/package=failed` + `a/run=stopped`；空态词 44；截图 9 张于 `state/board_shots/round25/`。

| 维 | 分 | 能定位的理由 |
|---|---|---|
| 美学 | 3 | 暗色终端风克制、对比度够；overview 正文下方约 1/3 高度全空，四卡底边留白不齐，视觉重心落在中部空「会话」框 |
| 布局 | 3 | params 右栏「长表/04 号偏移」标签与左栏行高错位，整页约 9 屏；overview 首屏黄金位给「会话」输入框，四卡被压到第二屏 |
| 易用 | 3 | 四卡空态给了「投入」命令 + 缺哪天产物，失败路径可走；但 `b/package=failed`、`a/run=stopped` 界面无任何红/黄提示 |
| 信息清晰度 | 3 | 数字带 real/66 项/来源标注；但四卡全「今日无数据」，params 顶部橙幅自报「三套口径 13,588 处不一致」 |
| 简单易学 | 3 | 分组一~九、长期/特殊分档有中文说明；「映射/解码/长表 04 号」首现无解释，需口口相传 |
| 参数介绍 | 3 | 每参数带「见明细/见来源」+ long_table 偏移可追出处；但 65/66/69 三个总数并存，特殊档二次确认未见 |

六维均 3 → 及格，记待改（并入 R25-01/09/16/17），不阻塞推进。

## 四、dsh 运行时（只认脚本）

`verify_dsh_runtime.py` → **3/7，exit=1**。A 构建标记 ✓；B 四路由 ✓；C 工单消费者 ✓；D status 8 字段 **ConnectionRefused(10061)**；E skills 技能数 0；F 心跳 `state/ask_consumer.json` mtime=09:25（约 11 小时不新鲜）；G 积压 4/4 回执。**HR-20 不得标 applied**（R25-36）。

## 五、本轮怎么处理积压

`execution_queue.json` 18 条**原 id 原样**并入（带 `@backlog` 的保后缀），31+18=49；再从 `R25-32` 续 8 条新发现 → **共 57 条**：open 53 / doing 3 / closed_by_dev 1。`queue_item` 全齐、`escalate` 全为 L1/L2/L3、无斜杠合并、无重号 id。task_card 前 6 = R16-10、R15-12、R1-07、R15-12@backlog、R16-03@backlog、R16-04@backlog（全来自队列头部，class 顺序 blocker_pending→executable；verify_first 实际 0 条已立 R25-39）。

## 六、诚实边界

khQuant 自身算得对不对，我仍无法独立验证（两边都是本项目代码，同错也一致）——R25-29 保持 open，需人眼核一份成交明细对通达信图。
