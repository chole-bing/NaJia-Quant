# 第 41 轮独立复核报告（auditor-r41）

## ① 复核范围与方法
- 立场：零上下文空降、权威高于开发自报；只读复核，不改任何代码/账目文件。
- 工作根 `E:/Deepseek Harness Project/纳佳量化工作台/quant`，解释器 `.venv/Scripts/python.exe`。
- 输入：`recheck_41.json`（closed 25 / partial 2 / unverifiable 2 / still_open 63）、`issues_41.json`、`result_41.json`、`probe_report_41.json`、四路 `evidence_r41_agent*.json`、`evidence_r41_driver.json`。
- 方法：对每条 closed 独立重跑 evidence 命令（或等价命令），比对 out/exit；对 partial/unverifiable 核 blocked 真伪；全量扫描 closed 证据字段；按 L1–L7 逐层核对触达。
- 纪律：未读取 `_AGENT-LOOP/` 下任何文件；MC-HR64-PENDING 证据首段涉及该目录，改用等价命令验证。

## ② 抽查明细
共独立重跑 11 条（6 条重点 closed + 4 条补充 + partial/unverifiable）。重点 6 条如下：

**1. PKG-SHA8-2（closed）**
- 命令：`python -c "from c.verify_pkg_iface_r37 import resolve,step2; r,n,o=resolve(8); ok=step2(r,n,o); sys.exit(0 if ok else 1)"`
- 实跑：`STEP2 PASS 契约4件齐；RenderResult 字段齐；落盘 r37_pkg_8` / `STEP2_RESULT=True` / `EXIT=0`
- 一致：是（out/exit 与自报一致）→ **verdict: 属实**

**2. NF64-HR-64（closed）**
- 命令：`python accept/check.py --groups D`（完整跑，非 head 截断）
- 实跑：`D: 6 条 → PASS 6 / FAIL 0`；D1=`12 源可证间隔合规（0 违规）`；真实 `EXIT=0`
- 一致：结论一致（D1 PASS、exit=0）；自报 out 写「含豁免」而原文为「0 违规」，措辞差异不改变事实 → **verdict: 属实**

**3. NF77-HR-77（closed）**
- 命令：`curl -s http://127.0.0.1:8877/ | grep ...`
- 实跑：命中 `已开发 <b>2</b> 套` / `用途 = 测试脚手架 test_scaffold` / `可交付生产 <b>0</b> 套`；`/c` 页同框命中
- 一致：是 → **verdict: 属实**

**4. PROBE-P04（自报 partial）**
- 命令：`python scripts/probes/p04_ledger_reconcile.py`
- 自报：`基线 RED…closed 19 vs 20；exit=1`，note 称「下一判据暴露 issues_40 里 19 条仍 open，白名单外故不硬改」
- 实跑：`"verdict":"GREEN"`；`closed_count=25/25`；`probe.red 两侧集合相等`；`EXIT=0`
- 交叉：`probe_report_41.json` P04=GREEN、`result_41.json probe.green` 含 P04、`issues_41.json` 中 25 条 closed id 状态全对齐（open/doing=0，缺失=0）；`max(round)=41`
- 一致：**否**——自报 out/exit 与当前重跑矛盾。探针判据读 `issues_<max round>=issues_41`（非 note 所称 issues_40），blocker 在当前账下已不存在 → **verdict: 建议改判 partial→closed（详见③）**

**5. NF76-HR-76（closed）**
- 命令：`ls -la docs/M-E-策略研究-选型对比-2026-12-01.md && wc -l < ...`
- 实跑：`-rw-r--r-- 10067 Dec 1 12:48` / `138` 行 / `EXIT=0`
- 一致：是（≥60 行达标）→ **verdict: 属实**

**6. MC-RESTART-8877（closed，五端点）**
- 命令：`curl /api/theme/list|/api/pref|/api/overview|62309/api/njquant/status` + netstat
- 实跑：四端点均 `HTTP 200 / source:real`；`netstat 8877 LISTENING pid 40240` → **verdict: 属实**

补充重跑（均一致）：REG-KEEP41 STEP1 exit=0；PKG-SHA8-4 STEP4 exit=0（双 sha、两次渲染一致）；NF65-HR-65 p11=`RED/超期240`/exit=1（红灯自证）；PT `check_run_trace` 2 trace 0 问题 exit=0；MC-HR64-PENDING 等价 `preflight C3=v2.8.21 ≥ v2.8.21 OK` exit=0（升版属实）。

**partial/unverifiable 诚实性**
- `FIX-PROBE-P04`（partial）：备份 `recheck_40.json.bak-r41`=90083B、`result_40.json.bak-r41`=5715B 实存，机械修账确实完成；partial 记为「未达 GREEN」在修账动作层面诚实 → 诚实。
- `FIX-PROBE-P06`（unverifiable）：13:04 重跑 `ls d/out/2026-12-01/` = No such file；15:30 盘后包未产生，blocked **真 blocked** → 诚实。

## ③ 改判建议
1. **PROBE-P04：partial → closed**。理由：独立重跑 P04 探针为 GREEN/exit=0；`probe_report_41`、`result_41.probe.green` 均记 P04 GREEN；`issues_41` 中 closed id 状态全对齐。自报 out 系修账前基线快照（记录时点诚实），但作为 r41 最终状态已过时，且与探针实际判据输入（`issues_41`）矛盾，账内不一致。按当前可复现事实应转 closed。
- 其余无改判。

## ④ 七层覆盖矩阵
| L1 | 数据接入 | P05/P07/P08 GREEN、D组12源PASS；P06九步历史RED如实立账，未触达缺陷 0 |
| L2 | 因子与出包 | PKG-SHA8/9/10 步级独立验收 STEP2/3/4 重跑 exit=0，REG-KEEP41 STEP1 exit=0，覆盖充分 |
| L3 | 回测与风险 | b/gate D组6/6 PASS；P11 F折减 RED(超期240)红灯自证、边界180/181明确，如实保留 |
| L4 | 账本对账 | e/P04 探针重跑 GREEN(25/25)，但 recheck 内 PROBE-P04 记 partial/RED → 账内不一致，改判1条 |
| L5 | 看板 | verify_board 9/9页、25/25接口真数据；五端点 source=real、三数同框/红灯条 curl 实证生效 |
| L6 | 参数血缘 | check_run_trace 2 trace 0 问题 exit=0；P02 参数台账不一致0，触达无问题 |
| L7 | 策略研究 | HR-76 M-E 选型对比文档 138行/10067B 落盘（≥60行），材料触达合规 |

## ⑤ 新发现问题
1. **NF64 证据命令管道失真**：evidence cmd 为 `accept/check.py --groups D | head -3`，head 提前关闭管道后 python 收 SIGPIPE，实测该管道 `PIPESTATUS=120`；自报 `exit=0` 实为脚本真实退出码。结论正确但命令原样复跑 exit 不可复现，建议 evidence 去掉 head 或记录 PIPESTATUS。
2. **MC-HR64-PENDING 证据含禁读路径**：其 cmd 首段为 `head -30 _AGENT-LOOP/protocol_changelog.md`（复核纪律禁读），复核方无法原样重跑；已用 `preflight.py` 等价验证 C3=2.8.21 属实。建议证据改用白名单内可重跑命令，提升透明度。

复核结论：PASS（改判 1 条，新发现 2 条）
