# 第 4 轮 · 暂停报告（未推进轮次 · 结构死锁）

```
┏━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
┃ 需要人处理 · 第 4 轮（未推进）
┃ 一句话：自动检查脚本把「上一轮已修好的老问题」判成「本轮被偷偷丢掉」，轮次编号被卡死在第 4 轮；
┃         再跑一轮只会把上一轮的证据和 5 条已定未做的改法全部覆盖掉，所以我主动停了。
┃ 需要你做：在问题单 Q04 里选 A 或 B（改 3 行判据 / 或规定审核方别把老问题写回清单）
┃ 我已停下：status=paused，stop_reason=agent_failed
┗━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
```

> 协议版本：**v2.7.4**（`_AGENT-LOOP/03-自动化任务提示词.md` 第 3 行读出）
> 本轮编号 `NN=4`（`loop_state.round` 仍为 4，闸门未放行，不许推进）
> 轮类型：慢轮（`4 % 3 == 1`）。但**本轮未跑审核/开发/复核任何一趟**，原因见下。

---

## 一、本轮实际做了什么

| 步骤 | 做了没 | 说明 |
|---|---|---|
| 第 0 步 读状态 | ✅ | `round=4`、`status=continue`、`last_full_check_round=4` |
| 第 1 步 环境体检 | ✅ | C 盘 **23.69 GB**（≥5GB 全速档）；kh 数据根 **True**；kh.exe **True** |
| 第 1 步 上锁 `status=running` | ❌ 有意不写 | 见第三节：本轮决定不进入执行，写锁会让心跳假装在干活 |
| 第 2 步 定轮次 | ✅ | `NN=4`，慢轮（`4%3==1`） |
| 第 3/5/6 步 唤子 Agent | ❌ **停在这里** | 跑下去会覆盖上一轮全部产物，见第三节 |
| 第 7 步 第 −1 件事 闸门 | ✅ | `--round 4` → **exit=1**，红项与上一轮逐字相同 |
| 第 0.5 步 停下 | ✅ | 写 `loop_state`（paused / agent_failed / paused_since）+ 本报告 + 醒目块 |

**时间线（这是决定停下的第一个理由）**：上一轮收工 `skip_log` 记 `ok @ 2026-11-24T20:51:24`；本次触发在 **20:54:36**，**间隔 3 分 12 秒**。上一轮刚跑满 31 分钟、刚写完「G02 需人裁」的结论，3 分钟后原地再跑一轮，不可能产出任何新信息。

---

## 二、红项（第 7 步闸门，原样输出）

```
[FAIL] G02 issues 全部 id 必须落在 closed/partial/deferred/rejected 里
        共 22 条题目，只有 19 条有处理记录；静默丢弃 3 条：['R1-11', 'R1-12', 'R2-01']
[WARN] G09 裁定已出 → executed 必须为 true
        有可执行裁定但 executed=false（可能断在 5.5→5.6 之间，或留给下一轮补执行）
GATE RESULT: FAIL  (PASS=8 WARN=1 FAIL=1)  round=4   EXITCODE=1
```

其余 8 项全 PASS：`G01`(27 个 id 全单条) / `G03`(无幽灵 id) / `G04`(deferred 2 条均非 L2) / `G05`(5 条 choose 全合法) / `G06` / `G07`(356+0=356) / `G08`(19 条全覆盖) / `G10`(22 条 escalate 齐全)。

> 按第 7 步判据表：**exit=1 → `round` 保持原值不推进、`last_round_verdict=REJECT`**。已照办：`round` 仍为 4，`last_round_verdict` 保留 `REJECT`，未伪造本轮新 verdict。

---

## 三、为什么停在子 Agent 之前，而不是「先跑一轮看看」

### 3.1 G02 这条红是假警报，但假警报也会咬人

复跑实测三条的归属（`status\loop\issues_4.json`）：

| id | `issues_4` 里的 status | escalate | severity | 是否在 `recheck_4` |
|---|---|---|---|---|
| `R1-11` | **closed_by_dev** | L1 | major | 不在（它是「已修好」，不在该复核对列） |
| `R1-12` | **closed_by_dev** | L1 | major | 同上 |
| `R2-01` | **closed_by_dev** | L1 | major | 同上 |

闸门 G02 的 `handled` 集合 = `result_4` 的 `closed ∪ partial ∪ deferred ∪ rejected = 19 条`。这三条**上一轮就修好了、本轮开发方无需再动**，所以不会出现在 `result_4` 的任何一类里 → 结构上必然判红。

**但它不是「真丢弃」**：它们是 `closed_by_dev`，不是 `open`。把它们补记进 `round4_silent_dropped` 就能让闸门变 WARN（脚本里有这个口子），但那个字段的语义是「驱动按 `still_open` 补记」——把已修好的写成「还没修」，是拿假数据换绿灯。**没做。**

### 3.2 真正的伤害：`round` 不涨 ⇒ 下一轮还是 NN=4 ⇒ 覆盖

`round` 只在第 7 步推进；闸门 exit=1 ⇒ 不推进 ⇒ 下次运行 `NN = round = 4`，产物同名：

