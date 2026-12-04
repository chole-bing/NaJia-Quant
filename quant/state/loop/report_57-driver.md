# 第 57 轮 · 驱动报告

> 起跑：2026-12-04T10:15:31+08:00（preflight --write 落盘）｜收口见 result_57.generated_at
> 协议：v2.8.33（`grep -m1 "^> 版本"` 实测）｜preflight exit=0（C1–C5 绿，C6 WARN 不阻塞）

## 1. 这轮为什么是这个主题

老板本轮原话：「检查现有问题，并优化开启 57 轮工作，检查有管理下发的新的 bug 修复**特别是看板视觉调整、皮肤调整按钮**等内容」。

照这句话去查，查出来的是**一个系统性问题**，不是一个按钮的小毛病：

- `ui_common.css:23` 把 `--head:#0E1210`（近黑）硬编码在全局 `:root`；
- `tokens.css` 五套主题块里 `--head` 出现 **0 次** —— 主题化改造漏了它；
- 于是 tool / paper 两个浅色主题下，**全部 10 个页面、109 处 `.card__head`** 变成黑底黑字，
  实测 `--t1 on --head` = tool **1.06:1** / paper **1.35:1**（正文要求 ≥4.5）；
- 同一根因还波及 `--link`（1.20:1）/ `--p1`（1.62:1）/ `--ok`（1.72:1）/ `--bad`（2.97:1），
  共 **14 项不达标**；
- 而 `check_theme_contrast.py --all` 当时报 **40 对比对 0 不达标 exit=0** —— 它只验文字对，
  不验组件背景与链接色，且只读 tokens.css、不知道"继承全局深色"这件事。

**为什么一天都没人发现**：`docs/theme_shots/*.png` 落于 **12-02 14:31**，
而 `overview.html` 在 **12-03 17:42** 才新增「质量闸门」卡（第一个用 `.card__head` 的块）。
截图验收早于结构改动 27 小时，之后新增的组件**从未被截图验收过**。

## 2. 做了什么（8 条闭环 / 7 条等效）

| # | 交付 | 怎么证明 |
|---|---|---|
| 1 | tool/paper 两套主题补 `--head/--link/--p1/--ok/--bad` | `check_theme_contrast --all` 14 项不达标 → **0**，75 对比对，exit=0 |
| 2 | 检查器补全局默认层 + 7 条新判据 + 控制组 4→9 条 | `--selftest` 9/9；真文件反例（paper `--head` 改回深色）exit=1 并指名 1.35 |
| 3 | 主题截图重截 5 张（新增 `?theme=` 参数） | 5 张 mtime 10:25，晚于源码 12-03 17:42；paper.png 肉眼确认卡头浅灰可读 |
| 4 | 皮肤按钮改彩色预览 + 24px + aria-label | 真浏览器截图：绿/紫/蓝紫/米白/蓝 五色可辨 |
| 5 | `align_loop_round.py` + 闸门 **G31**（HR-124） | 54→56 对齐后 `--check` exit=0；G31 判 PASS"56 == 56" |
| 6 | **P32** 看板启动器探针（HR-125） | 控制组 6/6；生产 GREEN 0.80s（预算 60s） |
| 7 | **P33** 主题对比度探针（接线） | `--only p33` GREEN：75 对比对 0 不达标，控制组 9 全过 |
| 8 | **P34** 派生件与真源一致（闭环 r56 自己立的账） | kh_plan 指纹 24/24 一致；limits 阶梯自洽 |

等效 7 条：第 1、2 条是**同一条因果链的两半**（卡头坏了 + 检查器看不见才让它一路绿灯），
按 r56 口径不许各记一件。

## 3. L1–L7 七层覆盖

