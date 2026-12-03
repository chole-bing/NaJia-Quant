# 第 20 轮开发日报 · M2 第 2 次机会：把风控接进生产撮合

## 一句话
四道检查（总仓 100% / 单行业 40% / 现金不得为负 / 卖出不得超持仓）**原来只接在重放器上**，本轮接进了生产撮合 `e/ingest/paper.py::simulate`：账户现金/持仓/最新价从 `e/e.db` **只读**推导，生产与重放共用同一个 `d/gate/limits.py::check_intent`（`P.check_intent is L.check_intent` → **True**）。

## 改了什么
| 文件 | 作用 |
|---|---|
| `e/ingest/account_state.py`（新建） | 从 `e/e.db` 的 `trades` 只读推导 cash/positions/last_prices；账本为空时初始现金取 `accept/params.yaml` 的 `chain.total_asset`，无写死金额 |
| `e/ingest/paper.py` | `simulate()` 新增 `state`/`enforce_risk`；按 `(trade_date, symbol, side)` 升序撮合；成交前调 `check_intent`，拒单 `fill_status=suppressed_<gate>` + `risk_gate/risk_expected/risk_actual`；成交后更新现金与持仓 |
| `e/run_daily.py` | `ingest_all(..., db=)` 整批只读一次账本，多份 orders 共用同一个 state；`run()` 把 db 传下去 |
| `e/selftest.py` | 仅两处 simulate 调用加显式 `enforce_risk=False` + 注释（只验「开盘+1tick」与「列名映射」），**未删改任何断言** |
| `scripts/probe_sim_risk.py`（新建） | 直接调生产 `simulate` 的 6 用例 + `--case` + `--control-off` + AST 旁路守卫 |

旧探针 `verify_risk_production.py` 已删除，只留一份。备份 `quant/_bak/m2_round20_20261126_030456/`（3 份原件）。工作根非 git 仓库。

## 验收（真实 exit code）
| 命令 | exit | 关键输出 |
|---|---|---|
| `probe_sim_risk.py` | **0** | 4 类越界全 `suppressed_*`；`normal_buy` 成交 1、`sell_after_buy` 成交 2；关闸 3/3 成交 |
| `--case oversell` | **0** | `suppressed_oversell` expected=0.0 actual=800.0 |
| `--case sell_after_buy` | **0** | 成交 2 笔（现金 99788.2，持仓 200） |
| `--control-off` | **0** | `check_intent` 换恒放行桩后 3/3 越界成交 |
| `replay_risk.py --account sim` | **0** | cash=61688.0、exposure=0.387048、negative={} |
| `replay_risk.py --inject-overrun` | **0** | 3/3 suppressed |
| `d/gate/selftest.py` | **0** | PASS |
| `e/selftest.py` | **0** | 11/11 PASS |

**守卫自测**：临时给 `e/run_daily.py` 的生产调用加 `enforce_risk=False` → probe **exit 1** 并点名 `e/run_daily.py:124`；还原后 **exit 0**。守卫真的接线了。

**排序实证**：`sell_after_buy` 用例故意把卖单排在买单前面，排序后 2 笔全成交——不排序会误杀成 `suppressed_oversell`。

## 我替你做的决定（都是 L1，无 L2）
1. 风控落在 `paper.simulate` 内部：任务单要求生产与重放共用同一函数对象，没有第二口径。
2. 生产侧只统计 `dedup_status='kept'`（214 笔）；replay 的 218 笔含 shadowed，重复扣现金。
3. 两个测试用例显式 `enforce_risk=False`：是给测试声明语义，不是放宽判据；生产调用点仍强制并被守卫锁住。
4. 同批次按 `trade_date` 稳定升序撮合（任务单字面要求）。

## 两个必须说清的事
1. **现金门在总仓 1.0 下被数学支配**：`cash_after<0` ⇒ 买入额>现金 ⇒ 权重>1（或单行业>40%），所以「现金不足」用例的生产标签是 `max_industry_pos`。没改 `limits.py` 判定顺序（会连 inject-overrun 期望一起变），改用探针里的独立分支证明 `cash_negative` 真会拒单。
2. **脏账本后遗症**：账本现金已是 -197,804.15，接线后 sim 新买单大面积被拒（冒烟：1310 行，成交 0，15 笔 `suppressed_max_total_pos`）。这是账本透支 20 万的必然结果，不是接线 bug；重生成 sim 流水需另立任务。

## 没做的
`R1-15`（M4）、`R16-04`（M1 遗留）：任务卡明确不动，0%。
