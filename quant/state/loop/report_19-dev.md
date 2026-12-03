# 第 19 轮 · 开发 Agent 日报（M1 参数单一真源与校验链）

## 一句话结论

M1 四条验收：命令 1 audit **exit=0**；命令 2 gen_params_doc `--check` **exit=0**（手改后 exit=1，已验证）；命令 3 佣金真代码 **0 处**（全量 90 处均为历史留档）；命令 4 本金真代码 **0 处**（全量 67 处均为历史留档；收工 compileall 刷新陈旧 pyc 前为 68）；额外项 `state/gate_report.json` **存在且记 65/65**。

## 本轮实际做了什么

开跑先按第 0 步读完角色提示词、M1 清单、issues_19 与 task_card_19，然后**先实跑、后下结论**——这一点救了这一轮：问题单写「gen_params_doc.py 不存在、gate_report 缺失、105/75 处」，但我在 23:35 的实测是三件产物都已在 23:31 落地、`--check` 已 rc=0、全量数是 90/68 而不是 105/75。差值是本轮之前真代码改动已经完成（c/param_ref.py 成为唯一读取口，6 个调用点已改为引用常量）。**所以我没有重复造轮子，而是把「改完」这件事补成「可复核」：实跑读值 + 手改检测 + 精确计数 + 落盘凭证。**

闭环 3 条：

- **R18-06**：`gen_params_doc.py --check` rc=0；把产物 `count` 从 63 篡改成 62 后 `--check` rc=1 并列出 sha 差异，重跑生成器后回到 rc=0——证明「禁止手改产物」不是写在文档里的话，是机判。`gate_report.json` 记 63 真参数 + 2 幽灵 = 65/65。
- **R17-01**：真代码里 `0.00025` 0 处；实跑 `cost_from_slot({})['commission_rate']` = **0.0003**、`get('e.config.COMMISSION_RATE')` = 0.0003。
- **R18-05**：真代码里 `1_000_000` 0 处；实跑 `from_slots(...)['backtest']['init_capital']` = **100000.0**。

## 三套分母收敛成一个数

`63`（真参数）+ `2`（幽灵丢弃）= `65`（账面覆盖）。这个式子现在只在一处定义：`gen_params_doc.py` 的 `_meta.coverage`，`state/gate_report.json` 的 `param_coverage` 与它同源；`d/param_docs.json` 实体 63 条、幽灵 0 条、`source_sha256` 已写。页面/产物各说各话的 65/66/234 三套口径，产物侧已收敛，页面侧需审核方复核后确认关闭（R16-04 / R15-12 记 partial 90%，不在本轮闭环配额内）。

## 一个需要主 Agent 裁的岔路口（R19-01）

审计器 `audit_consistency.py` 只拿 params.yaml 与生成它的同一组 locator 自比、path 集合来自二手 `params_six_fields.json`、不扫 `c/`，所以「审计全绿」和「全仓 90 处历史副本」并存。真代码已经 0 处，但**要不要把 c/ 纳入审计、以谁为准**会改变审计覆盖面，属 L2。已出 3 个方案写进 `decision_request_19.json`：

| 方案 key | 做法 | 代价 |
|---|---|---|
| `A_extend_audit_scan_c`（dev_lean） | 加第 5 判据扫 c/ 真代码，历史产物走排除清单 | 要维护排除清单；漏写会误报或漏报 |
| `B_sha_generate_chain` | 改生成链注入 c/ 副本并做 sha 校验 | 工作量大；历史包豁免写错会让出包停摆 |
| `C_single_reader_status_quo` | 不扩审计器，靠单一读取口 + gate_report 登记口径 | 无法机判防复发，审核方下轮会重提 |

按 dev_lean 默认走 A，但**本轮没有自行执行**，标 `pending_ruling=true` 等裁定。

## 我替你做的决定

本轮没有主 Agent 裁定（`ruling_19.json` 不存在），所以这一段是空的——上面三条 L1 是我按清单写死的规则照做，不是替你选的口径。唯一的口径岔路 R19-01 已经交上去，没有自己拍。

## 没动的东西

R1-15（看板 13 个动作）属 M4，按 backbone 规则原样留在 issues 里；R16-04 / R15-12 的产物侧已由 R18-06 顺带完成，但不在本轮 3 条闭环配额内，记 partial 待审核复核；R18-01（M2）、R18-03（M3）未开工。全程未碰 automation、未改 `_AGENT-LOOP/*.md`、未删历史产物、未碰 `data/_test`。

## 磁盘

C 盘可用 44.5GB，本轮无变化；TEMP/TMP/TMPDIR 均指向 `E:\_NAJIA_TMP`，临时文件未写 C 盘。

---

## 第二趟 · 按裁定执行

主 Agent 裁定 `ruling_19.json` 的 `choose=A_extend_audit_scan_c`（方案 A），本趟只执行这一条，没动别的。裁定文件的 `executed` 字段本 Agent 未改，留给驱动回写。

**改了什么**：`scripts/audit_consistency.py` 增加第 5 判据，扫 `c/` 下 `.py` 运行代码，禁止写死 `0.00025` / `1000000` / `1_000_000`；命中即列出 `文件:行号` 并 `exit=1`。历史产物走排除清单常量 `C_SCAN_EXCLUDE_DIRS` / `C_SCAN_EXCLUDE_SUFFIXES`（`packages*` / `work` / `w4` 含 plain、runs、cases、_ledger、_backup / 任意层级 `__pycache__` / 非 `.py` 的 md、json、csv），理由随常量注明，判断逻辑里不散落路径字符串。原有 4 判据一字未改。备份在 `E:\_NAJIA_TMP\audit_consistency.py.bak_r19_20261125-233743`（改动前复制并 diff 校验一致后才动手）。净变更 63 行（+62 / -1，123→184 行）。

**三组证据（不是"源码改了"，是实跑）**：

| 组 | 命令 | 结果 |
|---|---|---|
| 正常组 | `.venv/Scripts/python.exe scripts/audit_consistency.py` | **exit=0**；输出含「第5判据已执行：扫 c/ 下 .py 真代码 14 个文件，写死字面量 0.00025/1000000/1_000_000 命中 0 处」；原 `[OK] 四条判据全部通过` 保留 |
| 控制组 | 临时把含 `0.00025`/`1000000` 的探针 `c/_r19_control_probe.py` 放进被扫目录后跑 audit | **exit=1**；输出列出 `_r19_control_probe.py:2`（0.00025）与 `:3`（1000000）两处 `forbidden_literal`——证明第5判据确实会报红，不是摆设 |
| 还原组 | 删探针后复跑 | **exit=0**；扫描文件数回到 14、命中 0；`c/_r19_control_probe.py` 已删除，无污染文件残留 |

**另外两组交叉校验**：`grep -rn '0.00025' c/ --include=*.py | grep -v _backup | wc -l` → **0**；`grep -rn '1000000\|1_000_000' c/ --include=*.py | grep -v _backup | wc -l` → **0**。排除清单实测生效：实际只扫 14 个真代码 `.py`（c 根的 `__init__/build/kh_plan/param_ref` 与 `render/ slots/ verify/` 子目录），packages、packages_bak、work、w4 全部子目录、`__pycache__` 一个都没进扫描。

**状态**：R19-01 在 `result_19.json` 标 `partial`（控制组已通过，等审核方复核确认），`pending_ruling` 已清除。证据追加进 `evidence_19.json`（新 `pass:2` 条目，原有 4 条一条没覆盖）。全程未碰 automation、未改 `_AGENT-LOOP/*.md`、未改 `ruling_19.json` 的 `executed`、未碰 `data/_test`。