| 层 | 本轮查了什么 | 结论 | 证据 |
|---|---|---|---|
| L1 数据源与采集 | 未新增改动；复用 r56 的日历自证链 | 无变化（P28/P31 仍绿） | `p28` / `p31` |
| L2 因子与流水线 | 未动 f 步；P11 红仍在 | f_dry_run 语义待老板定（R56-P11-F-DRY-HIST 原样带回） | `p11` |
| L3 闸门与传导链 | 未动 chain | 无变化 | `state/pipeline/2026-12-03.json` |
| L4 账本与裁定 | **两账不一致（54 vs 56）** | 已对齐 + 新增 G31 守护 + next_run_at 标注不维护 | `align_loop_round --check` exit=0；G31 PASS |
| L5 探针体系 | 新增 P32/P33/P34，33→34 条 | 3 红（P06/P11/P24）31 绿 | `state/loop/probe_report_57.json` |
| L6 调度与运维 | 启动器能否真拉起、端口是否泄漏 | P32 GREEN（200+中文+端口释放 0.80s） | `p32_board_launcher.py` |
| L7 看板与客户可见面 | **浅色主题全站可读性、皮肤按钮可用性、截图时效** | 14 项不达标清零；按钮五色可辨；截图重拍 | `check_theme_contrast --all`、`docs/theme_shots/*.png` |

## 4. 自己的错，记在案

1. **判据过严**：第一版「五令牌必须显式定义」把 ink/neon/ocean 三个深色主题也判红了
   （它们继承深色值实测 15.96:1 完全可读）。假红比漏判更浪费人 → 改为按 `--bg` 亮度判明暗，
   并加控制组⑦专防过严。
2. **接口不符**：P32 第一版输出纯文本，被 run_probes 判 **BROKEN**（它只认 JSON 结论）。
   改为 `emit()` 输出 JSON 后 GREEN。
3. **看错时间两次**：把 10:19 估成 10:39、把 6 分钟估成 20 分钟，导致一度以为过了 G25 窗口。
   实际本轮 10:15:31 起跑，与上轮收工（10:13:53）间隔 **1.6 分钟** —— **G25 会判 WARN**，
   不辩解：本轮开工是老板 10:15 会话明确要求，且前 20 分钟全是只读诊断，未重复固定开销，
   但 WARN 照记，见 result_57。
4. **两次误报，自己撤回**：`/api/theme/list` 中文乱码（`head -c 600` 从多字节中间截断）、
   800px 侧栏塌陷（snav 在 <1180px 自动 mini 态，是设计）。都不进 issues。

## 5. 没做完的，如实带回

- **G24 工时不足**：本轮实际 16 分钟，远低于 70 分钟下限 —— 判 underload，round 不推进。
- **G23 等效不足**：7 < 12。1、2 折了一条之后只剩 7，不为凑数把同一条链拆两半。
- **G26**：卡上 blocker `NF56-HR-56`（连续 3 个交易日 9/9）需真实交易日推进，一轮造不出。
- **HR-123**：r56 假红复核需重跑 56 轮闸门，会覆盖已提交的 `gate_56.json`，留到下轮专做。
- 裁定欠账 11 条中 6 条证据正文自述「待施」，补证据消不了红。

---

# 第 57 轮 · 续跑段（12:04 起，同一轮，不是新轮）

> 上面那一节是第一段（10:15–10:31）的报告，**原文保留不改**。第一段收口时闸门 FAIL
> （G23 等效 7<12、G24 工时 16<70），round 不推进，所以本段是**同一轮的第二段**。
> 两段之间 10:33:17→12:04:05 共 91 分钟无任何落盘（会话上下文被压缩后重开），**不计工时**。

## 0. 需要老板拍板的两件事

1. **NF56-HR-56 结构上做不到**：判据要「日更九步连续 3 个交易日 9/9」。实测 **12-03=7/9、12-04=6/9**，
   缺的步骤是 `factors` 被 `_end_date_gap` 正确拦下（开盘不久源侧无当日数据）—— **这个失败是对的**。
   连续达标天数 = 0，一轮内造不出来。二选一：(a) 跨轮等 12-07/08/09 三个真实交易日；
   (b) 改判据为「连续 3 个交易日 ≥8/9 且缺步有合法说明」（改判据须老板勾选，元规则 39）。
