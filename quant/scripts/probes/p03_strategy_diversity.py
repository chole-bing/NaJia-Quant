"""P03 · 策略同质化：出包线到底是几个真策略，还是同一个包复制 N 份。

背景
----
`c/packages` 有 12 个包目录，看上去供给充足。但 12 个包的 `config_sha256` 只有 1 个
不同值 —— 它们是同一份配置复制 12 份只改了编号。于是：
  · 「12 包线 = 48 条任务」是假供给（真供给只有 4 条）
  · 参数调优没有对象（对同一份配置调参，得同一组数）
  · 策略分散度是 0，客户看到的「多策略组合」其实是一个策略

判据三条：
  1. distinct config_sha256 > 1（否则同质）
  2. 出包脚本里 `strategy_type` 不许是单一硬编码字面量（否则加多少包都是同一种策略）
  3. **distinct strategy_logic_sha > 1，且必须与 distinct strategy_type 一致**（内部编号 新增）

口径三条（内部编号 修订，老板 2026-12-01 00:36，**不改判据、只改怎么说**）
-----------------------------------------------------------------------
老板原话：「之前使用策略开发的功能确确实实是开发了两个策略，这两个策略就是用来测试用的。」

所以下面三句话必须同时成立，少一句都是错账：
  ① **已开发 2 套策略** —— 有代码、有参数、出包线真在用，不许说成「没有策略」；
  ② **用途 = test_scaffold** —— 是为了验证项目整体能跑通写的测试版，原理与技术尚未梳理；
  ③ **可交付生产 0 套** —— 不许把 ① 的数字对外当成「策略供给」卖给客户。

上一版接受标准写成「0 套生产策略」，容易被读成「压根没开发」，把成果抹掉了；
这一版把三分口径写进每轮 fact，两个数字同框出现，谁也盖不住谁。

第 3 条为什么必须加（2026-11-30 22:4x 人工确认「全部修理」）
-----------------------------------------------------------
内部编号 实测：12 个包 `config_sha256` 12 个不同、`strategy_sha256` 也 12 个不同 ——
但 `strategy_type` 只有 **2 种**（ma_cross 6 / breakout 6）。

原因是 `strategy_sha256 = sha256(strategy.py)`，而参数被嵌进了 strategy.py。
实测同策略两个包（0001 vs 0002）的 strategy.py **只差 8 行**：

    cfg_id        : 8d63942ed08d  →  40cd8b7045c7
    ENTRY_EXPR = "CROSS(MA(CLOSE,5),MA(CLOSE,20))"  →  "CROSS(MA(CLOSE,10),MA(CLOSE,30))"
    EXIT_EXPR  = "CLOSE<MA(CLOSE,20)"               →  "CLOSE<MA(CLOSE,30)"

策略逻辑一模一样，只把 MA 周期从 5/20 改成 10/30，两个 sha 就都变了。
**也就是说：只靠"distinct config_sha > 1"这条判据，换参数就能过，防不住凑数。**
这条探针存在的意义本来正是防凑数，所以必须加一条剥掉参数后再比的判据。

做法：把 strategy.py 里以 cfg_id / ENTRY_EXPR / EXIT_EXPR / CFG_ID / PARAMS 开头的行剔掉，
对剩余内容取 sha256。实测结果：ma_cross 6 个包全 = 1fe38617c9bd，breakout 6 个包全 =
290570a76eee → distinct = 2，与 distinct strategy_type = 2 完全吻合。方法有效。

注意：这一条**没有**设「逻辑哈希必须 ≥N」的数量门槛（因为该 N 是产品判定，
需要老板定 12 包到底该有几套策略）。它只保证两件事：
  · 逻辑哈希与策略类型必须一致（标了 3 种类型但只有 2 套代码 → 有包在撒谎 → RED）
  · **「N 个包 → M 套逻辑」必须写进 fact**，任何一轮报告都能看见真实分散度，
    不会被 `distinct config_sha256=12` 这个数字掩盖。
"""
from __future__ import annotations

import hashlib
import json
import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from _common import BLOCKED, GREEN, QUANT, RED, blocked, emit  # noqa: E402

REPRO = "python scripts/probes/p03_strategy_diversity.py"

# 剔掉「参数行」再取哈希。这份正则就是上面注释里解释的那三行差异。
# 用 ^\s* 锚行首：只剔独立的参数赋值行，不剔正文里偶然提到 ENTRY_EXPR 的地方。
_DROP_PARAM_LINE = re.compile(
    r"^\s*(?:#\s*cfg_id|ENTRY_EXPR|EXIT_EXPR|CFG_ID|STRATEGY_ID|PARAMS?)\b", re.IGNORECASE)


