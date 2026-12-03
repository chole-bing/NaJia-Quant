card_total: 88
from_backlog: 28 (HR-44 2 + HR-FEED 26)
from_packages: 60 (P1 26 / P2 16 / P3 8 / P4 10)

# 第 49 轮 · 审核日报（出题轮 · REJECT）

结论：**REJECT**。新增 3 条 blocker（R49-02/R49-03 及复现自任务卡的 NF89/NF87）+ 4 条 major + 2 条 minor，共 13 条。看板本轮截图只出了 4/9 页（含 /trace 缺失），L7 无法做完整六维评分。

## 环境体检（先跑，不写完不开审）
- `python -c "import shutil;print(shutil.disk_usage('C:').free/1024**3)"` → `36.3`（≥5GB，全速）
- `python -c "import os;print(os.path.exists(r'E:/Quant/khQuant/data'),os.path.exists(r'E:/Quant/khQuant/kh.exe'))"` → `True True`（与派单"False"相反，见 R49-07）
- `ls E:/Quant/khQuant/data` → `BJ SH SZ config.json`；`SH=3280 SZ=3706 BJ=0`
- `python -m _selftest_all` → `合计 399/399`，`自洽校验：通过 399 + 失败 0 = 399 → OK`

## 覆盖矩阵摘要（七层全触达）
| 层 | 检查项 | 方法 | 结论 |
|---|---|---|---|
| L1 | P06 缺口/连续数自算 | 读 facts 对拍文字 | pass（gap4/accepted4/consec3/checked8 一致） |
| L2 | P06 四个负例会不会红 | `selftest_probe_p06.py` | pass（4/4，A/B/D 均按期望红） |
| L3 | 测试集隔离 | 时间盒耗尽 | not_reached（顺延下轮最前） |
| L4 | run_trace 结构 | 读 effective_params[0] | pass（path/value/source/callsite 四段齐） |
| L5 | 顺延是否被当闭环 | 过滤 result_41.closed | **fail**（含 1 条"顺延"） |
| L6 | 三方页清单 + still_open | 读 PAGES/NAV、result_42 | **fail**（verify_board 少 /trace；79>73） |
| L7 | 三数 + 截图覆盖 | 静态计数 + 截图目录 | **fail**（round49 仅 4/9，无 trace.png） |

## 逐层证据（命令 + 实际输出）

**L1 统计正确性**
`python scripts/probes/p06_pipeline_state_integrity.py` → exit=0，`facts:{gap_days:4, accepted_days:4, consecutive_ok_days:3, checked_days:8, latest_date:2026-12-02}`，actual=`"8 个 state 九步全 ok（4 天为已登记缺口）；历史缺口 4 / 当前连续 3"`。数字自洽，PASS。

**L2 门是否真在拦**
`python scripts/selftest_probe_p06.py` → exit=0，`合计 4 条：PASS 4 / FAIL 0`；A→BLOCKED(2)、B→RED(1)、D→RED(1)、C→GREEN(0)。负例确实变红，PASS。

**L3 测试集隔离**
`(not reached)` — 18 分钟时间盒在第 16 分钟耗尽，未跑 `data/_test` 路径扫描。按 §4.1 ③ 写 not_reached，不进 carryover 结论。

**L4 数据与产物**
`python -c 读 state/run_trace/PT-R45-001-override-total-asset.json` → `effective_params[0]={"path":"chain.max_total_pos","value":1.0,"source":"yaml_default","callsite":"d/gate/limits.py:63"}`；`steps` 5 条各带 callsite。路径→取值→来源→调用点四段齐，PASS。

**L5 流程**
`python -c "import json;print([x for x in json.load(open('state/loop/result_41.json'))['closed'] if '顺延' in str(x)])"` → `['"HR-65..77 applied=false 顺延(本轮入卡8+顺延7)"']`。closed 25 条里 1 条是顺延说明，**FAIL**（R49-03）。

**L6 契约一致性**
`grep PAGES ui/server.py` → 含 `/trace`（10 项）；`client.js PAGES` 含 `/trace`（10 项）；`nav_common.js NAV` 含 `/trace`（10 项）。
`grep PAGES scripts/verify_board.py` → 第 62-64 行只有 9 项，**无 `/trace`**。
`python -c print(result_42['still_open_count'])` → `79`，而卡内要求 73。**FAIL**（R49-01、R49-02）。

**L7 看板（三个具体数字）**
1. stub 接口数：**unverifiable**。本轮 verify_board 未产出完整 stats（round49 截图仅 4/9），无法在不伪造的前提下给完整计数；可核实事实：`ui/server.py:790 source="stub"` 仍是无适配器时的回退路径。**不猜成通过。**
2. 未接线按钮数：**0**。证据 `nav_common.js:719`「该清单现在恒为 0 条」，`ui/server.py:340 meta/not_wired` 的 `not_wired_catalog` 现为空。
3. 参数可溯源占比：**73/73 = 100%**（`state/params_lineage.json count=73`，每条含 `source_file` + `source_locator`）；更严六字段口径 `67/67`（basis/range/default/impact/tier），`unit` 仅 `56/67`。
另：`ls state/board_shots/round49/` → `convert.png mining.png overview.png pitch.png`，仅 4 张，缺 risk/review/params/admin/help/trace。**六维评分因缺图不成立**（R49-06）。

## 五条 blocker 逐条对齐
- **PT-运行追踪最小闭环**：run_trace 文件在（steps+effective_params 含 path/value/source/callsite），但 `/trace` 页从未进过截图验收 → **still_open**（R49-01/R49-06）。
- **TU-调优前置体检**：`distinct_pkg_sha=16`（task_card_49:18），仅采信卡内值，本轮未独立重跑 → 记 pass 但注明未复算。
- **NF87-HR-87**：result_41.closed 仍含"顺延"假闭环 → **still_open**（R49-03）。
- **NF89-HR-89**：still_open_count=79 > 73，且缺 basis 算法 → **still_open**（R49-02）。
- **NF56-HR-56**：P06 两字段已在输出，但缺"连续3天逐日9步明细" → **still_open**（R49-04）。

## 诚实边界
我无法独立验证 khQuant 本身复权/成交是否正确（§12）；kh 数据根与 exe 实测存在（True/True），与派单不符已记 R49-07。本轮磁盘 36.3 GB，未写 C 盘临时文件。