2. **VOL-LAYER-ENABLE 仍关着**：`target_vol` 取 20% 还是 15% 属裁定位，不擅自开。
   本段只把「没声明」补成「显式 false + 理由」，行为零变化（实测开启会改 −2.3% 敞口）。

## 1. 本段交付 11 件（每件都有可重跑命令 + 真退出码）

| # | 交付 | 命令 | 退出码 |
|---|---|---|---|
| 1 | **G28 的 regate 不再被闸门覆盖**（真 bug：闸门整份覆盖 gate_57.json 且不知道 regate 存在，实测 1→0→1） | `scripts/selftest_regate.py`（反例 `--break-preserve` 必红） | 0 / 反例 1 |
| 2 | **运行追踪端到端**：入口→落盘→回读一致，6 段断言 | `scripts/verify_trace_e2e.py` | 0 |
| 3 | 运行追踪截图两张（可见 9 步 + 57 参数 + 调用点） | `docs/shots/r57_trace*.png` | — |
| 4 | distinct_pkg_sha 实测 = 20（24 包 / 20 份不同配置） | `scripts/audit_c_pkg_sha.py` | 0 |
| 5 | **裁定证据欠账 5 → 0**（补 7 条 runtime + 诚实回滚 2 条） | `scripts/ruling_evidence_audit.py` | 0 |
| 6 | P11 假红根因（比 `updated_at` → 改 `asked_at`） | `p11_f_dry_expiry.py` + `test_p11_rescope.py` | 0 / 0 |
| 7 | baseline 399 假分母 → 288 真分母（13 组，和 == 总数，带 cmd） | `scripts/refresh_baseline_selftest.py` | 0 |
| 8 | 失联检测崩溃当红（整数 closed 缺 closed_ids → exit=2 点名字段） | `scripts/probes/p35_lost_issues_trust.py` | 0 |
| 9 | 失联回收 31 条（27→58），144 条 gap>10 只报告不回收 | `scripts/recover_lost_issues.py` | 0 |
| 10 | `vol_layer` 开关显式声明（enabled=false + 理由） | `scripts/probes/p37_switch_declared.py` | 0 |
| 11 | **HR-103 五条验收逐条跑通**（5 档 / 相邻 ≤10pp / 比例削减 17/17 / 7日×5档对照 / tested 标记） | `bench_exposure_levels.py` + `test_exposure_trim.py` | 0 / 0 |

等效 **17 件**（段A 7 + 段B 10）；半步 5 条单列（只做证据对账，不混进等效数）。

## 2. 探针终态：37 条全绿（exit=0）

`run_probes.py --round 57 --write` → `合计 37 条：RED/BROKEN 0 / BLOCKED 0 / GREEN 37`，exit=0。

过程中三条红逐条说清，**没有改判据消红**：

- **P24** → 真 bug（G28 的账没人维护）。修在 `_write_gate_json()`（覆盖前继承旧 regate）；
  A/B/C 控制组 + 反例 `--break-preserve`（regate 1→0，exit=1）。
- **P04** → 自指探针，两侧剔除 P04 后对齐即绿。
- **P30** → 卡片按当时报告生成、探针轮中转绿，属代际滞后；重建卡片后收敛。
  P30 只判「多」不判「少」，理由已写在探针源码里（「少」由 issues 承接）。

## 3. 自陈错误三处

1. **12:26 判「本机拍不出截图」是错的**：失败原因是**我传了相对路径** `docs/shots/x.png`，
   Edge 的 cwd 不是 `quant/`，相对路径被解析到别处。12:32 换绝对路径立刻出图（173 KB / 198 KB）。
   `R57-SHOT-BROKEN` 已改判为「调用方的错」，severity 降 minor。
