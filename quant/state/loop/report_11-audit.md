# 第 11 轮 · 一句话结论

快轮白名单 5 项全跑完：上轮 3 条 closed 我逐条重跑都成立（仓内），但「清干净」只到仓门为止——仓外还有一份会被重建脚本写回来的旧数字；另外 4 条过程/账本缺陷（证据先于事实、G8 漏 2 个 trial 且两条 rho 同值、断言器没接线、验收报告自报不可采信）都实测坐实。**总判定：REJECT**（未闭环 blocker 1 条 R1-07，open 新缺陷 5 条）。

> 本轮类型：**fast**。白名单外（G5 在线/离线双口径、promote 门、PBO 块均值、S₀ 上游、看板）未展开，写进 `task_card_11` 的慢轮待办，不在本报告下结论。

---

## 我这轮查了什么（覆盖矩阵摘要）

共 **24 项**，逐项落在 `issues_11.json.coverage`（每条都有 `item/verdict/result`）。其中本轮**首次**查的 6 项：仓内数字唯一性终态、last_report 与 `_last_check` 同步、检查器人工基线 vs 当前 sha、evidence 落盘时序、G8 覆盖面/同值、validate_issues 接线与枚举、重建脚本上游（7 项，合并计 6 组）；**加深** 1 项：三条 deferred 现状抽查（发现原 issue 的两个文件路径已不存在）。

| 结果 | 条数 | 关键项 |
|---|---|---|
| pass | 12 | 磁盘 30.55GB、kh 根/kh.exe 在位、SH3280/SZ3686/BJ0、KH_DATA_ROOT 三级空、临时目录 E:\_NAJIA_TMP、⚠ 打印正常、自检 368/368、指纹未变、主流程日志无 `data\_test`、last_report 同步、契约快照抽验一致 |
| fail | 11 | R1-07 越界 693 行 / 锁无逐文件哈希、R3-04 reports=0、检查器基线不一致、evidence 时序、G8 覆盖与同值、validate_issues 未接线、重建脚本上游旧数字、三条 deferred 现状（见下） |
| skip | 1 | 本轮无 signoff_11 |

**自检数据是本轮实测**：`python -m _selftest_all` → EXIT=0，末行「合计 368/368」，23 组，失败组 0。

---

## 修好/发现的问题（按离钱远近排序）

1. **R11-02（T2，major）G8 相关性门仍有洞**：`trials=106`、`G8 行=104`，`T-fc5a711dc2a7` / `T-3675528b395a` 两个 trial 完全没被 G8 看过；另有两条 ACTIVE 行 `value=0.7373576524116219` 到小数点后 16 位完全相同，reason 却一个写 `ts_rank(close,20)`、一个写 `ts_delta(close,5)`。数值层面无法排除「同一数组自比对」。
2. **R1-07（T3，blocker，deferred→Q08）测试集隔离未动**：bars.csv 仍 1225 行、693 行晚于 2023-12-31；`_LOCK.json` 仍 255 字节开关位，无逐文件 path/sha256。本轮按要求未碰 `data/_test/`。
3. **R11-05（T1，major）验收体系自我否定**：`_check_baseline.sha256=e2d02bf…`（11-17），当前 `check.py=db3a92d5…`（11-20）；于是每份 `last_report.md` 都写「本次结果不可采信」，而 `baseline.json` 把 db3a92d5 当现行指纹。同一件事两个真相源。
4. **R11-04（T1，major，本轮展开的主缺陷）重建即回退**：`交付包/_工具-重建脚本.py:3` 的 `src` 在仓外 `E:\workbuddy—project\…\05-提示词`，该目录仍有 5 行「360 项/22 组」。仓内现在 0 命中只是「快照干净」，跑一次脚本就回退。
5. **R11-01（T1，major）证据先于事实**：`evidence_10.json` 05:03:01 落盘并写 `out_after=0`，被改的 18 份 md 05:03:46 才写入，05:03:22 实测仍 21 处。
6. **R11-03（T1，minor）断言器是装饰**：`scripts/validate_issues.py` 全仓引用只有它自己（refs=1）；枚举多 `closed/rejected_by_dev`、缺 `doing`；还把 `deferred+L3` 判错，与 G04「deferred 只装 L3」相反。
7. **三条 deferred 现状要更正路径**：R1-08 原 `quant/a/factor_pool.py`、R1-10 原 `quant/b/backtest.py` **本轮实测不存在**。现行跨境口径在 `engine/pool.py:75` vs `d/gate/__init__.py:587-589`（两套仍在）；`jaccard` 全仓 0 命中，换手率在 `engine/backtest.py:86-123` 自述「单边、唯一对外口径」；R1-18 `c/build.py:377` 仍 `kh_result_dir=None`。三条继续按 Q06 留档，不出新方案。

