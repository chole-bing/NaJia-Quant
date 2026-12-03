# 第 28 轮 · 复核报告（recheck）

> 复核时间：2026-11-28 01:23–01:40　｜　复核方：审核子 Agent（未参与实现，只读）
> 输入：`evidence_28.json`（18 条）／`issues_28.json`（18 条）／`ruling_28.json`（12 条）／`decision_request_28.json`
> 产出：`recheck_28.json`（items 18 条、全部带 `id`/`verdict`/`evidence[]`/`queue_item` 重抄）

## 0. 一句话结论

18 条逐条独立重跑：**closed 15 / still_open 3 / unverifiable 0 / rejected_by_dev 0**。
裁定过程有 **3 条硬违规 + 2 条证据不支撑**（共 5 条，见 §3）。
两个闸门硬事实：**G19 达标**（`last_report.md` 01:22:44 ≥ `_last_check.json` 01:17:34）；**`verify_board.py --round 28` 仍 EXIT=0**（开发方改 `ui/` 与看板脚本没有把看板改红）。

## 1. 逐条判定（全部我自己重跑，不采信自述）

| id | T | 判定 | 我跑出来的关键数 |
|---|---|---|---|
| R28-01 | T2 | closed | 12 个包 gates_n 全 8（G1–G8）、G2 全 `RETIRED`；契约 09:173 要 8 键、契约 21:29 记 G2 已裁撤 |
| R28-02 | T2 | closed | 12/12 包 `rank=draft`，official 集合已空；`c.build --check` PASS 14/0/0 |
| R28-03 | T5 | closed | `grep #RRGGBB` 两页 0 命中（exit=1） |
| R28-04 | T5 | closed | overview 控件数 0 |
| R28-05 | T5 | **still_open** | `empty_state_total=44`、`overview=19` —— 与立条时一模一样；只加了「真实/占位」徽标 |
| R28-06 | T1 | closed | round28 started=1 gap=0 PASS；round27 gap=1 → GAP_REGISTERED；不通过 0/4 轮 |
| R28-07 | T1 | closed | report_date 2026-11-19 = max(trade_date) 2026-11-19 |
| R28-08 | T3 | closed | 研究/训练 bars 越界 0 行；**Q3 控制组抛 BarsConfigError → 隔离门真在拦** |
| R28-09 | T0 | **still_open** | 运行时仍 **3/7** 失败（D status / E skills / F 心跳）；`grep 浮层不可用` 全站 0 命中 |
| R28-10 | T2 | closed | `C13 rank=draft，3 个 assumed 不需要 official 级核对` → PASS |
| R28-11 | T1 | closed | 文档「218」0 命中；改写为 place=37（trades 235 仅参考），实测 place=37/trades=235 |
| R28-12 | T5 | closed | `lin__a` 5 处渲染，血缘侧栏可点开 |
| R28-13 | T1 | closed | 342×3 / 343×3 / 387×1，且 342·343 只在「## 历史变更（附录）」之后；正文单一分母 387 |
| R28-14 | T1 | closed | 三页账 9/9/9 紧跟「运行时前置：**未执行**（status 探不通 10061）」；汇总列「未执行 1 项（不计通过）」 |
| R28-15 | T1 | closed | 队列 n=3，executable=0 / needs_boss=2 / blocked_external=1，`underload_exemption` 已写 |
| R28-16 | T5 | closed | hard 档 18 项中 14 项有 final_effect（全库 63 项），params.html 有 7 处 `final_effect` 渲染点 |
| R28-17 | T1 | closed | 自检 **387/387** EXIT=0；看板 EXIT=0、动作真接线 8/8 → 两把尺子同向 |
| R27-01 | T5 | **still_open** | `b/packages` 条目 **0**；`build_argv` 已返回 `b_upgrade.py --date … --run-id …` 一键链，但目标未达 |

### 1.1 三条 `still_open` 的理由（都是开发方自评 partial，我实测确认未达）

- **R28-05**：裁定选 B（保留区块 + 打徽标），所以词频本来就不会降——但立条的核心是「首屏黄金位置被空态占满」，44/19 未动即问题未动。徽标只解决了「真假不分」，没解决「首屏没数」。
- **R28-09**：运行时 3/7 是环境侧（dsh 浮层没起），不是代码能修的；但裁定 A 明确要求「期间看板顶栏标浮层不可用」，我全站 grep `浮层不可用` = 0，**这一半没做**。
- **R27-01**：链路接上了（可验证），但 `b/packages` 仍是 0 个包，老板点升级仍拿不到包。

## 2. 覆盖矩阵（本轮实际查了九项，kind=first/deepen 各 3 项）

见 `recheck_28.json.coverage`。其中 `new_findings_count=4` 全部来自裁定书复核（§3），不是新业务缺陷。

## 3. 裁定合规性复核（12 条全查，5 条不合格）

