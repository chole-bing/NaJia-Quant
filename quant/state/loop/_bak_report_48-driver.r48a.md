# 第 48 轮 · 驱动报告（sweep · 协议 v2.8.26）

时间：2026-12-02 09:38:27 起 · 实际耗时 17.0 分钟 · 时间盒 105 分钟

## 零、开跑自检（命令 + 真实退出码）

```
python scripts/preflight.py --write   → exit=0
C1 工作目录 OK（quant → 项目根）
C2 关键件 9/9 全在
C3 协议 v2.8.26 ≥ v2.8.26
C4 真源库可读 trades=235 行
C5 身份指纹 v2.8.26 无漂移、无洗白
C6 WARN：TEMP 未指向 _NAJIA_TMP（不阻塞）
```

版本闸：`grep -m1 "^> 版本"` → **v2.8.26**，≥ 要求，继续。

探针：`python scripts/run_probes.py` → **exit=1**，16 条 **1 RED / 15 GREEN**。红的是 P11
（F 折减 dry 311 日、超期 251 日），与上轮一致，**未洗绿**。

失联：`python scripts/check_lost_issues.py` → exit=0，**失联 0**。

出卡：`build_task_card.py --round 48 --write` → 草稿 **81 条全量**；`--promote` → 正式卡
`task_card_48.json`（81 条，blocker 6 / major 70 / minor 5）。distinct_pkg_sha=12（真值）。

## 一、本轮闭环 19 条（equivalent_closed = 17）

扣减 2 条：PT-运行追踪（r42 已修，本轮仅独立复验）、NF89（账目回填，HR-89 明令不算交付）。
半步数 = 19 − 17 = 2。PKG-SHA1..12 在 r44/r45 已销账，**本轮不重复计入**。

| # | id | 做了什么 | 命令 → 实测输出 |
|---|---|---|---|
| 1 | NF87-HR-87 | 新增闸门 **G27**：非交付条目不许进 closed（说明类/REG-MC 前缀/审计镜像/evidence 早于任务卡/closed_count 手写放大） | `python scripts/gate_g27_selftest.py` → **7/7 控制组全过**，5 反例必红 + 2 正例必绿，exit=0 |
| 2 | NF92-HR-92 | 新增闸门 **G28**：闸门通过后再改产物必须复跑并写 regate | `accept/_loop_gate.py --round 48` 输出含 G28 项 |
| 3 | TU-调优前置体检 | 新增 `scripts/tu_precheck.py`：distinct_pkg_sha>1 才允许开参数网格 | `python scripts/tu_precheck.py` → `distinct_pkg_sha = 12（16 个包，12 份不同配置）`，exit=0 |
| 4 | F-OBS-LEDGER | 新增 `scripts/build_f_obs_ledger.py`：HR-75 观察台账 + 折减影响对照 | `--write` → 台账 1 天（status=observing）；**12-01 折减生效会掉出 t_low 12 只 / 435 只**；`--check` 幂等 exit=0 |
| 5 | PROBE-P06-TWO-NUMBERS | P06 补「历史缺口 N / 当前连续 M」+ facts 结构化 | `p06_pipeline_state_integrity.py` → `gap_days=4, consecutive_ok_days=2` |
| 6 | NF95-HR-95 | `build_task_card.py` 增 `--promote` / `--check-formal`；缺正式卡必须停轮 | 缺卡时 `--check-formal` → **exit=1** 打印 `stop_reason=missing_card`；`--promote` 后 → exit=0 |
| 7 | PKG-POOL-EXPAND | 新增 `c/expand_pool.py` + 注册表扩池 13..16（MC-PKG-POOL 要求「新配置不是复制」），三道护栏 | `python -m c.expand_pool --from 13 --to 16` → 新增 5 份非基线配置，exit=0 |
| 8–11 | PKG-13/14/15/16 | 四个新包四步交付（后端/契约/反例/双 sha） | `c/verify_pkg.py --index 13` → **4/4 PASS**；14/15/16 同 |
| 12 | VERIFY-PKG-MAP-FIX | `c/verify_pkg.py` 包号→目录写死 `P20261130` 前缀，扩池后指到别的包造成假红 → 改读 `state/pkg_pool_map.json` | 修前 `--index 13` = **3/4 FAIL**（渲染≠盘上）；修后 **4/4 PASS**（同一份包） |
| 13 | PARAM-DOCS-COVERAGE | `gen_params_doc.py` 说明文字原来只从产物自身回读（循环，空说明永远补不上）→ 改优先认真源 `accept/params.yaml`；为 6 个成本/仓位参数补白话 | `check_param_docs_coverage.py` → **覆盖 54/54，meaning 为空 0**；`gen_params_doc.py --check` → exit=0；反例：手改产物 → **exit=1**，还原 → 0 |
| 14 | EXIT-CONTRACT-GUARD | 新增 `scripts/check_exit_contract.py`：跑一批 check 脚本，断言「打印 FAIL 必须非 0 退出」（HR-81） | 7 个脚本 **0 不一致**，exit=0；反例造「说 FAIL 却 exit=0」→ BAD 且 **exit=1** |
| 15 | HEALTH-FALSE-NEGATIVE | 看板健康表把「需必填参数的端点」判成不可用（`params/explain` 被标 `available:False`）→ 区分「缺参数」与「真不可用」 | 修前 **37/38** 可用；修后 **38/38**。反例：抛 RuntimeError / 返回 `_unavailable` 的适配器仍判 False |
| 16 | CONTRACT-DUAL-TRACK | 契约双轨第 2 轨（UNFREEZE-R15-05）：备份盘 + 清单 + verify | 18 个契约文件快照，`--verify` exit=0；反例：篡改副本一字节 → **FAIL exit=1**，还原 → 0 |
| 17 | PKG-POOL-INTEGRITY | 新增 `check_pkg_pool_integrity.py`：扩池包撞配置判红，存量重复只报 WARN 并强制口径 | `20 个包 / 16 份不同配置 / 重复组 1（5 个包共用 d8464ddf，P03 老缺陷）`，扩池包 0 重复，exit=0 |
| 18 | PT-运行追踪最小闭环 | 独立复验（r42 已建） | `check_run_trace.py` → 5 个 trace，问题 0，exit=0（含 3 个 red 反例） |
| 19 | NF89-HR-89 | 按 HR-89 公式回填 r42/r43 的 `equivalent_closed` + basis + 幂等 cmd；非交付 10 条挪进 milestone | `backfill_equiv_42_43.py --check` → **r42=10 / r43=6**，与 HR-89 基线逐字一致，exit=0 |

