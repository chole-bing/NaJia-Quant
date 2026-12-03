import os, shutil, re, sys

# R11-04 / DR11-01=A（2026-11-25）：
#   旧版 src 指向仓外 `因子工厂\05-提示词`，那份上游里仍留着 5 行早已作废的自检总数/组数，
#   于是任何人跑一次本脚本，刚清干净的交付包立刻回退 —— 真值源其实一直在仓外。
#   现在 src 收紧到仓内单一源（_AGENT-LOOP/contracts/05-提示词），
#   BASES 只保留仓内 交付包（删掉仓外第二项，不再双写），
#   并在末尾自检「重建后仓内旧数字必须 0 命中」，命中即 exit 2。
#   改前原件已备份到 E:\_NAJIA_ARCHIVE\round11_rebuild\。
ROOT = r"E:\Deepseek Harness Project\纳佳量化工作台"
src  = os.path.join(ROOT, "_AGENT-LOOP", "contracts", "05-提示词")

# `00-先看这个.md` 是手工维护的手册，不在本脚本范围；
# `W8-验收/03-golden_case.json` 由脚本外的流程放入，本脚本只覆盖同名文件、不删目录内其它文件，故会保留。
BASES = [
    os.path.join(ROOT, "交付包"),
]

S = [
 ("W0-主控", ["P0-公共宪法.md", "P-X-多代理调度.md"], """【这个窗口是干什么的】调度室。派活、汇总、决定要不要起对手团队。它自己不写代码。
【怎么用】
1. 发 01-P0-公共宪法.md（整份）
2. 发 02-P-X-多代理调度.md（整份）
3. 说：你是调度台，不写代码不跑数据。先读 P0，然后输出当前待办清单：哪份卡还没跑、按什么顺序跑。
【你在这里干什么】每次开新窗口前让它生成 state/context_brief.md（≤2KB）；它说要起对手团队时你点头；改任何决策都在这里改。
【做完交给谁】不产出文件，只产出待办清单和状态简报。
"""),
 ("W1-数据", ["P0-公共宪法.md", "P1-数据层.md"], """【这个窗口是干什么的】把 ETF 日线、换手率、跟踪指数落成 4 个文件。所有屏的地基。
【怎么用】
1. 发 01-P0-公共宪法.md
2. 发 02-P1-数据层.md
3. 说：按任务卡执行。做完用卡里的汇报格式回我。没做完就说没做完，不要写"基本完成"。
【你只核对这四个数】
  etf_list 1640 行 / etf_daily 合计 1,531,798 行（train 712,503 + test 819,295）/ turn 空值 <5% / 510300 @2026-11-13 close=4.0830 turn=1.857471
【做完交给谁】四个 parquet 就位后，把 _manifest.json 的 sha256 记下来，再开 W2。
"""),
 ("W2-挖掘", ["P0-公共宪法.md", "P-A-因子挖掘.md", "P-X-多代理调度.md"], """【这个窗口是干什么的】A 屏的后端。跑因子挖掘，出 official 包。
【怎么用】
1. 发 01-P0-公共宪法.md
2. 发 02-P-A-因子挖掘.md
3. 说：先只做 P-A.1 池构建和 P-A.2 引擎自检，做完停下等我确认，不要一口气跑 50 轮。
【为什么分段】池子中位数不在 40–100 只之间，后面 50 轮全白跑。
【你在这里干什么】
  池子中位数 40–100 才放行 → 自检要 8/8 → 每 5 轮只看 trials 计数不看收益 → 出包前让它起 3 个评委
【最容易骗你的】trials 行数比实际回测次数少。每次核对 SELECT count(*) FROM trials。
"""),
 ("W3-转换", ["P0-公共宪法.md", "P-B-通达信转换.md", "P-X-多代理调度.md"], """【这个窗口是干什么的】B 屏的后端。把通达信公式变成能回测的策略。
【怎么用】
1. 发 01-P0-公共宪法.md
2. 发 02-P-B-通达信转换.md
3. 说：先只做 P-B.1 画图剥离，把我下面这段公式剥完给我看剩余变量清单，不要直接翻译。
4. 粘贴你的指标源码
【为什么先看剥离】这是唯一能提前发现"这公式根本没法转"的时机。
【你在这里干什么】勾买卖条件（人的活）→ 看一致率是否 ≥90% → 出包前让它起 1 个红队
"""),
 ("W4-盘感", ["P0-公共宪法.md", "P-C-盘感转策略.md", "P-X-多代理调度.md"], """【这个窗口是干什么的】C 屏的后端。把一段大白话想法变成能回测的策略。
【怎么用】
1. 发 01-P0-公共宪法.md
2. 发 02-P-C-盘感转策略.md
3. 说：先加载策略类型让我选，然后一轮问一个问题。我的想法是：<用大白话说，越随意越好>
【你在这里干什么】老实回答，别敷衍；答完看它有没有重复问已答过的；生成后看 config.json 里 assumed 字段有几个，超过 3 个说明你描述太糙。
"""),
 ("W5-风控", ["P0-公共宪法.md", "P-D-风控网关.md", "P-X-多代理调度.md"], """【这个窗口是干什么的】D 屏的后端。接 34 个数据源、算 F 因子、出交易指令表。
【怎么用】
1. 发 01-P0-公共宪法.md
2. 发 02-P-D-风控网关.md
3. 说：先做第三节（34 源接入 + _probe 自检），把 34 行探测结果给我，不要开始算 F 因子。
【为什么先探测】34 个源里必然有几个不通。先知道哪些不通，后面才不会把"没数据"当成"没触发"。
【你在这里干什么】确认 f_dry_run=true 且 f_total 全是 1.0；抽一行手算乘积；它只出 CSV，绝不下单。
"""),
 ("W6-复盘", ["P0-公共宪法.md", "P-E-绩效复盘.md"], """【这个窗口是干什么的】E 屏的后端。算绩效、判健康度、回喂给 D。
【怎么用】
1. 发 01-P0-公共宪法.md
2. 发 02-P-E-绩效复盘.md
3. 说：先做纸面记账：读 quant/d/out/orders_*.csv 模拟成交。券商 CSV 和截图通道先留接口。
【你在这里干什么】每天丢截图；每周看 daily_review.md 第 2 节（D 的判断依据）；干预只由你点批准。
【红线】截图 OCR 永远不能触发自动干预，这条是代码级拦截。
"""),
 ("W7-界面", ["P0-公共宪法.md", "P-UI-七屏.md"], """【这个窗口是干什么的】全部 7 屏的前端。它不写业务逻辑。
【怎么用】
1. 发 01-P0-公共宪法.md
2. 发 02-P-UI-七屏.md
3. 说：先只做 / 和 /d 两屏，跑起来给我看，再做其余。技术栈硬约束：只用标准库 http.server。
【为什么最后做】接口没定就做界面，做完要返工。
【你在这里干什么】每屏点一遍，只看三件事：点了有没有反应 / 错了会不会白屏 / 红绿有没有反（涨必须红）。
"""),
 ("W8-验收", ["P0-公共宪法.md", "P-Z-公共验收.md", "P-X-多代理调度.md"], """【这个窗口是干什么的】审计员。跑 38 条检查，输出红黄绿报告。
【怎么用】
1. 发 01-P0-公共宪法.md
2. 发 02-P-Z-公共验收.md
3. 说：跑 38 条检查，输出红黄绿报告。C 组（测试集）单独强调。不要为了让报告变绿而改检查逻辑。
【你在这里干什么】看总判定（红就停手）；C 组任一条 FAIL 就把所有 official 包降 draft；人肉填角色评分。
"""),
]

