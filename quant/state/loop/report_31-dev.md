# 第 31 轮 · 开发日报（同号第 4 趟 · 2026-11-29 23:29–23:38）

> 第二趟日报备份在 `quant/_bak/r31r4/report_31-dev.pass1.md`。本趟无人值守、未提问：**两条必做的一级缺陷直接修并交控制组，九条需要拍板的岔路口只拆方案不动手**。所有改动先备份到 `quant/_bak/r31r4/`，每条改完立刻把命令与输出写进 `evidence_31.json`（E14–E17），没有攒到最后一次交。

---

## 1. 一句话结论

**看板验收脚本的退出码从 1 变成 0 了**：动作真接线由「7/8 红」变成「8/8 通过」，硬失败清零。原因是检查器自己在最后一行抛了一个没接住的业务异常——不是动作真没接。九条岔路口已拆成 `DR32-01` 到 `DR32-09`，等你裁定，我没替你选。

插件三页账的运行时前置本趟仍显示「未执行」（宿主进程不在），如实标注，**它不改退出码，也不是通过**。

---

## 2. 一级缺陷一：R31-17（看板退出码 1）

**复现（改前）**：`_bak/r31r4/diag_r31_17.py` 逐个调用 13 个动作的预演，发现 12 个正常，`b/package` 抛 `NO_PKG`（当前 0 个包可升级，HTTP 409）；自检函数随后在未接异常的求和处崩溃：

```
PLAN_RAISE b/package code= NO_PKG msg= 当前 0 个包可升级：b/packages 不存在或无 package.json http= 409
SELFTEST_CRASH ActionError code= NO_PKG msg= 当前 0 个包可升级：b/packages 不存在或无 package.json
```

**根因**：业务预期失败被误判成接线失败。检查器前面的循环有异常捕获，末尾统计独占动作数时没有。

**修法（只修检查器，不放宽任何断言）**：登记三类业务前置不可用码（`NO_PKG`/`NO_PACKAGES`/`NO_CFG`），它们表示「命令白名单仍在、只是当前没有可消费的对象」，不计为未接线；独占数改从静态元数据 `_KH_EXCLUSIVE` 取，不再调用会抛异常的预演。六类真红条件原样保留：命令行为空、超时非正、命令里混进 shell 元字符、`return _not_wired(`、缺 `/api/job` 路由、缺 `actions.txt`。

**改后自检**：`SELFTEST True 13/13 动作有命令白名单（跑批独占 kh 3 条；业务前置未满足 ['NO_CFG', 'NO_PACKAGES', 'NO_PKG'] 不算未接线）`。

**控制组（必交，已交）**：子进程内人为把 `a/stop` 的命令置空，再还原：

```
BASE_GREEN True | 13/13 动作有命令白名单（跑批独占 kh 3 条……）
BROKEN_RED False | a/stop: argv 为空
RESTORED_GREEN True | 13/13 动作有命令白名单（跑批独占 kh 3 条……）
```

证明真红判据还在，不是把红洗成绿。控制组只在子进程里替换内存对象，不改文件、不影响 8877 服务。

**验收脚本新退出码**：`verify_board.py --round 31` 由 **exit=1** 变为 **exit=0**；输出为「动作真接线 : 通过（8/8）」「无硬失败：可进入审核方六维评分」「未执行 1 项（运行时前置，宿主缺席，如实标注）」。截图仍是 9/9。

**未改** `ui/api/*`、未改 `ui/server.py`、未动 8877 服务，因此 `need_restart_8877=false`。

---

## 3. 一级缺陷二：R31-09（验收条数写了四处）

**改前**（`grep -rn '41 条' ../_AGENT-LOOP/contracts/`）四处：索引第 22 行、`P-Z` 第 21/30/236 行。索引还自称「条数只写在 P-Z §三」，自己却写了一个数字，自相矛盾。