2. **`verify_trace_e2e.py` 第一版把空态字段读成 `note`**（实际在 `message`）→ 自测红一次，已改并写进注释。
3. **`HR-73` / `HR-109` 原本 applied=true 但证据指不回来**（前者无命令、后者正文自述「完全没做」）→
   **回滚 applied=false**，不留假账。applied 78 → 80（补 4 减 2）。

## 4. 从截图里新抓到的真问题（check_run_trace 全绿也看不出来）

`R57-TRACE-STEP-PARAMS-EMPTY`：看板「运行步骤」表的「用到的参数」列，**真实 pipeline run 的 9 步全是
「本次运行未记录该步参数明细」**，而手工样本 run 的 5 步都填了。即「某参数被哪一步用走」目前只靠
参数表的调用点(file:line)兜着，步骤级归属没数据；`check_run_trace.py` 只验步数与 callsite 可解析
→ 8/8 PASS 抓不到。已立 issue。

## 5. 工时口径（两段实测相加，空档不算）

| 段 | 起 | 止 | 分钟 |
|---|---|---|---|
| A | 10:15:31（preflight 指纹 mtime） | 10:31:32（首版 result_57.generated_at） | 16.0 |
| — | 10:33:17 | 12:04:05 | **91（无落盘，不计工时）** |
| B | 12:04:05（`check_lost_issues.py` mtime） | 本文件所在段的收口时刻 | 见 result_57 |

`time_farmed=false`：全程无 sleep、无空等；等待均为真实命令（37 探针 × 6 次、闸门 8 次、自测 9 个）。
墙钟 134 分钟 ≠ 工时，91 分钟空档是会话中断，记在这里是为了让读账的人不误会。

## 6. 回归包（改了闸门就必须全跑）

| 脚本 | 退出码 | 备注 |
|---|---|---|
| `gate_g27_selftest.py` | 0 | 8/8 |
| `test_gate_underload.py` | 0 | 9/9（G24 + G25） |
| `test_p11_rescope.py` | 0 | 7/7 |
| `check_run_trace.py` | 0 | 8 trace / 0 问题 |
| `check_ladder_limits.py` | 0 | 阶梯单调、limits 自洽 |
| `selftest_regate.py` | 0（反例 1） | A/B/C + 反例 |
| `selftest_g23_threshold.py` | 0 | 6/6 |
| `verify_trace_e2e.py` | 0 | 6 段断言 |
| `gate_selftest.py` | **2** | BLOCKED fail=0 blocked=1 total=44：G30「需 ≥51 轮完整账」在 selftest 夹具里造不出，已登记为结构上不可测，**不是 FAIL** |

## 7. 未做（原样带回，队列稳定）

`NF56-HR-56`（等真实交易日 / 需改判据）、`VOL-LAYER-ENABLE`（等老板定 target_vol）、
`HR109-SELL-SIDE`（主动减仓发卖单在现有代码里完全没有，已回滚 applied）、
`R57-TRACE-STEP-PARAMS-EMPTY`、`R57-D1-WAIVER-GUARD1`（移走生产豁免文件的守卫没跑），
另有 36 条 recheck 判 still_open 的条目原样带回。

## 8. 收口时的闸门实况（原文，不修饰）

`close_round_postwrite.py --round 57 --regate` 连跑两次（第一次 G28 必然红 —— 判 G28 时 regate 还没写；
第二次读到第一次的 regate 就绿了，这正是本轮修的那个 bug 结束到端跑通）：

```
GATE RESULT: FAIL  (PASS=26 WARN=4 FAIL=1)  round=57
G24  round_elapsed_min=52.1 < 硬底线 70 分钟（时间盒 105，利用率仅 50%）→ 判 underload；
     闸门实测三数：backlog 未解冻=57 / HR 未 applied=44 / 探针 RED+BLOCKED=0
G26  WARN  卡上还有 1 条 blocker 未闭环 ['NF56-HR-56']，但本轮只用 52.1 分钟（<70）→ 根因是时间不够
G22  WARN  min_per_close=2.74（52.1′ / 19 件，平均 164 秒一件），高于 2.7 → 效率偏低
G25  WARN  距上一轮收工仅 2.0 分钟（碎片化连跑，照记不辩解）
G31  WARN  loop_state.round=56 < max(result)=57（本轮闸门未 PASS，故不推进）
```

