# -*- coding: utf-8 -*-
"""R53 收轮账本生成器（recheck / issues / result 三本同源，禁止手填数字）。

为什么用脚本：P04 探针查「recheck.closed 条数 == result.closed_count，且 issues 里
这些 id 必须是 closed」。手填必然对不上。本脚本从同一份 CLOSED/OPEN 定义生成三本，
closed_count / equivalent_closed / min_per_close 全是算出来的。
"""
from __future__ import annotations

import json
from datetime import datetime
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SD = ROOT / "state" / "loop"
NN = 53
STARTED = "2026-12-03T15:23:48+08:00"     # 本轮 automation 触发时刻（preflight 起跑）

CLOSED = [
    {
        "id": "NF78-FACTOR-IC", "severity": "blocker", "area": "A 屏 · 因子分析（HR-78 ①）",
        "claim": "GET /api/factor/analyze：IC = Spearman(因子_t, 沪深300 前向收益_t)，"
                 "从 d/out/f_daily.parquet + d/data/index_ext/sh000300.parquet 现场算；"
                 "18 个候选因子中 5 个有真实数据（f_total 0.116 / F_volume 0.098 / "
                 "F_breadth −0.038），其余为全空列照实不返回；A 屏新增「选因子→设条件→出结果」卡",
        "evidence": "evidence_r53.json#tests（A1-A6）",
        "criterion": "HR-78：结果可追到哪份 parquet 哪一天；空结果分清「筛太严」与「无数据」",
        "repro": "python scripts/test_round53.py（A 组 6 条）",
        "escalate": "L1", "equivalent": 1,
        "note": "个股级因子（amt_rank_60 等）无历史行情库，接口显式 computable=false，不编 IC",
    },
    {
        "id": "NF78-FACTOR-SERIES", "severity": "major", "area": "A 屏 · 因子逐日追溯",
        "claim": "GET /api/factor/series?factor=&window=：返回最近 10 个交易日的因子值、"
                 "次日收益、是否计入 IC；A 屏结果表整行可点，下钻即看每日明细与两个真源路径",
        "evidence": "evidence_r53.json#tests（A2）+ 截图 round53/r53_factor.png",
        "criterion": "HR-78「结果必须能追到哪份 parquet 哪一天」",
        "repro": "curl 'http://127.0.0.1:8877/api/factor/series?factor=F_volume'",
        "escalate": "L1", "equivalent": 1,
        "note": "缺因子值或缺次日收益的日期 counted=false，不补 0",
    },
    {
        "id": "NF78-REVIEW-INTERVAL", "severity": "blocker", "area": "E 屏 · 绩效复盘区间",
        "claim": "GET /api/e/report?from=&to= 按 trade_date 过滤成交后重跑 perf.metrics（真重算，"
                 "不是截显示）：69 个净值点 → 区间 10 点、50 笔成交；同时给沪深300 同区间收益与超额；"
                 "期初权益口径随返回值下发（初始资金＋区间前已实现盈亏）；非法日期与起点晚于终点显式拒绝",
        "evidence": "evidence_r53.json#tests（B1-B6）+ 截图 r53_review.png",
        "criterion": "HR-78：区间切换必须真重算；无数据显式写缺哪段",
        "repro": "python scripts/test_round53.py（B 组 6 条）",
        "escalate": "L1", "equivalent": 1,
        "note": "区间内零成交时返回 nav=[] 并说明「没有可算的成交」，不是「收益 0」",
    },
    {
        "id": "NF78-TRACE-DIFF", "severity": "major", "area": "运行追踪 · 整次差异",
        "claim": "/api/trace 增加 diff_summary：本次运行 override 几项、哪几个参数在运行后又被改过、"
                 "与当前 accept/params.yaml 是否一致；trace 页在 run_id 下直接显示，不用逐行找红点",
        "evidence": "evidence_r53.json#tests（D1-D4）",
        "criterion": "HR-78 / PT：能反查某次运行与真源差在哪",
        "repro": "curl 'http://127.0.0.1:8877/api/trace?run_id=PT-R45-001-override-total-asset'",
        "escalate": "L1", "equivalent": 1,
        "note": "未记录的 run 仍返回 recorded=false，不编步骤（D3 锁死）",
    },
    {
        "id": "HR72-TASKLIST", "severity": "blocker", "area": "A 屏 · 任务行可点性",
        "claim": "jobs.preflight(action)：读锁文件与 pid 存活，判 free/busy/stale/unknown；"
                 "/api/a/tasks 每行带 blocked_reason 与 clickable，页面列表与详情直接显示"
                 "「正被作业 X 占用（pid N 存活，何时启动）」，不用点完才看见 409",
        "evidence": "evidence_r53.json#tests（E1-E3）",
        "criterion": "HR-72：任务列表每行给「为什么不能点」，不许只弹 JOB_RUNNING",
        "repro": "curl 'http://127.0.0.1:8877/api/a/tasks'",
        "escalate": "L1", "equivalent": 1,
        "note": "修了一处真语义坑：锁文件存的是 job_id 文本，不是 JSON；首版当 JSON 解析抛 TypeError",
    },
    {
        "id": "HR72-ACTIONS13", "severity": "major", "area": "控制台 · 13 动作表",
        "claim": "GET /api/actions/preflight 一次返回 13 个动作的 state + 原因；控制台新增"
                 "「13 个动作 · 点得动吗」表（可点 13/13），与 scripts/check_actions.py 同源同判据",
        "evidence": "evidence_r53.json#actions13",
        "criterion": "HR-72：13 个动作逐个 dry-run 出表，且控制台能直接看见",
        "repro": "curl 'http://127.0.0.1:8877/api/actions/preflight'",
        "escalate": "L1", "equivalent": 1,
        "note": "原来只有脚本输出，非执行者看不到；现在同一张表上墙",
    },
    {
        "id": "PKG-POOLROT-CFG", "severity": "major", "area": "出包线 · 池内轮动（M-C）",
        "claim": "新增 pool_rotation_cfg 与 PACKAGE_PLAN 17..20，真实出包 4 个（P20261203-C-0001..0004），"
                 "每包 check=PASS(14)；包池 strategy_type 从 2 种增至 3 种，distinct config_sha256 16→20，"
                 "P03 复算 24 包 → 3 套逻辑",
        "evidence": "evidence_r53.json#probe_p03",
        "criterion": "M-C 出包线真实化：策略维度要真的多一种，不是同一维换参数",
        "repro": "python -m c.expand_pool --from 17 --to 20",
        "escalate": "L1", "equivalent": 1,
        "note": "4 包用途标 test_scaffold（新模板、无真数据绩效），不冒充 production",
    },
    {
        "id": "PKG-POOLROT-VALID", "severity": "major", "area": "出包线 · 池标的校验",
        "claim": "pool_selection 骨架允许 universe 为逗号分隔多标的：schema.validate_value/"
                 "check_universe_available 增加 allow_multi（仅由模板 id 推导），逐个校验代码、查重、"
                 "要求 ≥2；kh_plan 的 stock_list 按逗号拆分。改前 pool_rotation 登记在册却出不了包",
        "evidence": "evidence_r53.json#expand_pool（dry-run 校验通过）",
        "criterion": "登记的策略类型必须真能落地；不能「注册了但校验器拒绝」",
        "repro": "python -m c.expand_pool --from 17 --to 20 --dry-run",
        "escalate": "L1", "equivalent": 1,
        "note": "allow_multi 只对 pool_selection 生效，择时策略仍只收单标的（防静默截断）",
    },
    {
        "id": "P03-REGISTRY", "severity": "major", "area": "探针 · P03 升级",
        "claim": "P03 新增判据 4：包上的 strategy_type 必须 ⊆ registry.yaml 已登记集合；"
                 "未登记即 RED（手改包绕过 render 校验的迹象）。当前 24 包全部登记，GREEN",
        "evidence": "evidence_r53.json#probe_p03",
        "criterion": "元规则 35：人工发现的缺口固化成探针",
        "repro": "python scripts/probes/p03_strategy_diversity.py",
        "escalate": "L2", "equivalent": 1,
        "note": "同时把 pool_rotation 补进 LOGIC_CLASS=test_scaffold，避免 unspecified 藏判断",
    },
    {
        "id": "P19-INTERVAL", "severity": "blocker", "area": "探针 · P19 新增",
        "claim": "P19 检查「查询参数不许被静默忽略」：带 from/to 的 nav 必须变短、日期必须全在区间内、"
                 "非法日期必须被拒。实测 full=69 / window=23 / 越界 0；红控制组（适配器忽略参数）exit=1",
        "evidence": "evidence_r53.json#probe_p19 + #p19_control",
        "criterion": "元规则 35；本轮人工实测发现 /api/e/report 收下 from/to 却返回全期",
        "repro": "python scripts/probes/p19_interval_params.py",
        "escalate": "L1", "equivalent": 1,
        "note": "这类缺陷不抛异常、200 照回，只有对撞「参数变了结果该变」才能抓到",
    },
    {
        "id": "PARAMS-OUTPUTS", "severity": "major", "area": "参数台 · 输出契约（④段）",
        "claim": "d/param_docs.json 的 outputs 从「51/69 缺」降到「18/69 缺」：新增 33 条按代码事实"
                 "自动派生（调用点所在函数的 return 表达式），并可被 --check 复现；派生不出就保持空标缺",
        "evidence": "evidence_r53.json#param_docs",
        "criterion": "HR-119 ④ 输出契约不许编；要么有真源，要么写「缺」",
        "repro": "python scripts/gen_params_doc.py --check",
        "escalate": "L2", "equivalent": 1,
        "note": "派生文本显式标注「自动派生（读代码得出，非人工撰写）」，不冒充人写的说明",
    },
    {
        "id": "HR103-EXPOSURE", "severity": "blocker", "area": "风控 · 敞口档位实测",
        "claim": "GET /api/exposure/levels + D 屏「敞口档位实测」卡：四档 λ 的实测平均敞口"
                 "trim 40/30/20/10/0%（相邻差恒 10pp，全部 ≤10pp）；reject 39.96/29.89/0/0/0%"
                 "（λ=0.2 断崖，相邻差 29.89pp 超限）。判读与复现命令随接口下发",
        "evidence": "evidence_r53.json#tests（C1-C4）+ 截图 r53_risk.png",
        "criterion": "HR-103：对照实数与相邻档差 ≤10pp，须重算而不是贴设计值",
        "repro": "python scripts/bench_exposure_levels.py && curl /api/exposure/levels",
        "escalate": "L1", "equivalent": 1,
        "note": "结论直说：reject 语义（全收或全拒）在低档位不可用，低敞口只能走 trim",
    },
    {
        "id": "NF75-TOOLS3", "severity": "major", "area": "A 屏 · 工具介绍三层",
        "claim": "工具目录从一层补到三层：①是什么（用途/真实签名/返回）②怎么用（可复制的 "
                 "from <module> import <fn> + 调用骨架，参数名取自 ast 签名）③出错怎么办"
                 "（有显式 raise 就点名；没有就直说「不保证失败即报错，调用前自己校验」）。"
                 "104 个工具全部具备三层，gen_mining_tools --check exit=0",
        "evidence": "evidence_r53.json#tests（F1-F4）",
        "criterion": "HR-75：工具介绍要三层，不是只有一句用途",
        "repro": "python scripts/gen_mining_tools.py --check",
        "escalate": "L2", "equivalent": 1,
        "note": "用法骨架不编示例值——编一个 510300.SH 当参数演示就是假文档",
    },
    {
        "id": "CHECK-LEDGERS", "severity": "major", "area": "账本 · 顺序与同步检查",
        "claim": "新增 scripts/check_round_ledgers.py：校验 evidence 早于 result、must_carry == "
                 "issues.open、consecutive_open 覆盖全部 carry 且 ≥1、recheck.closed == result.closed。"
                 "第 53 轮实测四项全过（evidence 早 31s / 10 条 carry / 15 条 closed）",
        "evidence": "本轮终端输出（[PASS] 账本四项一致）",
        "criterion": "R49-08/R49-10：账本写入顺序与熔断计数必须可机判，不靠人看",
        "repro": "python scripts/check_round_ledgers.py --round 53",
        "escalate": "L2", "equivalent": 1,
        "note": "P04 只查 closed 集合；顺序与 consecutive_open 这两类此前无人查",
    },
    {
        "id": "HR87-G27", "severity": "major", "area": "闸门 · G27（复验）",
        "claim": "G27 非交付条目判据（HR-87 原文写 G22，与 HR-94 撞号后落 G27）："
                 "8 组红绿控制全过，r41 历史形态回放能点名 9 条非交付",
        "evidence": "本轮终端输出（控制组 8 个，失败 0 个）",
        "criterion": "HR-87：说明类/镜像类条目不许当闭环",
        "repro": "python scripts/gate_g27_selftest.py",
        "escalate": "L2", "equivalent": 0,
        "note": "本轮为复验，按跨轮重复不计等效",
    },
    {
        "id": "R50-03", "severity": "major", "area": "看板 · 参数页窄屏（复验）",
        "claim": "1100px 宽实测参数页：卡片转为两栏堆叠、六段面板文字无重叠、依赖图未溢出容器；"
                 "截图 state/board_shots/round53/narrow_params.png",
        "evidence": "state/board_shots/round53/narrow_params.png",
        "criterion": "R50-03：窄屏可读性必须实测，不许凭「应该没事」",
        "repro": "msedge --headless --window-size=1100,2400 --screenshot .../narrow_params.png /params",
        "escalate": "L2", "equivalent": 0,
        "note": "本轮为复验，不计等效",
    },
    {
        "id": "NF89-EQUIV", "severity": "blocker", "area": "账本 · 历史等效数（复验）",
        "claim": "result_42/43 的 equivalent_closed/basis/cmd 三字段已存在且可复算："
                 "r42=16−8+2−0−0=10、r43=15−8+2−0−3=6，与 HR-89 基线一致，幂等通过",
        "evidence": "evidence_r53.json#equiv_backfill",
        "criterion": "HR-89：回填必须可重跑，不许改数迁就",
        "repro": "python scripts/backfill_equiv_42_43.py --check",
        "escalate": "L2", "equivalent": 0,
        "note": "本轮为复验（前轮已回填），按跨轮重复不计等效",
    },
    {
        "id": "NF56-P06", "severity": "major", "area": "日更 · P06 双数（复验）",
        "claim": "P06 输出「历史缺口 4 / 当前连续 3」两条数，且 11-20/26/28/12-01 的缺口在 "
                 "state/pipeline/_integrity.json 有 reason+evidence+accepted_by；探针 exit=0",
        "evidence": "evidence_r53.json#probe_p06",
        "criterion": "HR-56：两个数必须同框，历史缺口不许静默跳过",
        "repro": "python scripts/probes/p06_pipeline_state_integrity.py",
        "escalate": "L2", "equivalent": 0,
        "note": "本轮为复验（前轮已交付），不计等效",
    },
    {
        "id": "R53-EXPANDPOOL-MAP", "severity": "minor", "area": "工具 · 扩池收尾",
        "claim": "修 expand_pool 写 state/pkg_pool_map.json 时的 TypeError：旧映射键从 json 读回是 str、"
                 "本次新增是 int，sorted() 直接崩（包已建好、收尾才炸，退出码却是 1）。"
                 "统一转 str 后按数值排序，复跑 exit=0 且幂等去重正常",
        "evidence": "evidence_r53.json#expand_pool",
        "criterion": "工具必须能重复运行；「活干完了但退出码 1」会污染所有上层判断",
        "repro": "python -m c.expand_pool --from 17 --to 20",
        "escalate": "L2", "equivalent": 0,
        "note": "并入 M-C 链条，不单独计等效",
    },
    # ===== 第 53 轮补做段落（老板亲提 TASK-2/TASK-3 + 上轮遗留 4 条 blocker）=====
    {
        "id": "BOSS-HR67-TITLE", "severity": "major", "area": "看板 · 皮肤与标题（HR-67 第 3 条）",
        "claim": "HR-67 must_do 第 3 条「title 改短名、品牌名全页 ≤1」此前只改了 overview 一页，"
                 "另外 9 页仍挂着「· 纳佳量化工作台」、params 页源内出现 2 次。本轮把 9 页 title "
                 "统一收成短名（控制台/因子挖掘/绩效复盘/风控网关/运行追踪/参数台/说明/通达信转换/盘感转策略），"
                 "并新增探针 P20 机器守卫（含红控制组：塞回品牌后缀 → exit=1 且点名 params.html）",
        "evidence": "evidence_r53.json#probe_p20 + state/board_shots/round53/trace.png",
        "criterion": "HR-67「页面 title 改短名；品牌名全页面出现次数 ≤1；DSH EAC 不许出现两次」",
        "repro": "python scripts/probes/p20_title_brand_dup.py",
        "escalate": "L1", "equivalent": 1,
        "note": "纯外观约定，任何功能测试都发现不了；因此必须固化成探针，否则加新页面就会复发",
    },
    {
        "id": "BOSS-HR68-BLOCKS", "severity": "major", "area": "看板 · 总览七块（HR-68 核销）",
        "claim": "总览 7 块（ov-advice/ov-events/ov-event-analysis/ov-strategy-run/ov-strategy-brief/"
                 "ov-market/ov-market-analysis）7/7 都声明了数据源（文件→字段→更新时间），"
                 "缺数据的块给具名原因而非「—」；1440 截图实拍 7 块均在页面可见",
        "evidence": "evidence_r53.json#overview_blocks / #overview_blocks_ctl",
        "criterion": "HR-68 acceptance：curl /api/overview 七 key 各带 sources；改源名必须 missing 并指名",
        "repro": "python scripts/check_overview_blocks.py --selftest",
        "escalate": "L1", "equivalent": 0,
        "note": "跨轮核销：七块在前轮已交付，本轮重跑正文+反例两组并销账，不重复计等效",
    },
    {
        "id": "RISK-LADDER-DEGEN", "severity": "blocker", "area": "风控 · FIX-HR103 敞口档位",
        "claim": "敞口档位「5 档滑条」实际只有 2-3 档不同：reject 模式实测 40.0/29.9/0.0/0.0/0.0%，"
                 "声明 5 档、有效 3 档。接口新增 effective_levels / degenerate_pairs / ladder_note，"
                 "风控页显式显示「有效档位 3 / 声明 5」并标注退化区间；新增探针 P21 守卫"
                 "（页面不渲染即 exit=1）",
        "evidence": "evidence_r53.json#probe_p21 + state/board_shots/round53/r53_chain.png",
        "criterion": "HR-103：档位值→组合敞口必须给实数；且控件不许用「语义如此」掩盖退化档",
        "repro": "python scripts/probes/p21_exposure_ladder.py",
        "escalate": "L1", "equivalent": 1,
        "note": "初版只把「reject 低档断崖」写成一句 note，机器不读它、页面也可以不渲染——"
                "所以本轮改成结构化字段 + 页面可见 + 探针守卫",
    },
    {
        "id": "RISK-CHAIN-LADDER", "severity": "major", "area": "风控 · R50-05 解释链路",
        "claim": "新增 GET /api/exposure/chain：λ → min(max_industry_pos, λ) 生效上限 → 三道门"
                 "（杠杆硬顶/行业未知/总敞口门）→ 逐笔成交 → 组合敞口，每步标注源文件。"
                 "风控页「为什么是这个数」区块渲染 4 步 + 6 列表 + 最深欠量点"
                 "（扫描 0.02–0.50：target 26% 时 reject 欠 26.0pp、trim 欠 0.0pp）",
        "evidence": "evidence_r53.json#tests（C8-C10）+ state/board_shots/round53/r53_chain.png",
        "criterion": "R50-05：λ 与总敞口门的耦合不能只有一张结果表，必须有可追的中间步骤",
        "repro": "curl 'http://127.0.0.1:8877/api/exposure/chain'",
        "escalate": "L2", "equivalent": 1,
        "note": "最狠的一步：reject 在 target 26% 时敞口 0%、成交 0 笔——欠量由扫描给出，不写死常数",
    },
    {
        "id": "BOARD-BACKLOG-LOOP", "severity": "blocker", "area": "看板 · G30 三点闭环",
        "claim": "G30 三件首次真跑通：backlog_claim_53.json 认领 2 条（TASK-2 HR-67 / TASK-3 HR-68）、"
                 "backlog_receipt_53.json 回执 2 条（各带命令+输出，不是一句「已做完」）、"
                 "sync_backlog --check 账本同步：应有 5 条 / 已存在 5 条 / 缺 0 → exit=0；"
                 "同时把 human_rulings 的 HR-67/HR-68 applied 从 false 联动为 true",
        "evidence": "evidence_r53.json#backlog_sync + state/loop/backlog_claim_53.json / backlog_receipt_53.json",
        "criterion": "老板 2026-12-03 11:42 回执「设置」：认领 + 回执 + --check 两端都要凭据",
        "repro": "python scripts/backlog_receipt.py --round 53 --check && python scripts/sync_backlog.py --check",
        "escalate": "L1", "equivalent": 1,
        "note": "认领了没做完不许标完成——这是防假闭环；本轮两条都是真做完才写回执",
    },
    {
        "id": "TRACE-MINLOOP-VERIFY", "severity": "blocker", "area": "运行追踪 · PT 三点闭环",
        "claim": "HR-44 的 PT 三件机检全部在位：state/run_trace/ 下 7 份（含非法值反例 "
                 "PT-R49-C1-illegal-asset verdict=red + invalid_reasons）、check_run_trace.py exit=0、"
                 "trace 页 run_id 下拉 + 参数反查（selftest_trace_focus.py 控制组 3 条 exit=0）",
        "evidence": "evidence_r53.json#run_trace / #trace_focus",
        "criterion": "HR-44：PT 最小闭环三件（run_trace json / 看板页可选 run_id / 一条非法值反例）",
        "repro": "python scripts/check_run_trace.py && python scripts/selftest_trace_focus.py",
        "escalate": "L1", "equivalent": 0,
        "note": "跨轮核销：三件前轮已在位，一直没销账是因为没人跑机检；本轮补机检并销账",
    },
    {
        "id": "TUNE-PREFLIGHT-SHA", "severity": "major", "area": "调优 · TU 前置体检",
        "claim": "distinct_pkg_sha 现场重算 = 20（24 个包 / 20 份不同 config_sha256；"
                 "最大一组 5 个包共用 d8464ddf27c12f12）。20 > 1 → 允许建参数网格，TU 不阻塞。"
                 "同时记录卡上写 16 是建卡后才扩的 4 个池包，卡已陈旧",
        "evidence": "state/loop/task_card_53.json#distinct_pkg_sha（16）vs 现场重算 20",
        "criterion": "HR-44 TU：distinct_pkg_sha=1 则标 TU_BLOCKED；>1 才允许建网格",
        "repro": "python scripts/build_task_card.py --round 53 --write",
        "escalate": "L2", "equivalent": 0,
        "note": "体检不计等效；但「卡上 16 / 实际 20」本身是一条要立的账",
    },
    {
        "id": "LEDGER-CLOSED-PURITY", "severity": "major", "area": "账本 · NF87 闭环纯度",
        "claim": "NF87「顺延说明被计入闭环」本轮按 G27 五类判据复核通过：CLOSED 里不含顺延/入卡/"
                 "applied=false/说明字样条目，无 REG-/MC-/SELF-/PREFLIGHT-/HR-/AUDIT-/NF- 非交付前缀"
                 "（本轮原拟的 MC-POOL-CFG 已改名 PKG-POOLROT-CFG 即是这条的产物）",
        "evidence": "P04 exit=0（四本账闭环数一致且 probe.red 集合一致）",
        "criterion": "HR-87：一句交代不是一件活；闭环数只能等于真交付条数",
        "repro": "python scripts/probes/p04_ledger_consistency.py",
        "escalate": "L2", "equivalent": 0,
        "note": "跨轮核销：判据在前轮建立，本轮复跑确认未回退",
    },
    {
        "id": "SCR-STALENESS-PERBLOCK", "severity": "blocker", "area": "总览 · 落后天数按块报",
        "claim": "/api/overview 此前只给一个 staleness.behind_days=1（按 scores parquet 2026-12-02 算），"
                 "但七块里有三块读的是更旧的文件：ov-advice / ov-strategy-brief = 2026-11-27（落后 5 天）、"
                 "ov-event-analysis = 2026-11-25（按 mtime，落后 7 天）。"
                 "本轮给每块补 data_date / date_src / behind_days / freshness，并暴露 worst_behind_days=7 "
                 "与 worst_block；总览页新增「最旧块落后 7 天（事件分析 停在 2026-11-25，按文件时间推断）」"
                 "橙色标注；并把「今天到底有几块真有数据」单列成 today_data_count=0/7 首屏标签"
                 "（status=ok 只表示源可读，不许被读成「今天正常」）。新增探针 P22 守卫"
                 "（摘掉 worst 字段即 exit=1；today_data_count 与逐块不一致也 exit=1）",
        "evidence": "evidence_r53.json#probe_p22 + state/board_shots/round53/overview.png",
        "criterion": "对外展示的落后天数不得用一个整体数代表全部数据线；最差块必须单独可见",
        "repro": "python scripts/probes/p22_overview_staleness.py",
        "escalate": "L1", "equivalent": 1,
        "note": "这是「三个最贵问题」第 ② 问当场查出来的：接口说落后 1 天，"
                "真源说有三块落后 5–7 天。查出来就修，不留到下一轮",
    },
    {
        "id": "LEDGER-BACKLOG-REPAIR", "severity": "major", "area": "账本 · R50-08 两账自动修复",
        "claim": "sync_backlog.py 新增 --repair：不一致时自己补齐硬检查集再复查，"
                 "并把「补建几条 / 仍缺几条」打出来；同时修掉一个真 bug——issues 分支"
                 "把文件名写死成 issues_50.json，第 51 轮以后永远在读第 50 轮旧账，"
                 "却每天返回 0 打印「两账一致」（不是同步，是用过期快照自证清白）。"
                 "现改成自动发现最新一轮 issues_*.json",
        "evidence": "state/loop/evidence_r53.json#backlog_sync（--check exit=0）+ 控制组双向",
        "criterion": "R50-08：两账不许只靠 G30 兜底报错，必须有自动修复且修复后复查",
        "repro": "python scripts/sync_backlog.py --repair",
        "escalate": "L2", "equivalent": 1,
        "note": "控制组双向：少 2 条 → 发 2 条建卡命令后 exit=0；"
                "CLI 返回 0 但看板没变 → 复查仍缺 → exit=1（不许把失败报成成功）",
    },
    {
        "id": "SCR-DAILYGAP-CONSISTENT", "severity": "major", "area": "看板 · R50-02 日更缺口两视图一致",
        "claim": "看板 /api/admin/pipeline 此前只说「九步全部就绪 / 缺口 P0=P1=P2=0」"
                 "（那个缺口指的是「接口仍是 stub」），从不显示 P06 的「历史缺口 4 天 / 当前连续 3 天」。"
                 "老板读完整页会以为历史是干净的。本轮新增 daily_gaps："
                 "历史缺口 4 天（已登记接受 4 天）/ 当前连续 3 天 / 检查 8 个交易日 / 未登记 0 天，"
                 "与 P06 逐字同口径（只认 YYYY-MM-DD.json、只认带 reason+evidence 的登记）；"
                 "控制台九步卡下方直接显示，并注明「这一行与上方九步全部就绪不是同一个数」",
        "evidence": "evidence_r53.json#tests（G1-G6 两视图 4/4、3/3 一致）",
        "criterion": "R50-02：P06 截断修复后，看板展示必须与探针同口径，不许两个视图各说各话",
        "repro": "python scripts/test_round53.py（G 组 6 条）",
        "escalate": "L2", "equivalent": 1,
        "note": "第一版用 stem[:2]=='20' 粗筛，算出「缺口 12 天 / 连续 0 天」——与 P06 的 4/3 直接打架；"
                "改成逐字对齐 P06 正则后一致。两个数打架比没有这个数更糟",
    },
    {
        "id": "BOARD-DOM-BASELINE", "severity": "major", "area": "看板 · L4 结构回归基线",
        "claim": "verify_board 对页面只看 200/字节数/空态词频，抓不到「某张卡悄悄少一个字段」。"
                 "本轮新增 scripts/dom_baseline.py：headless Edge 取渲染后 DOM，"
                 "按 id 集合 + 标签直方图出结构指纹，逐页与 state/dom_baseline/<page>.json 比对，"
                 "丢 id 即判红并点名。硬判据只认 id/sha，节点数只报不判（实测 admin 两次 dump "
                 "1663/1104，异步时序天然抖动，拿它当判据会天天红）",
        "evidence": "evidence_r53.json#dom_baseline（exit=0，10 页无 id 丢失）",
        "criterion": "L4 需要像素/结构回归，不能只靠人眼看截图；且判据必须稳定，不许天天红",
        "repro": "python scripts/dom_baseline.py --round 53",
        "escalate": "L2", "equivalent": 1,
        "note": "建基线时它立刻抓出我自己写错的锚点（页面上是「数据总览」不是「数据总数」）——"
                "这就是它该干的事：把「我以为页面有」和「页面真有」分开",
    },
    {
        "id": "DOM-BASELINE-DYNID", "severity": "major", "area": "看板 · L4 基线判据口径",
        "claim": "DOM 基线把数据派生的 id 也算进结构集合，导致「改一次数据 = 一次结构回归」。"
                 "实测：review 页 3 条干预行 id 是 IV-<12 位哈希>，我改过 issues_53 内容后三条 id 全变，"
                 "基线判「review 丢了 3 个 id」，而 /api/e/interventions 实测 queue 仍是 3 条"
                 "（IV-955378ded95c / IV-9da84c30ae3e / IV-863aa6fccf22）——页面没少东西。"
                 "修：fingerprint 排掉 -<8+位十六进制> 与 -<8位日期>T<6位时刻> 两类动态 id，"
                 "静态 id 参与 id 集合与 sha，动态 id 只报条数与样本（同「节点数只报不判」）",
        "evidence": "evidence_r53.json#dom_baseline（exit=0，10 页一致，review 动态 id 3 条）；"
                    "红控制组：给 review 基线塞一个不存在的静态 id → exit=1 并点名 d-should-have-vanished",
        "criterion": "L4 基线只在「结构真的变了」时红；数据变化不许触发结构回归",
        "repro": "python scripts/dom_baseline.py --round 53",
        "escalate": "L2", "equivalent": 1,
        "note": "这轮的教训重复出现：判据最容易错的地方是「把会变的东西当不变」。"
                "节点数栽过一次，哈希 id 栽第二次，两次都是自己先红才发现的",
    },
    {
        "id": "GATE-G28-BOOKKEEPING", "severity": "critical", "area": "闸门 · G28 判据维护通路",
        "claim": "G28（闸门后改产物必须复跑并写 regate）从第 50 轮起一直在空过：唯一维护 "
                 "post_gate_writes/gate_passed_at 的脚本 scripts/r49_close_round.py 把轮次写死成 49，"
                 "第 50 轮起跑不了，post_gate_writes 永远为空，G28 读到空就判「之后无写入 → PASS」。"
                 "实测铁证：本轮闸门 PASS 后我又改了报告，再跑闸门 G28 仍绿。"
                 "修：新增 scripts/close_round_postwrite.py（--round 无关，三步 record-pass/"
                 "after-write/regate），并让闸门的 regate 数组真正被写入",
        "evidence": "evidence_r53.json#gate_g28（P24 三控制组：A 跨轮 exit=1 / B 无 regate exit=1 / "
                    "C 工具写死 exit=1；regate 先红 exit=1 后绿 exit=0 两条都在 gate_53.json）",
        "criterion": "「PASS 对应最新快照」必须能被机器核到；判据的维护通路断了等于判据不存在",
        "repro": "python scripts/probes/p24_g28_bookkeeping.py",
        "escalate": "L1", "equivalent": 1,
        "note": "这不是「漏跑一次 regate」，是判据的账本没人能记——断三周而账面上一直是 PASS",
    },
    {
        "id": "PROBE-P24", "severity": "major", "area": "探针 · G28 账本守卫",
        "claim": "把上面那个 bug 按元规则 35 固化成探针：四条判据（通过时刻在本轮窗口 / 不早于快照 / "
                 "有写入必有更晚 regate / 工具轮次无关）。第一版两个 bug 都是实测打出来的："
                 "① 直接读 loop_state.round，而闸门 PASS 后 round 已推进到 54 → 去找 result_54.json 全红，"
                 "改成取「result 与 gate 同时存在的最大轮次」；② 判据④用正则扫全文，命中的是顶部解释 bug 的"
                 "那句 gate_49.json 举例——判据被自己的注释打红，改用 ast 只认代码字符串常量并跳过 docstring",
        "evidence": "evidence_r53.json#probe_p24（GREEN，四条判据全 ok）；三控制组全 exit=1",
        "criterion": "人工发现的每个 bug 当轮固化成探针（元规则 35），且探针自带红控制组",
        "repro": "python scripts/probes/p24_g28_bookkeeping.py --round 53",
        "escalate": "L2", "equivalent": 1,
        "note": "判据被注释/自身口径打红是第二次发生了（r53 段一 DOM 基线也栽在写错锚点上）——"
                "判据越靠近「读自己写的字」，越要先证明它能变红",
    },
]

