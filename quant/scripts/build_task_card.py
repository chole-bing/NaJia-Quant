# coding: utf-8
"""机械生成 task_card 草稿：把「出题」从自由发挥变成可复算的脚本。

为什么写这个（前因）
--------------------------------------------------------------------------
第 33 轮的 `task_card_33.json` 只有 **8 条**，其中 5 条是「修检查器 / 补台账」这类小修，
零个功能闭环。发 8 条就只能做 8 条，闭环上限 12（v2.8.9 提到 24）永远够不着。
连续 6 轮闭环数：r28=15 → r29=4 → r30=3 → r31=2 → r32=9 → r33=0。

人工判断为什么靠不住：出题是每轮最贵也最容易偷懒的一步——它没有退出码。
只要没人卡它，8 条也能交差。所以这一步必须机械化，用「有据可查的活源」直接铺满卡片。

三条管道（对应 03 必读 I.2）
--------------------------------------------------------------------------
- P1 解冻：`state/loop/backlog_frozen.json` 里冻结的 major/minor（按 severity 降序）
- P2 包线：`c/packages` 每个**真实不同**的 `config_sha256` × 4 步（后端接口/契约落盘/反例/双签名）
  ⚠ 现测 12 个包只有 1 个 distinct sha，所以只能出 4 条，不是 48 条
- P3 新增：上一轮 issues 里的 blocker / major（还没被接管的）

外加 HR-44 强制的两类：`PT-`（运行时参数血缘）与 `TU-`（参数调优前置体检）。

用法
--------------------------------------------------------------------------
    python scripts/build_task_card.py --round 34            # 只打印体检表
    python scripts/build_task_card.py --round 34 --write    # 写 task_card_draft_34.json

退出码：0 = 达到目标条数 / 1 = 不够 / 2 = 输入缺失（说清缺哪个文件哪个字段）
本脚本**只出草稿**，不覆盖 `task_card_<NN>.json`：最终卡片仍由出题方写，
但条数不许少于草稿（03 元规则 33：条数不足判 underflow）。
"""
from __future__ import annotations

import argparse
import glob
import json
import os
import re
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SD = ROOT / "state" / "loop"

TARGET = 32          # 供给下限：活源少于这个数就必须先补活源，不许编
BATCH_MAX = 12       # 单轮「预计吃得下」的条数（v2.8.26；105 分钟 ÷ 8 分钟/条真交付 ≈ 13，取 12）
DETAIL_N = 12        # 详情层展开前 N 条＝BATCH_MAX（其余条目只给索引，按序补详情）

# v2.8.26（2026-12-02 09:00 · 老板回执 D1=A「全量上卡（121 条）」）
#
# 旧 CAP=36 的语义是「单轮最多闭环几条」，同时被用来**截断卡片**（P1 段有一行
# `if len(items) >= CAP - 4: break`）。实测后果：卡永远只有 40–56 条，而
# human_rulings 里 46 条裁定、backlog 里 26 条冻结项、issues 里 48 条未闭——
# 有 100+ 条真活从没同时出现在一张卡上，驱动只能看到「本轮配额内的那几十条」。
#
# 老板要的是「所有任务都放上去，每轮去解决所有任务」。正确实现不是把所有内容
# 原样塞进一个 JSON（实测 121 条 × 446 字 = 54k 字符，读卡就吃掉半截上下文），
# 而是**两层结构**：
#   index 层：全部条目的 id / severity / source / 一句话 / 引用键（全量可见，成本低）
#   detail 层：只展开前 DETAIL_N 条的完整 must_do + acceptance（一轮真吃得下的量）
# 驱动按 index 顺序吃，吃到第 13 条时按 detail_ref 去真源取详情——卡片只放指针，
# 内容仍以 issues / backlog / human_rulings 为唯一真源（结构性缺陷第 8 条）。
BATCH_MAX_NOTE = "不是上限，吃更多不罚；吃不到才是问题"

# I.2c 真实功能级活源：每条都能指到具体文件/命令，不是凑数文案
FUNC_SOURCES = [
    ("auto-ingest 交易日历触发", "新建 e/auto_ingest.py：交易日 15:00 后触发，按日期幂等，节假日跳过",
     "同一日期跑两次不重复抓（第二次 exit=0 且不落新行）；非交易日 exit=0 且日志写「非交易日跳过」", "R33-01"),
    ("auto-ingest 完整性闸门", "抓完后校验：标的数=预期、行数>0、日期覆盖当日、close 无空",
     "人为制造缺日 → exit!=0 且指名缺哪个标的哪天", "R33-01"),
    ("auto-ingest 限流退避", "对 Push2RateLimitError 做指数退避 + 分批；失败标的记录后重试",
     "注入限流异常 → 退避后成功；连续失败 → exit!=0 且列出失败标的", "R33-01"),
    ("auto-ingest 断点续抓", "落 state/ingest/<date>.json 记录已抓标的，重跑跳过已完成",
     "中途 kill 后重跑，已完成标的不重抓（日志可证）", "R33-01"),
    ("auto-ingest 串九步", "抓完串 daily_ext→frontier→九步→d/out，每步退出码即熔断",
     "任一步 exit!=0 时整链停并写明卡在第几步", "R33-01"),
    ("auto-ingest 台账落盘", "每次写 state/ingest/<date>.json：起点/终点/标的数/行数/各步退出码",
     "文件存在且字段齐全；缺字段 exit!=0", "R33-01"),
    ("auto-ingest 手工兜底拒绝", "禁止「手工抓一次就结案」：脚本必须能独立跑通并留台账",
     "删掉手工产物后重跑仍 exit=0", "HR-42"),
    ("策略注册表", "把 c/build.py:719 与 c/kh_plan.py:161 的 \"strategy_type\": \"ma_cross\" 硬编码改成读 accept/strategies.yaml",
     "注册表加 1 种策略 → 出包 strategy_type 随之变化；不读注册表时 exit!=0 指出缺哪个键", "M-C"),
    ("策略注册表参数化", "每种策略带自己的参数组，config_sha256 因策略不同而不同",
     "用两种策略各出 1 包 → distinct config_sha256 = 2", "M-C"),
    ("b 线建包", "修 b/package 作业使 b/packages 下产出 package.json（现为空目录）",
     "b/packages 下 ≥1 个 package.json，且能被 check.py 读到", "R32-B4"),
    ("b 线对拍门槛", "对拍 0.992 未达 X9 边界的原因定位到字段（不是「跑完了但没达标」）",
     "报告里给出 0.992 与阈值的差值来源，并指出是哪个字段导致", "R32-B5"),
    ("补 11-30 数据缺口", "补齐 11-27 的 2 个 skipped 与 11-28 缺的 8 步",
     "state/pipeline 下连续三个交易日 9/9 ok", "R30-01"),
    ("看板 13 动作入口", "界面每条作业能在 state/jobs 找到同 id 同 started_at 的记录（现全仓 0 处真实路由）",
     "13 个动作逐个点一遍，每个都能在 jobs 目录找到对应记录", "R33-04"),
    ("参数决策出处", "为 69 个参数回填 decision_ref，无裁定的显式标「未裁定·默认值」",
     "参数页能点开任一参数的决策出处；未裁定项单列", "R32-04"),
    ("看板 UI 令牌化", "nav_common.js / ask_widget.js / _start_failed.html 改用 tokens",
     "三处无硬编码色值；降级页如需豁免在 P-UI 契约登记", "R32-MOD-UI3"),
]

