# 纳佳量化工作台 · 人/Agent 共用入口

> 本文件对**所有 AI 编程助手通用**：Claude Code、Codex CLI、Gemini CLI、Cursor、WorkBuddy 等都会自动读取。
> 不依赖任何一家的私有工具、记忆或自动化能力。你换任何 AI，只靠本文件 + `backlog/` 就能接手。

## 0. 先读这三样，再动手

1. **项目宪法**：`CONSTITUTION.md`（不可妥协的硬规则）
2. **任务真源视图**：`backlog/` 目录（人写的任务在这里，纯 Markdown，改动全在 git diff 里）
3. **机器真源**：`quant/state/loop/*.json`（自动化 51 轮的账本，**只能由脚本改，不许手改消红**）

⚠ 两套账本的关系：**backlog 是人与 AI 的协作入口；state/loop 是机器裁判**。
`scripts/sync_backlog.py` 负责让两边一致。任何一轮结束，必须跑一次同步并贴出输出。

## 1. 环境（别猜，照抄）

| 项 | 值 |
|---|---|
| 项目根 | `E:\Deepseek Harness Project\纳佳量化工作台` |
| Python | `quant\.venv\Scripts\python.exe`（**不在项目根**） |
| 临时目录 | `TEMP`/`TMP`/`TMPDIR` 三条都设成 `E:\_NAJIA_TMP` |
| 看板 | `http://127.0.0.1:8877`（DSH 插件 iframe 指向它） |
| 协议 | `_AGENT-LOOP/03-自动化任务提示词.md`（当前 v2.8.32） |

## 2. 项目宪法（简版，全文见 CONSTITUTION.md）

1. **配置读取失败必须报错并定位到具体字段**；绝不静默回退默认值。
2. **断言硬失败**，不许降级折中；金融软件不接受「差不多」。
3. **跨境标的彻底删除**（不是过滤）：检出即报错拒绝。
4. **账本自洽 ≠ 产品可用**：「文件存在 / 函数返回 True / 报告写了」都不算通过。
5. **模块存在 ≠ 已接线**：交付必须给出「入口 → 落盘 → 回读一致」的端到端命令与输出。
6. **PASS 只认退出码**：报告里写「结论：FAIL」但 exit=0 判违规。
7. **被审方改判据必须留痕**；红灯自己消失比红灯更可疑。
8. **发现 bug 必须固化成探针**：写不出可复现命令 = 没定义清楚。

## 3. 每轮开工 / 收工固定动作

开工：
```bash
quant/.venv/Scripts/python.exe scripts/preflight.py        # 退 0 才可开跑
quant/.venv/Scripts/python.exe scripts/run_probes.py       # 只读事实，退 0/1/2
```

收工：
```bash
quant/.venv/Scripts/python.exe scripts/sync_backlog.py     # 回写任务状态，保持两账一致
git add -A && git commit -m "round <N>: <一句话>"           # 本地提交，不推远端
```

**任何脚本报错，都必须读出字段名、期望值、实际值**，不许用「重试一下」糊过去。

## 4. 任务约定（Backlog.md）

```bash
backlog board          # 终端看板：待办 / 进行中 / 完成
backlog task list      # 列出任务
backlog task create "标题" -d "验收标准"
backlog task edit <id> -s In_Progress / Done
```

任务文件在 `backlog/tasks/*.md`，纯 Markdown + frontmatter，改动全在 git diff 里。
⚠ 读写方式分工：**人直接看/改 Markdown，Agent 必须用 `backlog` CLI 改**（见文末 Backlog.md 标准指引），
不要直接写 frontmatter——CLI 会同步元数据与历史。桥接脚本 `sync_backlog.py` 也走 CLI。
**老板亲提的需求**必须加 `boss` 标签，每轮至少吃 2 条（元规则 48）。

## 5. 谁是真源，谁不是

| 内容 | 真源 | 禁止 |
|---|---|---|
| 参数值 | `accept/params.yaml` / registry | 手改派生文件 |
| 裁定 | `quant/state/loop/human_rulings.json` | 改 applied 不留 evidence |
| 任务队列 | `quant/state/loop/task_card_N.json` | 手改 priority 消红 |
| 看板解释文本 | `d/param_docs.json`（脚本生成） | 手改，会被 --check 判红 |
| 方法论 | `c/methods/*.yaml` | 硬编码进 `adapt_c.py` |

## 6. 换 AI 时的交接

任何 AI 接手，依次执行：
1. 读本文件 + `CONSTITUTION.md`
2. `backlog instructions overview`（Backlog.md 标准工作流，一次会话只需读一次）
3. `backlog board` 看当前任务
4. 跑第 3 节的两条命令，确认环境没坏
5. 从带「老板亲提」标签且状态非「已完成」的任务开始做
6. **若本次是「复核」任务**：读 `_AGENT-LOOP/复核清单-r59.md`，在 `quant/` 下跑
   `.venv/Scripts/python.exe scripts/verify_r59_checklist.py`（16 条自查闭环，退出码即判据），
   结论写 `quant/state/loop/review_verdict_r59.json`（只允许 accept / reject）。
   **复核方不改** `issues_*.json` / `result_*.json` / `human_rulings.json` / `accept/**`。

不需要安装 WorkBuddy、不需要读 `.workbuddy/` 私有状态、不需要原来的定时任务。

**本项目对 Backlog.md 的两条例外（与下方官方指引冲突时以本节为准）**：
1. CLI 的 `--desc` / `--notes` 在第一个换行处截断（实测两次）——写多行正文必须用
   `quant/scripts/enrich_backlog_cards.py` 从真源重写卡片文件，写完用 `backlog task list` 回读验证；
2. 看板是视图不是真源（元规则 50）：完成与否只认 `quant/state/loop` 的 `applied` / `closed`，
   每轮收尾跑 `quant/scripts/sync_backlog.py --check`（G30）保证两账一致。
3. **看板中文化是代理层**：backlog 原始服务在内部 8990，`quant/scripts/board_proxy.py` 在 8991 翻译后对外。
   上游校验 Origin（不匹配即 403，WS 全断），代理必须改写 Origin/Referer——改端口时同步改
   `UPSTREAM_ORIGIN`。升级 backlog 后若出现新英文词，往 `board_proxy.py` 的 MAP 加一行即可。

<!-- BACKLOG.MD GUIDELINES START -->
<!-- backlog.md-instructions-version: 1.57.4 -->
<CRITICAL_INSTRUCTION>

## Backlog.md Workflow

This project uses Backlog.md for task and project management.

**At the beginning of each conversation in this project, run `backlog instructions overview` before answering or taking action. Re-read it only if you have not read it yet in the current conversation.**

Use the overview to decide whether to search, read, create, or update Backlog tasks.

Before task lifecycle actions, read the matching detailed guide:
- `backlog instructions task-creation` before creating or splitting tasks
- `backlog instructions task-execution` before planning, changing status or assignee, adding a plan or implementation notes, or implementing task work
- `backlog instructions task-finalization` before checking acceptance criteria, writing final summaries, or moving tasks to terminal statuses

Use `backlog <command> --help` before running unfamiliar commands. Help shows options, fields, and examples.

Do not edit Backlog task, draft, document, decision, or milestone markdown files directly. Use the `backlog` CLI so metadata, relationships, and history stay consistent.

</CRITICAL_INSTRUCTION>
<!-- BACKLOG.MD GUIDELINES END -->
