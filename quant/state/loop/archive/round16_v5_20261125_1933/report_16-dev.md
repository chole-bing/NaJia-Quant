# 第 16 轮 · 开发方人话日报（第 5 趟，2026-11-25 19:14–19:19）

> 时间盒：19:14 起、19:33 前返回。实际 19:19 收尾。
> 前 4 趟的 result / evidence / report / ruling 已另存 `state/loop/archive/round16_v5_20261125_191736/`。

## 一句话结论

两条闭环：**首屏线上四卡终于各说各的**（重启 8877 + health 自曝 build_id），**三条红线断言进了验收主表**（分母 38→41，A 组 11/11 全绿）。
作业模型（R1-15 / R16-05）与逐日补跑（R15-02）本轮**一行没动**——不是忘了，是成本装不下，如实记 0%。

## 做了什么

### 1. R16-17 · 线上四卡仍逐字同一句（P1，已闭环）

**根因**：代码 17:42 就修好了，但正在服务的 8877 进程是 15:58 起的——真实用户拿到的是旧代码的输出。
这正是「文件已改 ≠ 已生效」，拿 mtime 当证据会直接骗过自己。

**改了两件事**：

1. `ui/api/adapt_overview.py` 的 `/api/meta/health` 新增自述字段：
   `build_id`（进程 import 时算的指纹）、`build_id_now`（此刻磁盘算的）、`build_stale`（两者是否不等）、`build_files`、`build_latest_mtime`、`process_start`、`pid`。
   以后任何人只要看一眼 `build_stale=false`，就知道「在跑的进程就是当前代码」。
2. 重启 8877：旧进程 pid 15012（15:58:24 启动）→ 新进程 pid 2232（19:15:23 启动）。

**验收从运行中的进程取信号**（不是看文件 mtime）：

```
$ curl 127.0.0.1:8877/api/overview
snapshot_id = None            # 不再是 empty-20261125
distinct_subs = 4/4
card0 今日盈亏（sim） | 缺 e/e.db 中 2026-11-25 的成交记录（d/out/scores_20261125.parquet 也不存在）｜下一步：python b/daily.py
card1 涨跌家数       | 缺 d/out/breadth_daily.parquet 的 20261125 这一行｜下一步：python d/f/backfill_tdx.py
card2 F 因子覆盖     | 缺 d/out/f_daily.parquet 的 20261125 这一行｜下一步：python -m d.f.compute
card3 告警条数       | 缺 state/pipeline/2026-11-25.json（九步没跑过，无告警可算）｜下一步：python d/pipeline.py

$ curl 127.0.0.1:8877/api/meta/health
build_id = 20261125-191443-050865d8
build_id_now = 20261125-191443-050865d8
build_stale = False
pid = 2232   process_start = 2026-11-25T19:15:23
```

**一个必须说清的插曲**：原进程用的是系统解释器 `E:\python\3.12.10\python.exe`，本趟实测它现在 import `ui.server` 会因缺 pandas 直接退出（`ModuleNotFoundError: No module named 'pandas'`）。
也就是说，旧进程能跑是**靠它父进程注入了额外的 site-packages**，换个人重启就起不来——这是个隐藏地雷。
本趟改用 `.venv\Scripts\python.exe` 启动（`accept/check.py` 的 chk_ui 本来就用它）。这不是绕开问题，是把「靠父进程环境」的隐患一起去掉了。

### 2. R15-04 · 三条红线断言进主表（DR16-05=A，已闭环）

在 `accept/check.py` 的 A 组末尾新增 `chk_A9_A11()`，三条断言各带「坏实现上必红」的反证：

| 编号 | 断言 | 坏输入反证 |
|---|---|---|
| A9 | DSR 双口径：在线 `_g5(带 trial_sharpes)` 与离线 `g5_recompute` 逐值一致（\|Δ\|≤1e-12） | 把方差项退化成 0 → 与在线值差 0.597325，断言立刻红 |
| A10 | 升级零校验：缺门草稿调 `_promote_official` 必抛 `ContractGap` | `scripts/t2_r103_promote_gate.py` 造缺门草稿 + 断言源码顺序（校验早于写 rank） |
| A11 | PBO 排序口径：块内统计量必须是夏普 | `engine/gates_selftest.py` 用同一矩阵的 legacy(nanmean) 口径做反证 |

全量实跑（不是算术凑数）：

```
$ .venv/Scripts/python.exe accept/check.py --all
A: 11 条 → PASS 11 / WARN 0 / FAIL 0
B: 8 条  → PASS 5 / WARN 3
C: 5 条  → PASS 3 / WARN 1 / FAIL 1
D: 6 条 / E: 6 条 / F: 5 条 → 全 PASS
合计 41 条 → PASS 36 / WARN 4 / FAIL 1 / BLOCKED 0     # 38 → 41
```

**唯一的 FAIL 是既有的 C1**（未登记读取 9 条，首条 09:23，`etf_daily_test.parquet` / `d/test_guard.py`）。本趟没碰它，也没掩盖。

未删一条断言、未改任何阈值、文件头仍不写死条数。

## 没做什么，为什么

