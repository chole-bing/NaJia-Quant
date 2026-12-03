# 第 32 轮 · 第三趟开发报告（dev32c，第一趟）

时间：2026-11-30 17:31–17:40（+08）
工作树：`E:\Deepseek Harness Project\纳佳量化工作台\quant`，可编译、未提交。

## 一句话结论

今天 11-30 的九步流水线**第一次 9/9 全 ok**，产出了 `scores_20261130.parquet`；Q11「假红」根因（检查器读 `gates.Q11`）已改成读 `gate_extra.Q11`，B5 由 0/12 FAIL 转 PASS；dsh 七项、e 模块自检、pages 色值三件也已闭环。R30-01 因需要未来两个交易日，只能 partial；三条 L2 只出方案，没有自决。

## 闭环了哪几条

| issue | 证据 | 一句话 |
|---|---|---|
| R32-B5 | E2 | `q11_record()` 改为 `gate_extra.Q11` 优先、`gates.Q11` 兜底；B5 PASS，C6 + render 判据未动 |
| R32-91 | E3 | 新增 `scripts/assert_q11_fields.py`：12/12 双 sha 正例 + 缺失反例 + 兜底，exit 0 |
| R31-26 | E4 | dsh 七项 7/7 exit=0，逐项 `cmd/out/snapshot_ts` 已进 evidence |
| R32-03 | E5 | 交易日历 11-30 `is_trade=True`；无产物态写「今日数据未到 · 落后 1 个交易日」，两态均无「非交易日」 |
| R32-MOD-E0 | E6 | e.selftest 11/11 rc=0；最新 orders 无 T+1 时显式 skip，再用有 T+1 的真实文件做 1:1 对账 |
| R32-MOD-UI3 | E7 | 4 处 `#b3261e` → `var(--danger)`，grep 命中 0 |

## 哪几条 partial、卡点是什么

- **R30-01（40%）**：今天九步 9/9 ok、当日 scores/orders 齐备，但「连续三个交易日」必须等 12-01、12-02 真实跑完；11-27 历史是 7ok+2skip，不能改数冒充。
- **R32-02 / R32-B1 / R32-B4**：按纪律只出方案，分别写进 `decision_request_32.json` 的 DRQ32-10 / 11 / 12（每条 2 个方案，带真跑证据、cost/risk/rollback/if_nobody_decides）。

## 需要重启服务吗

**需要。** 改了 3 个页面文件：
- `ui/static/pages/convert.html`
- `ui/static/pages/params.html`
- `ui/static/pages/review.html`

已在 `result_32.json` 标 `needs_server_restart: true`，未自行重启 8877。

## 我替你做的决定

本轮没有执行新的 L2 裁定。上一趟 `ruling_32.json` 的 `DRQ32-01 = nine_steps_all_ok` 已照用（skipped 不计终态）；`DRQ32-03 = one_official_package` 的前提「双 sha 0 个」已被 12/12 实测推翻，故本轮把「现在升还是先复核同 sha 成因」重新作为岔路口上报，没有自行升包。

## 发现但未改的（留给裁定/下轮）

1. **12 个 C 包的 `sha_a/sha_b` 全部相同**（`30f9ee7a…`），像同一策略模板批量产出。升 official 前应确认代表性，已写进 DRQ32-11 的风险段。
2. **B4 文案与实测不符**：`b/packages` 目录存在但为空，检查器仍写「不存在」。修文案属改检查器输出，已作为 DRQ32-12 选项 B。
3. `ruling_32.json` 中 DRQ32-02 的 evidence 仍留着「dual_sha 0」，本轮没有改裁定文件（避免篡改决策记录），用可复跑断言 E3 作为更正依据。

## 磁盘

C 盘可用 43 GB（86% 已用）；本轮临时目录全部指到 `E:\_NAJIA_TMP`，未向 C 盘写临时文件。


---

## 第二趟 · 按裁定执行（2026-11-30 17:44）

三条裁定全部按 `choose` 执行，`ruling_32.json` 已回写 `executed=true`。

### DRQ32-10 → `promote_negative_first`（R32-02）
只补负例，不升包。用现有入口 `python -m b.batch promote-official` 跑了两个明确不合格的包：

| 负例 | 结果 |
|---|---|
| 缺 Q11 双 sha（副本） | **exit 3**：包校验 verdict=FAIL（C1/C4/C5/C6/C7/C10/C11）→ 不放行 |
| rank 已是 official | **exit 3**：`已是 official，不许二次升级` |
| 双 sha 门直调（缺 sha_b / 不一致 / 齐全 / 真实包） | 前三者按预期拦截或放行；真实包被拦（见下） |

12 个 C 包 rank 仍全部是 `draft`，一个 official 都没升。

**顺带发现一个真问题（没动）**：升级门的双 sha 检查读的是 `gates.Q11`，而 12 个真实包把 Q11 存在 `gate_extra.Q11`（`gates` 只有 G1–G8）。也就是说门方向是对的，但取数字段与包结构对不上，**真实包走到这一步会被误判成「缺双 sha」**。改它属于「检查逻辑」，要先会签，本轮按纪律不碰，留给下一轮。

### DRQ32-11 → `audit_same_sha_first`（R32-B1）
新增只读脚本 `scripts/audit_c_pkg_sha.py`，结论一句话：

> **这 12 个包是「1 份内容 12 个壳」，不是 12 个独立候选。**

依据：`sha_a/sha_b`、`cfg_id(7c9599f0)`、`template_id(single_timing)`、`config_sha256`、`n_lines(308)` 全部只有 1 种取值；独立重算 `strategy.py` 的字节 sha256 也正好等于 `30f9ee7a…`。创建时间显示是 4 批、每批 3 个（11-17 三批次 + 11-26 三批次）。没升 official，也没改任何包。

### DRQ32-12 → `fix_message_only`（R32-B4）
`accept/check.py` 的 B4 拆成三种情况，全部是红：

- `b/packages` 目录不存在 → **FAIL**「目录不存在…0 个包不是通过」
- 目录存在但为空 → **BLOCKED**「目录存在但为空（0 个 package.json）…空集不能算 Q9≥90%」
- 有 package.json 但全解析失败 → **FAIL**

两种空态各实测触发一次（第二种是把目录临时改名后再改回，`ls -d b/packages` 已确认还原）。B 组退出码仍是 1——B1（无 official）和 B4（无包）都是真红，不是文案问题。

### 磁盘
临时负例包与中间 json 全在 `E://_NAJIA_TMP//r32_promote_neg`、`E://_NAJIA_TMP//*.json`，仓库内无脏文件。
