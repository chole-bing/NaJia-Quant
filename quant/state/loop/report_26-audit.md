# 第 26 轮 · 审核报告（2026-11-27）

**上线剩余 7 天**（12-04 上线）。当日应交付：M5 已 PASS（d/out 5 个日期目录 + manifest 在位），今日目标 **M6 收口**。M6 四条命令全过（22:13 实测 exit=0），**卡在 `accept/report.py --no-run` 之后的总判定**：报告头写「🔴 不可信：B/C 组存在 FAIL」，源头是 B1/B7/C1 三条 FAIL（包 gates=10、`golden_case_ext_*.json` 缺失、`test_access.jsonl` 9/11 未登记）。**判据达标而系统仍红、两者同名**，故 REJECT。

> underload_reason：墙钟 22:08–22:22 不足 35 分钟；18 项覆盖全为秒级短命令，无注水条目，未做的是需 ≥5 分钟的 M6 全量重跑与 dsh 重启（等老板）。

## 看板（必读 B）

`scripts/verify_board.py --round 26` → **exit=0**（9/9 页 200、24/25 real、stub 0、缺口 0、POST 错位 0、三方页账 9/9、探活通过），截图在 `state/board_shots/round26/`。

三个客观数：① stub **0**，`empty` **1**=`/api/overview`；② `_not_wired` **1 处**（`ui/server.py:277` 仅注释），作业 11 success / `b/package=failed` / `a/run=stopped`；③ 参数能答「为什么是这个值」**52/65**（unit 缺 13 条）。

六维（1–5）：美学 **3**（暗色克制，但 overview 四卡全空、页底 1/3 留白，重心在第 3 行红告警）；布局 **3**（risk 两列栅格对齐，params 需 5 屏滚动）；易用 **3**（空卡给「注入」链接，日更仍要离开页面）；信息清晰度 **3**（risk 每参数有「口径：」并标 (全局)/(策略)，params 的「0 字讲解」不自解释）；简单易学 **3**（导航直白，隐性规则仍在）；参数介绍 **3**（65/65 有 basis，13 条无单位）。**无 ≤2 维 → 可推进 round**。

## L1–L7 覆盖矩阵（七层全触达）

| 层 | 判定 | 结果 |
|---|---|---|
| L1 统计正确性 | pass | 五份日更报告去 date/ts 后 md5 互不相同（b6a0434…0ee616b），非复制；lag 自算 6 交易日与 freshness 一致 |
| L2 门是否真在拦 | pass | 五条红条塞坏输入全红；`b.check_pkg --selftest` 16/16（K16 缺包→FAIL）；`c.build --selftest` 26/26（B17 无行情标的被拒） |
| L3 测试集隔离 | fail | `grep -rl 'data/_test' logs/` 命中 4 个文件；test_access.jsonl 9/11 未登记 |
| L4 数据与产物 | fail | runs.csv 无 BOM、run_id 无重号；但 11-25 同日 4 行 partial 无作废，manifest stale_days=4 与 freshness 6 打架 |
| L5 流程 | pass | M6 四条 exit=0，六组 11/8/5/6/6/5 全非 0、0/0=0；dsh 未触达 |
| L6 契约一致性 | fail | 参数分母三套（页面 66 / six_fields 65 / lineage 69）；文档条数两说（38 vs 实跑 41） |
| L7 看板 | pass | 机器项 exit=0；六维 3/3/3/3/3/3 |

**dsh（必读 C）= not_reached**：老板实跑 `verify_dsh_runtime.py` 3/7（D/E ConnectionRefused 10061、F 心跳停 09:25），宿主 pid 8380 已死；未重复跑，**不据此判 dsh 通过，HR-20 不记 applied**，等老板重启 `eac-cli.js --profile web-desktop`。

## 五个被挪用的 id（本轮第一件实质工作）

做法：id 保留、claim/evidence/criterion 重写单义、note 留挪用史；五条本轮实测复红，不沿用上轮 observed。

| id | 唯一对应 | 本轮实测 | recheck_25 的问题 |
|---|---|---|---|
| R25-30 | B1 | 12/12 包 gates=10、G2=null | 只写「未复测」无输出 |
| R25-31 | B7 | `golden_case_ext_*.json` 仍缺 | 同上 |
| R18-09 | C1 | 11 条中 9 条未登记 | 同上 |
| R25-20 | MOD-UI3 | `ui/static/pages/overview.html:31` 1 处 #c0392b | 路径写错（实为 ui/static/pages/） |
| R25-37 | MOD-UI8 | 同文件控件计数=1 | 上轮 verdict 写的是「编号唯一性」 |

被挤出的「编号唯一性」拆为 **R26-A02**（id_collided 13 个 + 五条红条无机读号，HR-33 的 G18 是解）。

## 必读 A：24 条 applied=false

10 条「为什么动不了」已写进 `blocked_reason`：R15-02（HR-02/24 缺行情）、R15-07 与 R3-04（HR-04/25 签名 36/36 空）、R25-26（HR-12/15/16/17）、R25-16（HR-16/17/29）、R25-10（HR-26）、R25-25（调度器）、R25-08（HR-23 无 redis）、R25-11（HR-19）、R15-12（HR-13）。

有推进证据 3 条：**HR-15**（自述落地 5/5 但 applied 仍 false → 台账漏更）、**HR-19**（本轮完成带图打分，元验收需改页面）、**HR-13**（协议已升 v2.8.4）。

其余 11 条（HR-10/27/28/30/31/33/34/35/36/37/39）**仓内无对应 issue 可挂**，都指向改代码/改页面，审核方禁改 → 只能列出，属账未销（台账结构缺口：近半无入口）。

**HR-14 不是假 applied**：实跑 `ui.api.freshness.build()` → `calendar_expired=True`、`calendar_lag_days=6`、`calendar_end=2026-11-19`，裁定已落地。R25-35 真因在落盘侧：`d/out/2026-11-25/manifest.json` 无这两个字段、`stale_days=4`（少算 2 天）→ 已立 **R26-A03**。

## 必读 E：队列

17 条（needs_boss=R15-07，blocked_external=R15-02）。`counts.by_class` 合计 **25** ≠ `total_after_merge` **17**，顶层无 `verify_first`（7 条只活在 counts 里）→ 由既有 **R25-39** 承载（上轮 27/18/18，本轮 25/17/17），按 G18 不另立号。

## 新增 5 条

R26-A01 M6 判据与总判定同名不同义（T1）；R26-A02 编号唯一性（T1）；R26-A03 两处 lag 打架、manifest 缺过期字段（T4）；R26-A04 B1 范围写窄 7 vs 12 个包（T1）；R26-A05 partial 行 exit_code=0 使 M5 判据失真（T4）。另实测闭环 6 条（R25-02/32/33、R16-10、R25-12）。

## 建议开发方优先

① R25-30+R26-A04（12 个包 gates→8、G2=RETIRED）；② R25-31 补 `golden_case_ext_*.json`；③ R18-09 登记下沉文件层——三条清完 B/C 组，M6 才「绿而可信」；④ R25-37+R25-20 同文件两行。

## 诚实边界

khQuant 算得对不对仍无法独立验证：仓内无成交明细，`kh_fills_check.csv` 的 reviewer 36/36 为空，两边一致可能同源于一个复权错误。只能由人核对一份 kh 成交（R3-04 / R15-07 已挂 L3）。