---

## 我替你做的决定（L2 级，你随时可以推翻）

- **R1-13 判 `closed_by_dev`（仅仓内）**：合并正则本轮独立重跑 Count=0，baseline.json 368/23 唯一出处。但明确不等于源头已修——源头问题另立 R11-04。
- **R6-01 判 `closed_by_dev`**：G8 假绿（passed=true 且 value=0.0）实测 0；恒真门已消除。遗留覆盖不全另立 R11-02。
- **R10-01 判 `closed_by_dev`**：issues_10 三条 deferred 均带 Q06，round10 G14=PASS。断言器本身的问题另立 R11-03。
- **R1-07 / R3-04 记 `deferred` + `issue_ref`（Q08/Q03），`escalate` 保留 L3**：这两条命中「不可逆」与「必须人做」，与 frozen.json 的 `not_counted` 语义一致。注意：新断言器会因 `deferred+L3` 报错——这是断言器规则与 G04 冲突，已并入 R11-03，不是这两条写错。
- **R1-08 / R1-10 / R1-18 继续 `deferred` + `escalate=L2` + `issue_ref="Q06"`**，未重新出方案。
- 本轮**没有**修改 `quant/` 下任何业务文件、契约、阈值、断言或检查逻辑；只写了 `state/loop/` 四件产物并归档了旧 baseline。

---

## 现在的真实状态

- 环境：磁盘 30.55GB 全速档；kh 根与 kh.exe 在位；SH=3280 / SZ=3686 / BJ=0（BJ 已登记豁免）；KH_DATA_ROOT 三级为空；临时目录在 E 盘。
- 自检：**368/368 通过，23 组，0 失败**；`check.py` 与 `_selftest_all.py` 哈希与第 10 轮逐字相同 → 分母没变、没人删断言。
- 账本：G8 从「102 条恒真」变成「102 条 RETIRED + 2 条真实 rho」，假绿 0——但覆盖少 2 个 trial。
- 测试集：越界 693 行仍在，锁仍无逐文件哈希；主流程日志 0 处 `data\_test`（只有审核方自己的沙箱日志 1 份）。
- 文档：仓内自检数字 0 命中；仓外上游 5 行旧数字，重建脚本随时可写回。
- 验收报告：`last_report.md` 与 `_last_check.json` 同步（11-25 02:25:14），但报告开头自报「检查器完整性告警，本次结果不可采信」。

---

## 需要你拍板的事

1. **R1-07 / Q08**：测试集物理移出，还是原地保留 + 读取层硬拦并留痕？（不可逆的那条需要你签字）
2. **R3-04 / Q03**：手动看一份 kh 成交明细，确认买卖日期与通达信看图一致——这一步机器替代不了。
3. **Q06 三条口径**（跨境过滤以哪边为准 / 换手单边还是双边 / 包内路径基准）仍等你定。
4. **R11-05**：11-20 对 `check.py` 的改动算不算数？算 → 更新人工基线；不算 → 回滚并同步 baseline.json。
5. **R11-04**：重建脚本是改指向仓内、保留双写，还是直接删？

（每条的具体选项见 `issues_11.json` 对应 `ask`；我没有替你选。）

---

## 诚实边界（必须写进报告）

