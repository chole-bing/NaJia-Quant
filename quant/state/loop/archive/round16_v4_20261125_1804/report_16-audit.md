# 第 16 轮 · 审核报告（出题轮，第 4 次全量）

**协议版本 v2.8.1** ｜ 审核方：只读，未改任何代码 ｜ 出具时间：2026-11-25T17:33:36+08:00

## 一句话结论

**REJECT —— 卡 round，不允许推进。** 机器可判项全绿（`verify_board` 退出码 0），但 **六维评分第 4 维「信息清晰度」仍 = 2 分**（≤2 即打回重做，老板 2026-11-25 裁定）；另 13 个看板动作本轮复测仍全为 NOT_BUILT、11-25 日更仍无记录。

---

## 第 0 步：机器可判表（先跑脚本，后打分）

命令：`.venv\Scripts\python.exe scripts\verify_board.py --round 16`（cwd=`quant`，进程级 TEMP/TMP/TMPDIR=`E:\_NAJIA_TMP`）
**退出码 = 0**；`state/board_verify/round16.json` 的 `hard_fail = []`、`ok = true`、`checked_at = 2026-11-25T17:23:32+08:00` → 允许进入六维打分。

| 检查 | 本轮实测 | 判读 |
|---|---|---|
| 页面可达 | 9 / 9 | 全部 HTTP 200，字节数 13.3K–67.6K |
| 接口真数据 | 24 / 25（stub **0**，empty 1） | 唯一 `empty` 是 `/api/overview`（当日无产物） |
| 契约缺口 | 0（后端注册 49 / 前端调用 47） | 无「按钮点了 404」 |
| POST 键对账 | 错位 0（适配器键 26 / POST 路由 26） | 无「静默回退 stub」 |
| 插件三方对账 | 后端 9 / dsh 浮层 9 / 导航 9 | 集合相等，无缺页 |
| 身份探活自检 | 通过（8 项全绿，含「旧判据在此例失效」对照） | 已执行，不是「未执行」 |
| 动作作业 | **13 / 13 NOT_BUILT**，`job_system_built=false` | 作业系统未建 |
| 空态词频 | 44 处（overview 一页 19 处） | 见 L7 打分第 4 维 |
| 截图 | 9 / 9 → `state/board_shots/round16/` | 全部 mtime 2026-11-25 17:23，属本轮，未复用旧图 |

**基线自检**：`.venv\Scripts\python.exe -m _selftest_all` → `合计 341/343`，exit=1，失败组 `['W3 端到端','UI 端点接线']`；与上一趟同值，本轮为独立重跑，未照抄。

---

## 六维评分卡（本轮自看，不引用开发方自评）

截图目录：`quant/state/board_shots/round16/`（overview / mining / convert / pitch / risk / review / params / admin / help）

| # | 维度 | 分 | 定位到页面的理由 |
|---|---|---|---|
| 1 | 美学风格 | **3** | 深色主题全站一致、告警色只有黄/红两档，克制；但 `params.png` 三、四、六、七组里滑杆与数值标签左右不对称（左列滑杆右端贴数值、右列滑杆左端贴数值），视觉重心在两列之间来回跳，像配置表不像参数台。 |
| 2 | 布局合理性 | **3** | `overview.png` 上部「四指标卡 + 研判/环境/资金流向」栅格对齐良好、首屏黄金位置给了当日结论（正确）；但 `params.png` 每组内左右两列滑杆的标签宽度不一致（左列名称后有 1 个 tag，右列常有 2–3 个 tag），造成同组行高与说明起点不齐，向下滚 3 屏后失去组间节奏。 |
| 3 | 易用性 | **3** | 主要任务（看结论 → 看哪块缺数 → 去命令补齐）三步可达，且 `overview.png` 红框直接给可复制命令 `.venv\Scripts\python.exe -m d.trade_cal --build`，失败路径有出口；但 13 个动作按钮全部点了不会成功（黄条自认「已置灰」），能用鼠标走完的只有「看」，不能「做」。 |
| 4 | 信息清晰度 | **2** | `overview.png` 中部四张指标卡（今日盈亏(sim) / 涨跌家数 / f≥阈值 / 告警数）在无产物时显示**逐字相同**的一句话「今日无数据：d/out 下没有 scores_20261125.parquet，先跑 d/score 才有今日决策。最近一次产物为 20261118。」——四块说同一句，读不出「哪块缺什么、要跑哪条命令」，代码侧同源：`ui/api/adapt_overview.py:188-214` 四卡共用 `msg = gate.get('reason')`；叠加上同屏另有 6 处空态，单页空态词频 19 处。上一趟判 2 分的另两条（黄条 14 vs 13、页眉三套日期）已复验修好，本维仍卡在空态这一条（新立 R16-17）。 |
| 5 | 简单易学 | **3** | `help.png` 有完整的「七个页签 / 二、术语表 / 三、颜色与信号词义 / 四、数字与时间口径 / 五、接口清单」五节，术语表把 `t_low / 五门 / dry / enforce / total / snap / IC / impact / tier / 三档` 逐条用中文解释，新人可自学；扣分点是术语表与主界面无双向跳转，学完回到 `params.png` 仍要自己找「total 在这行叫什么」。 |
| 6 | 参数介绍/标识/解析 | **3** | `params.png` 每行有名称、当前值、滑杆、单位（`60.0 / 30.0 日 / 0.62 / 0.50 / 1.2`）、权限 tag（global / locked / 执行）、一话说明与「详情」入口，比上一趟只有「名称+值+一句说明」明显进步；但「为什么是这个值」仍答不出——`d/param_docs.json` 的 `basis / range / default / unit / impact / tier / locked` 七个字段实测全为 0/66，页面上也没有「依据条款」栏位。 |

