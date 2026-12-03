"""P-A · 变异规则（L1–L2，一律不改结构）。

概率（P-A 卡 §三 P-A.4，三项和 = 100%）：
  窗口跳档        40%   只能在 8 档之间跳，不许 ±1
  换算子          30%   同类之间（均值↔中值、std↔skew 这类）
  多窗口联合跳档  30%   表达式窗口数 >=2 时一次改两个以上

单窗口回退（必须实现）：表达式只有 1 个窗口时，第三项的 30% 落到空集
→ 整份归入第一项，实际概率 70 / 30 / 0。不写这个回退，实现者要么去抽
一个不存在的窗口直接报错，要么悄悄把概率改成 70/30 与文档声明不符。

禁止动作（概率 0，不参与归一化）：交叉、全新表达式。
保留策略（不是变异分支）：精英 top 5，每父代最多 3 子代。
"""
from __future__ import annotations

import random
from dataclasses import replace

from . import dsl

WINDOWS = sorted(dsl.WINDOWS)

# 换算子：必须同参数个数，且**必须真正改变因子排序**。
#
# 【为什么砍掉一批】第 5 轮后发现 78 条 trial 里大量 t_IC 一字不差，原因是：
#   · rank / zscore / min_max  三者互为单调变换 → Spearman 秩相关完全不变 → RankIC 不变
#     连 Top-5 选股都选同一批（都是取最大），对组合收益也零影响
#   · ts_mean / ts_sum / decay_linear 同窗口下 ts_sum = n × ts_mean，排序相同
#   · abs / sign：sign 只剩 -1/0/1，Top-5 恒取正值那批
# 这些替换消耗变异预算却产生等价因子，是「搜索空间假枯竭」的主因之一。
OP_SWAP = {
    "ts_std": ["ts_skew", "ts_kurt"],
    "ts_skew": ["ts_kurt", "ts_std"],
    "ts_kurt": ["ts_skew", "ts_std"],
    "ts_min": ["ts_max"],
    "ts_max": ["ts_min"],
    "ts_argmax": ["ts_argmin"],
    "ts_argmin": ["ts_argmax"],
    "ts_rank": ["ts_pctchange", "ts_delta"],
    "ts_pctchange": ["ts_rank", "ts_delta"],
    "ts_delta": ["ts_pctchange", "ts_rank"],
    "decay_linear": ["ts_mean"],   # 加权与等权不同（新值权重更大），保留单向
}

P_WINDOW = 0.40
P_OP = 0.30
P_MULTI = 0.30


def _windows(node: dsl.Node, acc: list[tuple]) -> list[tuple]:
    """收集所有带 window 的 Call：[(parent, index_in_parent, window)]。"""
    out: list[tuple] = []
    if isinstance(node, dsl.Call):
        if node.window is not None:
            out.append((node, node.window))
        for a in node.args:
            out.extend(_windows(a, []))
    return out


def _rebuild_with_windows(node: dsl.Node, mapping: dict[int, int],
                          counter: list[int]) -> dsl.Node:
    """按出现顺序（pre-order，与 _windows 一致）给每个 window 编号，命中 mapping 就替换。"""
    if not isinstance(node, dsl.Call):
        return node
    idx = None
    if node.window is not None:
        idx = counter[0]
        counter[0] += 1
    args = tuple(_rebuild_with_windows(a, mapping, counter) for a in node.args)
    window = mapping[idx] if (idx is not None and idx in mapping) else node.window
    return dsl.Call(node.func, args, window)


def _rebuild_with_ops(node: dsl.Node, target_idx: int, new_func: str,
                      counter: list[int]) -> dsl.Node:
    """pre-order 编号（与 dsl.walk 的调用顺序一致），命中 target 就换算子。"""
    if not isinstance(node, dsl.Call):
        return node
    idx = counter[0]
    counter[0] += 1
    args = tuple(_rebuild_with_ops(a, target_idx, new_func, counter) for a in node.args)
    if idx == target_idx:
        return dsl.Call(new_func, args, node.window)
    return dsl.Call(node.func, args, node.window)


def mutate(expr: str, rng: random.Random | None = None) -> str | None:
    """对一条表达式做一次变异，返回新表达式（可能 None = 无合法变异）。"""
    rng = rng or random.Random()
    ast = dsl.bind_windows(dsl.parse(expr), expr)
    wins = _windows(ast, [])
    n_win = len(wins)

    # 有窗口的算子是哪些
    calls = [n for n in dsl.walk(ast) if isinstance(n, dsl.Call)]
    swappable = [n for n in calls if n.func in OP_SWAP]

    if n_win >= 2:
        r = rng.random()
        kind = "window" if r < P_WINDOW else ("op" if r < P_WINDOW + P_OP else "multi")
    else:
        # 单窗口回退：multi 的 30% 整份归入 window → 70 / 30 / 0
        r = rng.random()
        kind = "window" if r < 0.70 else "op"

    if kind == "op":
        if not swappable:
            return None
        target = rng.choice(swappable)
        idx = calls.index(target)
        new_func = rng.choice(OP_SWAP[target.func])
        new_ast = _rebuild_with_ops(ast, idx, new_func, [0])
    else:
        if n_win == 0:
            return None
        k = 2 if kind == "multi" else 1
        idxs = rng.sample(range(n_win), min(k, n_win))
        mapping: dict[int, int] = {}
        for i in idxs:
            cur = wins[i][1]
            cand = [w for w in WINDOWS if w != cur]  # 不许 ±1 微调，只能换档
            mapping[i] = rng.choice(cand)
        new_ast = _rebuild_with_windows(ast, mapping, [0])

    s = str(new_ast)
    # 变异后必须仍过 DSL 全量校验，否则丢弃
    try:
        dsl.compile_expr(s, n_codes=None)
    except dsl.DSLError:
        return None
    return s


def breed(parents: list[str], n_target: int = 20, seed: int = 0,
          max_attempts: int = 600) -> list[str]:
    """精英 top-5 各变异出子代，补齐到 n_target 条（按 expr_hash 去重）。"""
    rng = random.Random(seed)
    out: list[str] = []
    seen: set[str] = set(dsl.expr_hash(p) for p in parents)
    attempts = 0
    while len(out) < n_target and attempts < max_attempts and parents:
        attempts += 1
        p = rng.choice(parents)
        m = mutate(p, rng)
        if not m:
            continue
        h = dsl.expr_hash(m)
        if h in seen:
            continue
        seen.add(h)
        out.append(m)
    return out[:n_target]
