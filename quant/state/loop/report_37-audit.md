# 第 37 轮审核报告（auditor-r37 零上下文复核 + 编排方汇总）

- 复核人：auditor-r37（与开发隔离，全部 verdict 基于亲跑 cmd+exit，不采信开发自报 out）
- 复核范围：evidence_r37_agent{A,B,C,D}.json 共 18 条 + 1 条新发现
- 结论：19 条 closed（含新发现 R37-01 当轮修复）/ 1 条 partial（R30-01 如实待盘后数据）/ 1 条 already_fixed 镜像；**改判 0 条**

## 覆盖矩阵（L1–L7 七层）

| 层 | 内容 | 本轮触达证据 |
|---|---|---|
| L1 | 真源库与账本（e.db / 四本账） | P01 GREEN（filled 69 笔现金 61698.00 == sim.json 对外声明，差 0.0；suppressed 145 笔已立账）；P04 GREEN 四账闭环数一致 |
| L2 | 参数台账与血缘 | P02 GREEN 65 条可比对 0 不一致；check_run_trace.py exit=0（2 trace：1 green 1 red 反例在场）；TU 第 4 维度 sweep 6 组真跑落盘 |
| L3 | 数据管线与回测 | P06 GREEN 历史缺口 4 天（已登记）+ 连续 1 天；P07 GREEN 894 条间隔 0 违规；B-smoke 网关自检 45/45 exit=0；f_daily 补至 11-30；P08 探针首测 GREEN |
| L4 | 出包线与策略供给 | P03 GREEN distinct_pkg_sha=12、16 包=已开发 2 套（均 test_scaffold）/生产 0 套；PKG-SHA2/3/5 四步 4/4 复验亲跑 PASS，config_sha256 互异 |
| L5 | 引擎与门禁 | accept/check.py --groups B 9/9 PASS（R16-02 成对断言在场）；_loop_gate_selftest 全过；G21 升 FAIL 后反例判 FAIL、真数据 PASS |
| L6 | 看板与前端 | verify_board --round 37 exit=0 页面 9/9、接口真数据 25/25 桩 0、契约缺口 0、POST 键对账 27/27；DOC-SIM-FEE fee_basis 从 d/config.yaml::cost 真源下发、review.html 渲染亲验三层 |
| L7 | dsh 对接与运行时 | NF54-attestation：本轮 ui/api/web 改动仅 C 路 2 文件（live_adapters.py / review.html），编排方越界=无；R32-MOD-UI3 三文件 hex=0 rgba=0 令牌在场 |

## 复核裁定一览

| # | 条目 | verdict | 复核命令（摘要） |
|---|---|---|---|
| 1-3 | PKG-SHA2 / PKG-SHA3 / PKG-SHA5 | closed | 复跑 verify_pkg_iface_r37a/b/c 四步 4/4，cfg_id/logic_sha/config_sha256 逐字一致且互异 |
| 4 | TU-sweep-r37 | closed | sweep_r37.json 6 组重算 score 全吻合 |
| 5 | NF56-HR-56复验 | closed | P06 GREEN 双字段（缺口 4 / 连续 1）在场 |
| 6 | NF57-HR-57复验 | closed | P07 GREEN 0 违规 + 反例守卫在证 |
| 7 | R30-01-availability | partial | streak 判至 12-01 无状态文件（盘后数据未产生，如实不许拔高） |
| 8 | B-smoke | closed | 网关自检 45/45 复跑 exit=0，f_daily 最新行 2026-11-30 |
| 9 | MD-KEEP | closed | verify_board --round 37 整跑 exit=0 |
| 10 | DOC-SIM-FEE | closed | 渲染链三层亲验（live_adapters.py:231 → e/config.py:64-66 → d/config.yaml::cost） |
| 11 | NF54-attestation | closed | find ui -newermt 06:00 仅 C 路 2 文件 |
| 12 | UI-TOKENS-KEEP | already_fixed | E.3 镜像条，史证 r34；本轮 grep 复验在场 |
| 13-14 | HR50-G21-零误伤 / FAIL升级 | closed | r36 重复组=0 双通道确认；G21 WARN→FAIL 落码，反例 FAIL/真数据 PASS/自测全过 |
| 15-16 | NF58 / NF59 复验 | closed | check.py --groups B 9/9；P04 集合比对反例亲测 |
| 17 | HR43-AUDIT-37 | closed | 35 条 applied=false 全覆盖 15/15/5 零留空，程序化核查 0 违规 |
| 18 | P08-f-daily-freshness | closed | 正常态 GREEN + RED 反例（临时副本回退日期）亲测 |
| 19 | R37-01（新发现） | closed | G21 探测器 cmds_of 只读 evidence 结构 → 已修双格式兼容，flat dup 1 组/normal 0 组/嵌套回归 0 组 |

## 未触达与顺延

- R30-01：唯一 partial。堵点=12-01 盘后数据（15:30 后产生），非代码缺陷。下一有效轮窗在盘后。
- 七层全部触达，无「未触达」层。