**改法**：只保留 `P-Z` §三（第 30 行）的数字；其余三处改成「条数、分组以 §三 / 本节 §三 / P-Z §三 为唯一真源」的引用，**引用里不含写死数字**。

**改后**：grep 只剩一行——

```
../_AGENT-LOOP/contracts/05-提示词/P-Z-公共验收.md:30:## 三、六组检查（41 条：A11 + B8 + C5 + D6 + E6 + F5）
```

**控制组**：临时把唯一真源的数字 41 改成 42，grep「41 条」立即变 0 处（证明数字确只在真源一处），三处引用文本原样保留且仍指向 §三（证明真源被改时引用仍生效、不会变成过期数字）；脚本 `finally` 还原，最终 grep 仍是 1 处。

只改 `_AGENT-LOOP` 一份；`因子工厂/05-提示词/` 是契约原件，按规则只读不改。未改任何判据、阈值或断言。

---

## 4. 二级岔路口：九条只拆方案，不动手

全部写进 `state/loop/decision_request_31.json`，编号 `DR32-01` 到 `DR32-09`；每条 2–3 个做法、各有代价/风险/回滚/真跑命令与输出，附开发方倾向。逐字字段严格按协议，未自造字段。

| 编号 | 缺陷 | 一句话岔路口 | 开发方倾向 |
|---|---|---|---|
| DR32-01 | R31-13 | 升级门沿用现有校验，还是新增双 sha 一致性硬门 | 新增硬门，宁可继续红也不放没自证的包过门 |
| DR32-02 | R31-14 | 先建回测包，还是先补扩展消费方；历史换号冲突交不交驱动 | 建包 + 历史冲突交驱动，分两步 |
| DR32-03 | R31-19 | 清历史归档文本，还是裁定唯一队列键 | 裁键不动历史归档 |
| DR32-04 | R31-20 | **2026-11-29 是周日、无当日行情成交，`has_today=False` 是正确空态**：保持空态标注，还是只对最近真实交易日补跑 | 保持周日空态，绝不硬造当日数据 |
| DR32-05 | R31-01 | 沿用旧裁定换当前证据，还是重新出题裁定 | 换证据快照并注明时点，不重开岔路口 |
| DR32-06 | R31-12 | 证据过期一律判违规，还是区分执行后状态变化 | 区分状态变化，但必须带时点说明 |
| DR32-07 | R30-05 | 同屏两个滞后单位，统一自然日还是交易日 | 统一交易日 + 非交易日提示 |
| DR32-08 | R30-01 | 补跑三个交易日，还是等自然形成连续三日 | 补跑并如实标跳过，不冒充成功 |
| DR32-09 | R31-10 | 等老板重启宿主，还是先修心跳探活 | **保持 `not_reached` 等老板重启，不标 `applied`** |

`R31-20` 的问句已把周日事实写死为前提；`R31-10` 的 `keep_not_reached_wait_boss_restart` 方案明确不标通过。这两条都不允许把周末空态或宿主缺席当成缺陷去硬凑绿。

---

## 5. 我替你做的决定

本趟**没有新的裁定要执行**：工作区不存在 `ruling_30.json`，也没有需要我执行的新裁定。上面两条一级缺陷是我按「纯检查器异常 / 文档数字对齐」自行判定的一级改动，理由与回滚都写在 `result_31.json` 的 `decision` 里；九条二级岔路口**没有一条被我自己拍板**，全部等裁定。

---

## 6. 变更文件（路径 + 原因 + 时间）