**判定：第 4 维 = 2 分（≤2）→ 本轮不得推进 round，看板条目保持 open，下一轮重做。**

### 数据缺失 vs 设计缺陷（分开记）

- **数据缺失**：`d/out` 有 `20261118 / 20261119 / 20261125` 三个日期目录，其中 `20261125` 为空；`runs.csv` 末三条全是 11-25 12:05 的 Q02 回测，无 `daily-2026-11-25`。→ 记 **R15-02**（数据链问题），不并入设计缺陷扣分。
- **设计缺陷**：四块空态共用一句话、不说各块依赖什么 → 记 **R16-17**（设计缺陷），构成第 4 维 2 分的理由。

---

## 覆盖矩阵（L1–L7 七层全触达，层内按「离钱近」排序）

| 层 | 检查项 | 方法 / 命令 | 判定 | 结论 |
|---|---|---|---|---|
| L1 | 产物日期与账本日期自算 | `ls d/out \| grep -o '2026[0-9]\{4\}' \| sort -u; tail -3 b/_ledger/runs.csv; ls -l d/out/20261125` | fail | 三个日期目录，20261125 为空；runs.csv 末三条全是 Q02 回测，无 daily 记录 |
| L1 | G8 判定条数 vs 账本行数 | `ls state/gate*.json; find . -maxdepth 2 -name 'gate_report*.json'` | fail | `state/gate_report.json` 本轮不存在，G8 覆盖率无法核对（R15-09 升级为「产物路径消失」） |
| L2 | 测试集守卫缺 unlock_id 即抛 | `grep -n 'raise TestSetAccessError' d/testset_guard.py` | pass | 两处 raise 在位：只解第一道闸 / 缺 unlock_id 与 purpose |
| L2 | 训练集过滤失效即停机 | `sed -n '650,700p' b/batch.py` | pass | except 分支 `raise BarsConfigError`，不再静默继续 |
| L3 | 访问日志是否单源 | `grep -n 'VIOLATION_LOG\|_GUARD_LOG' d/testset_guard.py` | pass | `VIOLATION_LOG = _GUARD_LOG`，单一日志源 |
| L3 | C1 是否还会假绿 | `grep -n 'C1' accept/check.py` | pass | C1/C2/C4/C5 直接采信审计脚本，能报未登记读取 |
| L4 | 验收两份产物时间同步 | `ls -l --time-style=long-iso accept/last_report.md accept/_last_check.json` | fail | md 09:32 / json 16:32，差 7 小时 |
| L4 | 核验台 CSV 票数与签名列 | `python -c 读 reports/kh_fills_check.csv` | fail | 36 行全为 510300.SH，四列签名全空 |
| L5 | 日更能否逐日独立成账 | `tail -3 b/_ledger/runs.csv` | fail | 无 daily-2026-11-25，result_dir 未按日期分目录 |
| L5 | 看板动作能否从界面驱动 | `grep -c '/api/job' ui/api/server.py; ls state/jobs` | fail | 路由 0 命中、state/jobs 不存在，13 动作全 NOT_BUILT |
| L6 | 检查条数是否只在一处定义 | `grep -n '36 条\|38 条' accept/check.py; sed -n '1,14p' accept/check.py` | pass | 两数已删，改为「以 --all 实跑枚举为准」（R16-15 闭环） |
| L6 | HR-10 三条红线断言是否进主表 | `grep -c 'DSR\|PBO\|promote' accept/check.py` | fail | 仅 2 处命中，凑不出三条各一条用例 |
| L7 | 看板机器可判项 | `.venv/Scripts/python.exe scripts/verify_board.py --round 16` | pass | 退出码 0；9/9 页面、24/25 真数据、缺口 0、POST 错位 0、插件 9/9/9、探活通过、截图 9/9 |
| L7 | 三个对象数字 | `python -c 统计 d/param_docs.json`；读 `board_verify/round16.json` | fail | stub 0；未接线动作 13；可溯源 basis 0/66（impact/tier/range/default/unit/locked 亦全 0） |
| L7 | 六维评分卡 | 9 张本轮截图 + 回查 `nav_common.js` / `adapt_overview.py` 文案来源 | fail | 第 4 维 2 分（四块空态共用一句），余五维 3/3/3/3/3 |