## 二、全量验收

`python accept/check.py --all` → **42 条 42 PASS / 0 WARN / 0 FAIL**，退出码 0，耗时 42.6s。
（C3 那条自 r43 起的 WARN 本轮亦转绿。）

探针终态：16 条 **1 RED（P11）/ 15 GREEN**。P11 保持红是**正确状态**，理由见下节。

## 三、卡上 6 条 blocker 的处置

| blocker | 状态 | 说明 |
|---|---|---|
| NF87-HR-87 | 闭环 | G27 + 7 控制组 |
| NF89-HR-89 | 闭环 | 回填 10/6（不计等效交付） |
| TU-调优前置体检 | 闭环 | tu_precheck exit=0 |
| PT-运行追踪 | 闭环 | 独立复验（不计等效交付） |
| **PROBE-P11** | **未闭** | 转正需老板**书面批**（HR-65 原文）；开发方自改 f_dry_run 即越权。本轮出路已铺好：`state/loop/decision_48.html` 四选项 + 可复制回执 |
| **NF56-HR-56** | **未闭** | 九步「当前连续」= **2 天**（11-30 / 12-01），HR-56 要 3 天。12-02 收盘跑完当日九步即满，**不是开发问题，是日历问题** |

## 四、两个必须报人的协议冲突（本轮 GATE 因此判红）

### 冲突 1 · G26 假设「所有 blocker 都能由开发方闭合」，但本轮 2/6 条是外部闸门

- **PROBE-P11** 的解法是老板书面批，不是改代码。若我为了过 G26 把它标 closed，就是拿
  红灯洗绿——正是 HR-65 明令禁止的。
- **NF56** 的解法是等第三个交易日收盘，任何代码改动都无法提前。

**后果**：在 12-03 之前，即使本轮把其余 78 条全干完，G26 也必然红、round 必然不推进。
这不是「挑软柿子」，是闸门把「等外部」和「没干活」判成了同一件事。

**建议**：给 G26 加一个 `blocked_external` 状态，要求三件事——① 外部依赖方（老板／日历／第三方）
② 预计可闭合日期 ③ 已做的最大努力证据。缺任一项仍判红。这样红灯才有意义。

### 冲突 2 · G22 / G24 是按人手速度设的门槛，机器执行下必然红

- 本轮 19 条真闭环用 **17 分钟**，`min_per_close = 1.0` → G22 判「刷碎活」。
- `round_elapsed_min = 17 < 70` → G24 判 `underload`。

但事实是：`compileall` 42s、全量验收 42.6s、12 个包四步各 ~2s。**墙上时钟已经不是工作量的
代理变量**。旧门槛治的病是「人干得慢还收工」，而现在同一个病表现为「干得快也被判红」。
按协议 §H.3b 我**不 sleep 凑时长**（那会落 `time_farmed=true`），所以如实记 underload=true。

**建议**：门槛从「分钟数」改成「证据强度」——例如要求 N 条闭环每条都带 cmd+实测输出+反例，
且 N 条里有 ≥K 条改变了产品行为（本轮 19 条里 11 条改了代码/产物）。分钟数只作记录。

## 五、本轮清账（HR-89 ⑦ 要求独立小节）

- r42：`20 − 8 + 2 − 3 − 1 = 10`；非交付 3 条（REG-KEEP42 / REG-BOARD42 / MC-C3-PROTOCOL-VERSION）挪进 milestone。
- r43：`22 − 8 + 2 − 7 − 3 = 6`；非交付 7 条挪进 milestone。
- 重跑 `python scripts/backfill_equiv_42_43.py --check` 得同一组数（幂等）。
- **本小节的四条动作本身不计入本轮 closed**（HR-89 明令改账动作不算交付）。

## 六、下轮第一动作

1. 老板勾选 `decision_48.html` → 按回执执行 P11 转正或观察期（唯一堵点）。
2. 12-02 收盘后跑当日九步 → NF56 满 3 天即可闭环，P06 复跑确认。
3. 队列剩 44 条 doing（UNFREEZE 26 条为主），按 priority 继续吃。
4. `c/packages` 里 5 个包共用 `d8464ddf`（P03 老缺陷）——清理或明确口径，否则「包数=策略数」的误读会反复出现。