| 文件 | 原因 | 备份 |
|---|---|---|
| `accept/endpoints_selftest.py` | R31-17 修未捕获异常 | `_bak/r31r4/endpoints_selftest.py.bak` |
| `_AGENT-LOOP/contracts/05-提示词/P-Z-公共验收.md` | R31-09 条数收敛为 §三 唯一真源 | `_bak/r31r4/P-Z.md.bak` |
| `_AGENT-LOOP/contracts/05-提示词/00-索引与投喂顺序.md` | R31-09 索引改引用 | `_bak/r31r4/00-index.md.bak` |
| `state/loop/evidence_31.json` | 追加 E14–E17，原有 E1–E13 未改 | `_bak/r31r4/evidence_31.pre_r4.json` |
| `state/loop/decision_request_31.json` | 9 条 L2 方案 | `_bak/r31r4/decision_request_31.json.bak` |
| `state/loop/result_31.json` | 合并覆盖式更新本趟结果 | `_bak/r31r4/result_31.json.bak` |
| `state/loop/report_31-dev.md` | 本趟日报（覆盖第一趟） | `_bak/r31r4/report_31-dev.pass1.md` |

精确时间戳取文件真实修改时间，记录在 `result_31.json` 的 `change_log` 中，没有未来时间戳。

---

## 7. 收工自检

- 编译检查通过：`compileall accept/endpoints_selftest.py` 输出 `COMPILEALL_OK`。
- 没有删断言、没有降阈值、没有新增吞异常的写法；只收窄了「业务前置不可用」这一类误判，并保留全部真红条件。
- 没碰定时任务、没碰闸门 `accept/_loop_gate.py`、没碰 `issues_31.json`、没写复核单或裁定单。
- 临时文件全部落在 `E:\_NAJIA_TMP`，备份落在 `quant/_bak/r31r4/`，没写 C 盘。
- C 盘可用空间 **39G**（299G 总量、已用 261G），E 盘可用 **96G**；本趟没有撑满 C 盘。
- 时间盒到点前收尾：23:38 完成，未开新条目。

**产物路径**：`state/loop/result_31.json`、`state/loop/evidence_31.json`、`state/loop/decision_request_31.json`、`state/loop/report_31-dev.md`。


---

## 8. 第 5.6 步第二趟：按裁定执行 9 条（2026-11-29T23:48:59+08:00）

本趟只按 `ruling_31.json` 的 `choose` 执行，不再出题、不再拆方案。9 条逐条状态在 `result_31.json.ruling_exec_pass`，证据在 `evidence_31.json` E18–E24。

| 编号 | 裁定 | 执行结果 |
|---|---|---|
| DR32-01 | add_dual_sha_hard_gate | `b.batch` 加双 sha 硬门；控制组完整→放行、删 sha_b→拦、恢复→放行、sha 不等→拦、端到端晋级拦且 rank 仍 draft；真实 c 包 exit=3、仍 0 official、B1 诚实 FAIL |
| DR32-02 | defer_history_key_to_driver | B5 不认领，`g18_mapping.note` 改裁定口径 |
| DR32-03 | rule_single_queue_key | 唯一队列键=B7，五个映射未动；未改闸门与 issues |
| DR32-04 | keep_weekend_empty_state | 纯留痕：周日、当日成交 0，未造产物 |
| DR32-05 | refresh_evidence_keep_ruling | 通用快照规则 + selftest 真跑 45/45 PASS 当前快照 |
| DR32-06 | state_change_aware | 执行后状态变化带时点，不算造假 |
| DR32-07 | unify_trading_day | 首屏改「落后 0 个交易日（今天非交易日，数据日 2026-11-27）」；已用 python 直调函数验证 |
| DR32-08 | wait_natural_consecutive | 纯留痕：pipeline 仅 11-27 完整，11-26/28 小文件 |
| DR32-09 | keep_not_reached_wait_boss_restart | 纯留痕：dsh 3/7，HR-20 未标 applied |

**重启提示**：本趟改了 `ui/api/adapt_overview.py`，`need_restart_8877=true`。开发方未执行任何 `taskkill`，由驱动重启后再复核。

**诚实结果**：DR32-01 的硬门把 12 个缺双 sha 的候选包全部挡在门外，预期 0 个 official、B1 继续 FAIL；这是裁定接受的结果，未伪造任何包字段刷绿。