| 会被覆盖的文件 | 里面是什么 | 丢了会怎样 |
|---|---|---|
| `ruling_4.json` | **5 条已裁定未执行**（DR4-01…05，choose=A，`executed=false`） | 5 次决断的 `evidence_checked` 与理由全没；`executed` 永远回写不成 `true` |
| `issues_4.json` | 22 条题、blocker 6 / major 16，含 `queue_item` | 台账断代，`consecutive_open` 失去对照 |
| `recheck_4.json` | 19 条 verdict（closed 0 / still_open 19） | `consecutive_open` 本轮 +1 的依据消失 |
| `result_4` / `evidence_4` | 开发方 8 条实测证据 | 上一轮称「闭环 R1-16/R1-13」的记录没了，无法追 |
| `report_4-audit/dev.md`、`report_4.md` | 三份报告 | 本轮日报里的「我替你做的决断」全成孤儿 |

**额外风险**：`NN-1 = 3`，第 5.0 步会去读 `ruling_3.json`（`executed=false`）→ 再次补执行 `DR3-01` / `DR3-02`。`DR3-02` 上一轮已「记 partial 30%、未动 `check.py`」，再补一次就是同一处改两遍。

> 结论：这不是「一轮没干好」，是**每跑一次就把上一轮成果覆盖一次的循环**。红线 9 的「宁可少做一条，不许超时留脏树」在这里放大成「宁可整轮不跑，不许覆盖已裁成果」。

### 3.3 为什么不由我自己把 G02 改掉

- 红线「不要自己改代码」；且 `00` 把「改检查逻辑」列为需要 signoff 留痕的五类之一。
- 更根本：G02 是**判开发方有没有偷偷丢问题的尺子**。让被尺子量的人（或调度它的人）去改尺子，就是 v2.7 花一整版修掉的「选手兼裁判」。这条必须由人拍。

---

## 四、修法（二选一，问题单 Q04 同款）

### A（建议）· 给 `closed_by_dev` 一个合法归宿

`quant\accept\_loop_gate.py`，G02 段（现第 137–139 行附近）：

```python
# 现状
handled = set(closed) | set(partial) | set(deferred) | set(rejected)
gap = [i for i in issue_ids if i not in handled]
```

```python
# 建议：issues 快照里状态本就是 closed_by_dev 的条目，视为已有归宿
closed_by_dev = {i for i in issue_ids if issue_status.get(i) == "closed_by_dev"}
handled = set(closed) | set(partial) | set(deferred) | set(rejected) | closed_by_dev
gap = [i for i in issue_ids if i not in handled]
```

需要同步补一个 `issue_status` 映射（照 `issue_esc` 的写法即可，脚本里已有同款）。**判据不变、只是把「已修好的留档」划进合法归宿**，与 `00 §十五-7`「分类校验必列全合法归宿」同一条病根。

### B · 规定审核方不许把已闭环的历史条目写回 `issues_<NN>.json`

不改脚本，改 `01-审核Agent提示词.md`：`issues_<NN>.json` 只装 `open` / `doing`。省事，但把正确性押在「每轮都记得」，而这次的教训正是「靠记性会漏」。

---

## 五、恢复方式（改完任选其一）

```powershell
# 1) 改完判据后放行，下一轮从 round=4 继续（推荐：先手动跑一轮看闸门是否 exit=0）
#    编辑 E:\Deepseek Harness Project\纳佳量化工作台\quant\state\loop\loop_state.json：
#    "status": "paused" -> "continue"，"stop_reason": "agent_failed" -> null，"paused_since" -> null
# 2) 或先确认闸门已绿再放行：
cd "E:\Deepseek Harness Project\纳佳量化工作台\quant"
.venv\Scripts\python.exe accept\_loop_gate.py --round 4
```

改 `status` 后**下一个整点**自动续跑；`round` 会从 4 继续（上一轮产物因此保住，`ruling_4` 的 5 条裁定由第 5.0 步补执行）。

> ⚠️ 放行前请顺手确认：`DR3-01`（日更 automation）仍未建 —— 它被 `blocked_on_env`（当前会话带角色设定，建了会写入错误 `expertId`）。按第 5.7 步，这必须在**无专家会话**里由人或驱动创建。

---

## 六、本轮未做的事（免责清单）

- 未唤审核子 Agent、未唤开发子 Agent、未跑复核轮 → **没有 `issues_4` / `result_4` / `recheck_4` / `ruling_4` 的任何改写**（全部保持 20:30–20:48 原样）。
- 未写 `round4_silent_dropped`（不做洗绿）。
- 未改任何代码、未改 `_check_baseline.sha256`、未动 `frozen.json`（仍不存在，不是缺件）。
- `skip_log.csv` 记 `reason=agent_failed`（异常类，如实记「想干活没干成」）。
- 唯一新增的写入：`loop_state` 的 `pause_note` 字段（与既有 `round3_note` / `round4_note` 同款自由备注）+ 本报告。

---

## 七、给老板的一句话

系统没坏，是**尺子量错了**：它把「上轮已修好的老问题」当成「这轮被偷偷丢了」，于是轮次永远涨不动、每小时重跑一遍。**改 3 行判据就通了**；在你点头之前我停着不烧，也不会自己去改那把尺子。
