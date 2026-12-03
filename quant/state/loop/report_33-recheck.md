# 第 33 轮 · 复核报告

起 19:02:47 → 止 19:12（date）。只读 evidence_33 与产物，逐条亲跑；未读 result_33。

## 一、11 条判定（closed 8 / still_open 3 / rejected 0 / unverifiable 0）

| ID | T | verdict | 实测 |
|---|---|---|---|
| R30-01 | T4 | still_open | 11-26 仅 1 步 running、11-27 7ok+2skip、11-30 9/9 → 连续 9/9 仍 0 天（11-28 是周六，issue 误当日交易日） |
| R32-B1 | T2 | still_open | 12 包 rank 全 draft，official=0；主表 B1 FAIL |
| R32-B5 | T2 | closed | B5 PASS；删 sha_b 的负例仍 FAIL（check.py:846-848 要双 sha 非空且相等），门未放宽 |
| R32-B4 | T2 | still_open | b/packages 0 目录 0 包；4 条作业全 failed |
| R33-01 | T4 | closed | 自检 20/0 exit=0；check-due 四字段；回放 exit=3、台账 failed、sha256 前后同为 a70e4e54… |
| R33-02 | T1 | closed | 21/21 有 status+applied_by；--check exit=0；--selftest 四控制组全 RED 后还原 |
| R33-03 | T0 | closed | next_run_at 20:05:04、last_run 19:05:04（+1h 自洽）；仓库内无写入点 |
| R33-04 | T5 | closed | 界面 b/package = 20261129-220109-f70e/22:01:09，与台账 1:1；幽灵 f0ba 已消失 |
| R32-04 | T5 | closed | /api/d/config 68/70；正例 exit=0、HR-99 负例 exit=1；W-1 有契约原文、HR-15 真存在 |
| R32-MOD-UI3 | T5 | closed | ui/static 硬编码 0；_start_failed.html 有契约豁免 |
| R32-MOD-E0 | T1 | closed | e.selftest 11/11，真实 exit=0 |

## 二、六维（截图 round33，本人看图）

| 维度 | 改前 | 改后 | 理由 |
|---|---|---|---|
| 美学 | 4 | 4 沿用 | — |
| 布局 | 4 | 4 沿用 | 首屏 4 KPI 卡位置对；参数页右栏仍长 |
| 易用 | 3 | 3 沿用 | 作业表无筛选、失败行无重试入口 |
| 信息清晰 | 4 | 4 沿用 | 数字带 ¥/股/倍/日 |
| 简单易学 | 3 | 3 沿用 | 参数页「未知(14 参数)」无解释 |
| 参数说明 | **2** | **3** | 卡面已渲染「依据：W-1/契约·P0/未裁定·默认值」，68/70 可溯源；但 43/73 仍只到「未裁定·默认值」，答的是"没定过"不是"为什么 0.26" |

截图：`round33/params.png`(19:04)、`overview.png`(19:03)。无维度 ≤2。

## 三、抓到的问题（本轮不立案，供下轮）

1. **params_after.png 名不副实**：标 19:03"参数页"，实为管理页作业表；打分改用 params.png。
2. **state/loop/ingest_runs 是 18:54 新建 JUNCTION** 指向 state/ingest_runs；同一份真台账，但让"目录不存在"变通过，属等价入口。
3. **HR-42 销账与实际相反**：标 not_done，但 scheduler.py(18:48)/auto_ingest.py(18:54) 已存在且 20/0 通过。
4. **契约今日 18:49 被改**：P-UI 新增「硬编码色值豁免登记（R33/MOD-UI3）」，与施工同期；grep 范围本是 ui/static，未翻转自动判定。
5. R33-02 的 21 条 updated_at 全等于 18:49:01，属批量回填；21 条 rulings 的 evidence 均空数组。
6. G18：主表 FAIL = ['B1','B4'] @19:02。verify_board exit=0，9/9 页、8/8 真接线、桩 0。L3 未触达，记 BLOCKED。
