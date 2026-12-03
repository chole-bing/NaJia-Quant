# 第 19 轮驱动报告 · mode=backbone · M1 参数单一真源

> 协议 v2.8.1（2026-11-25 老板裁定：看板验收交审核 Agent，L7 六维度评分卡，任一维 ≤2 分打回重做不推进 round）。
> 本轮时间 23:23–23:46；档位 `backbone`（HR-40）；里程碑 **M1**；round **19 → 20**。

## 一、三项前置（全部实做）
- **必读 A**：`human_rulings.json` 40 条、**applied=false 25 条**，逐条归宿已写进 `issues_19.json.human_rulings_accounted`（M1 部分推进 3 / 被 M1 解锁 5 / 与主干无关 17）；没有无证据标 true。
- **必读 B**：审核方自跑 `verify_board.py --round 19` **exit=0**、无硬失败、9 张截图；9/9 页、真数据 24/25、POST 键差集 0、13/13 动作 NOT_BUILT。backbone 期六维不打分（M6 后整体打一次）。
- **必读 C**：驱动与审核各跑一次 `verify_dsh_runtime.py`，**7/7 exit=0**（pid 23144、四路由、工单消费者、8 字段、5 技能、心跳新鲜、积压 4/4 已回执）。

## 二、M1 四条验收命令（驱动独立复跑）
| 命令 | 结果 |
|---|---|
| `audit_consistency.py` | exit=0；63 条（48/12/3）；新增第 5 判据扫 14 个真代码 .py、命中 0 |
| `gen_params_doc.py --check` | exit=0；条数 63、**覆盖 65/65**、source_sha256=d2228701733a0d… |
| 佣金 `0.00025` | 全量 90（历史留档），**真代码 0**；实跑读到 0.0003 |
| 本金 `1000000/1_000_000` | 全量 67（历史留档），**真代码 0**；实跑读到 100000.0 |
| `state/gate_report.json` | 存在，covered=65 / expected=65 |

## 三、我替你做的决断
- `DR19-01`（R19-01：审计器要不要扫 c/ 副本）：三个方案 A 扩第 5 判据 / B 改出包链加 sha / C 维持现状只登记。实测三条证据：真代码 `0.00025`=0、`1_000_000`=0、`c.param_ref` 实跑 0.0003/100000.0 → 选 **A_extend_audit_scan_c**：改动最小，把现状变成机器可判、防复发；B 要动出包链与 12 份历史包，超出 M1；C 靠人守纪律，而「审计全绿 + 90 处副本」正是纪律失效的实证。回滚：删第 5 判据与排除清单常量即可，不动数据与历史包。

## 四、复核与闸门
- 复核 7/7 全覆盖：**closed 5**（R18-06/R17-01/R18-05/R15-12/R19-01）、**still_open 2**（R1-15 属 M4 原样保留；R16-04 = c/packages 三份 kh_plan 的 source_sha256=0，HR-39 的最后一步）。裁定合规通过（重跑 command 输出逐条相符，executed=true）。
- 闸门 `--round 19` **PASS=17 / FAIL=0 / exit=0**。中途发现并修正两处**结构病**：`decision_request_19` 原写扁平对象（无 `requests[].id`）、`ruling_19` 原写 `requests` 而非 00 §2.9 的 `rulings`+顶层 `executed`——导致 G05/G09 空跑。修正产物结构后 G05 才真正验到 choose。历史 `ruling_18.json` 仍是旧结构，未擅自改，待人裁。

## 五、状态与下一跳
- `round=20`、`status=continue`、`backbone.next=M2`（组合限额与持仓风控）、`last_round_verdict=REJECT`（复核仍有 2 条 still_open）。闸门在 backbone 期只作记账体检；本轮 round 推进依据是 M1 验收命令全 exit=0，终态闸门也 exit=0。
- 下一跳：M2 两道门 `max_total_pos` / `max_industry_pos` + 撮合前现金/持仓检查；R16-04 的三份历史包 sha 在 M6 一起收口。
- 无新 blocker、无熔断、未触发归档（19 是新批次首轮）。

本轮 C 盘可用空间：44.50 GB → 44.26 GB（变化 -240 MB）。
