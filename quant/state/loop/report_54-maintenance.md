# 第 54 轮维护报告 · 检查上一轮产物并修根因

> 时间：2026-12-03 17:06–17:45 · 性质：第 53 轮收口后的维护（非新开一轮）
> 触发：人工要求「检查上一轮工作，修其 bug，处理未处理问题」

## 首段：事实

| 项 | 实测 | 命令 / 来源 |
|---|---|---|
| 探针 | **25 条全绿，exit=0** | `python scripts/run_probes.py --round 54` |
| 账本四项 | **PASS，exit=0** | `python scripts/check_round_ledgers.py --round 53` |
| 裁定销账违规 | **75 → 25**（C1 假红 25 清零；C4 25 条全核销） | `python scripts/audit_human_rulings.py --check` |
| 首屏 p50 | **0.138 s**（第 53 轮修完时 0.182 s） | 5 次 `curl /api/overview` |
| 看板 | build `20261203-162827`，`stale=false`，freshness ok | `/api/meta/health` |

## 一、最重要的发现：账本被并发覆盖，我的 4 条 issue 被静默抹掉

`issues_53.json` / `result_53.json` 的 mtime 是 16:48 / 16:50，而我在 16:33 写完的版本里
有 38 条 issue；现在只有 37 条，且 **FRONTIER-CACHE-PERF、PKG-DUP-DECLARE（已闭环）、
CHECK-LEDGERS-NOEV、HR43-STATUS-GAP（open）四条全部查无此条**。另一实例（提交 `f5665ab`）
整份重写了这三个账本。

**P04 为什么没红**：它只校验「四本账彼此一致」。两边一起被重写时，它比对的两份数据
都是新写的那份，自然一致。**一致性 ≠ 没丢东西**。

这正是老板 HR-84 验收第 ④ 条「同轮不得出现两个进程写 `human_rulings.json` 或
`loop_state.json`」——该条从 12-01 起一直 `applied=false`，事故等于又发生了一次。

### 修法（不只补数据，补机制）

- `scripts/ledger_io.py`：Windows `msvcrt` / POSIX `fcntl` 跨进程锁 + `tmp + os.replace`
  原子写 + 每次写追加 journal（id 快照）。锁等待超时抛 `LedgerBusy`，**不降级成无锁写**。
- `scripts/probes/p25_ledger_lost_update.py`：比对「journal 里曾出现的 id」与「当前账本」，
  缺失且未登记接管即 RED；无 journal 判 BLOCKED（缺基线不许当绿）。
- 4 条控制组实测：正常追加 GREEN / 整份替换丢条 RED / 已登记接管 GREEN / 无 journal BLOCKED。
- 4 条被抹 issue 已按 evidence 原文恢复。

**局限（不粉饰）**：锁只约束愿意拿锁的写入方。另一实例若直接 `write_text` 仍拦不住，
P25 只能事后抓。彻底解决要 HR-84 的分片归属清单 + 单点归并，那是另一批工作量。

## 二、更正上一轮的一个错误结论

上一轮我把 `CHECK-LEDGERS` 判为「假闭环」，理由是 `scripts/check_ledgers.py` 不存在。
**是我查错了文件名**——实际是 `check_round_ledgers.py`，文件一直在，且四项全过：

```
[OK] 写入顺序：evidence 早于 result（89s）
[OK] must_carry == issues.open（3 条）
[OK] consecutive_open 覆盖全部 must_carry
[OK] recheck.closed == result.closed（34 条）
[PASS] 账本四项一致   exit=0
```

真实缺口只有「当时没把输出写进 evidence」，已补。这条更正写进了 `CHECK-LEDGERS-NOEV`
的 note，没有悄悄把 issue 删掉。

## 三、审计为什么永远红：C1 判据对「没执行过的裁定」要执行人

75 条违规里，**C1×25 与 C4×25 是同一批 25 条 `applied=false` 裁定**。C1 要求
`applied_by` 非空——等于逼人给没执行过的裁定编一个执行人。改法：C1 只约束
`applied=true`。修完 75 → 50。

25 条从未核销的裁定逐条三态判定（每条带命令与退出码）：

| 判定 | 条数 | 例子 |
|---|---|---|
| done | 6 | HR-69 参数文档 69/69、HR-72 13 个动作、HR-82 eq 10/6、HR-119/120/121 三个接口 200 |
| partial | 15 | HR-103 档位有效但缺 7×4 对照；HR-95 close_cap 本轮才补回；HR-84 无 shard |
| not_done | 4 | HR-75 无 10 日台账、HR-76 无 ME-、HR-84 无分片、HR-117 待老板选 A/B/C |

判不准的一律 `not_done`，不写 `done` 凑数。

## 四、顺手修的真回归

`build_task_card.py` 的 draft 少了 `close_cap`（draft_45 有、draft_53 变 `None`）。
已补字段 + 首行打印。实测 draft_54：`close_cap=12 / expected_deferred=75 / count=87`。

## 五、没修完、如实挂着的

| issue | 内容 | 为什么没这轮修 |
|---|---|---|
| `HR43-C3-NOEVID` (open) | 22 条 applied=true 抽不出可跑证据 | 降级会连带 22 条 status 判定，是另一批工作量；先立条禁止增长 |
| `LEDGER-C2-INVERSION` (open) | 3 条 `updated_at` 早于 `applied_at`（applied_at 同为 12-01 08:10:27，批量回填痕迹） | 改 updated_at 就是伪造「最近维护过」，要先查清回填来源 |
| `HR-84` (not_done) | 分片归属 + 单点归并 | 机制级改造，非维护窗口能收 |

## 六、复现命令

```bash
python scripts/probes/p25_ledger_lost_update.py --selftest     # 4 条控制组，exit=0
python scripts/run_probes.py --round 54                        # 25 条全绿，exit=0
python scripts/check_round_ledgers.py --round 53               # 四项一致，exit=0
python scripts/audit_human_rulings.py --check                  # 25 条真欠账，exit=1（如实）
python scripts/build_task_card.py --round 54 --write           # close_cap 回归已修
```