# HR-44 强制两条（03 元规则 32）
# R47 全量扫描修复：TU 的文案**不许再写死**，必须带本轮实测的不同配置份数。
# 旧实现把包池只有 1 份配置时的历史结论当成现状，每轮原样印进任务卡；
# 本轮实测 c/packages/P*/package.json 的 config_sha256 已有 12 个不同值，
# 属「对外数字最假」那一类（期望值=实测值，实际值=硬编码 1）。
def hr44_sources(dsha: int) -> list[tuple[str, str, str, str, str]]:
    if dsha > 1:
        tu = (f"先跑 distinct_pkg_sha；本轮实测 {dsha}>1，允许建参数网格；"
              f"报告须贴出 distinct_pkg_sha={dsha} 的实测输出（{dsha} 份不同配置）")
    else:
        tu = (f"先跑 distinct_pkg_sha；本轮实测 {dsha}≤1，**必须**在报告标 TU_BLOCKED "
              f"并写清原因（包池只有 {dsha} 份不同配置，不许拿复制包冒充扩池）")
    tu_acc = ("报告出现 TU_BLOCKED 或 distinct_pkg_sha>1 的实测输出，二者必居其一"
              f"（本轮实测 {dsha}）")
    return [
        ("PT", "PT-运行追踪最小闭环",
         "落 state/run_trace/<run_id>.json（steps[] + effective_params[]：路径→取值→source→callsite 文件:行）；"
         "看板「运行追踪」页可选 run_id 并反查某参数被哪步用走、与 accept/params.yaml 差在哪，无数据显式写「本次运行未记录」；"
         "一条反例：把 accept/params.yaml 改非法值 → trace 必须记 override 且该 run 标红，禁止静默回默认值",
         "check_run_trace.py exit=0；看板页面截图；反例 run 确实标红", "HR-44"),
        ("TU", "TU-调优前置体检", tu, tu_acc, "HR-44"),
    ]

SEV_ORDER = {"blocker": 0, "major": 1, "minor": 2}


def load(p: Path, required=True):
    if not p.exists():
        if required:
            print(f"[FATAL] 缺文件：{p}")
            sys.exit(2)
        return None
    try:
        return json.loads(p.read_text(encoding="utf-8-sig"))
    except Exception as e:
        print(f"[FATAL] 解析失败 {p}：{type(e).__name__}: {e}")
        sys.exit(2)


