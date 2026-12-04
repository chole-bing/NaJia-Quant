---
id: TASK-18
title: '[ISSUE r50] R49-09'
status: 待办
assignee: []
created_date: '2026-12-03T03:19:59Z'
updated_date: '2026-12-04T01:20:46Z'
labels:
  - 待查问题
dependencies: []
priority: 中
type: 缺陷
ordinal: 18000
---

## Description
**这是什么**：第 r50 轮自动化检查登记的问题单，当前状态「closed_by_dev」。

**问题**（重要 / major 级，板块：c/ 与 accept/）：M1 验收红：c/w4/_ledger/runs.csv 的回测结果路径指向 C:\Users\14997\AppData\Local\khQuant\backtest_results\…，不在仓库内

**实测证据**：python scripts/migrate_run_artifacts.py --apply → 复制 86 / 改写 86 / 回读不可解析 0 → PASS；python scripts/check_result_paths.py → 绝对路径 0 行、镜像命中 86、解析不到 0 → PASS；python scripts/selftest_result_paths_void.py → 7/7 PASS

**预期 vs 实际**：预期「路径全部相对化或落在仓库内」；实际「实迁完成：87 行外机绝对路径 → 0 行；86 个结果目录真搬进 c/w4/_ledger/artifacts/（20 MB）；4 行按事实标注（1 行原目录已丢失标 [PATH-VOID]，3 行 exit=1 本无结果目录）。check_result_paths.py 由 exit=1 转 exit=0。」。

**验收判据**：见 issues_49.json 同 id 的 criterion

**复现命令**：`grep -c 'C:\Users' c/w4/_ledger/runs.csv`

**修复提示**：这条与「迁移到另一台电脑」直接冲突：换机后这些路径全断。下轮优先