for base in BASES:
    os.makedirs(base, exist_ok=True)
    for name, cards, opener in S:
        d = os.path.join(base, name)
        os.makedirs(d, exist_ok=True)
        for i, c in enumerate(cards, 1):
            shutil.copy2(os.path.join(src, c), os.path.join(d, "%02d-%s" % (i, c)))
        with open(os.path.join(d, "00-开场白.txt"), "w", encoding="utf-8") as f:
            f.write(opener)

print("done")
for base in BASES:
    print("==", base)
    for name, cards, _ in S:
        d = os.path.join(base, name)
        print("  ", name, "->", len(os.listdir(d)), "files")

# ---- 重建后自检（DR11-01=A 要求的末尾断言）--------------------------------
# 为什么必须机器查而不是靠人记得：旧数字回退过一次，就是从仓外上游写回来的。
OLD = re.compile("360\\s*项|368\\s*项|22\\s*组|23\\s*组")
hits = []
for base in BASES:
    for dp, dn, fn in os.walk(base):
        for f in fn:
            if not f.lower().endswith((".md", ".txt", ".py")):
                continue
            p = os.path.join(dp, f)
            try:
                s = open(p, encoding="utf-8").read()
            except Exception:
                continue
            for ln, line in enumerate(s.splitlines(), 1):
                if OLD.search(line):
                    hits.append(f"{os.path.relpath(p, base)}:{ln} {line.strip()[:60]}")
print("\n[自检] 重建后仓内旧数字命中 =", len(hits))
for h in hits[:10]:
    print("   -", h)
if hits:
    print("[自检] FAIL：重建把旧数字写回来了，见上（exit 2）")
    raise SystemExit(2)
print("[自检] PASS：仓内 0 命中")
