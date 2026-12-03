# 第 26 轮 · 开发日报（22:16–22:42）

## 一句话

**M6 收口了**：报告不再用 `8/8` 这种会被读成「8 条全过」的写法，改成 `8 条 | 严格通过率 5/8`，口径写在报告第 5 行；四条验收命令合成一条 `accept/run_m6_accept.py`（rc=0，负例 rc=1）。自检 **387/387**，基线由脚本重定版。

## M6 三条验收（命令 → 结果）

| 验收 | 命令 | 结果 |
|---|---|---|
| 报告能出 | `accept/report.py --no-run` | **rc=0** |
| 六组条数非 0 | `grep -E "^\| [A-F] " accept/last_report.md` | A 11 / B 8 / C 5 / D 6 / E 6 / F 5 |
| 无 0/0 | `grep -c "0/0" accept/last_report.md` | **0** |
| 算术断言 | `accept/run_m6_accept.py` | 六组 `PASS+WARN+FAIL+BLOCKED == 条数` 全 OK；合计严格通过率 **36/41** |

正例 rc=0；负例（临时移走 `baseline.json`）→ rc=1，并报出两条 FAIL —— 说明它不是永远绿的脚本。

## 我替你做的决定（都是 L1，逐条可在 evidence 复核）

1. **表头口径**：删掉 `n/n`，条数列只写 `8 条`，另开「严格通过率」列。理由：改完任何一条检查的红绿都不变，只是不再误读。
2. **清单路径**：`主干攻坚清单.md:309` 的 `state/baseline.json` → `state/loop/baseline.json`。判据 `pass+failed==total` 一个字没改；原命令 100% `FileNotFoundError`（已实测），改前备份在 `_bak/主干攻坚清单.md.bak_r26_state_path_20261127_220900`。
3. **基线重定版**：`scripts/write_baseline.py` 重跑 → 386/387 变 387/387。这个脚本自己带闸门（不是 387/387 就拒绝写），所以不是我改数，是让唯一写入者按真实结果写。

## 自检：387/387，不是回归

`python -m _selftest_all` → `合计 387/387`、`自洽校验：通过 387 + 失败/未执行 0 = 387 → OK`。
上一轮记的 `386/387、failed=["UI 端点接线"]` 是 20:52 那份快照；单跑该组连跑 3 次都是 `8/8 PASS`。**结论：偶发红，不是回归也不是新失败**，没有代码回退需要查。

## 队列：真闭 5 条

| id | 结果 |
|---|---|
| R25-12 | 自检 387/387、该组 8/8 ×3 |
| R25-07 | 基线重定版，分母仍 387 未漂 |
| R25-10 | 0/0 空集负例判红（F 组 0 条 → 🔴 未执行） |
| R16-04@backlog | `audit_consistency.py` rc=0，三套口径不一致 = 0 |
| R18-05 | C 层 .py 活代码 `1_000_000` 命中 0；余 27 处全在历史账本 CSV |

**没做完的（partial，写明卡点，不硬凑）**：R17-03（端口三连 10061 已核死，但 overview 空态要改口径）、R16-03@backlog（`params.yaml` 禁止手改、`INIT_CAPITAL` 不在 65 项表、生成器的 path 清单来源没定位到）、R16-10（自检红已消，剩 L2 口径待裁）、R1-07 / R15-12 / R15-12@backlog / R20-05 本轮未动。

## 新发现（未立 issue，按约定只写 discovered）

- **D26-01**：`check_m1_acceptance.py` 有两处会永久判假红 —— 把历史账本 CSV 当活代码、`resolved==63` 写死（现 65）。
- **D26-02**：`INIT_CAPITAL` 有值（100_000）但不在参数表，且参数表禁止手改。
- **D26-03**：`execution_queue.json` 三个计数字段互不相等（25 / 17 / 17）。
- **D26-04**：同一个 overview 空态，自检判「诚实空态 PASS」，issues 要求「逐卡写缺哪天」——两套判据给相反结论。

## 磁盘与改动面

- C 盘可用 44.22 GB（基线里记的），本轮临时文件全在 `E:\_NAJIA_TMP`。
- 改动 4 个文件，`compileall` rc=0；没碰 `e/e.db`、`b/_ledger/runs.csv`、`quant/data/_test/`、automation。
