# 第 48 轮（第二次尝试）· 覆盖矩阵（G16 输入）

> 本文件只做一件事：把本轮「查了什么、拿什么事实查的」按 L1–L7 摊开，让 G16 能证明覆盖不是口号。
> 人写的结论不写 PASS —— PASS 只认命令退出码。

## ① 本轮命令与退出码

| 检查 | 命令 | 退出码 | 结论 |
|---|---|---|---|
| 开机自检 | `python scripts/preflight.py --write` | 0 | C1–C5 OK / C6 WARN |
| 探针 16 条 | `python scripts/run_probes.py` | 1 | 1 RED（P11）/ 15 GREEN |
| 失联 | `python scripts/check_lost_issues.py` | 0 | 失联 0（581 个历史 id） |
| 出卡 | `python scripts/build_task_card.py --round 48 --write` | 0 | 草稿 87 条；`--promote` 转正 |
| 全量验收 | `python accept/check.py --all` | 0 | 42 PASS / 0 WARN / 0 FAIL |
| 比例削减单测 | `python scripts/test_exposure_trim.py` | 0 | 14/14 |
| 档位对照实验 | `python scripts/bench_exposure_levels.py` | 0 | 7 日 × 5 档 × 2 路径 |
| 传导端到端 | `python scripts/verify_throttle_wiring.py` | 0 | 30/20/10/0% 逐档 |
| G29 控制组 | `python scripts/gate_g29_selftest.py` | 0 | 8/8 |
| G27 控制组 | `python scripts/gate_g27_selftest.py` | 0 | 7/7 |
| 参数一致性 | `python scripts/audit_consistency.py` | 0 | 四判据全过 |
| 成本真源守卫 | `python scripts/test_param_ref_sources.py` | 0 | 5/5 |
| G8 证据守卫 | `python scripts/check_g8_evidence.py --selftest` | 0 | 5/5 |
| 参数台覆盖 | `python scripts/check_param_ui_coverage.py` | 0 | 67 项 / 上台面 27 / mismatch 0 |
| 工时口径 | `python scripts/elapsed_busy_window.py --selftest` | 0 | 11/11 控制组（空档 30′ 合并 / 31′ 切窗 / 剔除量显式） |
| P04 自指控制组 | `python scripts/probes/_selftest_p04.py` | 0 | 5/5（含「报告含 P04、result 不含 → 不判红」） |
| 包池重复守卫 | `python scripts/check_pkg_pool_duplicates.py --selftest` | 0 | 2/2；20 包 / 16 份配置 |
| 参数台漂移块 | `node scripts/selftest_params_drift_block.mjs` | 0 | 4/4 |
| 等效交付复算 | `python scripts/equiv_48b.py --check` | 0 | result 23 = 复算 23 |

## ② L1–L7 七层覆盖矩阵

| 层 | 内容 | 本轮事实 | 触达 |
|---|---|---|---|
| L1 | 事实层（真源/文件现场） | `f_daily` 311 行至 12-01，`f_raw` 分布 214×1.0 / 91×0.90 / 6×0.85 / **0×0.80**；`accept/params.yaml` 67 条；20 个 C 包 / 16 份配置；`gate_report.json` 98 trial | 触达 |
| L2 | 声明层（json/yaml/报告） | 六字段台账与 `params.yaml` 口径已统一（镜像条目不再入账）；`dry.f_apply_mode` 说明补齐；协议版本行 v2.8.27 | 触达 |
| L3 | 探针层（事实 vs 声明对撞） | 16 条探针 RED 1（P11 如实红）；P12 因 `must_carry` 混入裁定号 `HR-103` 一度转红，归一后回绿 | 触达 |
| L4 | 出题层 | 草稿 87 条全量两层结构（items 索引 87 / detail 12），blocker 7；`distinct_pkg_sha=16` | 触达 |
| L5 | 开发层 | **6 件真交付** + 7 条只做复核 + 4 条镜像销账（见 driver 报告 §三/§四；三张表明分，等价交付只认第一张） | 触达 |
| L6 | 复核层 | 三问全带命令；等价交付复算 `scripts/equiv_48b.py --check` 幂等（**23**）；**G8 无基准放行 98/98 被点出**；**P04 自指死结修掉并补 5 组控制组** | 触达 |
| L7 | 闸门层 | 本轮 `_loop_gate.py --round 48`；G29 判据正则修复并补 S7/S8 控制组（真源码必绿、旧口径必红） | 触达 |

## ③ 本轮改动清单（文件级）

| 文件 | 变更 |
|---|---|
| `d/gate/limits.py` | 新增 `cap_weight_proportional` / `exposure_room`（按比例削减；优先级与互斥写死） |
| `d/gate/exposure.py` | 新增：档位表 L4–L0、`pick_level`、`level_status`（tested 由 311 日实测分布算）、`effective_limits` |
| `d/gate/exposure_throttle.json` | 新增：`enabled=false` / `mode=reject`，档位带 tested 标记 |
| `d/gate/__init__.py` | `run_day` 接线档位；`reject` 分支改用折算后限额（关闭时等价） |
| `accept/_loop_gate.py` | G29 正则加 `proportional|trim`（原判据认不出真实实现） |
| `c/param_ref.py` | 改读真源 `cost.*`（HR-17），保留 `e.config.*` 为第二候选 |
| `scripts/build_param_six_fields.py` | 与 `params.yaml` 同口径，镜像条目不进台账 |
| `scripts/gate_g29_selftest.py` | 加 `LEGACY_LIMITS` 夹具 + S7/S8 两条控制组 |
| 新增脚本 8 个 | `bench_exposure_levels.py` / `test_exposure_trim.py` / `verify_throttle_wiring.py` / `check_g8_evidence.py` / `check_param_ui_coverage.py` / `equiv_48b.py` / `elapsed_busy_window.py` / `check_pkg_pool_duplicates.py` |
| `ui/static/pages/params.html` | 参数台顶部新增「未上台面 N 项」块：把 40 项只在 yaml 里、页面上调不了的参数**列名**出来（不再假装全都在台面上） |
| `scripts/probes/p04_ledger_reconcile.py` | 集合比对两侧剔除自指 `P04`（它自己一红就出现在红名单里，写不写都错，实测抖动 3 次不收敛） |
| `scripts/probes/_selftest_p04.py` | 控制组 3 → 5（新增自指两例：含 P04 不判红 / 剔除后真差异仍抓得住） |

## ④ 未触达与未做

- **L7 看板本体**本轮未改（无 UI 交付）；参数台只做了「把 40 项缺口列名上台面」，**入口没补**——补不补、开不开放要老板定，故记为半步、不进 closed（`PARAMS-PAGE-GAP` 仍 open）。
- `R15-09` 的 106 条 trial 未补（现存 run 只有 98，补齐等于伪造）。
