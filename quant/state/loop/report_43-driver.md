# 第 43 轮驱动报告（v2.8.21）

## 首段五行实测
card_total=81（草稿 78 + 编排方插入 3：FIX-P12-MUSTCARRY / FIX-P13-BOM-REG / FUNC-08-VERIFY）
from_backlog=1 / from_packages=48 / distinct_pkg_sha=12 / functional_closures=22（closed 22，G21 重复组=0）

## 自检与探针
- preflight：exit=0（C1–C5 OK，C6 WARN TEMP 不阻塞），指纹无漂移无洗白。
- 探针：13 条终态 **2 RED（P06/P11 如实）+ 11 GREEN / 0 BLOCKED**，两连跑稳定 exit=1。P06 属实：本轮窗口 14:38 起、15:30 盘后包未发布；P11 如实保留待 HR-65。两条 RED 已立账 PROBE-P06/P11（G20 PASS）。
- 新增探针 P12（must_carry 接线）/ P13（decision_ref 可回搜，含反例必败）均 GREEN。

## 里程碑（元规则 33/37：命令 + 实际 exit code）
- M-KEEP43 账本自洽：`check.py --all` → 42 条 PASS 41 / WARN 1（C3 bars.csv 泄漏嫌疑，历史已知）/ FAIL 0，exit=0。
- M-KEEP43 看板保持：`verify_board.py --round 43` → exit=0，页面9/9、接口真数据、动作真接线8/8、截图9/9、无硬失败。
- 结构闸门 G01–G21（含 G20）：**PASS 21/0/0 exit=0**（首跑 18/0/3 → 机械修账：G12 补熔断计数、G16 补七层矩阵审核报告、G19 重生成 last_report）。

## 四路产出（22 closed / 73 still_open / 2 unverifiable）
- A：PKG-SHA1/2 步级 8 条（STEP1-4 各带独立命令）+ REG-KEEP43 = 9 closed。
- B：FUNC-05 对拍修复闭环（orig_days/recall 字段级，判定口径零改动，反例 24/24）+ P08/P05/P07 回归 = 4 closed；P11/R30-01 如实 blocked。
- C：FUNC-07/09 + TRACE-PAGE + REG-BOARD43 = 4 closed + FUNC-08 partial（假红根因当轮修复后升 closed）。
- D：MC-LOST11-REGLOST42（失联 10→0，check_lost_issues exit=0）+ HR-43 销账 42 条（3 条真实复跑取证覆盖）+ P04/P10 探针回归 = 4 closed。
- 编排方：SELF-INQ-43 三问（全带命令输出，sufficient）+ SELF-REPAIR-43（两真 bug 修复）+ PREFLIGHT-43。

## 当轮发现并修复的真 bug（元规则 35 固化）
1. **must_carry str 形态静默蒸发**（D43）：check_lost_issues/G17 只认 dict → result.must_carry_next 6 条 MC-* 字符串 id 假绿丢失 → 补 str 分支 + p12。建账前 P12 真实抓到 MC-LOST11-REGLOST42 未兑现。
2. **登记簿 BOM 静默兜底**（C43）：param_decisions.load_registry utf-8 读 BOM 文件抛 ValueError 被吞 → 缺 90 条 HR-* → 10 条 decision_ref 假报「疑似编造」（checker 假红遮真账）→ utf-8-sig + 解码错不再静默 + p13（反例 HR-999999 被 checker 拦下并点名）。

## 诚实改判
- PROBE-TERMINAL-43：closed 但 evidence exit=1 → still_open（本轮新增兜底规则自动命中驱动自己的条）+ G12 熔断计数 1。
- FUNC-08：partial → closed（修复后有据：73/73 exit=0 + P13 反例必败）。
- issues_43 终态同步 22 条 closed_by_dev（同步 10 + 镜像 12，史证=当轮 recheck closed）；P04 自引用震荡按「再生→探针」两连跑收敛。

## 收轮数字（机械）
closed_count=22 / distinct_close_count=22 / round_elapsed_min=12.0 / min_per_close=0.55（<1.5：4 路并行+先落盘初稿连续第 4 轮生效，每条带独立命令，非刷碎活）/ active_minutes=1.1（已知 mtime 口径 bug，仅作反作弊）/ time_farmed=false（无 ≥30s 零落盘等待）。

## HR-43 销账
42 条 applied=false 全销账（hr43_audit_43.json：沿用 r42 基线 39 + 3 条 r43 真实复跑取证覆盖），空判定 0。

## must_carry（下轮必带）
MC-R30-01-POST（15:30 后盘后九步重跑，P06 预期回绿）/ MC-P11-OBS（F 折减观察，HR-65）/ MC-P06-HIST / MC-PKG-POOL（PKG-SHA3..12 池 32 条待排）/ MC-C3-LEAK（bars.csv 泄漏嫌疑排查）。
MC-LOST11-REGLOST42 已真兑现移除（留痕 must_carry_history）。

round 43→44，verdict=PASS。
