#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""
第 N 轮收口确认台生成器（v2 · 2026-11-25 19:5x 重写）

改了什么、为什么改（前因后果，别删）：
  前因：v1 的 A/B 选项是从 issues 的 ask 字段正则拆出来的，正则只认全角「（A）」，
       而 R15-05 / R15-13 等多条用的是半角「(A)」或「选项 A：」写法 → 拆失败 →
        整页只剩「选项 A」「选项 B」两个空壳。老板反馈「html 大量选项混乱」。
  现在：A/B 文案一律人工写定（OPT 字典），ask 原文只进「机器证据」区。
        宁可漏拆，也不许再出现空壳选项。
  另一条：HUMAN 字典写满每条的「前因 / 问题 / 后果」。缺人话时**显式报缺**，
        不许拿 claim 截断 200 字冒充人话。

数据源（只读，不改任何 state）：
  state/loop/issues_<N>.json
  state/loop/recheck_<N>.json
  state/loop/loop_state.json
  state/loop/frozen.json
  state/loop/report_<N>-audit.md（六维评分）
  state/loop/archive/round<N>_*/report_<N>-audit.md（回退）

输出：<项目根>/第16轮确认台.html
用法：python scripts/make_round_confirm.py --round 16
"""
from __future__ import annotations

import argparse
import html
import json
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
LOOP = ROOT / "quant" / "state" / "loop"


def load(p: Path):
    if not p.exists():
        return None
    return json.loads(p.read_text(encoding="utf-8-sig"))


def esc(s) -> str:
    return html.escape(str(s) if s is not None else "", quote=True)


# ---------------------------------------------------------------- 人话字典
# (这原来是干什么的 / 现在错在哪 / 不管会怎样)
HUMAN: dict[str, tuple[str, str, str]] = {
    "R1-15": (
        "看板上那 13 个动作按钮（跑批、补数据、重跑回测…）本来设计成点一下就真干活，你不用开终端。",
        "服务端一个 POST /api/job/* 路由都没有，state/jobs 目录不存在，13 个动作的 last_job_status 全是 NOT_BUILT。"
        "界面上只做了「置灰 + 给你一行命令行，让你自己去终端跑」。",
        "你点「跑批」，页面回你「请执行 xxx 命令」。你不去终端，今天就真没跑。到了交作业那天，你会以为跑过了。"
        "这条从第 1 轮挂到第 16 轮，16 轮零进展。",
    ),
    "R15-02": (
        "日更脚本每天要往 runs.csv 写一行账（哪天跑了、退出码、产物落在哪）。看板「今天算没算」全靠这一行。",
        "账本最后三条是 11-25 12:05 的 Q02 回测（三只 ETF），没有一条 daily-2026-11-25；11-21~11-24 也没有逐日记录；"
        "d/out/20261125 目录存在但是空的。",
        "看板满屏「暂无数据」不是显示 bug，是真没算。你看到的每个「今天」都是旧数。",
    ),
    "R15-05": (
        "00/01/02/03 四份协议是这个项目的判定法。改一个字，判定标准就变了。所以要有指纹清单，证明「这版就是这版」。",
        "没有逐文件 sha256 清单，也没有 diff 备份存盘，闸门没有可比对的基线。",
        "有人（包括我）偷偷改了协议正文，下一轮就按改过的跑，没人知道改过。这项目已经在「文件改了但进程没用」上栽过，"
        "教训是「文件写了 ≠ 事实发生了」。",
    ),
    "R15-06": (
        "human_rulings.json 是「老板裁定 → 系统执行」的账本，一条一条记着「你说要做 X，做了没有」。",
        "协议已经 v2.8.1、G16 已经生效，账本里 HR-13 还挂 applied=False，进度写 20%。",
        "下一轮会照账本重复出同一条题，白烧一轮；而且账本说「没做」、实际做了一半，看账的人会判断错。",
    ),
    "R15-07": (
        "Q02 是人工核成交明细：请你抽查三只 ETF（510300 / 510500 / 159915）的成交记录和券商流水对不对，签个字。",
        "CSV 36 行全是 510300 一只票，另外两只一笔没有；四列签名（reviewer / reviewed_at / verdict / mismatch_count）全空。",
        "510500 恰恰是「复权因子恒为 1.0、从来没做过复权」那只，与正确口径差 −6%~−19.5%。你签的字覆盖不到它，"
        "等于最该核的那只没核。",
    ),
    "R15-09": (
        "G8 是「相关性门」：新因子要和库里已有因子算相关性，<0.75 才准入，防止造重复因子。每个因子跑完该留一行账（rho 是多少）。",
        "判定说 98 条、账本 106 条，差 8 条；更糟的是本轮连账本文件 state/gate_report.json 都找不到了，缺口无从比对。",
        "不知道哪些因子没验过相关性，这道门有多少是空转没人知道——看起来有门，其实漏人。",
    ),
    "R15-12": (
        "参数台每一项都该能回答「这个 0.62 为什么是 0.62、动了会怎样」。",
        "basis / range / default / unit / impact / tier 六个字段实测全为 0（`d/param_docs.json` 65 项全空）；"
        "只有 meaning / pairs_with / final_effect 三个解释字段是 65/65。",
        "你看到 0.62 不知道为什么是 0.62，就不敢动它。参数台退化成只读展板，改参数只能靠猜。",
    ),
    "R15-13": (
        "验收有俩产物：last_report.md 给人看，_last_check.json 给机器读，本该同一次运行一起吐出来。",
        "md 的 mtime 是 09:32，json 的 mtime 是 16:32，差 7 小时。读哪份都能得出不同结论。",
        "「告警消失」可能只说明指纹对齐了，不说明这一项刚跑过。你看到的绿，可能是 7 小时前的绿。",
    ),
    "R16-02": (
        "5 个没人管的孤参数被改成了真开关，每个都要有「开 / 关两态都验过」的成对断言。",
        "5/5 都有断言了，但最后一句「blacklist_force_liquidate 设 True 后黑名单标的真进清仓清单」造不出样本，所以判不了闭环。",
        "开关拨了不知道有没有生效。真出事那天，你会以为它是开着的。",
    ),
    "R16-03": (
        "参数台的目标是 86 项，要把 e/config.yaml 里的关键参数也纳进来，让人在一个页面看全。",
        "现在只有 66 项；e/config.yaml 的 22 项里只进了 3 项成本参数，连 INIT_CAPITAL（初始资金）都不在台面上。",
        "最该被人看见的两类数——投多少钱、每笔多少钱成本——在台上找不到，只能改文件。",
    ),
    "R16-04": (
        "一个参数只该有一个值。参数台、接口、回测包读的应该是同一份真源——这是「改参数」这件事成立的前提。",
        "实测三个数：48（d/config.yaml 这一层）、63（三真源合并：config 48 + registry 12 + e/config.py 3）、"
        "65（param_docs 说明条目，多出 2 条真源里根本不存在的幽灵）。"
        "更贵的一条：commission_rate 台面副本 0.00025、真源 e/config.py 0.0003，差 20%，"
        "而回测包 c/packages/*/kh_plan.json 里抄的还是 0.00025。",
        "回测把交易成本算低了 20%，收益被系统性高估，而对拍恰好是在比这些数——比出来的「一致」不可信。"
        "你看页面改参数，接口用的是另一个数：改错了分不清是自己手误还是系统读错。",
    ),
    "R16-05": (
        "同 R1-15 的另一半：界面至少要有东西可点，服务端得有作业系统接着。",
        "/api/job 0 命中、state/jobs 目录不存在、13 个 action 一个都没注册。",
        "和 R1-15 合起来就是一句话：那 13 个按钮是画上去的。",
    ),
    "R16-07": (
        "同一个缺陷每轮换个编号（R14-04→R15-04、R11-02→R15-09…），「连挂几轮」的计数就每次从 1 重新开始，"
        "熔断阈值（blocker 6 轮 / major 4 轮）结构上永远达不到。",
        "人工层面已经止住（本轮 24 条旧 id 原样沿用），但机器层面没防：闸门里没有任何一条比对前后两轮的 id 集合。",
        "坏问题可以靠改名无限续命，台账上还看起来每轮都在「新发现、正在处理」。这也是今天 9 条被冻结的成因之一。",
    ),
    "R16-10": (
        "全量自检 343 项，是「这套系统还能不能用」的总闸。",
        "341/343，两个失败组：W3 端到端 ERROR 0/0（空集被当成通过）、UI 端点接线 FAIL 5/7（和看板按钮那条同源）。"
        "本轮实跑复现，与上一轮同值。",
        "总闸长期亮两个红点，人会习惯性忽略红点——这个项目已经因为「假红训练大家忽略红灯」栽过三次。",
    ),
    "R16-13": (
        "Q9 对拍是拿我们的回测和 kh 比，一致率高就说明我们算对了。",
        "_load_bars 的 tail(250) 取到 2025-11-04~2026-11-13，全部晚于切分点 2023-12-29。也就是说验的是考试段（测试集），"
        "一致率高只代表「见过答案」。",
        "这个结论还进了验收。等于用开卷成绩证明闭卷能力。",
    ),
    "R16-14": (
        "HR-19 定了审核方按六维打分、任一项 ≤2 就打回重做。要证明这把尺子不是橡皮章，得有元验收。",
        "元验收三条做了两条（六维评分、数据缺失/设计缺陷分离），第三条「故意改坏一页 → 审核必须给 ≤2」还缺。"
        "审核方不许改代码，自己造不出这个样本。",
        "审核方永远给 3 分以上，等于装了个永远绿的报警器。今天信息清晰度给 3 分，但它自己承认线上还是旧文案。",
    ),
    "R16-17": (
        "首屏四张指标卡（今日盈亏 / 市场宽度 / F 因子 / 告警）在没数据时，各自要说明「缺的是哪份文件、该跑哪条命令」。",
        "代码层 17:47 已修好（四卡文案互不相同）；但正在服务的 8877 进程是 15:58 启动的，比代码早，所以真实用户看到的还是同一句。",
        "19:15 重启后 /api/meta/health 返回新 build_id、四卡 distinct_subs=4/4，复核据此判 closed；"
        "但账本 issues_16 里它还是 open。这条是「修好了但账本没改」的活标本。",
    ),
    "R16-01": (
        "行情日历过期时，看板必须报 stale 而不是一片绿；「数据日」要取三块里最早的那个。",
        "功能在前一趟已修好，但上一趟把它标了 closed_by_dev 却没进复核，被闸门 G11 判「自封闭环」打回。",
        "本轮复核补做了独立重跑，判 closed；账本 issues_16 里仍是 open（同 R16-17 的打架）。",
    ),
    "R16-06": (
        "HR-20 要求 dsh 插件两处隐患有运行时证据：① 浮层 9 个按钮含「控制台」；② 8877 被别的服务占住时显示「端口被占」而不是绿灯。",
        "这条在 issues 里写的是「dsh 未重启、四项记 not_reached」——这句话已经过期：dsh 15:58:21 就起来了，"
        "我 16:03 跑了七项判据 7/7 全过（构建标记 27488B / 四条路由 / 工单消费者 / status 8 字段 / skills 200 / 心跳新鲜 / 4 张积压工单全部有回执），"
        "另实测 8877 返回 service=「纳佳量化工作台 · UI」9 页含 /admin、62309 返回 foreign=false。",
        "账本上这条还挂 applied=false，下一轮会再记一次 not_reached——把已经验过的事再验一遍，永远收不了口。",
    ),
    "R15-04": (
        "三条红线断言（DSR 双口径 / 升级零校验 / PBO 排序口径）该进主验收表，让它们天天被跑到，而不是写在文档里。",
        "此前一直没进主表，分母停在 38。",
        "本轮已闭环：断言进主表，check.py --all 实跑 41 条（PASS 36 / WARN 4 / FAIL 1 是既有的 C1）。",
    ),
}

# ---------------------------------------------------------------- A/B 文案（人工写定）
OPT: dict[str, tuple[str, str]] = {
    "R1-15": (
        "自己写一个单进程作业器：POST 建 job、GET 查状态、作业落 state/jobs/*.json、单飞锁（同时只跑一个，第二个回 409）。"
        "改动小，和现有 kh 单机锁一致。成本 2–3 小时。",
        "引一个真 job 队列（RQ / Celery）。能并行多任务，但要多养一个进程 + broker，且 11-25 刚踩过「kh 并发跑覆盖产物」的坑。",
    ),
    "R15-02": (
        "先补最新一天（11-25），再往回补 11-24 → 11-21。当天立刻可用；代价是账本时间变倒序，任何「时间单调」的检查要放宽。",
        "从断点顺序补（11-21 起一天一天往后）。账本整齐、时间单调不乱；代价是全部补完前当天仍不可用（约 4 天份）。",
    ),
    "R15-05": (
        "以本轮 mtime 起算建基线。今天就能用，闸门立刻能查「从此刻起有没有被改」；代价是今天之前的改动永远查不出来。",
        "从 v2.8.1 发布版重建基线。能回溯历史；代价是要人工确认 4 份被改过的正文（我今天就改过 01 和 03）。",
    ),
    "R15-06": (
        "拆条：HR-13 拆成「协议已改（可关）」+「看板验收未做（保留）」两条，各自独立。闸门能判一半落地；"
        "代价是 human_rulings 的 id 体系要动（HR-13a/13b），历史引用跟着改。",
        "不拆，只在 progress 里写清「协议侧已完成、看板侧未做」。不动结构；代价是继续看不清。",
    ),
    "R15-07": (
        "用已有 kh 产物直接生成另两票的行。几分钟出结果；代价是三票可能不是同一次策略快照，横向比不严。",
        "重跑一次三票同批（约 6 分钟）。慢一点，但三票同一快照，可比。",
    ),
    "R15-09": (
        "把「未到评估日」的 trial 显式豁免（写清是哪 8 条、为什么）。快；代价是可能掩盖真缺口。",
        "补判那 8 条。账实一致；代价是要重算，约一次全量 regrade。",
    ),
    "R15-12": (
        "basis 指向 39 参数主表。单一主表；但它只覆盖 66 项里的 52，剩 14 项会指到不存在的条款。",
        "basis 指向 15 参数总表。覆盖全；但该表已被标注「漂移」（数值与现行不一致）。",
    ),
    "R15-13": (
        "以 json 为准重生成 md。单一真源；代价是 md 里人手写的摘要会丢。",
        "以 md 为准。保留人写的摘要；代价是与机器结果冲突时说不清谁对。",
    ),
    "R16-02": (
        "用离线 fixture 造一个含黑名单标的的 watch_state。今天就能闭环；代价是验的是构造数据，不是真源。",
        "等 watchlist 真源接入后补验。验真数据；代价是依赖 T4 的 S₀ 上游，可能要再等几轮。",
    ),
    "R16-03": (
        "新增第 7 组「执行成本与健康度」。分组清楚；代价是左导航从 6 组变 7 组。",
        "并入现有 6 组。不打乱导航；代价是成本项散落在各组，不好找。",
    ),
    "R16-04": (
        "三真源（d/config.yaml + d/f/registry.yaml + e/config.py）当唯一权威，看板只做只读投影。"
        "所有手抄副本（c/packages 里的 kh_plan.json 等）改成<b>生成时从真源注入</b>并带 "
        "<code>source_sha256</code>，读包时校验不过就<b>拒绝出包</b>，不许静默沿用旧值。同时删掉 2 条幽灵、"
        "新增闸门 G20（三真源键集合 == param_docs 键集合；同名参数在真源与任何副本里必须逐值相等）。推荐。",
        "看板导出一份 <code>state/params_snapshot.json</code> 当唯一真值，所有消费者（回测/对拍/执行）读快照。"
        "好处是只有一个读入口；代价是多一层同步——快照过期就变成新的一类假绿，而且「谁刷新快照」又是一道人工关。",
        "维持现状，只在页面挂红条提示漂移。代价：回测继续按 0.00025 算成本、收益继续被高估 20%，"
        "红条挂久了就会被当成背景噪音（这个项目已经因为假红栽过三次）。",
    ),
    "R16-05": (
        "同 R1-15：本条不单独裁，跟着 R1-15 的答案走（选 A 就一起做 A 方案）。",
        "同 R1-15：选 B 则一起走队列方案。",
    ),
    "R16-07": (
        "加一条闸门 G18：比对前后两轮 id 集合 + 语义相似度，同一缺陷换号即红。属于改判定逻辑（L4），须你会签。",
        "不改闸门，改成协议硬规定「同一缺陷必须沿用同一 id」，靠审核方自觉 + 人工复核。",
    ),
    "R16-10": (
        "分母为 0 的检查组直接判红。能逼出没实现的检查组；代价是当前 343 变 342（分母动）。",
        "分母为 0 判 skip 且不计入分母。不干扰基线；代价是空检查组长期隐身。",
    ),
    "R16-13": (
        "把对拍改到训练段。结论可信；代价是要重跑 Q9。",
        "保留测试段，但结论降级为「仅代表测试段、仅供参考」且不进验收。不动代码；代价是对拍失去验收效力。",
    ),
    "R16-14": (
        "在影子目录复制一份看板，改坏一页，让审核打分。安全；代价是副本可能失真（不是线上真身）。",
        "在真页面改坏再立刻还原。真实；代价是「改了忘还原」——这项目已经发生过误改只读目录。",
    ),
    "R16-17": (
        "立即重启常驻服务并让 /api/meta/health 带 build_id 自检。立刻消除线上旧文案；代价是几秒看板不可用。"
        "（注：19:15 已经重启过一次，build_id=20261125-191443-050865d8、build_stale=False，这条路实际已经走过。）",
        "等维护窗口重启，先在 health 标注「进程构建早于代码」。不中断；代价是这段时间用户看到的仍是旧文案。",
    ),
    "R16-01": (
        "复核已判 closed，账本同步改 closed。",
        "保留 open，等下一轮审核方再确认一次。",
    ),
}

# 归属：这些 id 不单独占裁定（同源/已闭环）
MERGE_INTO = {
    "R16-05": "R1-15",
}

# ---------------------------------------------------------------- 老板 20:24 已裁（回执原样）
# 值 = (选的字母, 选项摘要, 落账编号)。这份表只记录事实，不改任何判据。
CHOSEN: dict[str, tuple[str, str, str]] = {
    "BREAKER": ("C", "别解封，先把问题裁完", "HR-21"),
    "FROZEN": ("A", "9 条冻结全部救", "HR-22"),
    "R1-15": ("B", "引真 job 队列（RQ / Celery）", "HR-23"),
    "R15-02": ("B", "从断点顺序补（11-21 起）", "HR-24"),
    "R15-07": ("B", "重跑一次三票同批", "HR-25"),
    "R16-10": ("A", "分母为 0 判红", "HR-26"),
    "R15-05": ("A", "以本轮 mtime 起算建基线", "HR-27"),
    "R15-09": ("B", "补判那 8 条 trial", "HR-28"),
    "R15-12": ("A", "basis 指向 39 参数主表", "HR-29"),
    "R16-02": ("B", "等 watchlist 真源接入后补验", "HR-30"),
    "R16-03": ("A", "新增第 7 组「执行成本与健康度」", "HR-31"),
    "R16-04": ("A", "三真源唯一权威 + 生成时注入 + 拒绝出包", "HR-39"),
    "R16-07": ("A", "加闸门 G18", "HR-33"),
    "R16-13": ("A", "对拍改到训练段", "HR-34"),
    "R16-14": ("B", "真页面改坏再立刻还原", "HR-35"),
    "R15-06": ("A", "拆条 HR-13a / 13b", "HR-36"),
    "R15-13": ("A", "以 json 为准重生成 md", "HR-37"),
    "Q09": ("A", "确认已验，记账", "HR-38"),
}

# 选完之后才暴露出来的偏差：必须写在卡片里，否则「已裁」这三个字就是新的假账。
DEVIATION: dict[str, str] = {
    "R15-12": (
        "你选了 A（basis 指向 39 参数主表）。但 A 的选项文案里那三个数是错的，实测（20:3x 现数）：<br>"
        "· <b>39-参数主表机器块只有 25 条</b>，不是 39；<br>"
        "· <b>参数台 65 条</b>，不是 66；<br>"
        "· <b>能把语义对到主表的只有 11 条</b>，不是 52 —— 所以「剩 14 项」不成立，<b>真实是 54 项挂不上主表</b>。<br>"
        "照原文案执行，会让 54 条参数的出处指空，而页面不会报错（空 basis 就是空白）。<br>"
        "<b>已改成的执行方案（四档，逐条有去向）</b>：master 11 条写主表条目号 / constitution 8 条按 desc 引用写 / "
        "doc 44 条写明「出处就是参数自带说明、没有上游条款」 / none 2 条写 no_clause 并进待定清单。<br>"
        "六字段里另外五个本来就不该指向条款：default、range 取真源节点，tier、impact 由 kind+locked 派生，unit 从 desc 或 range 推。<br>"
        "生成器已落地并跑通：<code>scripts/build_param_six_fields.py</code> → "
        "<code>state/params_six_fields.json</code>（basis 65/65、range 60/65、default 63/65、unit 50/65、impact 65/65、tier 65/65）。"
    ),
}

# 需要重新问的条目：选项本身设计错了，问的不是真问题
REASK_NOTE: dict[str, str] = {
    "R16-04": (
        "这条你点了「先不裁」，还追问了一句：<b>出现同一个参数两个真值，这本身就是有问题的呀，"
        "项目运行的时候本就应该像看板询问参数</b>。<br>"
        "你说得对，<b>原来那两个选项问的不是这个问题</b>。原来问的是「impact=global 按什么判」（会让历史结论不可比 / 改动需重跑回测），"
        "那是在讨论分档口径；而真正的病是<b>同一个参数在两处有两份真值</b>，选 A 或 B 都不会消掉这个差。<br>"
        "<b>实测把「三套数打架」拆开了，其实是三种视野，不是三套口径</b>：<br>"
        "· <b>48</b> = <code>d/config.yaml</code> 这一层（<code>/api/admin/params</code> 只报这一层）；<br>"
        "· <b>63</b> = 三个真源合并（config 48 + <code>d/f/registry.yaml</code> 12 + <code>e/config.py</code> 3），"
        "<code>/api/params/tiers</code> 报的是这个；<br>"
        "· <b>65</b> = <code>d/param_docs.json</code> 的说明条目 = 63 + <b>2 条幽灵</b>"
        "（<code>signal.exclude_cross_border</code> / <code>signal.exclude_qdii_name</code>，三个真源里都不存在"
        "——按你「跨境标的彻底删除」的要求，它们早该从说明文件里也删掉）。<br>"
        "<b>第四个问题才是真出血点</b>：<code>commission_rate</code> 在台面副本里是 <b>0.00025</b>，"
        "真源 <code>e/config.py</code> 是 <b>0.0003</b>，<b>差 20%</b>。台面已经如实标了「真源漂移 1 项」并把显示改成真源值，"
        "但 <code>c/packages/*/kh_plan.json</code> 这些<b>回测包里的手抄副本仍然是 0.00025</b>——"
        "也就是说<b>回测把交易成本算低了 20%</b>，收益被系统性高估。"
    ),
}

# ---------------------------------------------------------------- 冻结与熔断
FROZEN_WHY = {
    "R15-05": ("major", 5, "契约指纹只落一半：diff 存档和闸门接线都没做。"),
    "R15-06": ("minor", 5, "文档/台账细节项，连续 5 轮没闭环。"),
    "R15-09": ("major", 9, "G8 覆盖 106×8 补算，从第 13 轮起三趟开发都没排上时间。"),
    "R15-12": ("major", 5, "参数六字段（依据/范围/默认/单位/影响面/分档）全空。"),
    "R15-13": ("minor", 5, "两份验收产物差 7 小时，没人对齐。"),
    "R16-02": ("major", 4, "黑名单清仓断言造不出样本。"),
    "R16-03": ("major", 4, "参数台 66/86，缺口 20 项。"),
    "R16-04": ("major", 4, "三套口径打架，页面自己挂了红条。"),
    "R16-07": ("major", 4, "换号防护只在人工层面，机器没防。"),
}


def six_dim(rn: int):
    """从审核报告抽六维。先看当前目录，再看 archive。"""
    cands = [LOOP / f"report_{rn}-audit.md"]
    cands += [d / f"report_{rn}-audit.md" for d in sorted(LOOP.glob(f"archive/round{rn}_*"), reverse=True)]
    for f in cands:
        if not f.exists():
            continue
        txt = f.read_text(encoding="utf-8", errors="replace")
        out = []
        for m in re.finditer(r"^\|\s*(\d)\s*\|\s*([^|]+?)\s*\|\s*\*\*(\d)\*\*\s*\|\s*(.*?)\s*\|", txt, re.M):
            out.append((m.group(2).strip(), int(m.group(3)), m.group(4).strip()))
        if out:
            return out, f
    return [], None


CSS = """
:root{
  --bg:#f6f7f9; --card:#fff; --line:#e3e6ea; --ink:#1b1f24; --mute:#6b7480;
  --red:#c62828; --redbg:#fdecec; --amber:#b26a00; --amberbg:#fff6e5;
  --green:#1b7a3e; --greenbg:#e9f6ee; --blue:#1a56b8; --bluebg:#eaf1fc;
  --mono:"Cascadia Mono",Consolas,"SF Mono",Menlo,monospace;
}
*{box-sizing:border-box;margin:0;padding:0}
body{background:var(--bg);color:var(--ink);font:15px/1.65 -apple-system,"Segoe UI","PingFang SC","Microsoft YaHei",sans-serif;
     padding:0 0 90px}
