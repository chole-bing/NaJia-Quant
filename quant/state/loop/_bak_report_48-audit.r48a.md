# 第 48 轮 · 审核覆盖矩阵（G16 输入）

> 本文件只做一件事：把本轮「查了什么、拿什么事实查的」按 L1–L7 七层摊开，让闸门 G16
> 能证明覆盖不是一句口号。人写的结论不写 PASS —— PASS 只认命令退出码。

## ① 本轮查了什么（命令 + 退出码）

| 检查 | 命令 | 退出码 | 结论 |
|---|---|---|---|
| 开机自检 | `python scripts/preflight.py --write` | 0 | C1–C5 OK / C6 WARN |
| 探针 16 条 | `python scripts/run_probes.py` | 1 | 1 RED（P11）/ 15 GREEN |
| 失联 | `python scripts/check_lost_issues.py` | 0 | 失联 0 |
| 全量验收 42 条 | `python accept/check.py --all` | 0 | 42 PASS / 0 WARN / 0 FAIL |
| 闸门 | `python accept/_loop_gate.py --round 48` | 1 | FAIL（G16/G22/G24 三条，见 §⑤） |
| 退码契约 | `python scripts/check_exit_contract.py` | 0 | 7 个检查脚本结论与退出码一致 |

## ② L1–L7 七层覆盖矩阵

| 层 | 内容 | 本轮事实 | 触达 |
|---|---|---|---|
| L1 | 事实层（真源/文件现场） | f_daily 311 行至 12-01；scores_20261201 435 只票 s_final 与 s_final_if_live 全不同、12 只跌破 t_low；c/packages 20 个包 / 16 份配置 / 5 个包共用 d8464ddf | 触达 |
| L2 | 声明层（json/yaml/报告） | `d/param_docs.json` 有 6 个参数 meaning 为空却长期无人发现——因为生成器只从产物自身回读说明（循环）；`report_47` 写「16 包」而实际已 20 包 | 触达 |
| L3 | 探针层（事实 vs 声明对撞） | 16 条探针，RED 1（P11 如实红，未洗绿）；P06 新增两数字段后 gap_days=4 / streak=2 | 触达 |
| L4 | 出题层 | `build_task_card.py --round 48 --write` → 草稿 81 条全量；`--promote` → 正式卡 81 条（blocker 6） | 触达 |
| L5 | 开发层 | 闭环 19 条 = 17 条真交付 + 2 条（已修复验 / 账目回填），见 §④ | 触达 |
| L6 | 复核层 | 三问全带命令输出；r42/r43 账目按 HR-89 公式复算 10/6 且幂等 | 触达 |
| L7 | 闸门层 | `_loop_gate.py --round 48` 新增 G27/G28 两条并跑 G27 的 7 组控制组（本文件是 G16 输入） | 触达 |

## ③ 本轮 17 条真交付（按功能批归并）

1. **闸门两件**：G27 拦五类非交付条目（7 控制组全过）；G28 拦「闸门后改产物不复跑」。
   证据：`python scripts/gate_g27_selftest.py` → 7/7，exit=0。
2. **包池扩到 16 份非基线配置**：`c/expand_pool.py` 三道护栏（撞配置即拒 / 重复目录自清 / 终局
   distinct 断言），13..16 号包各 4/4 步 PASS；同时修掉验收器把 13..16 号指到 20261130 老包的
   假红（`state/pkg_pool_map.json`）。
   证据：`python c/verify_pkg.py --index 13|14|15|16` → 4/4 PASS；`check_pkg_pool_integrity.py` → exit=0。
3. **F 折减可量化**：观察台账 + 影响对照，首次给出「折减生效会掉出 12 只」这个可决策的数；
   决策页 `decision_48.html` 四选项 + 可复制回执。
   证据：`python scripts/build_f_obs_ledger.py --write` → 12-01 掉出 12 票；`--check` 幂等 exit=0。
4. **参数说明有真源**：生成器改为优先读 `accept/params.yaml`，6 个成本/仓位参数补白话说明，
   覆盖率 54/54、meaning 为空 0。
   证据：`check_param_docs_coverage.py` exit=0；反例手改产物 → `gen_params_doc.py --check` exit=1。
5. **体检不再骗人**：健康表把「需必填参数」误判不可用 → 修后 38/38 可用；退码契约守卫落地（HR-81）。
6. **契约双轨第 2 轨**：18 个契约文件快照 + 清单 + verify；篡改副本必红。
7. **账目回填**：r42/r43 按 HR-89 公式得 10/6，幂等可复算。

## ④ 本轮没做到的（如实）

- **PROBE-P11 仍红**：转正需老板书面批（HR-65），本轮只把「批与不批的代价」算清并出决策页。
- **NF56 仍开**：九步连续 2/3 天，等 12-02 收盘。
- **存量 5 个包共用一份配置**（P03 老缺陷）未清理，只加了守卫与口径。

## ⑤ 闸门红条原文（不改历史文件消红）

```
[FAIL] G16 审核报告覆盖矩阵须触达 L1–L7 七层 —— 本文件即为修复该条而生成
[FAIL] G22 min_per_close=1.00（elapsed=17.0′ / distinct=19），低于 1.5 判「刷碎活」
[FAIL] G24 round_elapsed_min=17.0 < 硬底线 70 分钟，判 underload
```

G22/G24 的成因已写入 `report_48-driver.md` §四：墙上时钟与工作量在机器执行下已脱钩，
本轮不 sleep 凑时长，如实记红。