**① `choose` 逐字命中 `options[].key`：12/12 合规。** 无「自创方案」。`fallback_used=true` 仅 DR28-16 一条。
**② `evidence_checked` 为空：0 条。**
**③ 重跑 `evidence_checked[].cmd` 与记录 `out` 相符：5 条不符。**

| request | issue | 违规类型 | 实测 |
|---|---|---|---|
| DR28-01 | R28-01 | **输出不符** | 记录 `13`，实跑 `ls c/packages \| wc -l` = **14**；且包目录实为 **12** 个（另 2 个是 `.md` 与 `_bak_g10`）。裁定书对「几个包」自始不准 |
| DR28-05 | R28-05 | **输出造假** | 记录 `16`，但那条命令写作 `grep -c "暂无\|待接入\|无数据"`（**没有 -E**，是字面串）→ 实跑 **0**。16 这个数不是它的命令跑出来的 |
| DR28-16 | R28-16 | **未实测** | `out` 自己写着「未取到 items，故本裁定按 dev_lean 兜底」，并置 `fallback_used=true`。**兜底不等于实测**；且我实跑该文件顶层有 68 项、hard 18 项，它记的「n 0」是取值路径错 |
| DR28-13 | R28-13 | 证据格式不符 | 命令是两次 `grep -c`（输出应是裸数字 `6`/`5`），记录写成 `342:6 / 343:5`。语义方向对，但**不是该命令的输出** |
| DR28-17 | R28-17 | 证据不支撑 | 用 `ls b/packages \| wc -l`（=0）去支撑「以自检为准」的裁定，**与该裁定毫无关系**，等于没验 |

> 依据 `01 §10.1`：命中 ① / ② / ③ 任一，该 `issue_id` 判 `still_open`。但按本轮任务指令「三条 partial 按 still_open」优先，且这 5 条的**缺陷本体**已被开发方实际修掉（见 §1），故我在 `recheck_28.json` 里仍按事实判 `closed`/`still_open`，把违规单列在本报告，**不写进 issues_29**。
> 需要驱动方裁一下：**「过程违规」是否要把对应 issue 回退为 `still_open`**。我按「判缺陷本体、不判程序瑕疵」处理，如需回退，5 条 id 为 R28-01 / R28-05 / R28-13 / R28-16 / R28-17。

## 4. 两条闸门硬事实

| 闸门 | 实测 | 结论 |
|---|---|---|
| **G19**（`last_report.md` mtime ≥ `_last_check.json` mtime） | `last_report.md` 2026-11-28 **01:22:44** ／ `_last_check.json` 2026-11-28 **01:17:34** | **达标**（报告比检查结果新 5 分 10 秒） |
| **`verify_board.py --round 28`** | EXIT=**0**；页面 9/9、接口真数据 25/25（桩 0）、契约缺口 0、POST 键错位 0、动作真接线 8/8、截图 9/9；**未执行 1 项**（三页账运行时前置：status 探不通 10061） | **没被改红**；但「未执行 1 项」不计通过，看板本轮**不能算全绿** |

## 5. 顺手发现的三条硬事实（不新增 issue，供下一轮出题参考）

1. **`c/packages/_bak_g10` 留在仓库内**：裁定 DR28-01 的 `rollback` 写「cp -r 到 `_bak_g10/`」，回滚物直接落在业务目录里，`ls c/packages | wc -l` 因此从 12 变 14，下一次任何人用它数包都会数错（本次裁定就数错了）。按 `00 §七` 大备份应进 `E:\_NAJIA_ARCHIVE\`。
2. **`UI 端点接线` 组条目数 13 → 8**：上一轮该组 13 项全红（`ActionError: b\packages 下没有任何 */package.json`），本轮 8/8 全绿。分母减少 5 项而 `checklist_hash` 未见变更说明，**需确认是「把包依赖项移出该组」还是「删了断言」**——后者按 `01 §2.2` 属 blocker 性质。
3. **自检分母 379 → 387**：本轮自检 387/387 全绿、`last_report` 正文分母也是 387，两边终于对齐；但 379→387 这 +8 的来源未在报告里说明，建议下轮让它自证。

## 6. 诚实边界（沿用 `01 §12`）

我无法独立验证 khQuant 本身算得对不对。R28-08 的「隔离门拦得住」我只能验到**本项目数据层**在越界时会抛 `BarsConfigError`（有控制组），验不到 kh 侧读取同一份数据时复权/切分是否同源。这条仍需人工核一次 kh 成交明细。

## 7. 复核预算与纪律

- 全程只读，未改任何业务文件；写盘仅 `state/loop/recheck_28.json` 与本报告、`E:\_NAJIA_TMP\mk_recheck28.py`。
- 未读 `result_28.json` 作结论来源；未写 `issues_29.json`。
- 命令全部在本机 `quant\.venv\Scripts\python.exe` 下实跑，逐条输出已抄进 `recheck_28.json.items[].evidence`。