def _logic_sha(p: Path) -> str:
    """剥离参数后的策略逻辑哈希。参数变了哈希不变，逻辑变了哈希才变。"""
    body = [ln for ln in p.read_text(encoding="utf-8", errors="replace").splitlines()
            if not _DROP_PARAM_LINE.match(ln)]
    return hashlib.sha256("\n".join(body).encode("utf-8")).hexdigest()


def main() -> int:
    pkgs = sorted((QUANT / "c" / "packages").glob("*/package.json"))
    if not pkgs:
        return blocked("P03", "策略同质化", why="c/packages 下没有 package.json",
                       source="quant/c/packages", repro=REPRO,
                       impact="出包线供给与调优对象均无法评估")

    shas, ranks = set(), {}
    types, logics, classes = {}, {}, {}
    dup_of, counted = {}, {}
    by_sha: dict[str, list[str]] = {}
    for f in pkgs:
        d = json.loads(f.read_text(encoding="utf-8-sig"))
        ge = d.get("gate_extra") or {}
        q11 = ge.get("Q11") or {}
        s = q11.get("config_sha256") or d.get("config_sha256")
        shas.add(str(s))
        by_sha.setdefault(str(s), []).append(f.parent.name)
        dup_of[f.parent.name] = d.get("duplicate_of")
        counted[f.parent.name] = bool(d.get("supply_counted", True))
        ranks[d.get("rank")] = ranks.get(d.get("rank"), 0) + 1
        pkg = f.parent
        types[pkg.name] = str(d.get("strategy_type") or "")
        # 用途分级：缺失时是 unspecified —— 既不算 production，也不算「没开发」
        classes[pkg.name] = str(d.get("logic_class") or "unspecified")
        sp = pkg / "strategy.py"
        logics[pkg.name] = _logic_sha(sp) if sp.is_file() else f"__missing__{pkg.name}"

    n_logic = len(set(logics.values()))
    n_type = len(set(types.values()))

    # ── 三分口径（不改判据，只改怎么说）──
    # ① 已开发：剥参后逻辑哈希去重 —— 这是「真开发了几套策略」的唯一硬数字
    developed = n_logic
    # ② 用途：按 logic_class 分。同一套逻辑里只要有一个包没标 production，就不能算可交付
    logic_class_of_logic = {}
    for pkg, h in logics.items():
        logic_class_of_logic.setdefault(h, set()).add(classes[pkg])
    prod_logic = {h for h, cs in logic_class_of_logic.items() if cs == {"production"}}
    scaffold_logic = {h for h, cs in logic_class_of_logic.items()
                      if "test_scaffold" in cs and "production" not in cs}
    unreg_logic = {h for h, cs in logic_class_of_logic.items()
                   if "production" not in cs and "test_scaffold" not in cs}
    # ③ 可交付生产：只有显式标 production、且没有包同时标着 test_scaffold 的，才算
    prod_supply = len(prod_logic)

    class_cnt = {}
    for c in classes.values():
        class_cnt[c] = class_cnt.get(c, 0) + 1

    type_of_logic = {}
    for pkg, h in logics.items():
        type_of_logic.setdefault(h, set()).add(types[pkg])
    # 同一个逻辑哈希对应多种 strategy_type → 有包标错了类型（或代码没真换）
    mixed = {h[:12]: sorted(ts) for h, ts in type_of_logic.items() if len(ts) > 1}

    # 硬编码 strategy_type 的地方
    hard = []
    for rel in ("c/build.py", "c/kh_plan.py"):
        f = QUANT / rel
        if not f.is_file():
            continue
        for i, line in enumerate(f.read_text(encoding="utf-8", errors="replace").splitlines(), 1):
            if re.search(r'["\']strategy_type["\']\s*:\s*["\']([a-z_0-9]+)["\']', line):
                m = re.search(r'["\']strategy_type["\']\s*:\s*["\']([a-z_0-9]+)["\']', line)
                hard.append(f"{rel}:{i} → {m.group(1)}")

    # 判据 5（r53b 新增）：复制件必须自己承认是复制件。
    # 为什么：`distinct config_sha 20 / 包 24` 这个数，只要不点破，对外就还是「24 个包」。
    # 历史上 5 个包共用 d8464ddf27（12-01 连点三次「定稿」，每次都复用最新 config 落新目录），
    # 而 `check_pkg_pool_duplicates.py` 把它钉成「已知基线」——**知道不等于守住**。
    # 现在要求组内非主包必须带 duplicate_of + supply_counted=false，
    # 否则等于悄悄把 1 份配置当 2 份供给卖。
    undeclared = []
    for sha, names in by_sha.items():
        if len(names) < 2:
            continue
        owners = [n for n in names if not dup_of.get(n)]
        if len(owners) != 1:
            undeclared.append(f"{sha[:12]}: 主包数 {len(owners)}（{sorted(owners)}）")
            continue
        for n in names:
            if n == owners[0]:
                continue
            if dup_of.get(n) != owners[0] or counted.get(n):
                undeclared.append(f"{n} 指向 {dup_of.get(n)}、计入供给={counted.get(n)}")

    supply_pkgs = [n for n, c in counted.items() if c]
    dup_pkgs = [n for n, c in counted.items() if not c]

    # fact 必须把三分口径同时写出来。这是本探针最重要的一句话：
    # 只报 distinct config_sha（13）会让人以为有 13 套策略；
    # 只报 production（0）又会让人以为「压根没开发」——两种都是错账。
    type_cnt = {}
    for t in types.values():
        type_cnt[t] = type_cnt.get(t, 0) + 1
    fact = (f"包 {len(pkgs)} 个 → 已开发 **{developed} 套策略**（strategy_type {n_type} 种：{type_cnt}）；"
            f"用途分级：test_scaffold {len(scaffold_logic)} 套（测试脚手架）/ "
            f"production {prod_supply} 套（可交付）/ 未登记 {len(unreg_logic)} 套；"
            f"包级 logic_class 分布 {class_cnt}；"
            f"distinct config_sha256 = {len(shas)}；rank 分布 {ranks}；"
            f"供给口径：{len(pkgs)} 个包目录 / {len(shas)} 份不同配置 / "
            f"{len(supply_pkgs)} 个计供给 / {len(dup_pkgs)} 个复制件 {sorted(dup_pkgs)}；"
            f"strategy_type 硬编码 {len(hard)} 处 {hard}")
    actual_supply = len(shas) * 4

    # 判据 0（新增，防「两头糊」）：同一套逻辑不许既标 production 又标 test_scaffold。
    # 这不是在提高通过门槛 —— 现状 13 包全是 test_scaffold，不会触发；
    # 它挡的是「同一个策略，对客户说能交付、对内部说是测试版」这种两本账。
    both = {h[:12]: sorted(cs) for h, cs in logic_class_of_logic.items()
            if "production" in cs and "test_scaffold" in cs}
    if both:
        return emit("P03", RED, "同一套策略逻辑同时被标成 production 和 test_scaffold",
                    fact=fact,
                    expect="一套逻辑只能有一个用途分级",
                    actual=f"逻辑哈希 {both} 同时挂了两种用途",
                    source="quant/c/packages/*/package.json.logic_class",
                    repro=REPRO,
                    impact="对外说能交付、对内说是测试版 —— 两本账，"
                           "出问题时谁都不认；必须先定这一套到底算不算可交付")

    if len(shas) <= 1:
        return emit("P03", RED, "12 个包是同一份配置复制 N 份（假供给）",
                    fact=fact,
                    expect="distinct config_sha256 > 1",
                    actual=f"distinct = {len(shas)}；真实 P2 供给 = {len(shas)}×4 = {actual_supply} 条",
                    source="quant/c/packages/*/package.json gate_extra.Q11.config_sha256",
                    repro=REPRO,
                    impact="① 任务供给被虚报为 48 条（实际 4 条）；"
                           "② 参数调优没有对象，调同一份配置得同一组数；"
                           "③ 客户买到的「多策略」实际是一个策略")

    if len(hard) > 0 and len(set(h.split("→ ")[-1] for h in hard)) <= 1:
        return emit("P03", RED, "出包脚本把 strategy_type 硬编码成单一策略",
                    fact=fact, expect="strategy_type 来自策略注册表，可多种",
                    actual=f"硬编码 {hard}",
                    source="quant/c/build.py / quant/c/kh_plan.py",
                    repro=REPRO,
                    impact="无论注册多少包，产出的都是同一种策略，差异只体现在参数上")

    # 判据 4（内部编号 新增）：包上写的 strategy_type 必须在 templates/registry.yaml 里登记。
    # 为什么要有：登记表是「这个类型能不能被渲染」的唯一真源。台账里出现未登记的类型，
    # 说明包是手改出来的（绕过 render 校验），其 strategy.py 与 config 未必来自同一份模板。
    try:
        import yaml
        reg = yaml.safe_load((QUANT / "c" / "templates" / "registry.yaml").read_text(encoding="utf-8"))
        registered = set((reg.get("strategies") or {}).keys())
    except Exception as exc:                                     # noqa: BLE001
        return blocked("P03", "策略注册表读不了", why=str(exc),
                       source="quant/c/templates/registry.yaml", repro=REPRO,
                       impact="无法判断包上的策略类型是否真能被渲染")
    unreg = sorted({t for t in types.values() if t and t not in registered})
    if unreg:
        return emit("P03", RED, "包上出现了注册表里没有的策略类型",
                    fact=fact,
                    expect="strategy_type ⊆ registry.yaml::strategies（{0}）".format(sorted(registered)),
                    actual="未登记类型：{0}".format(unreg),
                    source="quant/c/packages/*/package.json.strategy_type",
                    repro=REPRO,
                    impact="这类包多半是手改出来的，绕过了 render 校验；"
                           "它声明的策略与实际代码未必是一回事")

    # 判据 3：逻辑哈希必须与策略类型一致。
    # 同一份策略代码被标成两种类型，等于「改了个名字就说是新策略」——这是比同质更隐蔽的造假。
    if mixed:
        return emit("P03", RED, "同一套策略代码被标成多种 strategy_type",
                    fact=fact,
                    expect="一个 strategy_logic_sha 只对应一种 strategy_type",
                    actual=f"逻辑哈希 {mixed} 各自对应多种类型",
                    source="quant/c/packages/*/strategy.py（剥离参数后取哈希）vs package.json.strategy_type",
                    repro=REPRO,
                    impact="台账上写着 N 种策略，实际是同一份代码换了标签；"
                           "客户拿到的「多策略组合」没有分散风险的作用")

    if n_logic <= 1:
        return emit("P03", RED, "策略逻辑只有一套（参数不同不算不同策略）",
                    fact=fact,
                    expect="distinct strategy_logic_sha > 1",
                    actual=f"剥参后逻辑哈希只有 {n_logic} 种",
                    source="quant/c/packages/*/strategy.py",
                    repro=REPRO,
                    impact="换参数能让 config_sha256 变化，但策略逻辑没变——"
                           "回撤会同步、分散度为零，等于一个策略配 12 组参数")

    # 判据 5：复制件必须自认身份（否则「24 个包」里有 4 个是同一份配置的复制）
    if undeclared:
        return emit("P03", RED, "包池里有未声明身份的重复配置（复制件冒充独立供给）",
                    fact=fact,
                    expect="同一 config_sha256 的组内，非主包必须 duplicate_of=主包 且 supply_counted=false",
                    actual="未声明：" + "；".join(undeclared[:6]),
                    source="quant/c/packages/*/package.json（duplicate_of / supply_counted）",
                    repro=REPRO,
                    impact="对外报「24 个包」，实际只有 20 份配置；"
                           "老板按包数量判断供给，会高估 4 份，且调参时对同一份配置调两遍")

    # 通过，但把「真实分散度 + 用途」写在结论里。
    # 这里刻意用「已开发 N 套 / 可交付 0 套」两个数字同框：
    # 不许用 config_sha 的数字冒充策略数，也不许用 production=0 抹掉已开发的事实。
    return emit("P03", GREEN,
                f"{len(pkgs)} 个包目录 = {len(supply_pkgs)} 份计供给配置（另 {len(dup_pkgs)} 个复制件已标身份）"
                f"，已开发 {developed} 套策略（用途 test_scaffold 测试脚手架），可交付生产 {prod_supply} 套",
                fact=fact,
                expect="distinct sha > 1、strategy_type 不单一硬编码、逻辑哈希与类型一致、用途分级不自相矛盾、复制件自认身份",
                actual=f"distinct config_sha {len(shas)} / 计供给 {len(supply_pkgs)} / "
                       f"复制件 {len(dup_pkgs)} / 已开发 logic_sha {developed} / "
                       f"production {prod_supply} / test_scaffold {len(scaffold_logic)} / "
                       f"strategy_type {n_type} 种 {type_cnt}",
                source="quant/c/packages（config_sha + 剥参 logic_sha + strategy_type + logic_class 四方对照）",
                repro=REPRO,
                impact="无硬缺陷；但对外只能称「已开发 " + str(developed) +
                       " 套测试用策略模板」，不得称「" + str(developed) + " 个策略」当卖点，"
                       "也不得称「没有策略」——两句话都是错账")


if __name__ == "__main__":
    sys.exit(main())