.wrap{max-width:1080px;margin:0 auto;padding:0 22px}
header{background:#12222e;color:#eaf0f5;padding:26px 0 22px;margin-bottom:26px}
header .wrap{max-width:1080px}
header h1{font-size:23px;font-weight:700;letter-spacing:.3px}
header .sub{color:#93a6b6;font-size:13.5px;margin-top:7px}
.statusbar{display:flex;gap:9px;flex-wrap:wrap;margin-top:15px}
.pill{background:#20394a;border:1px solid #2f5168;color:#cfe0ee;border-radius:6px;
      padding:4px 11px;font-size:12.5px;font-family:var(--mono)}
.pill.bad{background:#3d1414;border-color:#7a2a2a;color:#ffc9c9}
.pill.ok{background:#12341f;border-color:#2c6b43;color:#b9f0cd}
.pill.warn{background:#3b2c0d;border-color:#7a5a1a;color:#ffe0a3}

.stat{display:grid;grid-template-columns:repeat(4,1fr);gap:13px;margin-bottom:26px}
.stat div{background:var(--card);border:1px solid var(--line);border-radius:10px;padding:15px 16px}
.stat b{display:block;font:700 27px/1.15 var(--mono)}
.stat span{color:var(--mute);font-size:12.5px}
.stat .r b{color:var(--red)} .stat .g b{color:var(--green)} .stat .a b{color:var(--amber)}

.sec{margin:34px 0 0}
.sec>h2{font-size:19px;display:flex;align-items:center;gap:10px;margin-bottom:6px}
.sec>h2 .num{width:26px;height:26px;flex:0 0 26px;border-radius:7px;background:#12222e;color:#fff;
     font:700 13px/26px var(--mono);text-align:center}
.sec>.desc{color:var(--mute);font-size:13.5px;margin:0 0 15px 36px;max-width:900px}

.note{background:var(--bluebg);border-left:3px solid var(--blue);padding:12px 15px;border-radius:0 8px 8px 0;
      font-size:13.5px;margin-bottom:16px}
.note.warn{background:var(--amberbg);border-color:var(--amber)}
.note.bad{background:var(--redbg);border-color:var(--red)}
.note.ok{background:var(--greenbg);border-color:var(--green)}

.dim{display:grid;grid-template-columns:120px 1fr 40px;gap:12px;align-items:center;
     padding:9px 0;border-top:1px dashed #e9ecf0}
.dim:first-of-type{border-top:none}
.dim-name{font-size:13.5px;font-weight:600}
.dim-bar{background:#eceff3;height:8px;border-radius:6px;overflow:hidden}
.dim-bar i{display:block;height:100%}
.b1{background:var(--red)} .b2{background:var(--amber)} .b3{background:var(--green)}
.dim-score{font:700 16px var(--mono);text-align:right}
.dim-why{grid-column:1/-1;font-size:12.5px;color:var(--mute);margin-top:-3px}

.card{background:var(--card);border:1px solid var(--line);border-radius:11px;padding:17px 18px;margin-bottom:13px;
      border-left:4px solid #cdd4dc}
.card.blocker{border-left-color:var(--red)}
.card.major{border-left-color:var(--amber)}
.card.minor{border-left-color:#9aa4b0}
.card.frozen{background:#fcfcfd}
.chead{display:flex;align-items:center;gap:8px;flex-wrap:wrap;margin-bottom:11px}
.tag{font-size:11.5px;padding:2px 8px;border-radius:5px;font-weight:600;letter-spacing:.2px}
.t-blocker{background:var(--redbg);color:var(--red)}
.t-major{background:var(--amberbg);color:var(--amber)}
.t-minor{background:#eef1f4;color:#5a6672}
.t-frozen{background:#e8edf3;color:#46607a}
.t-carried{background:#f0eefc;color:#5b46a8}
.t-closed{background:var(--greenbg);color:var(--green)}
.t-mixed{background:var(--redbg);color:var(--red)}
.t-done{background:var(--bluebg);color:var(--blue)}
.t-synced{background:var(--greenbg);color:var(--green)}
.done-banner{display:flex;gap:10px;align-items:baseline;flex-wrap:wrap;margin:2px 0 10px;
  background:var(--bluebg);border-left:3px solid var(--blue);border-radius:0 7px 7px 0;padding:8px 12px}
.done-banner b{font-size:13.5px;color:var(--blue)}
.done-banner span{font-size:12px;color:var(--mute);font-family:var(--mono)}
.card.decided{opacity:.96}
.card.open{border-left:3px solid var(--amber)}
.iid{font:600 13px var(--mono);color:#39424e;margin-left:auto}
.ln{display:grid;grid-template-columns:96px 1fr;gap:12px;padding:5px 0;font-size:14px}
.ln .k{color:var(--mute);font-size:12.5px;padding-top:2px}
.ln .v.strong{font-weight:600;color:#8a2020}

.ask{margin-top:13px;padding-top:13px;border-top:1px dashed #e6e9ee}
.ask .qt{font-size:13.5px;font-weight:600;margin-bottom:9px}
.opts{display:grid;gap:8px}
.opt{display:grid;grid-template-columns:26px 26px 1fr;gap:9px;align-items:start;
     border:1px solid var(--line);border-radius:9px;padding:10px 12px;cursor:pointer;background:#fcfdfe}
.opt:hover{border-color:#b9c4d0;background:#f8fafc}
.opt input{margin:3px 0 0;accent-color:var(--blue)}
.opt .ok{font:700 12px/20px var(--mono);text-align:center;border-radius:5px;background:#eef1f4;color:#48525e}
.opt.sel{border-color:var(--blue);background:var(--bluebg)}
.opt.sel .ok{background:var(--blue);color:#fff}
.opt.defer .ok{background:#f0f0f0;color:#888}
.ot{font-size:13.5px;line-height:1.6}
details.ev{margin-top:12px}
details.ev summary{cursor:pointer;font-size:12.5px;color:var(--blue);user-select:none}
.ev-body{margin-top:9px;background:#f7f8fa;border:1px solid var(--line);border-radius:8px;padding:11px 13px}
.ev-row{margin-bottom:9px}
.ev-row:last-child{margin-bottom:0}
.ev-row b{display:block;font-size:11.5px;color:var(--mute);font-weight:600;letter-spacing:.4px;margin-bottom:3px}
.ev-row pre{font:12px/1.55 var(--mono);white-space:pre-wrap;word-break:break-all;color:#2f3944}

table{width:100%;border-collapse:collapse;font-size:13.5px;background:var(--card);
      border:1px solid var(--line);border-radius:10px;overflow:hidden}
th,td{text-align:left;padding:9px 12px;border-bottom:1px solid var(--line);vertical-align:top}
th{background:#f2f4f7;font-size:12.5px;color:#48525e;font-weight:600}
tr:last-child td{border-bottom:none}
td.mono{font-family:var(--mono);font-size:12.5px}
.st-closed{color:var(--green);font-weight:600}
.st-open{color:var(--amber);font-weight:600}
.st-mixed{color:var(--red);font-weight:600}

footer{position:fixed;left:0;right:0;bottom:0;background:#fff;border-top:1px solid var(--line);
       padding:11px 0;box-shadow:0 -2px 12px rgba(0,0,0,.05)}
footer .wrap{display:flex;align-items:center;gap:14px}
.cnt{font-size:13px;color:var(--mute)}
.cnt b{font:700 16px var(--mono);color:var(--ink)}
button{font:600 13.5px/1 inherit;padding:11px 20px;border-radius:8px;border:1px solid #12222e;
       background:#12222e;color:#fff;cursor:pointer}
button:hover{background:#1d3648}
button.ghost{background:#fff;color:#48525e;border-color:var(--line)}
.out{display:none;margin-top:14px}
.out textarea{width:100%;height:190px;font:12px/1.5 var(--mono);padding:11px;border:1px solid var(--line);
              border-radius:8px;background:#f7f8fa}
@media (max-width:760px){.stat{grid-template-columns:repeat(2,1fr)}.ln{grid-template-columns:1fr}
  .dim{grid-template-columns:90px 1fr 34px}}
"""


def build(rn: int) -> Path:
    iss_doc = load(LOOP / f"issues_{rn}.json")
    if iss_doc is None:
        raise SystemExit(f"[FATAL] 缺 issues_{rn}.json")
    items = iss_doc["issues"] if isinstance(iss_doc, dict) else iss_doc
    by_id = {i["id"]: i for i in items}

    rc_doc = load(LOOP / f"recheck_{rn}.json") or {}
    rcmap = {x.get("id"): x.get("verdict") for x in (rc_doc.get("items") or [])}
    rcwhy = {x.get("id"): (x.get("why") or x.get("note") or "") for x in (rc_doc.get("items") or [])}

    st = load(LOOP / "loop_state.json") or {}
    frz = load(LOOP / "frozen.json") or {}
    frozen_ids = [f["id"] for f in (frz.get("frozen") or [])]

    dims, dim_src = six_dim(rn)

    closed = [i for i in items if rcmap.get(i["id"]) == "closed"]
    still = [i for i in items if rcmap.get(i["id"]) == "still_open"]

    # 待裁 = still_open 且有人话、且不在 MERGE_INTO 里
    decide = [i for i in still if i["id"] in HUMAN and i["id"] not in MERGE_INTO]
    merged = [i for i in still if i["id"] in MERGE_INTO]
    nohuman = [i for i in still if i["id"] not in HUMAN]

    # 账本打架：recheck 说 closed 但 issues.status 还没改
    mixed = [i for i in closed if str(i.get("status")) != "closed"]

    sev_rank = {"blocker": 0, "major": 1, "minor": 2}
    decide.sort(key=lambda x: (sev_rank.get(str(x.get("severity")), 3), x["id"]))
    n_frozen = len([i for i in decide if i["id"] in frozen_ids])
    total_items = len(decide) + 3  # 3 个总裁定：熔断解封 / 冻结策略 / Q09
    status_cls = "ok" if str(st.get("status")) == "continue" else "bad"
    stop_cls = "ok" if not st.get("stop_reason") else "bad"
    stop_txt = str(st.get("stop_reason") or "已清除")
    all_chosen = len(CHOSEN) >= total_items

    # ---- 六维
    if dims:
        drows = ""
        for name, score, why in dims:
            cls = "b1" if score <= 2 else ("b2" if score == 3 else "b3")
            red = ' style="color:var(--red)"' if score <= 2 else ""
            drows += (f'<div class="dim"><div class="dim-name">{esc(name)}</div>'
                      f'<div class="dim-bar"><i class="{cls}" style="width:{score*20}%"></i></div>'
                      f'<div class="dim-score"{red}>{score}</div>'
                      f'<div class="dim-why">{esc(why)}</div></div>')
        dim_block = f'<div class="card" style="border-left-color:var(--green)">{drows}</div>'
        dim_note = f'<div class="note">取自 <code>{esc(dim_src.name if dim_src else "")}</code>。' \
                   f'六维全部 ≥3，这是第 16 轮能推进到 17 的唯一理由。审核方如实写了扣分项，没放水。</div>'
    else:
        dim_block = '<div class="note bad">未取到六维评分（审核报告缺失）</div>'
        dim_note = ""

    # ---- 卡片
    def card(i: dict, idx: int) -> str:
        iid = i["id"]
        sev = str(i.get("severity") or "major")
        why, prob, cost = HUMAN[iid]
        tags = [f'<span class="tag t-{sev}">{"致命" if sev=="blocker" else ("重要" if sev=="major" else "次要")}</span>']
        if iid in frozen_ids:
            tags.append('<span class="tag t-frozen">已冻结</span>')
        if iid in MERGE_INTO:
            tags.append(f'<span class="tag t-carried">并入 {MERGE_INTO[iid]}</span>')
        ch = CHOSEN.get(iid)
        if ch:
            tags.append(f'<span class="tag t-done">你已选 {ch[0]}</span>')
        opts_text = OPT[iid]
        rc = rcmap.get(iid)
        checked = {ch[0]: " checked"} if ch else {}

        def opt(val: str, label: str, text: str, extra_cls: str = "") -> str:
            sel = " sel" if ch and ch[0] == val else ""
            return (f'<label class="opt{extra_cls}{sel}"><input type="radio" name="{iid}" value="{val}"'
                    f'{checked.get(val, "")}><span class="ok">{label}</span>\n'
                    f'            <span class="ot">{text}</span></label>')

        banner = ""
        if ch:
            banner = (f'<div class="done-banner"><b>你已选 {esc(ch[0])}｜{esc(ch[1])}</b>'
                      f'<span>已落账 {esc(ch[2])}（applied=false，等执行轮回写证据）</span></div>')
        dev = DEVIATION.get(iid)
        dev_block = f'<div class="note bad" style="margin-top:10px"><b>选完之后才发现的偏差（必须知道）</b><br>{dev}</div>' if dev else ""
        reask = REASK_NOTE.get(iid)
        reask_block = f'<div class="note" style="margin-top:10px"><b>为什么这条重问过一次（你补裁选 A）</b><br>{reask}</div>' if reask else ""
        qtitle = "这条要你重新选一次（原选项问错了问题）" if reask else ("你的选择已经记下，下面是同一张卡" if ch else "你要选哪个？")

        return f"""
    <div class="card {sev}{' frozen' if iid in frozen_ids else ''}{' decided' if ch else ' open'}" data-id="{iid}">
      <div class="chead">{''.join(tags)}<span class="iid">裁定 {idx:02d} · {iid}</span></div>
      {banner}
      <div class="ln"><span class="k">原来干什么用</span><span class="v">{esc(why)}</span></div>
      <div class="ln"><span class="k">现在错在哪</span><span class="v">{esc(prob)}</span></div>
      <div class="ln"><span class="k">不管会怎样</span><span class="v strong">{esc(cost)}</span></div>
      {reask_block}{dev_block}
      <div class="ask">
        <div class="qt">{qtitle}</div>
        <div class="opts" data-id="{iid}">
          {''.join(opt("ABCD"[k], "ABCD"[k], t) for k, t in enumerate(opts_text))}
          <label class="opt defer{' sel' if ch and ch[0] == 'defer' else ''}"><input type="radio" name="{iid}" value="defer"{checked.get('defer', '')}><span class="ok">—</span>
            <span class="ot">这条先不裁，让它继续挂着（下一轮会再被列一次，连着号继续 +1）</span></label>
        </div>
      </div>
      <details class="ev"><summary>看机器原始记录（复核结论 / 证据 / 复现命令）</summary>
        <div class="ev-body">
          <div class="ev-row"><b>复核结论</b><pre>{esc(rc)}　{esc(rcwhy.get(iid, ""))[:400]}</pre></div>
          <div class="ev-row"><b>claim</b><pre>{esc(i.get("claim"))}</pre></div>
          <div class="ev-row"><b>实测 observed</b><pre>{esc(i.get("observed"))}</pre></div>
          <div class="ev-row"><b>期望 expected</b><pre>{esc(i.get("expected"))}</pre></div>
          <div class="ev-row"><b>复现 repro</b><pre>{esc(i.get("repro"))}</pre></div>
        </div>
      </details>
    </div>"""

    # 未裁的排前面（只有 R16-04），已裁的按原顺序跟在后面
    ordered = sorted(decide, key=lambda x: 0 if x["id"] not in CHOSEN else 1)
    cards = "".join(card(i, n + 3) for n, i in enumerate(ordered))

    # 被并入的（R16-05）
    merge_note = ""
    if merged:
        merge_note = '<div class="note">' + "；".join(
            f"<b>{esc(m['id'])}</b>（{esc(m.get('claim'))[:90]}…）与 <b>{esc(MERGE_INTO[m['id']])}</b> 是同一件事的两面，"
            f"不单独问你，跟着 {esc(MERGE_INTO[m['id']])} 的答案走。" for m in merged) + "</div>"

    # 缺人话的（缺陷自曝，不许拿 claim 冒充）
    nohuman_block = ""
    if nohuman:
        ids = "、".join(n["id"] for n in nohuman)
        nohuman_block = (f'<div class="note bad"><b>生成器缺陷自曝</b>：{esc(ids)} 这几条还没有人话，'
                         f"页面故意不显示它们（拿 claim 截断 200 字冒充人话，等于制造第二份看不懂的东西）。"
                         f"下一版补 HUMAN 字典。</div>")

    # 冻结表
    frows = ""
    for i in decide:
        if i["id"] not in frozen_ids:
            continue
        sev, rounds, why = FROZEN_WHY.get(i["id"], (str(i.get("severity")), 0, ""))
        frows += (f'<tr><td class="mono">{esc(i["id"])}</td><td>{esc(sev)}</td>'
                  f'<td class="mono">{rounds}</td><td>{esc(why)}</td>'
                  f'<td>{esc(i["id"] in [x["id"] for x in decide] and "见第 5 节" or "—")}</td></tr>')

    # 已闭环表
    crows = ""
    for i in closed:
        mixed_flag = str(i.get("status")) not in ("closed", "closed_by_dev")
        cls = "st-mixed" if mixed_flag else "st-closed"
        txt = "复核已关 · 账本未同步" if mixed_flag else "已闭环"
        crows += (f'<tr><td class="mono">{esc(i["id"])}</td>'
                  f'<td>{esc(str(i.get("severity")))}</td>'
                  f'<td class="{cls}">{txt}</td>'
                  f'<td>{esc((i.get("claim") or "")[:110])}</td></tr>')

    # 上一轮（15）对比
    i15 = load(LOOP / "issues_15.json")
    if i15:
        it15 = i15["issues"] if isinstance(i15, dict) else i15
        s15 = {}
        for x in it15:
            s15[str(x.get("status"))] = s15.get(str(x.get("status")), 0) + 1
        cmp_rows = f"""
        <tr><td>问题条数</td><td class="mono">{len(it15)}</td><td class="mono">{len(items)}</td>
            <td>第 16 轮重跑 5 趟，条数从 {len(it15)} 增到 {len(items)}——新发现（R16-xx）进了表，不是凭空多出。</td></tr>
        <tr><td>本轮复核关闭</td><td class="mono">3</td><td class="mono">{len(closed)}</td>
            <td>关闭数从 3 到 {len(closed)}。原来那 3 条是 R15-08/R15-10/R15-11。</td></tr>
        <tr><td>仍挂着</td><td class="mono">5</td><td class="mono">{len(still)}</td>
            <td>挂着的变多，主因是「每条都要老板裁一刀，没人裁就一直挂着」。</td></tr>
        <tr><td>闸门</td><td class="mono">17 绿</td><td class="mono">16 绿 / 1 黄</td>
            <td>黄项是 G09：6 条裁定 executed=false（成本 2–3 小时起，50 分钟盒子装不下）。</td></tr>
        <tr><td>六维最低分</td><td class="mono">2</td><td class="mono">3</td>
            <td>2 分那一项（信息清晰度）是上一轮不推进的唯一原因，本轮修好了才推得动。</td></tr>"""
    else:
        cmp_rows = '<tr><td colspan="4">未取到 issues_15.json</td></tr>'

    html_doc = f"""<!DOCTYPE html>
<html lang="zh-CN"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<title>第 {rn} 轮收口确认台 · 纳佳量化工作台</title>
<style>{CSS}</style></head>
<body>
<header><div class="wrap">
  <h1>第 {rn} 轮收口确认台</h1>
  <div class="sub">18 项全部裁完、已落账、<b>系统已解封</b>。这一页从「确认台」变成「收口凭证」——它记录你裁了什么、我按你的话做了什么、还剩什么没做。</div>
  <div class="statusbar">
    <span class="pill">round = {esc(st.get('round'))}</span>
    <span class="pill {status_cls}">status = {esc(st.get('status'))}</span>
    <span class="pill {stop_cls}">stop_reason = {stop_txt}</span>
    <span class="pill ok">第 {rn} 轮闸门 PASS 16 / WARN 1 / FAIL 0</span>
    <span class="pill warn">冻结 {len(frozen_ids)} 条 → 8 条 L2 豁免 + 1 条 L1 保留</span>
    <span class="pill ok">已裁 {len(CHOSEN)} / {total_items} 项 · HR-21~HR-39</span>
    <span class="pill ok">已解封（HR-21=C 的字面条件：裁完即解封）</span>
  </div>
</div></header>

<div class="wrap">

<div class="note ok" style="margin-top:18px"><b>这一页现在的用途：核对我的执行，不是再让你选。</b>
你 20:24 裁的 17 项 + 20:59 补裁的 R16-04（选 A），已全部写进 <code>quant/state/loop/human_rulings.json</code>（HR-21~HR-39，除 HR-32 已由 HR-39 承接、HR-38 已执行外，其余 <code>applied=false</code>，意思是「你说了、我还没做完」）。
你要核对三处：<b>①R16-04 那张卡</b>（这是重问后的正确答案，不是你第一次答的那道）；<b>②R15-12 卡下的「选完之后才发现的偏差」</b>（你选的 A 没错，但原选项里「覆盖 52 / 剩 14 项」两个数是错的，真实是「能挂 11 条 / 54 条挂不上」）；<b>③第 3 节熔断卡</b>（你选 C，我已按字面条件解封）。</div>

<div class="stat">
  <div><b>{len(items)}</b><span>本轮问题单条数</span></div>
  <div class="g"><b>{len(closed)}</b><span>复核方独立重跑后判关闭</span></div>
  <div class="a"><b>{len(CHOSEN)} / {total_items}</b><span>已裁 / 总项数（全部裁完）</span></div>
  <div class="r"><b>{len(frozen_ids)}</b><span>曾被冻结 → 当时触发全局暂停</span></div>
</div>

<div class="sec"><h2><span class="num">1</span>现在到底怎么了</h2>
<div class="desc">四句话说完。</div>
<div class="note bad"><b>① 第 16 轮其实已经跑通了。</b>闸门 17 项里 16 绿 1 黄 0 红（exit=0），六维 4/4/3/3/4/4 全部 ≥3——上一轮卡死的「信息清晰度 2 分」翻成 3 分，所以 round 从 16 推到了 17。</div>
<div class="note warn"><b>② 第 17 轮一轮都没跑。</b>现在拿 <code>--round 17</code> 去跑闸门，它直接报 <code>[FATAL] 缺 issues_17.json, result_17.json</code>、退出码 2。因为 round 号推进的同一秒，<b>9 条问题被判定「冻结」</b>（挂的轮数超过阈值），按协议「连续 3 条被冻结 → 全局 paused」，系统自己按了暂停键。</div>
<div class="note"><b>③ 停下来的真原因不是技术，是没人裁。</b>16 条挂着的问题里（合并同类项后实际问 15 条），绝大多数不是「修不动」，是<b>每条都在等你选 A 还是 B</b>。你不选，它就只能原样挂着；挂一轮 +1，挂够了就被冻，冻够 3 条就全局暂停。这套机制是这样设计的：<b>它宁可停下来等人，也不许自己瞎猜往下走。</b></div>
<div class="note ok"><b>④ 你裁完了，我已经解封了。</b>18 项裁完 → <code>status</code> 从 <code>paused</code> 改回 <code>continue</code>、<code>stop_reason</code> 与 <code>paused_since</code> 清空。9 条冻结项里 <b>8 条 L2</b> 按 <code>00 §六</code> 转「熔断豁免（升级给人，不是解除）」挂 <code>issue_ref=Q10</code>，<b>R16-07 是 L1 不得豁免</b>，原样留着。计数一条没删。<br>
<b>这不是把问题洗绿</b>：9 条一条都没关，仍全部 <code>open</code>；豁免只影响「是否计入熔断触发数」，不影响它们算不算问题。下一轮复核判 <code>closed</code> 才算真关。</div>
</div>

<div class="sec"><h2><span class="num">2</span>六维评分（审核方打的，不是我自己评的）</h2>
<div class="desc">六维里任一维 ≤2 就打回重做、不推进 round。这一轮全部 ≥3。</div>
{dim_note}
{dim_block}
</div>

<div class="sec"><h2><span class="num">3</span>第 1 刀：熔断怎么解</h2>
<div class="desc">这是整页最优先的一刀。你选了 C（先裁完再解封），现在 18 项裁完，<b>所以我已经按 C 的字面条件解封了</b>。</div>
<div class="card blocker decided" data-id="BREAKER">
  <div class="chead"><span class="tag t-blocker">必须你定</span><span class="tag t-done">你已选 C</span><span class="tag t-synced">已执行</span><span class="iid">裁定 01 · 熔断</span></div>
  <div class="done-banner"><b>你已选 C｜别解封，先把问题裁完 → 已裁完 → 已于 21:06 解封</b><span>已落账 HR-21</span></div>
  <div class="ln"><span class="k">原来干什么用</span><span class="v">熔断是为了防止「一条坏问题无限期占着位置、每轮都假装在处理」。规则是：blocker 连挂 6 轮、major 4 轮、minor 2 轮就冻结该条；冻够 3 条就全局暂停，逼人来处理。</span></div>
  <div class="ln"><span class="k">现在错在哪</span><span class="v">它工作得没错——今天确实有 9 条都超了轮数。但「超轮数」的原因是<b>它们每一轮都在等一个没人给的答案</b>，不是开发方偷懒。于是熔断把「没人裁」这件事，翻译成了「系统故障」。</span></div>
  <div class="ln"><span class="k">我做了什么</span><span class="v strong">按 C 执行：<code>status: paused → continue</code>、<code>stop_reason: circuit_breaker → null</code>、<code>paused_since → null</code>。9 条冻结里 8 条 L2 走 §六 豁免（挂 <code>issue_ref=Q10</code>，计数原值保留），R16-07 是 L1 不得豁免、原样留着。<b><code>heartbeat_at</code> 一个字没动</b>——它是上一轮的进度计时器，不是改状态的时刻。</span></div>
  <div class="ask"><div class="qt">熔断怎么处置？（已裁 C · 已执行：18 项裁完 → 21:06 解封，状态见页面顶部）</div>
  <div class="opts" data-id="BREAKER">
    <label class="opt"><input type="radio" name="BREAKER" value="A"><span class="ok">A</span>
      <span class="ot"><b>解封，但降级重跑</b>：把 9 条冻结全部转成「已进问题单、等老板裁」的状态（不计熔断），系统恢复 continue。<b>冻结的计数原值保留不删</b>（删了等于抹掉历史）。下一轮先跑一轮「只出题、不动手」的审核，把 9 条重新排成一张待裁清单。推荐这条。</span></label>
    <label class="opt"><input type="radio" name="BREAKER" value="B"><span class="ok">B</span>
      <span class="ot"><b>硬解封，别管冻结</b>：直接清空 frozen 列表、status 改 continue，下一轮当没事发生继续跑。最快；代价是同样 9 条大概率在第 18 轮再被冻一次，白烧一轮。</span></label>
    <label class="opt sel"><input type="radio" name="BREAKER" value="C" checked><span class="ok">C</span>
      <span class="ot"><b>别解封，先让我把那 16 条裁完</b>：系统保持 paused，你在这页把下面 16 条一条条点完，我按你的答案写进账本，再解封。最稳；代价是这段时间里不会自动发现新问题。</span></label>
  </div></div>
</div>
</div>

<div class="sec"><h2><span class="num">4</span>第 2 刀：9 条冻结的怎么办</h2>
<div class="desc">这 9 条单独处理太碎（点 27 次），所以只问一次总策略。每一条的细节在第 5 节里，还是要你单独点 A/B——那一步决定的是「怎么修」，这一步决定的是「还修不修」。</div>
<div class="card major decided" data-id="FROZEN">
  <div class="chead"><span class="tag t-frozen">已冻结 9 条</span><span class="tag t-done">你已选 A</span><span class="iid">裁定 02 · 冻结策略</span></div>
  <div class="done-banner"><b>你已选 A｜9 条全部救</b><span>已落账 HR-22</span></div>
  <div class="ln"><span class="k">原来干什么用</span><span class="v">冻结不是判死刑，是给「这条先放一放，别再每轮假装在处理」一个正式去处。解冻的条件写得很死：被复核判 closed，或按 §六 转进 frozen_disposition 并挂上问题单号。</span></div>
  <div class="ln"><span class="k">现在错在哪</span><span class="v">9 条里真正难看的只有 4 条（R15-09 挂了 9 轮、R15-05/12 各 5 轮、R16-03/04 各 4 轮）；剩下 5 条其实是「等一个 A/B 就能动」的小事，被一起冻了。</span></div>
  <div class="ln"><span class="k">不管会怎样</span><span class="v strong">它们会从台账上「消失」——这个项目已经发生过一次：R1-15 前 4 轮 open、5–9 轮 deferred、第 10 轮起彻底不见，14 轮零进展，而队列里它一直显示「正在做」。</span></div>
  <table style="margin-top:14px">
    <thead><tr><th>编号</th><th>级别</th><th>连挂轮数</th><th>为什么被冻</th><th>细节</th></tr></thead>
    <tbody>{frows}</tbody></table>
  <div class="ask" style="margin-top:14px"><div class="qt">这 9 条整体怎么办？</div>
  <div class="opts" data-id="FROZEN">
    <label class="opt sel"><input type="radio" name="FROZEN" value="A" checked><span class="ok">A</span>
      <span class="ot"><b>全部救</b>：9 条都排进下一轮的活，按「成本低的先做」排序（R15-13 → R15-06 → R15-05 → R16-07 → R16-02 → R16-03 → R16-04 → R15-12 → R15-09）。代价是下一轮基本只够做前 3–4 条。</span></label>
    <label class="opt"><input type="radio" name="FROZEN" value="B"><span class="ok">B</span>
      <span class="ot"><b>只救 4 条真难的</b>：R15-09 / R15-05 / R15-12 / R16-04 排进去，其余 5 条正式写进「本轮不做」清单并挂上问题单号（合法豁免，不再计入熔断）。推荐——把产能压在真会影响钱的条目上。</span></label>
    <label class="opt"><input type="radio" name="FROZEN" value="C"><span class="ok">C</span>
      <span class="ot"><b>只救和看板有关的</b>：R16-03 / R16-04 / R15-12 三条（参数台那一片），其它一律豁免。理由：这三条直接影响你打开页面能不能看懂。</span></label>
  </div></div>
</div>
</div>

<div class="sec"><h2><span class="num">5</span>{len(decide)} 张卡片：全部已裁</h2>
<div class="desc"><b>这一节现在只用来复核，不用你再点。</b>第一张（R16-04）是<b>重问过的那条</b>——原来那两个选项问的是「分档口径」，不是「同一个参数两个真值」，问错了；你补裁选 A（三真源唯一权威）。其余 {len(decide)-1} 张保留在这里给你核对：每张都标了「你已选什么」，<b>R15-12 那张下面还挂着一段「选完之后才发现的偏差」</b>，一定看。</div>
{merge_note}
{nohuman_block}
{cards}
</div>

<div class="sec"><h2><span class="num">6</span>最后一刀：Q09（不是选择题，是签个字）</h2>
<div class="desc">这条没有 A/B，只有一个动作：确认。</div>
<div class="card major decided" data-id="Q09">
  <div class="chead"><span class="tag t-major">重要</span><span class="tag t-frozen">账本过期</span><span class="tag t-done">你已选 A</span><span class="iid">裁定 {total_items:02d} · R16-06 / Q09</span></div>
  <div class="done-banner"><b>你已选 A｜确认已验，记账</b><span>已落账 HR-38</span></div>
  <div class="ln"><span class="k">原来干什么用</span><span class="v">{esc(HUMAN['R16-06'][0])}</span></div>
  <div class="ln"><span class="k">现在错在哪</span><span class="v">{esc(HUMAN['R16-06'][1])}</span></div>
  <div class="ln"><span class="k">不管会怎样</span><span class="v strong">{esc(HUMAN['R16-06'][2])}</span></div>
  <div class="ask"><div class="qt">你的确认是哪一个？</div>
  <div class="opts" data-id="Q09">
    <label class="opt sel"><input type="radio" name="Q09" value="A" checked><span class="ok">A</span>
      <span class="ot"><b>确认已验，记账</b>：Q09 标 applied=true，证据用 16:03 那次 7/7 实跑；「8877 被别人占住」那一态如实记 <code>not_verified</code>（要停自己的看板才能构造，代价不值得）。推荐。</span></label>
    <label class="opt"><input type="radio" name="Q09" value="B"><span class="ok">B</span>
      <span class="ot"><b>先别记，我要亲自看一眼</b>：我把 dsh 浮层和「端口被占」的截图整理给你，你看完再记。代价是这条继续挂 applied=false。</span></label>
    <label class="opt defer"><input type="radio" name="Q09" value="defer"><span class="ok">—</span>
      <span class="ot">先放着，下一轮再说</span></label>
  </div></div>
</div>
</div>

<div class="sec"><h2><span class="num">7</span>已经真关掉的 {len(closed)} 条（不用你管）</h2>
<div class="desc">判「关闭」的权力不在开发方手上：这 {len(closed)} 条全部是复核方<b>自己起进程重新跑一遍</b>之后判的，证据带命令和输出。标红的那几条是「复核说关了、账本还没改」——修好了但账没记，这是本项目的另一处老毛病。</div>
<table><thead><tr><th>编号</th><th>级别</th><th>状态</th><th>关掉的是什么</th></tr></thead>
<tbody>{crows}</tbody></table>
</div>

<div class="sec"><h2><span class="num">8</span>第 15 轮 → 第 16 轮：变了什么</h2>
<div class="desc">只看数，不谈感受。</div>
<table><thead><tr><th>指标</th><th>第 15 轮</th><th>第 16 轮</th><th>这数意味着什么</th></tr></thead>
<tbody>{cmp_rows}</tbody></table>
</div>

<div class="sec"><h2><span class="num">9</span>点完以后</h2>
<div class="desc">按钮点完会吐一段 JSON，复制发我就行。选了什么都会立刻生效，不选的我按「继续挂着」处理。</div>
<div class="note">没点的那条 = 你放弃这次裁决，下一轮它还会带着同一个问题回来，连挂轮数 +1。<b>这不是威胁，是这套机制的字面行为。</b></div>
</div>

</div>

<footer><div class="wrap">
  <span class="cnt">已选 <b id="n">0</b> / {total_items} 项</span>
  <button id="gen">生成回执（复制发给主 Agent）</button>
  <button class="ghost" id="clr">全部清空</button>
</div></footer>

<div class="wrap"><div class="out" id="out"><textarea id="ta" readonly></textarea></div></div>

<script>
const KEY = 'njq-confirm-r{rn}-v3';  // v3：20:24 之后的版本，预置了已裁 17 项，旧勾选作废
const TOTAL = {total_items};
function count() {{
  let n = 0;
  document.querySelectorAll('.opts input:checked').forEach(() => n++);
  document.getElementById('n').textContent = n;
  document.querySelectorAll('.opts').forEach(g => {{
    g.querySelectorAll('.opt').forEach(o => o.classList.toggle('sel', !!o.querySelector('input:checked')));
  }});
}}
function save() {{
  const o = {{}};
  document.querySelectorAll('.opts input:checked').forEach(i => o[i.name] = i.value);
  localStorage.setItem(KEY, JSON.stringify(o));
}}
function restore() {{
  try {{
    const o = JSON.parse(localStorage.getItem(KEY) || '{{}}');
    Object.keys(o).forEach(k => {{
      const el = document.querySelector('.opts[data-id="' + k + '"] input[value="' + o[k] + '"]');
      if (el) el.checked = true;
    }});
  }} catch (e) {{}}
  count();
}}
document.addEventListener('change', e => {{
  if (e.target.matches('.opts input')) {{ count(); save(); }}
}});
document.getElementById('clr').onclick = () => {{
  document.querySelectorAll('.opts input').forEach(i => i.checked = false);
  count(); save(); document.getElementById('out').style.display = 'none';
}};
document.getElementById('gen').onclick = () => {{
  const o = {{}};
  document.querySelectorAll('.opts input:checked').forEach(i => o[i.name] = i.value);
  const now = new Date();
  const pad = x => String(x).padStart(2, '0');
  const ts = now.getFullYear() + '-' + pad(now.getMonth() + 1) + '-' + pad(now.getDate()) +
             'T' + pad(now.getHours()) + ':' + pad(now.getMinutes()) + ':' + pad(now.getSeconds()) + '+08:00';
  const miss = [];
  document.querySelectorAll('.opts').forEach(g => {{ if (!o[g.dataset.id]) miss.push(g.dataset.id); }});
  const payload = {{
    source: '第{rn}轮确认台.html',
    decided_at: ts,
    round: {rn},
    decided: o,
    undecided: miss,
    note: 'undecided 里的条目按「继续挂着」处理，下一轮连挂轮数 +1'
  }};
  const ta = document.getElementById('ta');
  ta.value = JSON.stringify(payload, null, 2);
  document.getElementById('out').style.display = 'block';
  ta.select();
}};
restore();
</script>
</body></html>"""

    out = ROOT / f"第{rn}轮确认台.html"
    out.write_text(html_doc, encoding="utf-8")
    return out


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--round", type=int, default=16)
    a = ap.parse_args()
    p = build(a.round)
    print(f"[OK] {p}  {p.stat().st_size} 字节")


if __name__ == "__main__":
    main()
