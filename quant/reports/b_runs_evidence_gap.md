# b/runs 证据链缺口清单（R31-05/B）

- 生成时间：2026-11-29T22:01:29+08:00（真实系统时间）
- 方法：只读扫描包清单、RUN 产物、trials 账本；不跑新 trial、不动 G4 阈值
- 结论格式：逐包逐字段列 MISSING，不以「样本不足」概括

## 1. b/runs 与 RUN 产物缺口

- `b/runs/` 存在？否 —— MISSING：连一条可引用的 run 证据目录都没有
- 顶层 `runs/` 下有 5 个目录：['G8PROBE-20261125T005854', 'R10G8-20261125T045904', 'RUN-001', 'RUN-002', 'RUN-003']
  - G8PROBE-20261125T005854: 有 []；缺 ['gate_report.json', 'gates_breakdown.md', 'rounds']
  - R10G8-20261125T045904: 有 []；缺 ['gate_report.json', 'gates_breakdown.md', 'rounds']
  - RUN-001: 有 ['gate_report.json', 'gates_breakdown.md', 'rounds']；缺 []
  - RUN-002: 有 []；缺 ['gate_report.json', 'gates_breakdown.md', 'rounds']
  - RUN-003: 有 []；缺 ['gate_report.json', 'gates_breakdown.md', 'rounds']
- gate_report.json 共 1 份；全部逐门结果来自这些文件，Q11/C6 双 sha 不在其中

## 2. 12 个包逐字段缺口（字段级，不是「样本不足」）

| 包 | rank | 缺的字段 | 可自证(Q11 双 sha + C6) |
|---|---|---|---|
| P20261117-C-0001 | draft | gates.Q11.sha_a, gates.Q11.sha_b, rank=official, run_id（建仓批次） | 否 |
| P20261117-C-0002 | draft | gates.Q11.sha_a, gates.Q11.sha_b, rank=official, run_id（建仓批次） | 否 |
| P20261117-C-0003 | draft | gates.Q11.sha_a, gates.Q11.sha_b, rank=official, run_id（建仓批次） | 否 |
| P20261126-C-0001 | draft | gates.Q11.sha_a, gates.Q11.sha_b, rank=official, kh_run_id, run_id（建仓批次） | 否 |
| P20261126-C-0002 | draft | gates.Q11.sha_a, gates.Q11.sha_b, rank=official, kh_run_id, run_id（建仓批次） | 否 |
| P20261126-C-0003 | draft | gates.Q11.sha_a, gates.Q11.sha_b, rank=official, kh_run_id, run_id（建仓批次） | 否 |
| P20261126-C-0004 | draft | gates.Q11.sha_a, gates.Q11.sha_b, rank=official, kh_run_id, run_id（建仓批次） | 否 |
| P20261126-C-0005 | draft | gates.Q11.sha_a, gates.Q11.sha_b, rank=official, kh_run_id, run_id（建仓批次） | 否 |
| P20261126-C-0006 | draft | gates.Q11.sha_a, gates.Q11.sha_b, rank=official, kh_run_id, run_id（建仓批次） | 否 |
| P20261126-C-0007 | draft | gates.Q11.sha_a, gates.Q11.sha_b, rank=official, kh_run_id, run_id（建仓批次） | 否 |
| P20261126-C-0008 | draft | gates.Q11.sha_a, gates.Q11.sha_b, rank=official, kh_run_id, run_id（建仓批次） | 否 |
| P20261126-C-0009 | draft | gates.Q11.sha_a, gates.Q11.sha_b, rank=official, kh_run_id, run_id（建仓批次） | 否 |

- 包总数 12；official 包 0 个
- 按字段汇总缺口（缺的个数 / 包总数）：
  - `gates.Q11.sha_a`：12/12 缺
  - `gates.Q11.sha_b`：12/12 缺
  - `render_deterministic`：0/12 缺
  - `gates.G4`：0/12 缺
  - `gates.G5`：0/12 缺
  - `rank=official`：12/12 缺
  - `kh_run_id`：9/12 缺
  - `run_id（建仓批次）`：12/12 缺

## 3. trials 账本字段缺口（裁定文写 98 条，实测以本段为准）

- trials 共 106 条；字段：['trial_id', 'run_id', 'round_no', 'expr_hash', 'expr', 'params_json', 'start_date', 'end_date', 'snapshot_id', 'is_dryrun', 'created_at', 'status', 'params_locked_at']
  - `p_value`：MISSING（无法出 p 值分布 / 无法按 run 归因）
  - `pvalue`：MISSING（无法出 p 值分布 / 无法按 run 归因）
  - `t_stat`：MISSING（无法出 p 值分布 / 无法按 run 归因）
  - `tstat`：MISSING（无法出 p 值分布 / 无法按 run 归因）
  - `n_effective`：MISSING（无法出 p 值分布 / 无法按 run 归因）
  - `effect_size`：MISSING（无法出 p 值分布 / 无法按 run 归因）
  - `run_id`：有

## 4. 结论（可执行下一步）

- 本清单回答的是「还差什么」：字段级见 §2/§3，包级见 §2 表格，run 级见 §1。
- 在 Q11 双 sha、C6 重渲、run_id 批次三项补齐前，无法判断 98 条 trial 是「样本差一点」还是「现族不可达」；
  继续加样本前必须先补上述字段。本轮不跑新 trial、不改 G4 阈值。
- 注意：本清单是证据链缺口，不是「换数据源」的结论；换源属 L2，需主 Agent 另裁。
