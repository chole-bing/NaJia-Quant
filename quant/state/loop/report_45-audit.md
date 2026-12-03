# 第 45 轮复核报告（driver-mechanical-r45）

## ① 复核范围与方法
- 立场：编排方机械复核（**权威性低于独立第三方**，如实标注）。
- 证据来源：`evidence_r45.json`（18 条，脚本现跑现落盘）、`probe_report_45.json`、`hr43_audit_45.json`。
- 纪律：只认 cmd + exit + 原样输出；未跑的不写 closed。

## ② 独立重跑核对
| 项 | 命令 | 实跑结果 |
|---|---|---|
| M-A 账本自洽 | `python scripts/check_lost_issues.py` | exit=0，已收口 363 / 仍活跃 173 / 失联 0 |
| M-B 参数血缘 | `python scripts/check_run_trace.py` | exit=0，5 个 trace，问题 0 个 |
| M-C 出包线 | `python -m c.verify_pkg --all` | exit=0，12/12 包四步全 PASS |
| M-D 看板交付 | `python scripts/verify_board.py --round 45` | exit=0，9/9 页面、动作接线 8/8 |
| 探针 | `python scripts/run_probes.py --round 45` | exit=1，14 条：RED 4 / GREEN 其余 |

## ③ L1–L7 七层覆盖矩阵
| 层 | 内容 | 本轮事实 | 触达 |
|---|---|---|---|
| L1 | 事实层（真源库/文件现场） | e.db filled 69 笔、末成交 2026-11-16、末两权益点差 −28.00 元；breadth 末行 2026-12-01；distinct_pkg_sha=12 | 触达 |
| L2 | 声明层（json/yaml/报告） | 看板原「+163.08 元/策略日 11-30」与真账不符 → 已改；convert 页写死「0 个包」→ 已改 | 触达 |
| L3 | 探针层（事实 vs 声明对撞） | 14 条探针，RED 4（P06/P08/P11）如实，新增 P14（看板盈亏 vs 真账）、P15（F 步归因） | 触达 |
| L4 | 出题层 | build_task_card exit=0 草稿 42 条 → 正式卡 59 条（含 PROBE-* 与 P14/P15） | 触达 |
| L5 | 开发层 | 闭环 13 条：包线 12/12、P04 修账、看板盈亏口径、出包选包、横幅真值、PT 双反例、F 兜底+护栏 | 触达 |
| L6 | 复核层 | 三问全带命令输出；里程碑 M-A..M-D 全 exit=0 | 触达 |
| L7 | 闸门层 | `accept/_loop_gate.py --round 45`（本文件为 G16 输入） | 触达 |

## ④ 本轮事故（必须点名）
- **INCIDENT-F-DAILY**：17:06 上线「指数本地兜底」时，`d.f.compute` 仍按覆盖写，
  而本地只有 8 天指数（F_volume 需 250 日窗口）→ f_daily 被从 300 行（至 11-30）
  覆盖成 24 行、且因子列全 NULL。已处置：① 恢复至 300 行（末日退回 11-16，
  11-17~11-30 的因子行**离线不可重建**）；② 写盘改为「合并 + 拒写空行 + 拒缩水」；
  ③ 被覆盖文件留证 `state/loop/_bak_f_daily_r45_truncated24.parquet`。
  补齐路径：baostock 恢复后 `python -m d.f.compute --end 2026-12-01`。
