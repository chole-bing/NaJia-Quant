# 第 2 轮 · 复核结论（recheck）

> 本轮只读 `evidence_2.json`，未读 `result_2.json`。所有判定均来自我自己的重跑。
> 产出：`quant/state/loop/recheck_2.json`（19 条，evidence 均为数组）

## 一句话结论

开发方本轮只闭环了 1 条（`R1-02` C 渲染器自检缩表），我逐条重跑确认它**真的修好了**；其余 16 条上一轮未闭环的条目，本轮实测**一条都没动**；`ruling_2.json` 的裁定过程**合规**，但裁定未被执行。

## 判定计数

| closed | still_open | unverifiable | rejected_by_dev |
|---|---|---|---|
| 2 | 17 | 0 | 0 |

## 逐条

| id | queue | verdict | evidence 条数 | 一句话 |
|---|---|---|---|---|
| R1-01 | T0 | closed | 6 | 单一来源 True True、在用代码旧根 0 命中、全量 356/356 |
| R1-02 | T1 | closed | 5 | 塞必失败 build 后 26 行（PASS4/FAIL1/SKIP21）不再抛 KeyError |
| R1-03 | T2 | still_open | 4 | promote 仍 0 门校验；只写 package_rank，C 侧只读 rank |
| R1-04 | T2 | still_open | 3 | runner.py 里 trial_sharpes 出现 0 次，G5 仍拿不到候选夏普 |
| R1-05 | T2 | still_open | 3 | gates.py:156 仍是块内平均收益，不是夏普 |
| R1-06 | T2 | still_open | 4 | 三包 end_time 仍 20241231，验收仍 1 条 FAIL |
| R1-07 | T3 | still_open | 4 | bars 到 2026-11-13；锁文件只有 4 个键，无目录清单 |
| R1-08 | T4 | still_open | 3 | 池内 143 只里仍有 2 只 QDII |
| R1-09 | T2 | still_open | 4 | 77/78 行 continue 丢空仓日，101 行硬编码 sqrt(252) |
| R1-10 | T2 | still_open | 4 | backtest.py:87 仍是 Jaccard 单边换手 |
| R1-11 | T1 | still_open | 4 | 报告 11-17 / 结果 11-20 / 指纹 e2d02bf1 vs db3a92d5 |
| R1-12 | T1 | still_open | 4 | 文档 36 条 / 实测 38 条；「九份」/ 实际 10 份 |
| R1-13 | T1 | still_open | 4 | 文档 238 / 实测 356，差 118 |
| R1-14 | T1 | still_open | 3 | check.py 里 promote 0 命中，DSR 只比分母 |
| R1-15 | T5 | still_open | 3 | 首屏 source 仍 shell/demo；_not_wired 15 处 |
| R1-16 | T0 | still_open | 3 | 产物仍只有 11-18 两份，最新流水线日志 11-18 |
| R1-17 | T2 | still_open | 2 | score.py:36 仍静默兜底 0.26/0.20 |
| R1-18 | T3 | still_open | 2 | C-0003 仍为本机用户目录绝对路径，另两包 None |
| R2-01 | T1 | still_open | 5 | 裁定合规但 executed=false，三条约束一条未落地 |

## ruling_2.json 合规性：合规

| # | 查什么 | 结果 |
|---|---|---|
| ① | `choose` 是否逐字等于某 `options[].key` | 合规：`choose="A"`，`decision_request_2.options[0].key="A"`，逐字相同 |
| ② | `evidence_checked` 是否为空 | 合规：2 条，非空 |
| ③ | 重跑 `evidence_checked[].cmd` 与 `out` 是否相符 | 合规 |

③ 实测细节：

- 归档基线 `archive/baseline_20261124T173555.json` 实读 ts=`2026-11-24T16:14:48+08:00`、env_fingerprint=`kh_root=present;sh=3280;sz=3686;bj=0;disk_c=23.93GB;py=3.12.10`、selftest=`330/329/["W4 槽位契约","W4 落盘与包校验"]`、checklist_hash=`accept/check.py=db3a92d530fe;_selftest_all.py=aa0ec335620c` —— 与裁定所记逐字段一致（所记 out 省略了 `env_blockers:[]` 一项，属截断，非造假）。
- `-m c.build --selftest` 实跑：`26/26 PASS`，`exit=0` —— 与所记一致。

仍有两处格式问题（不构成违规，但需下轮修正）：`decision_request_2.json` 缺 `requests[].id`、`options[]` 用 `desc` 而非 `do`。

## 本轮新发现

无。本轮为快轮复核，白名单内的两类加深动作（R1-02 失败路径、ruling 证据重跑）都做了，均未发现新缺陷。下次值得查：`R1-02` 的 SKIP 语义是否被上游正确消费（现在 `None` 会被 `bool()` 当成 False，若有调用方 `all(...)` 会误判为失败）。
