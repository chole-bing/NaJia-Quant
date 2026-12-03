# 第 20 轮复核报告（同号重跑 · M2 第 2 次）

复核对象：`issues_20.json` 4 条（R18-01 / R20-03 / R1-15 / R16-04）。只读 `evidence_20.json`，命令全部由本 Agent 重跑；未读 `result_20.json`。
结论产物：`recheck_20.json`（本报告为其人话摘要）。

## 4 条 verdict

| id | verdict | 一句话理由 |
|---|---|---|
| R18-01 | **closed** | `check_intent` 是 `paper.py:427` 的调用行，`P.check_intent is L.check_intent=True`；探针 exit=0、关闸 3/3 放行；我禁用该调用后探针 exit=1，还原后 exit=0 |
| R20-03 | **closed** | `--case oversell` 拒单 0.0/800.0；`--case sell_after_buy` 成交 2 笔（不误杀）；排序按 `trade_date` 升序 |
| R1-15 | **still_open** | `state/jobs` 不存在，`api/job` 在 ui/ 下 0 命中（仅说明文字提及）——属 M4，非本轮 |
| R16-04 | **still_open** | `c/packages/*/kh_plan.json` 3 份、0 份带 `source_sha256`——属 M1 收尾，非本轮 |

## 两条自做反证（判「接线是真的」而非「文件里有字」）

1. `paper.py:426` 的 `if enforce_risk:` 临时改 `if False:`（调用文本保留、不再执行）→ 探针 **exit=1**，overrun_total 由拒单变成交；还原后 **exit=0**，sha256 `9795bc96…` 与改动前一致。
2. `run_daily.py:124` 注入 `enforce_risk=False` → 探针 **exit=1** 并点名 `e/run_daily.py:124`；还原后 **exit=0**，sha256 `fa661208…` 一致。

两处均用 `E:/_NAJIA_TMP/recheck20/*.bak` 还原，`grep TEMP-RECHECK20` 0 命中，生产代码净变化 0。

## `enforce_risk=False`（selftest:392/:467）的判定

**算「给用例显式声明语义」，不算开后门。不要求补 signoff。** 五条实测依据：

1. 默认 `True`（`paper.py:295`）；
2. 生产调用点 `run_daily.py:124`、`paper.py:490` 均不传该参数；
3. 探针 `run_case` 走默认值——默认若被翻成 False，4 类越界立刻成交 → exit 1；
4. 生产点若被塞该参数，AST 旁路守卫 exit 1（已实测）；
5. 两处自检只放回「会被风控拦掉的合规成交」，断言一字未改；其验的是列名映射与成交价口径，风控由探针独立覆盖。

**要求下轮补一条加固（T1 性质，不属本轮判定）**：`probe_sim_risk.py` 未接入任何自检链（`accept/`、`_selftest_all` 中 0 命中，仅 `e/selftest.py` 注释提及），旁路守卫只靠手动跑，会随轮次衰减。

## 上一轮裁定抽查（不重判）

`ruling_20.json` 属遗留（`executed=true` / DR20-01）。`choose=A_category_proxy` 逐字命中 `decision_request_20.options[].key`（3 选 1），`evidence_checked` 3 条非空，抽 3 条重跑（etf category 分布 / replay cash=61688 exposure=0.387 / `ls data|grep industry` EXIT=1）与记录相符。合规。

## 观察项（未登记 issue、不影响判定）

1. 门被禁用时探针不是打印 `[FAIL]` 而是 `TypeError` 崩溃（`probe:204`，`sk` 为 None），exit 仍为 1，判定力不丢但文案不可读。
2. `run_daily` 按文件逐个调 `simulate`，排序是文件内排序；跨文件的同日买卖理论上仍可能误杀，当前 orders 按日分文件未触发。

## 本轮新发现

0 条 issue 级新发现。两条观察项已如上留痕，交下轮/backlog 定夺。
