# 第 57 轮 · 复核报告

> 复核对象：`result_57.closed` 的 8 条。原则：不看代码读起来对不对，只看**命令跑出来的退出码**。

## 1. 逐条复核

| issue | 判定 | 复核方式（可复跑） | 实测 |
|---|---|---|---|
| R57-THEME-HEAD-HARDCODED | closed | `check_theme_contrast.py --all` | exit=0，5 套主题 / 75 对比对 / 不达标 **0**（修前 14 项不达标） |
| R57-CONTRAST-CHECKER-BLIND | closed | `--selftest` + 真文件反例 | 控制组 **9/9**；反例把 paper `--head` 改回 `#0E1210` → `--theme paper` exit=1，打印 1.35 / 2.91；还原后回 exit=0 |
| R57-THEME-SHOT-STALE | closed | `_r57_shot_themes.py` + mtime 对比 | 5 张全部 10:25 落盘；`overview.html` = 12-03 17:42；paper.png 肉眼确认卡头浅灰 |
| R57-THEME-SWATCH-NO-PREVIEW | closed | 真浏览器点击 + 截图 | 点 ④paper / ③tool 均生效；五色可辨；命中区 24px |
| R57-LOOP-STATE-DRIFT | closed | `align_loop_round.py --check` | exit=0，`loop_state.round=56 == max(result)=56`；G31 判 PASS |
| R57-PROBE-ID-COLLISION | closed | `run_probes.py --only p32` | GREEN，端口 62142，0.80s；控制组 6/6 |
| R57-CONTRAST-UNWIRED | closed | `run_probes.py --only p33` | GREEN；控制组 9 全过 |
| R56-NEW-SCRIPTS-UNWIRED | closed | `run_probes.py --only p34` | GREEN；kh_plan 24/24、漂移 0；limits `[PASS]` |

## 2. 复核里发现的两个"差点蒙混过去"

1. **反例不能只用夹具**。控制组⑥已经能模拟"浅色主题把 `--head` 设成深色"，
   但它验的是 `judge()` 的算术，不是真文件链路。所以额外做了一次**真文件反例**：
   用 sed 改 `tokens.css` 里的真实值 → 跑 `--theme paper` → 必须 exit=1 → 还原。
   这一步才证明「改真源会被抓到」，而不只是「函数算得对」。
2. **P32 差点带着 BROKEN 上线**。单独跑是 GREEN，接进 run_probes 却判 BROKEN ——
   因为它输出纯文本而 run_probes 只认 JSON。**"我跑通了" 与 "体系认它" 是两件事**，
   这正是元规则 47 要防的。

## 3. 未复核（明确不假装做过）

- `HR-123` 的 r56 假红复核：需重跑 56 轮闸门对照，会覆盖已提交的 `gate_56.json`，
  本轮不动历史账，留到下轮。
- 裁定欠账 11 条：本轮未触碰，欠账数与 r56 收口时一致（`ruling_evidence_audit --check` exit=1）。


## 4. L1–L7 覆盖矩阵（G16）

| 层 | 本轮查了什么 | 结论 | 证据 |
|---|---|---|---|
| L1 数据源与采集 | 未新增改动 | 无变化（P28/P31 仍绿） | `p28` / `p31` |
| L2 因子与流水线 | 未动 f 步；P11 红仍在 | f_dry_run 语义待老板定 | `p11` |
| L3 闸门与传导链 | 未动 chain | 无变化（复用 12-03 产物） | `state/pipeline/2026-12-03.json` |
| L4 账本与裁定 | 两账 54 vs 56 不一致 | 已对齐 + G31 守护 | `align_loop_round --check` exit=0 |
| L5 探针体系 | 新增 P32/P33/P34 | 34 条：3 红 / 31 绿 | `probe_report_57.json` |
| L6 调度与运维 | 启动器能否真拉起 | P32 GREEN 0.80s | `p32_board_launcher.py` |
| L7 看板与客户可见面 | 浅色主题可读性 / 皮肤按钮 / 截图时效 | 14 项不达标清零；按钮五色；截图重拍 | `check_theme_contrast --all`、`docs/theme_shots/` |
