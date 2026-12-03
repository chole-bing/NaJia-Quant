# context_brief（≤2KB，2026-11-18 00:35）

- 项目：AI 挖 ETF 轮动因子→可上实盘；10 万本金；khQuant；Win11+Python 3.12(`quant/.venv`，duckdb 2.0.0，系统 3.13 读不了账本)。
- 工作根：`E:\Deepseek Harness Project\纳佳量化工作台`；产品 `quant\`；卡 `交付包\W0–W8`。
- 模块：W1 数据✅ · W2 A 收口(98 trial，骨架 t 2.507<3.5，无 official 包) · W3 B✅ · W4 C✅ · W5 D✅(gate 40/40) · W6 E✅(11/11) · W7 UI✅(7 页+换皮 ink) · W8 审查 22P/12W/4F。
- **T1 完成**：trials 加 `params_locked_at`、`mark_params_locked`、`runner.py:223`→`dsr_denominator`、`b.batch promote-official`、round_06 补录 → gate_report **98/98**。A2/B2/B8 转 PASS；**A6 如实 FAIL**（locked_at 2026-11-18T00:25 晚于首条 trial 2026-11-16 18:05；hypotheses_r6 21:51/mutate 19:48 在 run 中途改过——真边跑边调参，不伪造）。
- **T3 完成**：`d/out/events_20261118.parquet`(20×15)、`flow_20261118.parquet`(305×13)、新快照 `etf_list_qdii_v2_20261118.parquet`(1640×10,is_qdii=74)，原 etf_list sha 未变，manual.csv 0 命中。
- **首屏五块全活（24+25 号 + 复核后处理）**：`overview_today.py` 五填充 + `sys.path` 补根 + 5 处 except 写 reason；`SHELL_VERSION=today-shell/0.3.0`；顶栏/页头改「本地只读 · 干跑」；盈亏副标题「数据截至 MM-DD · 距今 N 天」。API `status=ok`、sim `-250.4`、breadth 1136/4346。11-17 收益待 11-18 早盘日更自动出现。
- 锁定：DSR>0.95、t>3.5、PBO<0.40、t_low 0.26(×100 仅 ui/presenter.py)、单标 20%、起单 2000、三段、20/30、embargo 5、dryrun 置空。
- 高优待办：①首屏接线(overview_today) ②A 新跑 RUN-002 让 A6 自然满足 ③F dry 300 日校准 ④C 包 P0001/0002 漂移 ⑤ths_hsgt sgt 35/262 源缺。
- 调度：M2 仅 official 出包前/上线前/月度；E/UI 不起 agent；dpx 隔离调不了 kh。