| 条目 | 状态 | 卡在哪 |
|---|---|---|
| R1-15 / R16-05 作业模型（DR16-03） | partial 0% | 原估 2–3h，时间盒 19 分钟。按裁定「装不下就如实不启」，`state/jobs` 未建、`/api/job` 仍 0 命中。不写半成品骨架冒充接线。 |
| R15-02 逐日补跑（DR16-04） | partial 0% | 原估半天。`runs.csv` 与 `d/out` 一行没动。 |
| R16-06 dsh 运行时 | deferred | 标 `escalate=L3` 且已进问题单 Q09，按 §2.1 不碰。 |
| R15-13 两份验收产物不同步 | partial 0% + pending_ruling | 这是真岔路口（以谁为准重生成），按铁律 12 不自裁，已出 **DR16-06**（A 一次性重生成 / B 改 check.py 同事务写 / C 弃 md）。 |
| P3 找一条 L1 | 未取到 | task_card 里剩下的 minor 项（R15-13、R15-06）`ask` 都非空，按协议属 L2，不能自选；唯一 `ask` 为空的 R16-07 要改闸门 `accept/_loop_gate.py`，明令禁止。所以本趟没有第三条 L1 可闭。 |

## 我替你做的决定（全部来自裁定，不是我自选）

| 裁定 | 你裁的 | 我怎么执行 |
|---|---|---|
| DR16-05（R15-04） | **A**：直接进主表、分母随实跑变 41、文件头不写死数字 | 新增 A9/A10/A11；`--all` 实跑 41 条；文件头一字未改 |
| DR16-03（R1-15） | **A**：先接 a/run 一条打通 | **未启动**（时间盒装不下），executed 保持 false |
| DR16-04（R15-02） | **A**：先改写入方再逐日补跑 | **未启动**（半天量级），executed 保持 false |
| R16-17 选项 A（驱动预批） | 立即重启 + health 暴露 build_id | 已执行，`build_stale=false` |

`ruling_16.json` 回写：DR16-05 → `executed=true` `executed_at=2026-11-25T19:17:45+08:00`；DR16-03/04 仍为 false。

## 磁盘与工作树

- 本趟未向 C 盘写任何临时文件（只在 `E:\_NAJIA_TMP` 与 `quant\logs\loop\` 写）。
- C 盘可用空间本趟**未测**（脚本转义报错后未重跑），不编数字。
- `compileall`：`accept/ + ui/api/ + ui/server.py` 全部通过（19:17:36），工作树可编译。
- 工作根不是 git 仓库，无 `git diff --stat`；改动文件只有两个：`ui/api/adapt_overview.py`、`accept/check.py`。

## 下一轮建议顺序

1. DR16-03（R1-15 + R16-05 同批）：先做 `POST /api/job/a-run` 一条纵向样板（job_id / 落盘 / 409 单飞 / 900s 超时），再复制。
2. DR16-04（R15-02）：先改 `e/run_daily.py` 产物目录为 `d/out/<trade_date>/`，再逐日补跑。
3. DR16-06 等裁后做 R15-13。

## 第 6 趟补记（19:20–19:21）：执行 DR16-06=A（R15-13 验收产物同步）

裁定到手后按 A 执行：只重渲染 md，`check.py` 一行未改（前后 sha 均为 `6c7e3155…`），`_last_check.json` 也未改。

做了什么：先把 `accept/last_report.md` 备份成 `last_report.md.bak_192039`，再用现有入口 `accept/report.py --no-run --in accept/_last_check.json` 重生成，md 的 mtime 从 09:32 变成 **19:20:39**。

三条自证里两条成立、一条不成立，如实说：

- **mtime**：md 19:20:39，json 16:32:45，同为 11-25；md 头「结果生成于 2026-11-25T16:32:45」就是它渲染的那份 json，批次能对上。
- **条目数**：md 表格 8 条 = json `summary` 合计 8 = json `results` 长度 8，一致。
- **头部 sha**：**不相等**。md 头部写 `6c7e3155…`（当前 `check.py`），json 记的是 `9315aa31…`。原因是渲染入口按 P-Z §八 的既有语义，头部固定写「当前检查器」的指纹，json 的指纹只出现在紧随其后的 🔴 告警段。根子还是那句：json 停在 16:32 的 38 条，而 `check.py` 已在 19:16 因 DR16-05 变成 41 条（A9–A11）。

所以 **R15-13 记 `partial`（70%）**，不记 closed——按「不许把 FAIL 写成 WARN」的规矩，这条不一致不能靠手写 md 抹平，也不该改 `report.py` 去迎合判据。要真闭合，下一轮只有两条路：先重跑 `check.py --all` 让 json 与当前 `check.py` 同 sha 再渲染；或按裁定 note 里那句补 **B（md 与 json 同事务写）**。A 只是把今天的口径对齐了一次，病根没拔。

`ruling_16.json` 里 `DR16-06` 的 `executed` 已置 `true`（`executed_at=2026-11-25T19:21:08+08:00`），只动这一条；`DR16-03`、`DR16-04` 仍是 `false`，顶层的 `executed` 也保持 `false`（这两条没做完，顶层不该绿）。
