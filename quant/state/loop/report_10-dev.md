# 第 10 轮 · 开发方日报

生成时间：2026-11-25T05:03+08:00（真实系统时间，非推算）
本轮用时：约 10 分钟（04:53 接单 → 05:03 收工），C 盘可用 30.58 GiB（本轮几乎无变化，主要读写都在 E 盘）

## 一句话结论

三条闭环：**补做了拖三轮的 G8 裁定（DR8-01=C）**、**把文档里的「360 项 / 22 组」字面量清到 0**、
**deferred 条目的 issue_ref 追溯链补上断言器**。两条 L3（测试集越界、成交明细人眼核对）原样留在问题单，我没动。

## 我替你做的决定

本轮没有新裁定——唯一要裁的 `DR8-01` 上一轮主 Agent 已经给了 `choose=C`，我是照做，不是自己选的口径。
具体照做内容写在 `result_10.json` 的 `decision` 里（`level` 全部 `L1`，三条都不是岔路口）：

| 条目 | 决定 | 为什么不是岔路口 |
|---|---|---|
| R6-01 | 首因子落 null + 批次收尾 ≥2 因子补真实 Spearman | `ruling_8` 已裁 C，执行方无权另立方案 |
| R1-13 | 数字改成引用 `baseline.json`（不是 360→368） | 判据已写成可执行命令（命中数=0），只有一种做法满足 |
| R10-01 | 新增 `scripts/validate_issues.py` 断言器 | 00 §2.1 / 01 §9.2.3 已规定字段，照做 |

## 本轮干了什么（人话）

### 1）G8「相关性门」终于真的会拦了（R6-01，裁定拖延三轮的那条）

以前账本里 102 条 G8 长这样：`passed=True, value=0.0, 理由=「无已有因子可比对（首个因子）」`。
翻成人话：这道门每次都记「通过」，但它其实**没有对照物可算**，等于装饰。

按裁定 C 做了两件事：

- **首因子如实记「不算」**：`status=RETIRED / passed=null / value=null`。null 的意思是「没对象可比」，
  不是「算出来是 0」。顺带修了两个让它写不进去的坑：账本 `verdicts` 表根本没有 `status` 列（RETIRED 和
  FAIL 混在一起），写库那行还有 `bool(None)` 会把「不算」压成「没过」。
- **一个批次里有 ≥2 个因子时，收尾真算一次秩相关**：拿本批每个因子跟其余因子比（排除自己，否则
  自己跟自己算出来恒等于 1），取最大 |rho| 回写。

实测结果：真跑了一个两因子小批次（200 只票子集、2021-01-01~2023-12-31，不越切分点），两条 trial 都
拿到 **rho=0.737** 的真实判定，状态 `ACTIVE`。账本现在是 `RETIRED/null 102 条 + ACTIVE/真实 rho 2 条`，
同一 trial 出现两条 G8 的情况 = 0。

### 2）文档里的自检数字不再写死（R1-13，冻了 8 轮）

改前：`360 项` / `22 组` 在 `_AGENT-LOOP`、`交付包` 里共 41 行（按出现 60 处）命中，而实跑是 368 项 / 23 组。

**没有**把 360 改成 368——那只是把漂移推到下一轮。改成写「见 `quant/state/loop/baseline.json` 的
`selftest.total` / `group_count`」，真值只留一处。历史教训里的 `238 项` 一个字没动（改了教训就失真）。
改后同一条命令命中 **0**。源文件与 `交付包` 副本 SHA256 仍然逐字节一致。

### 3）deferred 条目的追溯链（R10-01）

`issues_9` 里有 9 条 `status=deferred` 但 `issue_ref` 是空的（审核方点名的 3 条 + 另外 6 条），Q06 这条线在
机器读的层面是断的。`issues_9` 是审核方的不可变快照，我不能回改；`issues_10` 里三条已经补上 Q06。
我做的是**断言器**：`quant/scripts/validate_issues.py`，谁写下一份 issues 先过它，缺 `issue_ref` 直接
exit=2。拿它跑 `issues_9` 会拦下 9 条、跑 `issues_10` 通过——说明它会红，不是又一个装饰检查。

## 没做的（如实）

- **R1-07（blocker，Q08）**：测试集越界 693 行 + 锁没有逐文件哈希。两条路一条不可逆（物理删 `_test`）、
  一条要在外部二进制链路外挂拦截，都各撞一条硬约束，等人在场选 A/B。本轮 `bars.csv` 与 `_LOCK.json` 一个字节没动。
- **R3-04（Q03）**：kh 成交明细的人眼对图，机器替代不了。

## 需要你知道的两件事

1. **账本多了 2 条探针 trial**（`run_id` 前缀 `R10G8-`），是我为了证明「收尾补算真能出非零 rho」留下的证据。
   它不参与任何因子选择结论，清理 SQL 在 `R6-01.log` 第 7 节。要不要清由你定。
2. **`reports/` 仍然是空的**（R3-04 的产物），本轮没往里塞任何东西。

## 工作树状态

- `compileall engine scripts` → exit=0，**可编译，下一轮可以正常审计 `quant/`**
- `_selftest_all` → exit=0，末行「合计 368/368 全部通过」（文档改完又跑了一遍，没红）
- `engine.gates_selftest` → exit=0，G8 三条断言全 PASS
- 工作根不是 git 仓库，没有 `git diff --stat`；改动清单见下表

| 文件 | 改动 |
|---|---|
| `quant/engine/gates.py` | 新增 `g8_recompute()` |
| `quant/engine/ledger.py` | `verdicts` 补 `status` 列；`write_verdicts` 保留 `passed=None` |
| `quant/engine/runner.py` | `TrialOutcome.factor_values`；`run_round` 末尾补算 G8 |
| `quant/scripts/round10_g8_backfill.py` | 新增（历史 102 行回填，幂等） |
| `quant/scripts/round10_g8_probe.py` | 新增（两因子批次实测） |
| `quant/scripts/validate_issues.py` | 新增（issues schema 断言器） |
| `quant/ledger.duckdb` | G8 104 行重写 + status 列 + 2 条探针 trial |
| `_AGENT-LOOP/`、`交付包/` 共 18 份文档 | 数字字面量 → `baseline.json` 引用 |

备份位置：`E:\_NAJIA_ARCHIVE\round8_g8\`（三份代码）、`E:\_NAJIA_ARCHIVE\round10_md360\`（18 份文档）。
