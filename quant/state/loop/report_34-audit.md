# 第 34 轮 · 审核报告（出题轮 · 只读 · 第二方）

**判定：REJECT**（issues 25 条：blocker 9 / major 16；探针 RED 3 条）
**环境**：C 盘 41.99GB 全速；kh 根/kh.exe present；SH 3280 / SZ 3706 / BJ 0；py 3.12.10；临时目录 E:\_NAJIA_TMP 可用。
**状态**：sweep / round=33 / continue / last_verdict=REJECT。

## 一、覆盖矩阵（L1–L7 七行齐全，每行 verdict）

| 层 | 查什么 | verdict | 命令 + 退出码/结果 |
|---|---|---|---|
| L1 统计正确性 | 账户现金复算 | fail | `python scripts/probes/p01_account_truth.py` exit=1：现金 -203465.85、负持仓 sh512880 -800，对外 cash=61688.0 |
| L2 门是否真在拦 | 整改1 max_industry_pos 反例 | pass | `python -c 从 d.gate.limits 两笔各39000买入` exit=0：sh510050 放行、sh510040 被 max_industry_pos 拦截 |
| L3 测试集隔离 | 主流程日志路径 | pass | `grep -rl data/_test logs/ --include=*.log \| grep -v logs/loop` exit=0、nonloop_count=0；5 处命中在 logs/loop 说明文本 |
| L4 数据与产物 | manifest 新鲜度 | fail | `python 读 d/out/*/manifest.json` exit=0：3 份 calendar_expired=None、lag=None、stale=3/4/0（整改10 未销） |
| L5 流程 | 日更九步 | fail | `ls -la state/pipeline/2026-11-30.json` exit=0 文件在；11-30 才首次 9/9、11-27 7ok+2skipped、11-28 仅 1 步，连续 0 天（R30-01） |
| L6 契约一致性 | 契约路径+哈希 | pass | `python -c from d.kh_paths import KH_DATA_ROOT,KH_EXE` exit=0 → True True；`sha256sum accept/check.py`=9bca71b47e73（同 r33） |
| L7 看板 | verify_board+六维 | pass | `verify_board.py --round 34` exit=0：9/9 页、接口 25/25 real、缺口 0、POST 错位 0、三页账 9/9/9、截图 9/9 |

未到项：无，七层全触达。

## 二、前置探针（G20 立账即过）

`python scripts/run_probes.py --round 34` **exit=1**（RED 3 / GREEN 2）。3 条 RED 已在 `task_card_34.json` 立账：`PROBE-P01` 穿仓、`PROBE-P03` 12 包同配置假供给、`PROBE-P04` result 缺 closed_count。

## 三、看板第 0 步 + 六维（截图 round34/）

`verify_board.py --round 34` **exit=0** 无硬失败。三数：桩接口 0（25 GET 全 real）；未接线按钮 0（13 动作中 8 真接线，b/package 最近状态 failed）；参数可溯源 69/69 有 source_file、0/69 有决策依据。

| 维度 | 分 | 定位理由 |
|---|---|---|
| 美学风格 | 4 | overview 深色底+单一强调绿，KPI 卡/网格克制；风险页黄条红条并用语义色略挤 |
| 布局合理性 | 4 | overview 四张 KPI 卡在首屏黄金位；params 右栏长滚动约 6 屏偏长 |
| 易用性 | 3 | 看今日数值 1 步可达；mining 页 13 动作表无筛选、b/package 失败行无重试入口 |
| 信息清晰度 | 4 | overview 数字带单位口径（元/%/股/倍/日）；help 页术语表口径清楚 |
| 简单易学 | 3 | help 页有术语表与 7 条 API；params「未知(14 参数)」区块新人无法判断重要性 |
| 参数说明 | 2 | params 每条有「管什么/和谁配对/改了怎样」模板，但 basis 只写契约章节、0/69 决策依据 → 触 2 分线 |

**参数说明 2 分（≤2）→ 本轮看板不得推进 round，条目保持 open。**

## 四、必读 G 客户看板七项

| 项 | 命令 | 退出码/实测 |
|---|---|---|
| dsh 七项 | `verify_dsh_runtime.py` | **exit=0** A–G 7/7（pid 26272、8 字段 status、5 技能、心跳新鲜、5/5 工单回执） |
| foreign:false | `curl :62309/api/njquant/status` | **exit=0** `foreign:false`、service=纳佳量化工作台·UI |
| health<1.2s | `curl -w %{time_total} :8877/api/meta/health` | **exit=0** 3 次 0.005728/0.005413/0.006122s |
| CLOSE_WAIT=0 | `netstat -ano \| grep -i CLOSE_WAIT` | 全局 5 条属 WorkBuddy/豆包/ldremote(26880/29052/7060)；**看板 8877 与 dsh 62309 各 0** |
| 四卡 disp | `curl :8877/api/overview` | **exit=0** 163.08 / 4960:525 / 3:16 / 5 全非空 |
| strategy_verdict | 同上 | **exit=0** `status=ok`、as_of=2026-11-27 |
| 首屏截图 | verify_board 产出 | round34/ 共 9 张 |

## 五、整改单逐条（04 必读 D）

1 max_industry_pos：本轮反例 sh510040 已被拦（L2 exit=0），比 r33 有进展，但缺全局累计口径反例 → 部分修。2 _guard_new_trades dry-run：not_reached。3 HR-40 boss_words：r33 记已补(true)，未改。4 updated_at：r33 实测 mtime=updated_at=11-30T17:36:16 → 已修。5 skip_log started 行：not_reached。6 重复决策点：未见新增。

## 六、三问驱动（引用驱动实测数值）

客户骂什么：P01 对外 cash=61688.0、复算 -203465.85（净值假）。哪个对外数假：四卡 disp 非空但净值/持仓口径假（P01），12 包实为 1 配置（P03）。哪条已修没修：R30-04 代码已修(check.py:1971 hard_fail=bool(_fails))但未销账 → 本轮带回给方向。

## 七、must_carry 两条（G17）

| id | status | queue_item | 销账方向 |
|---|---|---|---|
| R30-01 | open | T4 | 守 11-30/12-01/12-02 三个交易日真跑九步 9/9，skipped 不计终态 |
| R30-04 | open | T0 | 代码已修未销账：收尾用同一批 json+md 跑 `accept/check.py --all --modules` 与 `_loop_gate.py`，MOD FAIL 时 exit!=0，cmd+out 写下轮 recheck 判 closed；**不许只凭静态代码 closed** |

## 八、闸门实测退出码

`accept/_loop_gate.py --round 34` **exit=2（FATAL：缺 result_34.json）**。result 由驱动/开发轮产出，本轮出题轮不产出，属正常时序非产物缺陷；G19 同批验证留收尾。`validate_issues.py issues_34.json` **exit=0**（25 条合规）。baseline selftest 11=11+0 自洽 **exit=0**。

## 九、产物

四件（baseline 旧档备份至 archive/r33_before_r34、issues_34 25 条含 must_carry、task_card_34 24 条探针 3 RED 立账、本报告）均落盘；截图 9 张 round34/。未改源码、未碰 loop_state.json、未写 _AGENT-LOOP/**。

## 十、诚实边界

无法独立验 khQuant 本身对错：本轮只验项目内两侧一致；kh 复权若与 bars 同错则一起错。仍需人工核 kh 成交明细（HR-04 四签名栏空白未变），不作已验。