**not_reached（未轮到，非 deferred）**：L2 未做「塞必然失败输入看显著性门/G4 会不会红」的动态负向试验（42 分钟收工线前只做到静态读 raise 分支），转下一轮 carryover 排最前。

---

## 本轮 issue 概览

- 总条数 **25**（旧 id 24 条原样沿用 + 新立 1 条 R16-17），`verdict = REJECT`。
- 新增发现 **1** 条（R16-17：首屏四块空态共用一句话）。
- 终态 `closed_by_dev` **5** 条：R15-10、R15-11、R16-11、R16-12、R16-15（均满足「本轮独立重跑出证据」且「前轮已有闭环史证」）。
- `deferred` **0** 条：R16-06 虽 `escalate=L3`（需老板启动 dsh），但填不出 `issue_ref`（未进问题单），按 G15 不挂 `deferred`，改回 `open` 并由驱动按 L3 推问题单。
- `doing` **1** 条：R16-14（元验收控制组）。
- 其余 19 条 `open`，其中两条需单独说明：
  - **R16-01**（日历过期报 stale）：功能三条全中，但上一趟未进 `recheck_16`，G11 判「本轮自封闭环、前轮无任何记录」，故本轮**不判 terminal**，保持 open，等复核轮重跑后关（不改代码）。
  - **R16-07**（每轮换号）：人工层面已止住（24 条旧 id 原样沿用），但闸门仍无「前后两轮 id 集合比对」，机制未落地，故保持 open 并派进任务卡 `seq=18`。
- **must_carry 合规**：`R1-15` 原样在列，id 未变、`queue_item=T5` 未变。

### 闸门自测（accept/_loop_gate.py --round 16，只跑不改）

`PASS=14 / WARN=1 / FAIL=2`。两条 FAIL 均为**出题阶段的结构性结果**，不是产物缺陷：

| 闸门 | 结果 | 原因 |
|---|---|---|
| G02 / G08 | FAIL | 只对 `R16-17` 一条：它是本轮新立的题，尚未经过开发方 `result_16` 与复核轮 `recheck_16`，按协议在下一环节自然有归宿。其余 24 条全部有归宿。 |
| G09 | WARN | 有可执行裁定但 `executed=false`，留给下一轮补执行，未阻断。 |
| 其余 G01/G03–G07/G10–G17 | PASS | 含 G16 七层齐全、G17 `R1-15` 带回、G07 baseline `341+2=343` 自洽。 |

> 上一趟钉死 round 的 G11 本轮已转绿：`R16-01` 与 `R16-07` 不再硬标 terminal，改由复核轮闭环。

### 上一趟三条 2 分理由的独立复验

| 上一趟理由 | 本轮实测 | 结论 |
|---|---|---|
| ① 首屏黄条动作数写死 14，实测 13 | `nav_common.js:96-108` 已改 `var nAction = cat.items.length`，注释写明「不读任何 count 字段、也不写在文案里」；截图读到「13 个动作没有 HTTP 执行入口」；`stats.actions` 键数 13 | **已修**（R16-11 闭环） |
| ② 页眉三套日期口径打架 | `adapt_overview.py` 中 `snapshot_id=None`、`snapshot_label` 改「快照 未构建（今日无产物）」/「快照 未记录（无快照登记表）」，并注明 as_of 是页眉唯一「决策数据日」口径；`grep -rn 'SN20261116-07' ui/static ui/web` → 0 命中（只剩 `ui/api/stubs.py` 与旧设计稿） | **已修**（R16-12 闭环） |
| ③ 三块空态共用一句话 | `adapt_overview.py:188-214` 四张卡 `disp` 全为「今日无数据」、说明共用 `gate.get('reason')`；截图逐字相同 | **未修** → 新立 **R16-17** |