我**无法**独立验证 khQuant 本身算得对不对。我能验的只是「策略信号与公式信号是否一致」，而两边都是本项目的代码——如果 kh 的复权处理与本地 bars 不同源，这种「一致」可能建立在同一个错误上。这一步只能靠人手动核对一份 kh 成交明细（买卖日期与通达信看图逐笔对一次），已作为 **R3-04 / Q03（L3）** 留在问题单，我没有假装验过。

另外两条我不越界：`quant/data/_test/` 我只读了 `_LOCK.json` 与目录清单，没有读任何行情本体、没有做任何计算；`03-决策记录与矛盾消解` 与协议 §十二～§二十五 我都没有读，所以「某条缺陷该不该现在修」不在我的判断范围内——我只负责把它归到正确的 T 项下。

---

## 技术明细（可折叠）

<details>
<summary>复现命令与实测输出（节选）</summary>

```
# 自检
cd quant; .\.venv\Scripts\python.exe -m _selftest_all
→ EXIT=0；合计 368/368；23 组；失败组 0

# 指纹
Get-FileHash accept\check.py,_selftest_all.py -Algorithm SHA256
→ DB3A92D530FE / 33FE5DBF9BEB（与第 10 轮逐字相同）

# R1-07
python -c "import csv;d=[r['date'] for r in csv.DictReader(open('b/_ledger/bars.csv',encoding='utf-8-sig'))];print(len(d),sum(1 for x in d if x>'2023-12-31'),max(d))"
→ 1225 693 2026-11-13
_LOCK.json → 255 bytes, keys={locked,max_unlock,unlock_count,history}, history 仅 init(2026-11-16)

# G8
select status,passed,value,count(*) from verdicts where gate_id='G8' group by 1,2,3
→ [('ACTIVE',True,0.7373576524116219,2),('RETIRED',None,None,102)]
g8_rows=104  trials_total=106  trials_no_g8=[T-fc5a711dc2a7, T-3675528b395a]

# 仓内数字
Get-ChildItem _AGENT-LOOP,交付包,quant\accept -Recurse -Include *.md,*.py | ? {$_.FullName -notmatch '\\(state\\loop|archive|_bak)\\'} | Select-String '360\s*项|368\s*项|22\s*组|23\s*组' | Measure-Object
→ Count=0

# 仓外上游
Get-ChildItem 'E:\workbuddy—project\…\05-提示词' -Recurse -Include *.md | Select-String '360\s*项|22\s*组'
→ hit_lines=5（P0:332/:384, P-B:471, P-C:15/:52）

# 检查器基线
_check_baseline.sha256 → e2d02bf120610cf6…
Get-FileHash accept\check.py → db3a92d530feeb6c…（mtime 2026-11-20 16:08:57）
last_report.md:6-9 → 「≠ 人工基线 … 本次结果不可采信」

# 证据时序
evidence_10.json mtime=2026-11-25 05:03:01
交付包\W0-主控\01-P0-公共宪法.md mtime=05:03:46
（recheck_10: 05:03:22 同正则实测 21 处）

# 断言器
全仓 grep 'validate_issues' → refs=1（仅自述）
ALLOWED_STATUS = {open, closed_by_dev, deferred, closed, rejected_by_dev}（缺 doing）
:32-33 把 deferred+L3 判错；G04 名称=「deferred 只装 L3」
```

</details>

---

## 本轮为什么只有这 5 条新发现（下一次查什么）

- 已查到底的：仓内文档数字（0 命中，抗不动了）、G8 假绿（0 条）、三条 closed 的判据（逐条重跑）。
- 下一轮值得查：**G5 在线与离线双口径逐值比对**（T2）、**promote 门在缺字段时是否真抛**（T2）、**PBO 块均值与 Sharpe 排序是否一致**（T2）、**S₀ 是否仍是 proxy**（T4）、**看板参数血缘能否点出决策出处**（T5）。这些都在慢轮白名单外，本轮标 `deferred`，不在本轮下结论。
