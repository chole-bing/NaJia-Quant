# 第 43 轮复核报告（driver-mechanical-merge-r43）

## ① 复核范围与方法
- 立场：编排方机械复核，**权威性低于独立第三方复核**（如实标注，不冒充）；四路 evidence 机械映射 + 编排方实跑交叉验证。
- 工作根 `E:/Deepseek Harness Project/纳佳量化工作台/quant`，解释器 `.venv/Scripts/python.exe`。
- 输入：`recheck_43.json`（22 closed / 73 still_open / 2 unverifiable）、`issues_43.json`（83 条）、`result_43.json`、`probe_report_43.json`（13 条 2 RED / 11 GREEN / 0 BLOCKED）、四路 `evidence_r43_agent*.json`、`evidence_r43_driver.json`、`hr43_audit_43.json`。
- 方法：核对 evidence 命令 exit/out；对重点项目独立重跑；全量扫描 closed 证据字段（G21）；按 L1–L7 逐层核对触达。
- 纪律：未读取 `_AGENT-LOOP/` 下长协议文件；复核证据均白名单内可重跑命令。

## ② 独立重跑核对
| 项 | 命令 | 实跑结果 | 一致 |
|---|---|---|---|
| M-D 看板 | `verify_board.py --round 43` | exit=0，页面9/9、接口真数据、动作真接线8/8、截图9/9，无硬失败 | 是 |
| 失联账 | `check_lost_issues.py` | exit=0，失联 10→0（修复前 exit=1） | 是（D 路真兑现） |
| FUNC-08 假红 | `check_param_decision_basis.py` | 修复前 exit=1 十条假红 → 修复后 PASS 73/73 exit=0 | 是 |
| P13 反例 | `probes/p13_decision_ref_resolves.py` | exit=0 GREEN；反例 HR-999999 → exit=1 点名 anomaly.sources_registry | 是（拦得住真编造） |
| P12 接线 | `probes/p12_must_carry_wiring.py` | issues 建账前 RED 抓到 MC-LOST11-REGLOST42 未兑现 → 建账后 GREEN | 是 |
| 策略供给 | `probes/p03_strategy_diversity.py` | exit=0，distinct sha=12、strategy_type 2种、硬编码0处 | 是 |
| P01 现金 | `probes/p01_account_truth.py` | exit=0 GREEN，61,698.00 对平（69 filled vs 145 suppressed 口径） | 是 |
| P06/P11 红灯 | `probes/p06/p11` | exit=1 RED（九步历史缺失 / F折减超期240） | 是（如实红不洗绿） |

**诚实性核对**
- `PROBE-TERMINAL-43`：驱动记账条 verdict=closed 但 evidence exit=1（探针终态 2 RED）→ 被本轮新增的「closed 但退出码全非 0 → still_open」诚实兜底自动改判 still_open，补熔断计数（G12）。自报与证据矛盾一律降级，不粉饰。
- `FUNC-08`：C 路自报 partial（10 条 decision_ref 假红）→ 根因=param_decisions.load_registry BOM 静默兜底（r43 修复），驱动复跑 exit=0 + P13 反例必败 GREEN → **partial 升 closed 有据**（FIX-P13-BOM-REG）。
- `P11-F-decay-watch-day2` / `R30-01`：如实 unverifiable（15:30 盘后包未发布 / 判据待 HR-65），未凑数。

## ③ 改判汇总
1. `closed 但退出码全非 0 → still_open`：兜底规则本轮新增并首先命中驱动记账条 PROBE-TERMINAL-43（机械、零改判据）。
2. `FUNC-08：partial → closed`（假红根因修复有据：修复前 exit=1 十条假红，修复后 73/73 exit=0 + P13 反例必败）。
3. issues_43 终态同步：recheck closed 22 条 → closed_by_dev（同步 10 条 + 镜像 12 条，史证=当轮 recheck closed；消除 P04 自引用震荡，探针两连跑收敛 2 RED 稳定）。
4. A 路 PKG-SHA1/2-x：stepN() 独立命令提首位（G21 唯一主命令，合规选证据，不改判据）。
- 其余无改判。

## ④ 七层覆盖矩阵
| L1 | 数据接入 | P05/P07/P08 GREEN；P06 九步历史 RED 如实立账（本轮窗口 14:38 起，15:30 盘后包未发布；下轮盘后重跑验证回绿）；P12 must_carry 接线修复 |
| L2 | 因子与出包 | PKG-SHA1/2 步级独立验收 STEP1-4 重跑 exit=0（8 条各带独立命令）；REG-KEEP43 注册表保持（audit_c_pkg_sha exit=0）；终卡 81 条（草稿78+插入3） |
| L3 | 回测与风险 | FUNC-05 对拍修复闭环（orig_days/recall 字段级，判定口径零改动，反例 24/24）；P11 F折减 RED 如实（超期240交易日，HR-65 待老板）；R30-01 如实 unverifiable |
| L4 | 账本对账 | P04 探针两连跑收敛 GREEN；失联 10→0（check_lost_issues exit=0）；HR-43 销账 42 条（3 条 r43 真实复跑取证覆盖）；P12 熔断接线修复 |
| L5 | 看板 | verify_board --round 43 exit=0：页面9/9、接口真数据、动作真接线8/8、截图9/9、无硬失败；TRACE-PAGE 回归 |
| L6 | 参数血缘 | check_param_decision_basis 修复后 73/73 PASS exit=0（BOM 假红根除）；P13 反例必败 GREEN；P02 参数台账 GREEN |
| L7 | 策略研究 | P03：16 包 = 已开发 2 套（ma_cross 10 / breakout 6，用途 test_scaffold），可交付生产 0 套——对外口径如实；M-E 深度研究未启动（不纳入 12-15） |

## ⑤ 新发现问题（当轮固化，元规则 35）
1. **must_carry str 形态被静默忽略**（D43 发现）：check_lost_issues.py 与 G17 只认 dict，result.must_carry_next 的 6 条 MC-* 字符串 id 静默蒸发=假绿 → 修复（两消费者补 str 分支）+ 固化 p12（issues 建账前真实抓到 MC-LOST11-REGLOST42 未兑现）。
2. **param_decisions.load_registry BOM 静默兜底**（C43 发现）：utf-8 读带 BOM 的 human_rulings.json 抛 ValueError 被吞 → 登记簿缺 90 条 HR-* → 10 条 decision_ref 假报「疑似编造」（checker 假红遮真账）→ 修复（utf-8-sig + 解码错不再静默）+ 固化 p13（含反例必败）。
3. min_per_close=0.55<1.5：4 路并行 + 先落盘初稿策略连续第 4 轮生效，12 分钟墙钟完成 22 条真闭环（每条带独立命令，G21 重复组=0），非刷碎活。time_farmed=false。

复核结论：PASS（改判 3 类 + 诚实兜底 1 条；新发现 2 条已当轮修复并固化探针）