---

## 环境体检（写入 baseline.json）

| 项 | 实测 |
|---|---|
| C 盘可用 | **44.97 GB** → 全速 |
| `E:\Quant\khQuant\data` | True |
| `E:\Quant\khQuant\kh.exe` | True |
| 子目录票数 | SH 3280 / SZ 3686 / BJ 0（已结案豁免） |
| 自检 | **341/343**，failed=`['W3 端到端','UI 端点接线']`；`341 + 2 == 343` 自洽 |
| 包校验器 / C 渲染器 | 含在自检 `W3 包校验 16/16`、`W3 翻译 10/10` 两行内，均 PASS |
| 控制台编码 | 设 `PYTHONIOENCODING=utf-8` 后正常，无假失败 |
| 临时目录 | `E:\_NAJIA_TMP` |
| `checklist_hash` | `51fdfcb9d374:33fe5dbf9beb`（accept/check.py 由上轮 `9315aa318e44` 变更，_selftest_all 未变） |

`baseline.json` 旧的已 Copy 到 `state/loop/archive/baseline_2026-11-25T1728+0800.json`，原文件留在原位。

---

## 一个诚实的边界

我**无法**独立验证 khQuant 本身算得对不对。我能验的是「策略信号与公式信号是否一致」，两边都是本项目的代码；若 kh 的复权处理与本地 bars 不同源，两边的「一致」可能建立在同一个错误上。这条只能靠人手动看一份 kh 成交明细核对——对应 **R15-07**（核验台目前只有 1 票 36 笔、四列签名全空，老板没有可核对的东西），`escalate=L3` 已进问题单，我没有假装验过。

---

## 本轮 terminal 清单（须由复核轮逐条重跑）

> 下列 5 条本轮判 `closed_by_dev`，每条给出可复现命令；复核轮须逐条重跑，任一不成立即改判 `still_open`。

1. **R15-10** — `grep -n 'VIOLATION_LOG\|_GUARD_LOG' d/testset_guard.py` → 期望出现 `VIOLATION_LOG = _GUARD_LOG  # 单一真源`
2. **R15-11** — `grep -n 'raise TestSetAccessError' d/testset_guard.py` → 期望 2 处 raise
3. **R16-11** — `sed -n '96,108p' ui/static/nav_common.js` + `python -c "import json;print(len(json.load(open('state/board_verify/round16.json',encoding='utf-8'))['stats']['actions']))"` → 期望代码为 `cat.items.length`，数值 13
4. **R16-12** — `grep -n 'snapshot_label\|snapshot_id' ui/api/adapt_overview.py; grep -rn 'SN20261116-07' ui/static ui/web` → 期望前者有「未构建/未记录」与 `snapshot_id: None`，后者 0 命中
5. **R16-15** — `grep -n '36 条\|38 条' accept/check.py` → 期望 0 命中

### 另两条「功能已修但手续未完成」——请复核轮顺手闭环

- **R16-01** — `.venv/Scripts/python.exe scripts/verify_board.py --round 16` 后看 `state/board_shots/round16/overview.png` 顶部红框 → 期望含「交易日历过期」「请先重建日历」「今日建议已灰化」。G11 判自封闭环，须由 recheck 记录闭环。
- **R16-07** — `python -c "import json;a=json.load(open('state/loop/archive/round16_v3_20261125_1721/issues_16.json',encoding='utf-8'));b=json.load(open('state/loop/issues_16.json',encoding='utf-8'));print(sorted(set(i['id'] for i in a['issues'])-set(i['id'] for i in b['issues'])))"` → 期望输出 `[]`；但闸门侧机制未建，本条按 open 派活，不列 terminal。

---

## 下一步（给驱动）

1. **round 保持 16，不得 +1**：第 4 维 2 分触发「打回重做」。
2. 开发方按 `task_card_16.json` 施工，`seq=1` 的 R16-17 是 30 分钟能闭环的那条，先做它，下一轮第 4 维可直接复评。
3. R1-15 已按老板 13:19 要求排进任务单（`seq=16`），未因时间盒被移出。
4. 复核轮请按上面「terminal 清单」逐条重跑，避免上一趟 `R16-01` 未进 recheck 导致 G11 红。
