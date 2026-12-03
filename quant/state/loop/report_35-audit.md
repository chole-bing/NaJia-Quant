# report_35-audit · 第 35 轮审核方七层触达矩阵

复核方：auditor-r35（零上下文，全部 verdict 带自跑 cmd+exit）。收轮时编排方按 G08 判据补录 4 条 still_open（R16-02 / R30-01 / R35-01 / R35-02，均为本轮确实未修的条目，如实计入）。

## 覆盖矩阵（L1–L7）

| 层 | 本轮触达证据 | 结论 |
|---|---|---|
| L1 代码/策略层 | check.py --groups B 8/8 PASS（B1 gates 回填 + B7 golden_case_ext 容差修正）；TU sweep 换维度（退出语义+均线类型），首跑抓到死叉表达式方向写反并修正 | 已触达
| L2 数据层 | 探针 P01（e.db 账户真值自洽）/P05（交易日历覆盖最新行情日）GREEN；sim.json 对外 cash=61698 与 e.db 真值一致 | 已触达
| L3 回测/引擎层 | PKG-SHA1-1..4 包线四步（接口可调用/反例拒损坏 config/输出字段/幂等 4/4 PASS）；TU sweep 结果落 tu_sweep_35.json | 已触达
| L4 账本层 | P04 四本账对账两连跑 GREEN；result_35 全字段机械再生（make_result_mechanical，closed_count=23 禁手填）；HR-43 销账 audit --check exit=0 | 已触达
| L5 看板层 | M-D：verify_board --round 35 exit=0 hard_fail=[]；/trace 页 + /api/trace、/api/trace/runs 200 含 effective_params；R32-MOD-UI3 三文件 tokens 零裸色值 | 已触达
| L6 协议/闸门层 | preflight exit=0（C1–C5 OK/C6 WARN）；闸门全量跑（本轮首跑 FAIL=6 全为账目格式类，逐条按判据机械修账后复跑）；supersede_map 登记 R32-B1→R35-01（不改历史文件） | 已触达
| L7 看板验收评分 | M-B 复验 check_run_trace exit=0（运行追踪页真实 run 血缘+非法值反例 verdict=red）；复核方对看板证据逐条复跑（M-D/M-B/TRACE-PAGE/R32-MOD-UI3/R16-04 五条 verdict=closed） | 已触达

## 复核结论

- recheck_35：26 条卡条复核（23 closed / 3 partial），零改判；3 条 partial（R30-01 / NF56 / R15-05）开发自报如实，复核确认。
- 新发现：R35-02（minor，check_denominators.py L4 断言空转——键嵌套取 None 被静默跳过）。
- 改判：无。抽查反作弊 2 条（数字级比对一致）。
- 本轮未修清单（如实，下轮 P3 进卡）：R16-02（分工盲区，断言接入 accept/check.py）、R30-01（HR-56 待老板勾选判据）、R35-01（b/** 域源头修复）、R35-02（minor）。