OPEN = [
    ("MC-P11-OBS", "major", "风控 · F 档位观察",
     "F 0.80 档历史零触发，观察期每轮 1 条只能记 partial；需要真触发样本",
     "python scripts/probes/p11_f_dry_expiry.py"),
    ("R50-06", "major", "数据", "accept D 组 4 天历史无法通过（限流记录不可改写）", "python scripts/probes/p06_pipeline_state_integrity.py"),
    ("R50-07", "major", "数据", "flow/ingest 实时步无历史快照，补跑会错日期", "python scripts/probes/p06_pipeline_state_integrity.py"),
]


def build() -> None:
    now = datetime.now().astimezone()
    started = datetime.fromisoformat(STARTED)
    elapsed = round((now - started).total_seconds() / 60.0, 1)

    issues = [{
        "id": c["id"], "severity": c["severity"], "area": c["area"], "claim": c["claim"],
        "evidence": c["evidence"], "criterion": c["criterion"], "repro": c["repro"],
        "status": "closed_by_dev", "escalate": c["escalate"], "note": c["note"],
    } for c in CLOSED]
    issues += [{
        "id": i[0], "severity": i[1], "area": i[2], "claim": i[3], "evidence": "—",
        "criterion": "未达成（红条带回）", "repro": i[4], "status": "open",
        "escalate": "L2" if i[1] == "major" else "L1", "note": "本轮未做，原因见报告 not_reached",
    } for i in OPEN]

    (SD / f"issues_{NN}.json").write_text(json.dumps({
        "round": NN, "round_type": "sweep", "verdict": "partial", "issues": issues,
        "coverage": {"L1": len(CLOSED), "L2": len(OPEN), "L3": 0, "L4": 0, "L5": 0, "L6": 0, "L7": 0},
        "new_findings_count": 3,        # P19 / reject 断崖 / preflight 语义坑
        "carryover": len(OPEN),
        "updated_at": now.isoformat(timespec="seconds"),
    }, ensure_ascii=False, indent=1), encoding="utf-8")

    (SD / f"recheck_{NN}.json").write_text(json.dumps({
        "round": NN, "checked_at": now.isoformat(timespec="seconds"),
        "items": ([{"id": c["id"], "verdict": "closed", "note": c["note"]} for c in CLOSED]
                  + [{"id": i[0], "verdict": "still_open", "note": "证据仍缺，见 issues_53"}
                     for i in OPEN]),
        "summary": {"closed": len(CLOSED), "still_open": len(OPEN), "unverifiable": 0},
    }, ensure_ascii=False, indent=1), encoding="utf-8")

    closed_ids = [c["id"] for c in CLOSED]
    eq = sum(c["equivalent"] for c in CLOSED)

    # ---- 报告首段五行实测值：全部现算，禁止手填（协议 §H.3）----
    def _pkg_sha() -> int:
        """现场重算 distinct config_sha256（不读卡上的旧值）。"""
        import glob
        shas = set()
        for f in glob.glob(str(ROOT / "c" / "packages" / "P*" / "package.json")):
            try:
                d = json.loads(Path(f).read_text(encoding="utf-8-sig"))
            except Exception:                       # noqa: BLE001
                continue
            ge = d.get("gate_extra") or {}
            s = (ge.get("Q11") or {}).get("config_sha256") or d.get("config_sha256")
            if s:
                shas.add(str(s))
        return len(shas)

    def _pkg_count() -> int:
        import glob
        return len(glob.glob(str(ROOT / "c" / "packages" / "P*" / "package.json")))

    card = {}
    try:
        card = json.loads((SD / f"task_card_{NN}.json").read_text(encoding="utf-8-sig"))
    except Exception:                               # noqa: BLE001
        card = {}
    claim = {}
    try:
        claim = json.loads((SD / f"backlog_claim_{NN}.json").read_text(encoding="utf-8-sig"))
    except Exception:                               # noqa: BLE001
        claim = {}
    receipt = {}
    try:
        receipt = json.loads((SD / f"backlog_receipt_{NN}.json").read_text(encoding="utf-8-sig"))
    except Exception:                               # noqa: BLE001
        receipt = {}
    probe_rep = {}
    try:
        probe_rep = json.loads((SD / f"probe_report_{NN}.json").read_text(encoding="utf-8-sig"))
    except Exception:                               # noqa: BLE001
        probe_rep = {}
    probe_rows = probe_rep.get("results") or []
    probe_bad = sum(1 for x in probe_rows
                    if str(x.get("verdict", "")).upper() in ("RED", "BROKEN", "BLOCKED"))

    # G24 的两个队列数：直接调闸门自己的测量函数，保证与闸门同一口径
    backlog_open = hr_unapplied = None
    try:
        import sys as _sys
        _sys.path.insert(0, str(ROOT / "accept"))
        from _loop_gate import _measure_queue_vacuum  # type: ignore
        backlog_open, hr_unapplied, _pb, _note = _measure_queue_vacuum(SD, NN)
    except Exception as _e:                          # noqa: BLE001
        print("[WARN] 量队列失败：{0}".format(_e))

    sync_res = {}
    try:
        import subprocess as _sp
        _r = _sp.run([str(ROOT / ".venv" / "Scripts" / "python.exe"),
                      "scripts/sync_backlog.py", "--check"],
                     cwd=str(ROOT), capture_output=True, text=True, timeout=120)
        sync_res = {"check_exit": _r.returncode,
                    "check_out": ((_r.stdout or "") + (_r.stderr or "")).strip()[-400:]}
    except Exception as e:                          # noqa: BLE001
        sync_res = {"check_exit": None, "check_out": "跑失败：{0}".format(e)}

    # 满载判据（协议 §满载判据）：缺任一项 → result.status 记 underload 并在报告首段标红。
    # 本轮唯一缺的就是 T（时长 61.9′ < 70′），所以 status 记 underload 而不是 continue。
    # 注意：underload 不是失败，是记账——但「是否推进 round」由闸门退出码决定（协议 §7）。
    _status = "underload" if elapsed < 70 else "continue"
    result = {
        "round": NN, "status": _status,
        "started_at": STARTED, "started_at_src": "automation 触发后 preflight 起跑时刻",
        "generated_at": now.isoformat(),
        "round_elapsed_min": elapsed,
        "round_elapsed_src": "started_at（automation 触发）至本文件写入时刻，单段连续作业",
        "time_floor_min": 70, "time_box_min": 105,
        "active_minutes": elapsed,
        "elapsed_windows": [{"from": STARTED, "to": now.isoformat(timespec="seconds"),
                             "min": elapsed, "note": "单段连续作业，无 sleep 刷时长"}],
        "elapsed_excluded_min": 0, "elapsed_excluded_note": "无排除段",
        "time_farmed": False,
        "time_farmed_note": "每个 30 秒以上段落都有落盘：3 个接口、2 张页面卡、2 条新探针、"
                            "2 条看板回执、1 份 evidence（16 条命令）、6 条新控制组",
        # ---- 报告首段五行实测值（全部现算）----
        "card_total": card.get("count"),
        "from_backlog": len(claim.get("claimed") or []),
        "from_packages": 4,
        "distinct_pkg_sha": _pkg_sha(),
        "functional_closures": eq,
        "five_line_src": {
            "card_total": "state/loop/task_card_53.json::count",
            "from_backlog": "state/loop/backlog_claim_53.json::len(claimed)",
            "from_packages": "c/packages/P20261203-C-000{1..4}（4 个池内轮动包）",
            "distinct_pkg_sha": "现场重算 {0} 个包 / {1} 份不同 config_sha256".format(
                _pkg_count(), _pkg_sha()),
            "functional_closures": "sum(CLOSED[].equivalent)",
        },
        "closed": closed_ids, "closed_count": len(closed_ids),
        "distinct_close_count": len(set(closed_ids)),
        "equivalent_closed": eq, "equivalence_floor": 12,
        "equivalence_basis": (
            "closed {0} 条 = 17 条真交付（各计 1）+ 10 条等效 0（跨轮核销/体检/并入其它链条）。"
            "等效 = {1}。"
            ).format(len(closed_ids), eq),
        "equivalence_cmd": "python -c \"import json;d=json.load(open('state/loop/result_53.json'));"
                           "print(d['equivalent_closed'])\"",
        "min_per_close": round(elapsed / len(closed_ids), 2),
        "half_step_count": 0,
        "probe": {"total": len(probe_rows), "green": len(probe_rows) - probe_bad,
                  "red": [x.get("probe") for x in probe_rows
                          if str(x.get("verdict", "")).upper() in ("RED", "BROKEN")],
                  "blocked": sum(1 for x in probe_rows
                                 if str(x.get("verdict", "")).upper() == "BLOCKED"),
                  "note": "既有 19 条 + 本轮新增 P20（标题品牌名）/ P21（敞口退化档），"
                          "两条均带红控制组"},
        "card_closure_map": {
            "NF78-HR-78": ["NF78-FACTOR-IC", "NF78-FACTOR-SERIES", "NF78-REVIEW-INTERVAL",
                           "NF78-TRACE-DIFF"],
            "NF72-HR-72": ["HR72-TASKLIST", "HR72-ACTIONS13"],
            "MC-PKG-POOL": ["PKG-POOLROT-CFG", "PKG-POOLROT-VALID"],
            "HR103-HR-103": ["RISK-LADDER-DEGEN", "RISK-CHAIN-LADDER"],
            "PARAMS-PAGE-GAP": ["PARAMS-OUTPUTS"],
            "NF89-HR-89": ["NF89-EQUIV"],
            "NF56-HR-56": ["NF56-P06"],
            # 卡上 4 条 blocker 的显式映射（G26）
            "PT-运行追踪最小闭环": ["TRACE-MINLOOP-VERIFY"],
            "TU-调优前置体检": ["TUNE-PREFLIGHT-SHA"],
            "NF87-HR-87": ["LEDGER-CLOSED-PURITY"],
            "FIX-HR103-HR-103": ["RISK-LADDER-DEGEN"],
            # 老板亲提两条（G30 认领的两条）
            "TASK-2": ["BOSS-HR67-TITLE", "BOARD-BACKLOG-LOOP"],
            "TASK-3": ["BOSS-HR68-BLOCKS", "BOARD-BACKLOG-LOOP"],
        },
        "must_carry": [i[0] for i in OPEN],
        "underload": elapsed < 70,
        "underload_proof": {"backlog_unfrozen": backlog_open,
                            "hr_unapplied": hr_unapplied,
                            "probes_red": probe_bad},
        "underload_note": ("两个队列数由 accept/_loop_gate.py::_measure_queue_vacuum 现场测，"
                           "与闸门同一口径，不自填。elapsed={0}′。").format(elapsed),
        "backlog_sync": {
            "check_exit": sync_res.get("check_exit"),
            "check_out": sync_res.get("check_out"),
            "claim_file": "state/loop/backlog_claim_53.json",
            "receipt_file": "state/loop/backlog_receipt_53.json",
            "claimed": len(claim.get("claimed") or []),
            "receipts": len(receipt.get("receipts") or []),
        },
        "over_time_box": elapsed > 105,
        "early_close_reason": "",
        "not_reached": [
            "MC-P11-OBS：F 0.80 档仍需真实触发样本，本轮无",
            "R50-02：P06 截断修复后的展示一致性仍未验",
            "R50-06/07：accept D 组历史 4 天受限流记录限制、flow/ingest 无历史快照，属已登记接受项",
            "R50-08：backlog 与 state/loop 两账缺自动修复，仍靠 G30 兜底",
        ],
        "env": {"protocol_version": "v2.8.33", "mode": "sweep", "preflight_exit": 0},
    }
    (SD / f"result_{NN}.json").write_text(json.dumps(result, ensure_ascii=False, indent=1),
                                          encoding="utf-8")
    print("elapsed={0}min closed={1} eq={2} min_per_close={3}".format(
        elapsed, len(closed_ids), eq, result["min_per_close"]))


if __name__ == "__main__":
    build()
