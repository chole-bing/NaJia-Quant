# report_37 · 第 37 轮收轮报告（协议 v2.8.19）

**verdict=PASS，round 37→38 推进**。闸门 PASS 21/0/0 exit=0（G21 首次以 FAIL 模式参跑并 PASS）；探针 8/8 全绿两连跑。

**编排方越界自曝段（HR-54/NF54）**：本轮编排方产品代码（c/d/e/engine/api/web/ui/e.db）改动 **0 次**（NF54-attestation 亲证：本轮 ui/api/web 改动仅 C 路 live_adapters.py + review.html 两文件）。编排方改动集中在判据与账本域（HR-54 明文授权）：① accept/_loop_gate.py——**判据 0 改**，只修 recheck 扁平 list 格式装载崩溃（原 G08 直接 AttributeError，判据语义不变）；② scripts/make_result_mechanical.py——同因修 list 格式兼容；③ scripts/preflight.py——C3 期望版本 2.8.18→2.8.19（元规则 39 升版配套）；④ 协议文档（03 版本行 + J.4 补登 P06/P07/P08 + protocol_changelog v2.8.19 节）；⑤ 账目文件（issues_37 同步/修账、recheck_37 枚举归一 pass/done→closed 语义不变带注、驱动条目补录 PROTO-V2.8.19/ISSUES-37/R30-01 别名）。G21 升 FAIL（accept/_loop_gate.py 776 行 WARN→FAIL）是 HR-50 老板裁定授权的判据变更，已走元规则 39 程序（零误伤双通道确认 + changelog + 自测）。

## 首段一 · 开机自检（第 −1 步）

`preflight.py --write` → **exit=0**（06:22 首跑 v2.8.18 全绿；06:32 升版后复跑认账）

| 项 | 结果 |
|---|---|
| C1 工作目录 | OK（quant 子目录） |
| C2 关键件 | OK 9/9 |
| C3 协议版本 | OK v2.8.19 ≥ 2.8.19 |
| C4 真源库 | OK trades=235 行 |
| C5 身份指纹 | 06:32 按规程认账一次：协议 v2.8.18→v2.8.19 漂移（本轮合法升版，drift log 已追加 06:32:34 条目，非平台重建、非洗白） |
| C6 TEMP 指向 | WARN（不阻塞） |

## 首段二 · 探针

`run_probes.py --round 37 --write`：06:22 首跑 **exit=0 7/7 GREEN**（P01–P07）；P08 探针落码后 06:33/06:49 两连跑 **exit=0 8/8 GREEN**。**G20：本轮 RED/BLOCKED=0，无立账义务**。

轮内真活：P08 f_daily 新鲜度探针（元规则 35）固化 B 路抓到的真 bug——f 步源数据未发布时静默少行仍 exit 0（11-30 f_daily 止于 11-27 而自检 44/45 才暴露）。B 路真实补跑 `d.f.compute --end 2026-11-30`（11-30 盘后数据当时已存在，非合成）修复。

## 首段三 · 五行实测值

`build_task_card.py --round 37 --write` exit=0，草稿 73 条（≥20）：

| 项 | 值 |
|---|---|
| card_total | 73 |
| from_backlog | 8（P1 解冻） |
| from_packages | 48（P2） |
| distinct_pkg_sha | **12** |
| functional_closures | 6（PKG-SHA2/3/5 四步×3 / TU 第 4 维 sweep / DOC-SIM-FEE / P08 探针） |

活源真实性闸（当场输出）：`distinct_pkg_sha= 12`。HR-FEED 对账：卡内 5 == 台账 feeds_card&applied=false 5（HR-54/56/57/58/59），无丢活。

## 首段四 · 里程碑结论（命令 + 实际 exit code）

本轮里程碑 **M-KEEP37 回归保持 + HR-50 落地**（M-A…M-D 已于 r33–r36 全 PASS，M-E 未启动不凑数）：