def distinct_pkg_sha() -> int:
    shas = set()
    for f in glob.glob(str(ROOT / "c" / "packages" / "P*" / "package.json")):
        try:
            d = json.loads(Path(f).read_text(encoding="utf-8-sig"))
        except Exception:
            continue
        ge = d.get("gate_extra") or {}
        s = (ge.get("Q11") or {}).get("config_sha256") or d.get("config_sha256")
        if s:
            shas.add(str(s))
    return len(shas)


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--round", type=int, required=True)
    ap.add_argument("--write", action="store_true", help="写 state/loop/task_card_draft_<NN>.json")
    ap.add_argument("--promote", action="store_true",
                    help="把已存在的 task_card_draft_<NN>.json 转正为 task_card_<NN>.json"
                         "（HR-95：闸门与耗时起点只认正式卡，禁止拿草稿当正式卡）")
    ap.add_argument("--check-formal", action="store_true",
                    help="只检查正式卡是否存在（driver 启动第一步用）。缺 → exit=1 并打印 stop_reason=missing_card")
    ap.add_argument("--state-dir", default=None, help="state/loop 目录（默认按脚本位置推），控制组测试用")
    args = ap.parse_args()
    NN = args.round
    global SD
    if args.state_dir:
        SD = Path(args.state_dir)

    backlog = load(SD / "backlog_frozen.json")
    queue = load(SD / "execution_queue.json")
    smap = load(SD / "supersede_map.json", required=False) or {}
    prev_issues = load(SD / f"issues_{NN - 1}.json", required=False)

    superseded = {k for k in smap if not str(k).startswith("_")}
    items = []
    seen_ids = set()
    seen_refs = set()
    dup_log = []        # 被跨管道去重吃掉的条目：(撞的键, 新 id, 已存在的 id)

    def norm_key(s):
        """把同一件事的不同 id 写法归一成一个身份键。

        v2.8.26 新增。病根（2026-12-02 实测 issues_47）：同一件事有 3–4 种 id：
            HR-89 / NF89-HR-89 / FIX-HR-89-NF89 / HR89-HR-89   → 全是同一件裁定
            PKG-SHA3 / FIX-PKG-SHA3                            → 同一个包
            PROBE-P11 / FIX-PROBE-P11                          → 同一条探针
        原来 `refs & seen_refs` 是**字符串交集**，`{"HR-89-HR89"} & {"NF89-HR-89"}` = 空，
        于是同一件事每轮都能出 2 张卡、账面记 2 次。全量上卡会把这个缺陷放大 100 倍。

        ⚠ 只处理**已实证的等价关系**，不做宽泛猜测。第一版实现用 `re.finditer("HR-?(\\d+)")`
        配 fallback，结果把 `HR-44-PT` / `HR-44-TU` 合并成 `HR-44`、把 `Y-*` 批次号
        `R33-01` 当成实体键 → 12 个包塌成 1 个、9 个功能级塌成 1 个。那是**假去重**，
        比重复更糟：它让活凭空消失。所以这里用 fullmatch 精确匹配四种已知写法。
        """
        s = str(s).strip()
        while s.startswith("FIX-"):
            s = s[4:]
        m = re.fullmatch(r"(?:HR-?(\d+)-NF(\d+)|NF(\d+)-HR-?(\d+)|HR(\d+)-HR-?(\d+))", s)
        if m:
            nums = {int(x) for x in m.groups() if x}
            if len(nums) == 1:                    # HR 号与 NF 号一致才合并；不一致说明是真两件事
                return f"HR-{nums.pop()}"
        return s

    # 已占用的身份键 → 首次占用它的 id（用于把重复项点名报出来，不静默吞掉）
    owner = {}

    def add(src, item_id, task, acceptance, issue_ids, sev="major", why=""):
        if item_id in seen_ids:
            dup_log.append((item_id, item_id, item_id))   # 同 id 重复
            return False
        k = norm_key(item_id)
        if k in owner:
            dup_log.append((k, item_id, owner[k]))
            return False
        seen_ids.add(item_id)
        owner[k] = item_id
        # ⚠ 不再拿 issue_ids 去重（v2.8.26）。实测反例：FUNC_SOURCES 里 7 个功能级
        # 全挂同一个批次号 R33-01，按 refs 去重会把 7 件不同的活合并成 1 件。
        # 引用号相同 ≠ 同一件事；身份只由 id 决定。
        items.append({
            "id": item_id,
            "source": src,
            "severity": sev,
            "task": task,
            "acceptance": acceptance,
            "issue_ids": issue_ids,
            "why_first": why or "按 03 必读 I.2 管道顺序取，离钱近的优先",
        })
        return True

    # P0 HR-44 两条：不许缺
    # R47：包 sha 实测值提到最前面算一次，HR-44 的 TU 文案与 P2 供给共用同一真源。
    dsha = distinct_pkg_sha()
    for prefix, tid, task, acc, ref in hr44_sources(dsha):
        # 引用键带上前缀：PT/TU 同属 HR-44 但**不是同一件事**，不许被去重逻辑吃掉
        add("HR-44", tid, task, acc, [f"{ref}-{prefix}"], "blocker",
            "老板 2026-11-30 19:57 新提需求，元规则 32 要求本轮必含")

    # P00 探针红条（v2.8.14 新增，**排在 backlog 之前**）：
    # 探针是唯一「只认事实不认声明」的活源，它报红说明产品真坏了。
    # 老管道按 backlog 取活 → backlog 是上一轮自己写的 → 永远在自己造的坑里转，
    # 所以探针红条必须插在 HR-44 之后、所有历史积压之前。
    probe_src = None
    probe_age_h = None
    for _cand in (SD / f"probe_report_{NN}.json",
                  SD / f"probe_report_{NN - 1}.json",
                  SD / "probe_report.json"):
        if _cand.is_file():
            probe_src = _cand
            probe_age_h = (time.time() - _cand.stat().st_mtime) / 3600.0
            break
    # 新鲜度闸（v2.8.33 · r56）：
    # 卡片上的 `PROBE-*` blocker 是拿这份报告生成的。报告一旦过旧，卡片就会把**早已转绿**
    # 的探针继续挂在 blocker 名单上——G26「挑软柿子」读的正是这份名单，于是「本轮有没有
    # 把 blocker 吃完」判的是一个不存在的洞。
    # 2026-12-03 r56 实测：task_card_56 里 PROBE-P12 标 RED，当场跑 p12 是 GREEN。
    # 所以：报告超过 6 小时 → 直接拒绝出卡（不许拿旧报告铺新卡），要求先 run_probes --write。
    # 豁免：NAJIA_ALLOW_STALE_PROBES=1（只用于复现历史卡片，会在卡片里留痕）。
    _STALE_H = 6.0
    if probe_src is not None and probe_age_h is not None and probe_age_h > _STALE_H:
        if os.environ.get("NAJIA_ALLOW_STALE_PROBES") != "1":
            print(f"[FAIL] {probe_src.name} 是 {probe_age_h:.1f} 小时前的（阈值 {_STALE_H}h）→ "
                  f"卡片会把早已转绿的探针继续挂成 blocker。先跑："
                  f"`python scripts/run_probes.py --round {NN} --write`", file=sys.stderr)
            return 3
        print(f"[WARN] 使用过期探针报告 {probe_src.name}（{probe_age_h:.1f}h，"
              f"NAJIA_ALLOW_STALE_PROBES=1 已豁免）")
    n_probe = 0
    if probe_src is not None:
        _pd = load(probe_src, required=False) or {}
        for _r in (_pd.get("results") or []):
            if not isinstance(_r, dict):
                continue
            if str(_r.get("verdict")) not in ("RED", "BROKEN", "BLOCKED"):
                continue
            _pid = str(_r.get("probe") or "")
            if not _pid:
                continue
            # v2.8.24 修（HR-95）：issue_ids 原为 `[_pid]`（如 "P06"），而 P3 从 issues 里
            # 取到的是 `PROBE-P06` —— 同一件事两种写法，`refs & seen_refs` 永远不交，
            # 于是同一条探针红既出 `PROBE-P06`（P00）又出 `FIX-PROBE-P06`（P3），开发方
            # 拿两张卡修同一个洞，账面还记两次。现统一成 issues 里的真实 id 形态。
            add("P00", f"PROBE-{_pid}",
                f"修探针 {_pid} 报出的问题：{str(_r.get('title'))[:80]}｜事实：{str(_r.get('fact'))[:160]}",
                f"重跑 `{_r.get('repro') or 'python scripts/run_probes.py'}` 必须退出 0 且该探针转 GREEN；"
                "若判为误报，须改探针并在探针文件里写明为什么原判据不成立（不许只改结论）",
                [f"PROBE-{_pid}"], "blocker",
                f"探针实测为 {_r.get('verdict')}，影响：{str(_r.get('impact'))[:80]}")
            n_probe += 1

    # P3 上一轮遗留 blocker/major（v2.8.26：取消 6 条上限，全量接管）
    #
    # ⚠ 关键：P3 跑在 P1/P2/P4/HR-FEED **之前**，而 `add()` 是「先到先占键」。
    # 若不跳过专用管道覆盖的前缀，P3 会先把 PKG-1..12、FUNC-01..09、HR-66..95 全部占住，
    # 于是 P2 一个包都出不来（12 个包凭空消失）、P4 的 9 个功能级全消失、46 条裁定全消失。
    # 实测会得到一张「48 条全是 FIX-xxx 的卡」——那不是全量，那是把其它四条管道全吃掉。
    # 所以这里必须显式跳过，不靠归一化兜底。
    _P3_SKIP = ("PKG-SHA", "FUNC-", "UNFREEZE-", "PROBE-", "PT-", "TU-")
    p3 = 0
    for it in (prev_issues or {}).get("issues") or []:
        if not isinstance(it, dict):
            continue
        iid = str(it.get("id") or "")
        if not iid or iid in superseded:
            continue
        sev = str(it.get("severity") or "major")
        if sev not in ("blocker", "major"):
            continue
        if str(it.get("status") or "").lower() not in ("open", "doing"):
            continue
        # v2.8.23（2026-12-01 15:40 编排方）：禁 FIX 递归。
        # 病：上一轮生成的 FIX-xxx 若本轮仍是 open，再包一层就成 FIX-FIX-xxx。
        # 实测 task_card_43 已出现 `FIX-FIX-PROBE-P06`（2 层），且它的 task 文本被重复了 3 遍
        # 「修复 FIX-PROBE-P06：修复 FIX-PROBE-P06：修复 PROBE-P06…」——同一条活被记了三次，
        # 每轮都在「修上一次的修复」，真实缺陷一次都没动。
        # 治法：剥掉全部 FIX- 前缀取 base，id 恒为 FIX-<base>，第二次撞 id 就被 seen_ids 吃掉，
        # 结构上不可能再繁殖（不靠人记得别包两层）。
        _base = iid
        while _base.startswith("FIX-"):
            _base = _base[4:]
        if _base.startswith(_P3_SKIP):
            continue
        # NF<num>-HR-<num> 是「裁定未 applied」的镜像条，由 HR-FEED 出（文案含老板结论，更全）
        if re.fullmatch(r"(?:NF\d+-HR-\d+|HR-\d+-NF\d+)", _base):
            continue
        if add("P3", f"FIX-{_base}", f"修复 {_base}：{str(it.get('claim') or '')[:120]}",
               "给出可重跑命令 + 输出，证明 claim 描述的现象已消失；无法重跑须写 unverifiable 并说明",
               [iid], sev, "上一轮遗留阻塞项，不修会继续污染主表"):
            p3 += 1

    # P4 功能级活源（I.2c）：**留固定席位**，至少 8 条。
    # 为什么必须前置：若让它排在 backlog 之后，24 个格子会被「修检查器/补台账」占满，
    # 于是又回到 r33 那种「闭环了不少、产品状态没变」的老路。老板要的是能看见的东西。
    p4 = 0
    for name, task, acc, ref in FUNC_SOURCES:
        if add("P4", f"FUNC-{p4+1:02d}", f"{name}：{task}", acc, [ref], "major",
               "功能级活源（03 必读 I.2c），能改变产品状态、老板可见"):
            p4 += 1
        if p4 >= 10:
            break

    # P1 解冻 backlog（severity 降序，v2.8.26：全量解冻，不再按格子上限截断）
    bf = sorted((backlog.get("items") or []),
                key=lambda x: SEV_ORDER.get(str(x.get("severity")), 9))
    p1 = 0
    for it in bf:
        iid = str(it.get("id") or "")
        if not iid or iid in superseded:
            continue
        sev = str(it.get("severity") or "major")
        try:
            opened = int("".join(c for c in iid.split("-")[0] if c.isdigit()) or 0)
        except ValueError:
            opened = 0
        if add("P1", f"UNFREEZE-{iid}",
               f"解冻并修复 {iid}（{it.get('area') or '?'}）：{str(it.get('claim') or '')[:120]}",
               "反例测试：修复前 exit!=0 / 修复后 exit=0；证据写 evidence 文件并回写 backlog_frozen 的 unfrozen_at_round",
               [iid], sev,
               f"冻结于 {it.get('frozen_at') or '?'}，已挂约 {max(NN - opened, 0)} 轮"):
            p1 += 1

    # P2 包线：distinct_sha × 4 步（dsha 已在 main 开头实测，此处复用，不重复扫盘）
    steps = ["后端接口可调用", "数据与契约落盘", "反例测试", "出包与双 sha 签名"]
    p2 = 0
    # v2.8.23（2026-12-01 15:40 编排方 · 老板原话「把大量待办压到任务中，而不是每次解决很小的问题」）
    #
    # 原来：1 个包拆 4 条（后端 / 契约 / 反例 / 双 sha），12 个 distinct sha = 48 条，占卡 59%。
    # 实测后果（r40）：那 12 条 PKG-SHA 全部只做到 1/4 步 →「本轮新完成包线交付 = 0 个」；
    #   一轮 12 分钟干 9 件等效 = 9 个半步，账面 9 件、交付 0 个包。
    #   这不是产能问题，是粒度问题：把一件事切成四份，做三份也换不来半个可交付物。
    #
    # 现在：1 包 1 条「批任务」，验收内列 4 项，做一半即整条不算完成。
    #   同样的 12 分钟做 9 件 = 9 个完整包（不是 9 个 1/4 步）。
    # ⚠ 不许把这条改回去：若某轮报告出现「PKG-SHA7-2」这类带 -N 后缀的 id，说明有人在退版本。
    for k in range(dsha):
        add("P2", f"PKG-SHA{k+1}",
            f"包线交付（第 {k+1} 个不同配置，一轮内一次做完 4 项）：" + " → ".join(steps),
            "四项全过才算这条完成，缺一项整条不算（严禁把「做到第 2 步」报成闭环）："
            "① 后端接口可调用：给出 cmd + 真实输出；② 数据与契约落盘：文件路径 + 可回读命令；"
            "③ 反例测试：必须能失败，贴失败那次的输出（只证明能过不够）；"
            "④ 出包双 sha：与 config_sha256 一致，不一致须说明为何不同",
            ["PKG"], "major",
            f"P2 供给 = distinct_pkg_sha({dsha}) × 1 条批任务（内含 4 验收项）")
        p2 += 1

    # P0b HR-FEED 管道（v2.8.18 · HR-54）：老板新需求与「编排方越界债」必须进卡。
    # 以前只硬编码 HR-44 的 PT/TU 两条，其余裁定写进台账也不会进卡 —— 结果是
    # 「文件写了、闸门全绿、下一轮照跑，只是需求不在里面」，比没写更隐蔽。
    # 认法：human_rulings.json 里 applied=false 且 feeds_card=true 的条目，各出 1 条。
    n_feed = 0
    _rd = load(SD / "human_rulings.json", required=False) or {}
    _rl = _rd.get("rulings") if isinstance(_rd, dict) else _rd

    # v2.8.20：HR-FEED 必须分批 + 轮转。
    # 为什么：2026-12-01 老板一次提了 7 条需求，加上历史未销账的裁定共 19 条
    # 全部 feeds_card=true。若一轮全塞进卡，24 个格子里 19 条是裁定，
    # 摊到 37 分钟工时上 = 每件 2 分钟 → 每件都是浅做，「做了」等于「没做」。
    # 同时如果不轮转，永远是最前面那几条被反复入卡，后面的结构性轮不到，
    # 与 deferred 不进 consecutive_open 是同一类病（状态存在，无人计数它）。
    # 规则：按 batch 分批（第1批→第2批→第3批→待定），同批内按「上次入卡轮次」升序，
    # 每轮最多 FEED_LIMIT 条；入卡即记录轮次，下一轮自动轮到后面的。
    # 第0批（2026-12-01 15:15 编排方新增，HR-89）：只给「清账 / 堵漏」用，不给新需求用。
    # 为什么必须开这个口子：第1批现有 13 条 > 限额 12，同批内按 last_carded_round 升序排，
    # HR-87（G22 建闸门）连续被判在第 13 位挤出——而它正是用来拦「closed 装非交付条目」的。
    # 结果就是：拦污的闸门进不了卡，污继续进 closed，r42 违反 3 条、r43 违反 7 条。
    # 约束：第0批每轮建议 ≤3 条，且只允许装「把已经错记的账改对」的条目；
    # 把新功能需求标成第0批 = 插队，属元规则 41 禁止的「用速度换口径」。
    BATCH_W = {"第0批": -1, "第1批": 0, "第2批": 1, "第3批": 2, "待定": 3}
    # HR-85（老板 2026-12-01T11:54:35 拍板「提到 12 条」）：8 → 12。
    # 为什么改：41 条未执行裁定里 22 条该进卡，按 8 条/轮要 2.6 轮才轮完一遍；
    # r39 实测 HR-77（第1批）被轮转直接挤出，结构性轮不到。
    # ⚠ 必须说清：放宽上限只缩短「轮到」的等待，不提高「做完」的能力——
    # 卡片总条数 76 → 约 80，而每轮能闭环的仍是 20 条上下（CAP=24 从未达到）。
    # 若某轮 equivalent_closed 低于门槛，先怀疑「入卡太多导致每件浅做」，不许继续加条数。
    FEED_LIMIT = None   # v2.8.26（老板 D1=A 全量上卡）：None = 不限，46 条裁定全部进索引层
    _rot_p = SD / "hrfed_rotation.json"
    _rot_doc = load(_rot_p, required=False) or {}
    _rot = _rot_doc.get("last_carded_round") if isinstance(_rot_doc, dict) and isinstance(_rot_doc.get("last_carded_round"), dict) else {}
    _cand = []
    for r in (_rl or []):
        if not isinstance(r, dict) or r.get("applied") or not r.get("feeds_card"):
            continue
        rid = str(r.get("id") or "")
        if not rid:
            continue
        _bw = BATCH_W.get(str(r.get("batch") or "").strip(), 0.5)   # 无 batch 的历史债排在第1批之后、第2批之前：欠着的比新排期的更急
        _last = int(_rot.get(rid) or 0)
        _cand.append((_bw, _last, rid, r))
    _cand.sort(key=lambda t: (t[0], t[1], t[2]))

    # HR-118（老板 2026-12-03 回执：亲提的每轮先吃 2 条）：
    # v2.8.26 全量上卡解决了「不在卡里」，没解决「永远排不到」——46 条裁定全进索引后，
    # 老板 12-01 亲提的 HR-67/68/69/70/71/79 落在第 14–31 位，r45–r50 连续六轮零触碰。
    # 规则：最近一次提问批次内未 applied 的裁定按 id FIFO，每轮强制前移 2 条；
    # 被前移过的写进 boss_quota_rotation.json，下轮换下 2 条，不吃完不回头。
    BOSS_QUOTA = 2
    _bq_p = SD / "boss_quota_rotation.json"
    _bq_doc = load(_bq_p, required=False) or {}
    _bq_done = set(str(x) for x in (_bq_doc.get("forced") or []))
    _asked_pairs = [(str(x[3].get("asked_at") or ""), str(x[2])) for x in _cand]
    _latest_ask = max((a for a, _ in _asked_pairs), default="")
    # 优先吃老板点名的那批（boss_push_list.json），不是「时间上最新的一批」：
    # 实测反例：按最新批次选中的 HR-103 已被 P3 用另一 id 出题，去重后配额条目直接消失，
    # 等于老板亲提配额空转一轮。点名列表 FIFO 才能保证这批 UI 需求真的被前移。
    _push_p = SD / "boss_push_list.json"
    _push_doc = load(_push_p, required=False) or {}
    _push_ids = [str(x) for x in (_push_doc.get("ids") or [])]
    _asked_by_id = {rid: a for a, rid in _asked_pairs}
    _boss_cands = [rid for rid in _push_ids
                   if rid in _asked_by_id and rid not in _bq_done]
    if not _boss_cands:                       # 点名批次吃完后，回落到「最新批次」通用规则
        _boss_cands = sorted(rid for a, rid in _asked_pairs
                             if a == _latest_ask and rid not in _bq_done)
    _boss_forced = _boss_cands[:BOSS_QUOTA]
    # ⚠ 轮转台账只在 --write 时落盘：dry-run 试跑几次就把配额名额占掉，
    # 和 hrfed_rotation 的既有规矩一致（见本文件末段 _rot_doc 注释）。
    print(f"BOSS 配额：批次 {_latest_ask or '(无 asked_at)'}，本轮强制前移 {_boss_forced}")

    # v2.8.26：全量入卡后不存在「顺延」，保留变量只为兼容旧字段与打印
    _deferred_feed = 0
    _feed_dropped = []
    print(f"HR-FEED：未 applied 且 feeds_card=true 共 {len(_cand)} 条，全量入卡（v2.8.26 取消 12 条上限）")

    _feed_iter = _cand if FEED_LIMIT is None else _cand[:FEED_LIMIT]
    for _bw, _last, rid, r in _feed_iter:
        _rot[rid] = NN
        _before_add = len(items)
        prefix = str(r.get("card_prefix") or rid.replace("-", ""))
        _must_list = [str(m) for m in (r.get("must_do") or [])]
        must = "；".join(_must_list) or str(r.get("decision") or "")[:200]
        # 2026-12-01 15:18 编排方修：原实现只截 must[:400]，一条写全的裁定（如 HR-89 全文 1799 字、
        # 连 acceptance 共 4028 字）到执行方手上只剩 22%。「要求没传全」会被下一轮报成「没做」，
        # 这是「文件改了 ≠ 进程用了」的同类病：内容存在，消费者拿不到。
        # 修法：截断必须留指针，且指针要指到唯一真源（human_rulings.json 的该条），不许只说「详见文档」。
        _must_full_len = len(must)
        _acc_len = len(str(r.get("acceptance") or ""))
        if _must_full_len > 400:
            must = (must[:400]
                    + f"……【本条要求全文 {_must_full_len} 字，此处只显示前 400 字（{len(_must_list)} 条 must_do + "
                      f"{_acc_len} 字 acceptance）。执行前必须读原文："
                      f"quant/state/loop/human_rulings.json 里 id={rid} 的 must_do 与 acceptance 两个字段，缺一不可】")
        sev = "blocker" if rid in ("HR-44", "HR-54", "HR-55", "HR-56", "HR-57", "HR-87", "HR-89") else "major"
        _is_boss = rid in _boss_forced
        _boss_task = ("【本轮老板亲提配额·必须先做】" if _is_boss else "") + \
            f"[{rid}] {str(r.get('question') or '')[:90]}｜老板结论：" \
            f"{str(r.get('boss_answer') or r.get('decision') or '')[:120]}｜要求：{must[:400]}"
        _before_add = len(items)
        add("BOSS" if _is_boss else "HR-FEED", f"{prefix}-{rid}", _boss_task,
            str(r.get("acceptance") or "见 human_rulings.json 的 acceptance 字段"),
            [f"{rid}-{prefix}"], "blocker" if _is_boss else sev,
            ("老板 2026-12-03 回执：每轮先吃 2 条亲提需求（HR-118）" if _is_boss else
             f"裁定未 applied，feeds_card=true（元规则 32 / 40）"))
        # 老板配额条目若被跨管道去重吃掉（例如 P3 已用另一 id 出同一件事），
        # 必须把保留下来的那条**升格**，否则配额空转、这批需求继续轮不到。
        if _is_boss and len(items) == _before_add:
            _kept = owner.get(norm_key(f"{prefix}-{rid}"))
            for _it in items:
                if _it["id"] == _kept:
                    _it["source"] = "BOSS"
                    _it["severity"] = "blocker"
                    _it["task"] = "【本轮老板亲提配额·必须先做】" + _it["task"]
                    _it["why_first"] = "老板 2026-12-03 回执：去重后升格保留，配额不许空转（HR-118）"
                    break
        n_feed += 1
        # v2.8.24：add() 内部会按 id 去重，被吃掉的裁定**这轮就没进卡**，但旧文案只打印
        # 「入卡 12 条」而来源分布显示 9 条 —— 两个数打架，读者不知道少了 3 条、少了哪 3 条。
        # 一条裁定在轮转里排到了却因去重没进卡，等于白等一轮，必须点名。
        if len(items) == _before_add:
            _feed_dropped.append(rid)

    # 排序：blocker → major → minor；同类按 source 顺序。
    # P00（探针红条）排在最前：产品真坏了，比任何历史积压和功能需求都优先。
    src_order = {"P00": 0, "BOSS": 0.5, "HR-44": 1, "HR-FEED": 1.5,
                 "P3": 2, "P1": 3, "P2": 4, "P4": 5}
    items.sort(key=lambda x: (SEV_ORDER.get(x["severity"], 9), src_order.get(x["source"], 9)))
    for i, it in enumerate(items, 1):
        it["priority"] = i

    from collections import Counter
    cnt = Counter(x["source"] for x in items)
    sev_cnt = Counter(x["severity"] for x in items)
    N_ALL = len(items)
    N_DETAIL = min(DETAIL_N, N_ALL)

    # ---------- v2.8.26 两层结构 ----------
    # 老板 D1=A 要的是「所有任务都放上去」。原样塞 121 条完整内容 = 54k 字符，
    # 驱动读完卡就没余量干活了（实测每条 446 字）。所以拆两层：
    #   items  = 索引层：全量条目，每条只留 id/severity/source/120 字摘要（全量可见、成本低）
    #   detail = 详情层：前 N_DETAIL 条的完整 must_do + acceptance（一轮真吃得下的量）
    # 吃到第 13 条时按 detail_ref 去真源取详情，卡片本身只放指针（结构性缺陷第 8 条）。
    index_layer = []
    detail_layer = {}
    for it in items:
        _brief = re.sub(r"\s+", " ", str(it["task"])).strip()[:120]
        index_layer.append({
            "priority": it["priority"],
            "id": it["id"],
            "source": it["source"],
            "severity": it["severity"],
            "task": _brief,                     # 兼容旧消费者（G20 等按全文搜 id / 探针号）
            "issue_ids": it["issue_ids"],
            "detail": "inline" if it["priority"] <= N_DETAIL else "see detail_ref",
        })
        if it["priority"] <= N_DETAIL:
            detail_layer[it["id"]] = {
                "task": it["task"],
                "acceptance": it["acceptance"],
                "why_first": it["why_first"],
            }
    _expected_deferred = max(0, N_ALL - BATCH_MAX)
    _il = sum(len(json.dumps(x, ensure_ascii=False)) for x in index_layer)
    _dl = sum(len(json.dumps(x, ensure_ascii=False)) for x in detail_layer.values())
    _old = sum(len(json.dumps(x, ensure_ascii=False)) for x in items)

    print(f"=== task_card 草稿 round={NN}（v2.8.26 全量队列 + 两层结构）===")
    print(f"全量队列 {N_ALL} 条（这是**全部**已知待办，不再按 36 条截断）")
    print(f"详情已展开 {N_DETAIL} 条 / 其余 {N_ALL - N_DETAIL} 条只给索引，"
          f"按 priority 顺序吃到第 {N_DETAIL + 1} 条时去真源取详情")
    print(f"单轮预计吃得下 {BATCH_MAX} 条（{BATCH_MAX_NOTE}）")
    print(f"单轮闭环上限 {BATCH_MAX} 条 / expected_deferred {_expected_deferred} 条")
    print(f"读取成本：索引 {_il/1000:.1f}k + 详情 {_dl/1000:.1f}k = {(_il+_dl)/1000:.1f}k 字符"
          f"（若不分层，完整塞进去是 {_old/1000:.1f}k）")
    if _expected_deferred:
        print(f"[NOTE] 队列比一轮吃得多 {_expected_deferred} 条：这些**不是丢了**，"
              f"它们在下一轮会原样出现在同一位置（队列稳定，不经轮转）")
    print(f"来源分布：{dict(cnt)}")
    print(f"distinct_pkg_sha = {dsha}（P2 出 {p2} 条，1 包 1 条批任务）")
    _feed_actual = cnt.get("HR-FEED", 0)
    _fd = f"{_feed_actual} 条（全量）"
    if _feed_dropped:
        _fd += (f"；按「同一件事只出一张卡」跳过 {len(_feed_dropped)} 条 {_feed_dropped}"
                f" —— 它们已由 P3/P00/P2/P4 以别的 id 出题，不是丢了")
    print(f"backlog 解冻 {p1} 条 / 上轮遗留 {p3} 条 / 功能级 {p4} 条 / "
          f"HR-44 {cnt.get('HR-44', 0)} 条 / HR-FEED {_fd}")
    print(f"severity：{dict(sev_cnt)}")
    if dup_log:
        print(f"[DEDUP] 跨管道去重 {len(dup_log)} 条（同一件事多个 id，已合并为一条）：")
        for k, nid, existed in dup_log[:20]:
            print(f"        键 {k}：{nid} 与 {existed} 是同一件事，保留前者出题")

    if N_ALL < TARGET:
        print(f"[FAIL] 只有 {N_ALL} 条，低于下限 {TARGET}：活源不够，不许编，必须先补活源")
        rc = 1
    else:
        print(f"[PASS] {N_ALL} 条 ≥ 下限 {TARGET}")
        rc = 0

    if args.check_formal:
        _f = SD / f"task_card_{NN}.json"
        if _f.is_file():
            print(f"[OK] 正式卡存在：{_f.relative_to(ROOT)}")
            return 0
        print(f"[STOP] 正式卡缺失：{_f.relative_to(ROOT)} → stop_reason=missing_card")
        print("        禁止读 task_card_draft_*.json 当正式卡（HR-95）；先跑 --write 再 --promote")
        return 1

    if args.promote:
        _src = SD / f"task_card_draft_{NN}.json"
        _dst = SD / f"task_card_{NN}.json"
        if not _src.is_file():
            print(f"[FAIL] 草稿不存在：{_src.relative_to(ROOT)} → 先跑 --write")
            return 1
        _doc = json.loads(_src.read_text(encoding="utf-8"))
        _doc["promoted_from"] = _src.name
        _doc["promoted_at"] = __import__("datetime").datetime.now().astimezone().isoformat()
        _doc["promoted_note"] = ("正式卡=草稿全量队列转正（HR-95）。闸门 G26 与 "
                                 "round_elapsed_src 只认本文件；草稿仅供比对")
        _dst.write_text(json.dumps(_doc, ensure_ascii=False, indent=1), encoding="utf-8")
        print(f"已转正 {_dst.relative_to(ROOT)}（{_dst.stat().st_size/1000:.1f} KB，"
              f"{_doc.get('count')} 条）")
        return 0

    if args.write:
        out = SD / f"task_card_draft_{NN}.json"
        doc = {
            "round": NN,
            "schema": "v2.8.26-two-layer",
            "generated_by": "scripts/build_task_card.py",
            "policy": "全量队列（老板 2026-12-02 回执 D1=A）：所有已知活源全部进卡，不再按 CAP 截断；"
                      "items=索引层（全量，每条 120 字摘要）/ detail=详情层（前 "
                      f"{N_DETAIL} 条完整 must_do+acceptance）。吃到第 {N_DETAIL+1} 条时按 id 去真源取详情，"
                      "卡片本身只放指针，不承载第二份真源",
            "count": N_ALL,
            "detail_expanded": N_DETAIL,
            "batch_max": BATCH_MAX,
            "batch_max_note": BATCH_MAX_NOTE,
            "boss_quota": BOSS_QUOTA,
            "boss_forced_this_round": _boss_forced,
            "boss_quota_note": "老板亲提需求每轮强制前移 2 条（HR-118）；已前移的记入 "
                               "state/loop/boss_quota_rotation.json，下轮换下 2 条",
            "expected_deferred": _expected_deferred,
            # HR-95 ②：draft 必须同时带 close_cap 与 expected_deferred。r45 有、r53 丢了
            # （实测 draft_53.close_cap=None），是回归而不是没做。close_cap 与 batch_max
            # 同源，都是「一轮最多闭环几条」。
            "close_cap": BATCH_MAX,
            "close_cap_note": "单轮闭环上限；超出的顺延到下一轮，不进本轮 closed_count",
            "expected_deferred_note": "队列长度 − 单轮吃得下。这些**不是丢了**：队列稳定，下一轮原样出现在同一 priority 位置",
            "read_cost_chars": {"index": _il, "detail": _dl, "total": _il + _dl, "if_flat": _old},
            "distinct_pkg_sha": dsha,
            "by_source": dict(cnt),
            "by_severity": dict(sev_cnt),
            "deduped": [{"key": k, "dropped": nid, "kept": ex} for k, nid, ex in dup_log],
            "items": index_layer,
            "detail": detail_layer,
        }
        out.write_text(json.dumps(doc, ensure_ascii=False, indent=1), encoding="utf-8")
        print(f"已写 {out.relative_to(ROOT)}（{out.stat().st_size/1000:.1f} KB）")
        # 老板亲提配额轮转：只在 --write 时记，dry-run 不许占名额（HR-118）
        _bq_doc["forced"] = sorted(_bq_done | set(_boss_forced))
        _bq_doc["latest_ask"] = _latest_ask
        _bq_doc["note"] = ("HR-118 老板亲提配额轮转：每轮强制前移 boss_push_list.json "
                           "里的 2 条，写过的不重复前移")
        _bq_p.write_text(json.dumps(_bq_doc, ensure_ascii=False, indent=1), encoding="utf-8")
        # 轮转台账：只在 --write 时记，dry-run 不许污染（否则试跑几次就把位置占了）
        _rot_doc = {"_doc": "HR-FEED 轮转台账：rid -> 最近一次入卡的轮次。v2.8.26 起为全量入卡，"
                            "此台账仅作历史留痕，不再决定谁进卡。",
                    "last_carded_round": _rot}
        _rot_p.write_text(json.dumps(_rot_doc, ensure_ascii=False, indent=1), encoding="utf-8")
        print(f"已记 HR-FEED 轮转台账（{len(_rot)} 条，仅留痕）")

    return rc


if __name__ == "__main__":
    sys.exit(main())
