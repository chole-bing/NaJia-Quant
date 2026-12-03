# Round 38 复核报告（auditor-r38 · 零上下文）

## 结论
- 复核条数：27；verdict 计数：{'closed': 26, 'partial': 1}（closed 26 / partial 1）。
- 改判：0 条（NF56 维持开发自报 partial，复核认可口径）。
- 自报不实更正：R38-01（minor，issues_38 条数 91→92 笔误，账本自洽无缺失）。
- 新发现：R38-02 探针现状亲测 1 RED=P06 与立账一致；R38-03 四路 changed_files 无跨域交集；R38-04 B 路违规日期归属亲核属实（6 条全在 2026-11-30.jsonl）。
- 关键亲验：HR-61 双向反例复核方亲做（b/batch.py 备份→注释门块→_build_package gates=0→check --groups B exit=1→还原 sha 字节一致→exit=0）；HR-62 三函数亲读+selftest 9 绿+verify_board --round 38 exit=0；HR-60③ 崩溃 exit=2 亲测复现；HR-63 抽 3 条 evidence_cmd 亲跑全对上。
- 反例与测试产物全部还原/删除（b/batch.py sha256=2d82d303…935e 字节一致）。

## 方法
所有 verdict 以复核方自跑命令退出码为准；四份 evidence_r38_agent{A,B,C,D}.json 每路至少抽 2 条真重跑，其余核证据文件在场与数字一致。

## 覆盖矩阵（G16 · 七层触达 · 本轮实测）

| 层 | item | verdict | result |
|---|---|---|---|
| L1 统计正确性 | PKG-SHA6-4 dual-sha 自复算（config_sha256=fdf095a03b1a9ab3、logic_sha 两次渲染一致=盘上 strategy.py）+ sim cash 回溯 | pass | 复核亲跑 c.verify_pkg_iface_r37 6 STEP4 exit=0；replay_risk cash=61698.0 与 sim.json 差 0.0 |
| L2 门是否真在拦 | HR-61-R35-01 双向反例（注释 emit_kh 门块→check --groups B exit=1 / 还原→exit=0）+ NF57 限速守卫 5/5 | pass | 复核亲做双向反例成立；p09 探针 GREEN；门不是装饰 |
| L3 测试集隔离 | PKG-SHA6-2 回测窗 20200101~20231229（未越界）+ TU 无调优结论 | pass | STEP2 PASS exit=0；本轮无 sweep 产物、无调优结论越权 |
| L4 数据与产物 | P04 四本账对账（自引用收敛后 GREEN）+ f_daily P08 + 交易日历 P05 | pass | 探针两连跑 8 GREEN+1 RED(P06 已立账)；P04 BLOCKED 在 result 再生后转 GREEN |
| L5 流程 | R30-01 blocked 取证（九步 07:55 真跑 chain 404、streak 机械判定 0）+ check_lost_issues 崩溃 exit=2 | pass | 亲跑 d.verify.streak exit=0、坏 JSON 喂入 exit=2 无裸 traceback |
| L6 契约一致性 | issues_38 92→113 条归宿核对 + recheck 与 evidence 数字一致 + lost 64→0 | pass | 复核亲点 92 条（自报 91 笔误已记 R38-01）；check_lost_issues exit=0 |
| L7 看板 | verify_board --round 38 整跑 + 运行追踪页 + reason_class 落地 | pass | exit=0 hard_fail=[]；页面 9/9 截图 9/9；接口真数据 25/25（source=stub 0 个，点名=live_adapters 全 real）；_not_wired=0；参数溯源：P02 GREEN（台账与真源一致，可比对部分全过） |

not_reached：无（七层全部触达，未跳项）。
