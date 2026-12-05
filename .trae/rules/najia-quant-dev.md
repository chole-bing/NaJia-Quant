# 纳佳量化工作台 · TRAE 开发规范（项目规则）

> 本文件是 TRAE IDE 在本仓库内的开发约束。与 `_AGENT-LOOP/03-自动化任务提示词.md`（自动化 Agent 规范）、`CONSTITUTION.md`（宪法）并行生效；冲突时以宪法为准。

## 环境边界（最高优先级）

- **本仓库是唯一真源（DEV）**。你在这里改代码，改完必须 commit。
- **使用环境（RUNTIME）= DSH 副本 + offline-board**，禁止直接编辑：
  - `~/.dsh/local-plugins/njquant-board/**`
  - `~/.dsh/profiles/web-desktop/node_modules/@local/njquant-board/**`
  - `%LOCALAPPDATA%/Deepseek Harness EAC/**`
  - `offline-board/`（由其 `tools/build.py` 生成）
- 到达 RUNTIME 的唯一通道：`quant/.venv/Scripts/python.exe scripts/deploy_board.py --deploy`（要求 git 干净）。
- 部署前体检：`scripts/deploy_board.py --check`（exit 0 = 全同步）。

## 环境硬事实（改代码前先知道）

- Python 解释器：`quant/.venv/Scripts/python.exe`（**不在项目根**）。
- 临时目录三变量：`TEMP`/`TMP`/`TMPDIR` = `E:\_NAJIA_TMP`。
- 读 JSON 用 `encoding='utf-8-sig'`（PowerShell 写的文件带 BOM）。
- `.bat`/`.cmd` 文件必须是 **GBK 编码 + CRLF 换行**（.gitattributes 已锁 CRLF；编码由生成脚本 `E:\_NAJIA_TMP\_stage_fix_launcher.py` 管理，别手编 bat）。
- 看板本地服务：`127.0.0.1:8877`（DEV 直连源码 `quant/ui`）；离线版双击 `offline-board/纳佳看板-单文件版.html`。
- 时间戳必须现取（`date "+%Y-%m-%dT%H:%M:%S%z"`），禁止手写推算。

## 金融软件纪律（老板明令，不容降级）

1. **禁止静默兜底**：配置读取失败必须报错并定位到具体字段（哪个文件、哪个键、期望值 vs 实际值），禁止回退默认值继续跑。
2. **断言硬失败**：任何断言失败必须报错卡住，禁止分级容错、降级折中。
3. **跨境标的**：彻底删除（不是过滤）；筛选后必须「检出即报错拒绝」。
4. **PASS 只认退出码**：「文件存在 / 函数返回 True / 报告写了」都不算通过；验收 = 命令 + 实际 exit code。
5. **账本自洽 ≠ 产品可用**：改完必须以运行中的进程/真实 API 返回为证据。

## Git 纪律

- 分支：`master` = 已部署基线（打 tag）；`dev` = TRAE 日常开发。功能完成、`--check` 全绿后才允许合回 master 并 deploy。
- 提交信息格式：`类型(范围): 摘要`，类型 ∈ fix/feat/docs/chore/ledger/board。
- 每个 RUNTIME 字节必须可溯源到 git sha（deploy manifest 记账）。
- 禁止 `git add -A` 后无脑提交——先 `git status` 逐项确认，`_bak/`、临时产物不入库。

## 复用工具（重复性工作别手搓）

| 脚本 | 用途 |
|---|---|
| `quant/scripts/deploy_board.py` | DEV→RUNTIME 部署/体检 |
| `quant/scripts/preflight.py` | 开机自检（第 −1 步） |
| `quant/scripts/run_probes.py` | 探针总入口（0绿/1红/2无法判定） |
| `quant/accept/_loop_gate.py` | 结构闸门 G01–G31 |
| `offline-board/tools/build.py` | 离线单文件版构建 |
| `quant/scripts/port_check.py` | 端口探活 |