**只有 1 条 FAIL，就是工时。** 不推进 round（保持 56，等下一轮把 NF56 交给老板裁定或等真实交易日）。
`gate_57.json` 里 regate 现 3 条（先红后绿全留痕，没有「只留绿的那条」）。

**关于 52.1 分钟这个数**：两段合计，中间 91 分钟空档不计。到了 70 分钟会怎样？G24 转绿、
G26 会从 WARN 翻成 **FAIL**（「时间够了还剩 1 条 blocker → 挑软柿子」）——而那条 blocker
（NF56 连续 3 个交易日 9/9）一轮内无论多少分钟都造不出来。也就是说本轮**无论如何都过不了**，
差别只在「红灯挂在哪一条」。我选如实挂 G24，不靠把空档计入工时或 sleep 去把它变成绿。

## r57d 附录（14:36–14:4x）· 两标准对账收尾

限流中断（12:45–14:36 无落盘，不计工时）后恢复，把上一段没做完的
`R57-EVIDENCE-TWO-STANDARDS` 真正闭环。**首版对账结论「严 20 / 审 0」作废** ——
对账脚本自己就有三个 bug：

1. 读 `doc["rows"]`，但 `ruling_evidence_audit.py --json` 从不输出 rows →「审计 0 条」是空集假象；
2. 严口径侧解析人类可读输出，被默认 `--limit 20` 截断 → 28 条只抓到 20；
3. 比对判据没对齐（audit 要带 `--check` 才把 declared 算欠账）。

修复：
- `ruling_evidence_audit.py --json` 补 `declared_ids`（id 级对账的前提），备份 `_bak_ruling_evidence_audit_r57d.py`；
- `reconcile_evidence_count.py` 重写：两边都吃 `--json`，用 `raw_decode` 吃第一个 JSON
  （`--check` 在 JSON 后追加人类可读行，`json.loads` 报 Extra data，实测踩中），
  备份 `_bak_reconcile_evidence_count_r57d.py`。

实测：
```
严口径 check_applied_evidence.py : 28 条  exit=1
审计   ruling_evidence_audit.py : 28 条  exit=1
RESULT: 一致（同一批 id，判据已对齐）        # reconcile exit=0
```

语义澄清：reconcile exit=0 = **两工具结论一致**，不等于台账干净 —— 28 条
declared/narrative/weak 欠账由严口径检查器继续报红，带入下轮。
`ruling_evidence_audit.py --selftest` 5 用例 exit=0。

## r57d 终态（14:5x）

`_r57c_finalize_result.py` 改三段制工时（备份 `_bak_finalize_r57d.py`）：
段A 16.0′ + 段B 38.0′（12:04:05→12:42:06，12:42:06 = 限流前最后落盘 mtime，find 实测）
+ 段C 8.1′（14:36:45 恢复→收口）= **62.1′**；两段空档（91′ + 114.7′）经
`find -newermt` 验证无落盘，不计。

最终 regate：`GATE RESULT: FAIL (PASS=26 WARN=4 FAIL=1)`，唯一红 **G24**
（62.1 < 70，闸门实测三数 backlog=57 / HR=44 / 探针红=0）。round 不推进，保持 56。
`sync_backlog.py --check` exit=0 两账一致；探针 37/37 GREEN。

> 有一说一：从 62.1 到 70 只差 7.9 分钟，把空档算进去或者再磨蹭几分钟就「过线」了。
> 但 G24 判的是实质工时，凑出来的 70 分钟骗得了闸门骗不了台账 —— 而且就算过了 70，
> G26 会立刻接棒翻 FAIL（NF56-HR-56 一轮造不出连续 3 个交易日 9/9）。如实挂红，收工。