| 验收命令 | exit | 结论 |
|---|---|---|
| `accept/_loop_gate.py --round 37 --json accept/_gate_37.json` | **0**（PASS 21 / WARN 0 / FAIL 0） | M-KEEP37 PASS |
| `scripts/verify_board.py --round 37`（MD-KEEP，复核亲跑） | **0** | 六维≥3 无硬失败 |
| `run_probes.py --round 37`（终态两连跑） | **0 / 0** | 8/8 GREEN |

HR-50 落地：G21 WARN→FAIL（r36 观察轮重复组=0，编排方与 dev-D37 双通道独立复核零误伤）；元规则 39 程序完整（changelog v2.8.19 节 + preflight C3 + 自测反例）。

## 四路交付与复核（recheck_37：19 closed / 1 partial / 1 already_fixed 镜像，改判 0）

- **A 路**：PKG-SHA2（注册表 2 号 ma_cross 10/30）/ PKG-SHA3（5 号）/ PKG-SHA5（4 号 breakout n=55）四步 4/4，config_sha256 互异；TU 第 4 维度 sweep 6 组真跑（评分 cagr-|mdd|，落盘 c/out/sweep_r37.json）。
- **B 路**：NF56/P06 双字段复验 closed；NF57/P07 0 违规复验 closed；R30-01 **partial 如实**（12-01 盘后数据未产生，唯一堵点等 15:30 后九步续连，不许拔高）；B-smoke 网关 45/45 + f_daily 修复。
- **C 路**：MD-KEEP verify_board exit=0；DOC-SIM-FEE fee 口径真源下发前端可见（e.config.CFG ← d/config.yaml::cost）；NF54 越界=无；tokens 回归在场。
- **D 路**：G21 升级零误伤+落码+自测；NF58/59 复验 closed；HR-43 销账 35 条（done15/partial15/not_done5）零违规；P08 探针三态自测；R37-01（复核新发现：G21 探测器对扁平 cmd 格式判空洞 PASS）当轮修复，编排方复验 flat dup 1 组 / normal 0 组 / 嵌套回归 0 组。

收轮硬门槛：closed_count=**19**（≥14 ✓，机械汇总）、distinct_close_count=19、round_elapsed_min=**33.5**、min_per_close=**1.76**（≥1.5 非刷碎活 ✓）、time_farmed=false。

## 元规则 36 · 三个最贵的问题（全部带当场命令输出）

1. **客户第一句骂什么**：`logic_class 分布: {'test_scaffold': 16}`（当场命令：遍历 c/packages/*/package.json 统计）——16 个包全部 test_scaffold，**可交付生产仍 0 套**，与 r34/35/36 同口径不变。原理说明属 M-E（未启动，判据见元规则 33）。
2. **对外哪个数字最可能是假的**：sim.json `cash=61698.0`。当场回溯：按 P01 同口径重算 filled 69 笔 → **61698.00，差值 0.0**；145 笔 suppressed 已按 HR-45 D1=B 落账（trades.status='suppressed'）。附加发现：若用全量 218 笔粗算得 −303,465.85——这正是「口径不写清就会被当成假账」的活例，DOC-SIM-FEE 本轮把 fee/口径在前端可见化。
3. **哪条「已修」最可能没修**：抽 TRACE-PAGE（PT 运行追踪）。复跑 `check_run_trace.py` → exit=0，2 trace（1 green + 1 illegal 反例标红）在场；PT 非法值反例链路（params.yaml 改坏 → run 标红）为 r35 复核亲测史证。真修。

self_inquiry=ok。

## 遗留与下轮第一动作

1. **R30-01**：今日 15:30 盘后数据产生后跑当日九步续连（当前连续 1 天：11-30；streak 判据豁免仍待老板勾选 HR-56）。⚠ 有效轮窗=盘后，若下一轮触发仍在早盘，如实记 blocked 不许凑。
2. R36-02 已闭环带回（G17 销红）；DOC-SIM-FEE 已闭环（G17 销红）。
3. P2 供给池余量：PKG-SHA6..12 共 28 条留池待排。
4. HR-56 streak 判据升级、D1 豁免机制：仍待老板勾选，不许自行放宽。
