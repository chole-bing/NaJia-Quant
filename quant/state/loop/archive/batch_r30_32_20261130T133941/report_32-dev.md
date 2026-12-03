# 第 32 轮 · 第二趟开发报告（dev32b）

时间：2026-11-30 13:44（+08）
输入：state/loop/ruling_32.json（9 条，fallback_used 全 false）

## 一句话结论
**客户看板已可用**：/api/meta/health 冷启动首请求 78ms、稳态 11~28ms（阈值 1200ms），
dsh 从 `foreign:true / foreign-timeout` 变成 `foreign:false / reason:ok`，CLOSE_WAIT=0。
其余 8 条按裁定执行：6 条口径类闭环、1 条诚实未达标（R30-01）、1 条被门拦住（R32-02）、
1 条半成品（R32-04 的「非 JSON」实为服务未监听，已自愈；hard 18 血缘未补）。

## 1. R32-01 · 看板探活超时（closed）
- 改动：`ui/server.py` 给 `adapters_status` 加 60s TTL 缓存（`ADAPTERS_TTL_S=60.0`）+ 过期后台线程刷新
  （`adapters-refresh`）+ 启动预热；原主体改名 `_adapters_status_uncached`。
- 关键一手：**预热挪到 `build_server`（bind 端口）之前**。原来 bind 在前、预热在后，
  端口已开但 `serve_forever` 未跑，此时探活会被 backlog 接住却不回包 → 冷启动照样超时。
- 冷启动实测（20ms 粒度轮询端口，一开就立刻打）：`port_open_after=2.344s`，
  `req1=0.0780s / 0.0310 / 0.0310 / 0.0000 / 0.0160`，全 200。
- 稳态：`0.028232 / 0.020337 / 0.019706 / 0.011015 / 0.011705`
- dsh：`{"running":true,"listening":true,"foreign":false,"service":"纳佳量化工作台 · UI","reason":"ok"}`
- `netstat | grep :8877 | grep CLOSE_WAIT | wc -l` → `0`
- 新监听 pid 37640，命令行 `.venv\Scripts\python.exe -m ui.server --port 8877 --quiet`
  （`E:\python\3.12.10\python.exe` 起会 `ModuleNotFoundError: pandas`）。
- 残留核查：3580 / 21460 / 38652 均已不存在（CIM 查 python.exe 无此 PID），未误杀。
- 未动：`adapt_overview.adapt_meta_health` 的 stale-while-revalidate 一行没改。

## 2. R32-02 · 出包自证（blocked）
- 双 sha 负例 / 控制组（`b.batch._gate_dual_sha`）：
  - `NEG_missing_sha_b -> ContractGap: 缺 gates.Q11.sha_b（双 sha 自证缺失），不许升 official`
  - `CTRL_both_present -> PASS {'sha_a': 'aa..', 'sha_b': 'aa..', 'equal': True}`
- 原有门自测 `scripts/t2_r103_promote_gate.py`：`OK: 0 条断言未通过`，CLI 退出码 3。
- **blocker**：12 个 `c/packages/*` 逐个跑 `b.check_pkg.check_pkg`，全部 `('FAIL', 7)`。
  promote 前置门 verdict!=PASS 一律 ContractGap → 本轮没有任何包能真升 official。
  如实记录，不伪造 sha、不改判据。

## 3. R30-01 · 九步全终态（closed，结论是「未达标」）
口径写死：9 步全部 `status==ok` 才算达标；skipped/running/failed 都不算。
11-27 实测：`数据源连通性 ok / 资金流落盘 skipped / 事件候选采集 skipped / 事件层 E_score ok /
市场广度 ok / F 因子 ok / 配置闸门 ok / 九步传导链 ok / 验收 D 组 ok`
→ **9 步 / 7 ok / 2 skipped，未达标**（连续达标天数 = 0）。
下一个可能达标日：**2026-12-01**（11-30 无 pipeline 文件，当日 trades=0、scores 缺 20261130），
需 `资金流落盘`、`事件候选采集` 两步从 skipped 变 ok。

## 4. R32-04 · 血缘（partial）
- 先查「返回非 JSON」：两端点现在是 **HTTP 200 + 合法 JSON**，`od` 首字节 `7b 0a 20 20`（无 BOM）。
- 根因：13:29 时 8877 进程已死（38652 不存在、端口无监听），curl 拿空体 →
  `json.load` 报 `Expecting value: line 1 column 1 (char 0)`。**不是编码问题，是服务没在跑**，
  随 R32-01 重启自愈。
- hard 18 条血缘未补（当前 items 只有 path/label/tier/source/value），留待下一轮。

## 5. R31-21..25（五条 closed）
统一 `snapshot_with_ts + resnapshot_keep_ruling + grep_key_lines + keep_state_change_aware + caliber_fields_only`：
每条证据补 `snapshot_ts=2026-11-30T13:44:00+08:00`，tail -3 改关键行 grep，
删掉 pid/process_start 类字段，只留口径字段。

## 遗留
1. R32-02：需要先把某个包 11 项校验做到 PASS，才谈 official。
2. R32-04：hard 18 条血缘字段设计+回填。
3. R30-01：等 12-01 的真实九步产物。
