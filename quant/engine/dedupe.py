"""P-A · 假设空间三层计数（D31，2026-11-16）。

病根：旧卡只说「族 = (主算子, 主字段) + IC 等价合并」，在嵌套表达式下无法机械执行，
于是两边各自语义归类，同一批 trial 给出两套族表（67 / 69 / 68 打架）。

三层，每层一条可执行规则，人不参与判断：

  L0 trial     = 一次回测。count(trials where status='done') = count(results)
  L1 唯一假设  = 表达式**骨架** sha256 去重
                 ① 解析 AST
                 ② 只剥【最外层连续的】截面算子链 rank / zscore / min_max
                    （对 RankIC 逐值零影响；截面算子在时序内部如 ts_mean(rank(close),5) → 不剥）
                 ③ 所有窗口值替换为 N
                 ④ 规范序列化 → sha256 前 16 位
  L2 族        = (主算子, 基础列集合) 分组
                 → 组内【只用数据】判 IC 序列逐点相同或互为相反数 → 并查集合并
                 → 族名形如 ts_max@close+ts_min@close

三条硬规则：
  ① sum(各 L2 族的 L1 计数) = L1 总数（差一条要落到具体 trial_id）
  ② L1 不可加（骨架跨轮会碰撞，只有全账本重跑才算）
  ③ 禁止语义归并（「时序动量」这类名字只许进自然语言，不许当族表第一列）

TODO(D31-待确认)：当前算子表里没有「非窗口的整数常量参数」。若将来引入
`quantile(x, 0.3)` 这类，③ 的「窗口抹 N」会把 0.3 一起抹掉 → 必须改成
「只抹 ts_* 的最后一个参数位」，否则会静默合并不同表达式。
"""
from __future__ import annotations

import hashlib
import re
from dataclasses import dataclass, field
from pathlib import Path

import numpy as np
import pandas as pd

from . import dsl

CROSS_OPS = {"rank", "zscore", "min_max"}
WINDOW_TOKEN = "N"

ROOT = Path(__file__).resolve().parents[1]
IC_DIR = ROOT / "runs" / "RUN-001" / "ic"


# ------------------------------------------------------------ 骨架 ----
def strip_outer_cross(node: dsl.Node) -> tuple[dsl.Node, int]:
    """只剥最外层连续的截面算子链，返回 (剥后 AST, 剥掉的层数)。"""
    n = 0
    while isinstance(node, dsl.Call) and node.func in CROSS_OPS:
        node = node.args[0]
        n += 1
    return node, n


def serialize(node: dsl.Node) -> str:
    """规范序列化：列名保留，常量（窗口）一律替换为 N。"""
    if isinstance(node, dsl.Column):
        return node.name
    if isinstance(node, dsl.Const):
        return WINDOW_TOKEN
    if isinstance(node, dsl.Call):
        return f"{node.func}({','.join(serialize(a) for a in node.args)})"
    raise TypeError(f"未知 AST 节点: {node!r}")


def skeleton(expr: str) -> str:
    """表达式骨架字符串（剥截面链 + 窗口抹 N）。"""
    ast, _ = strip_outer_cross(dsl.parse(expr))
    return serialize(ast)


def skeleton_hash(expr: str) -> str:
    return hashlib.sha256(skeleton(expr).encode("utf-8")).hexdigest()[:16]


# ------------------------------------------------------------ L2 分组 ----
def main_operator(expr: str) -> str:
    """剥掉截面链后 AST 中最外层的算子（就是主算子）。"""
    ast, _ = strip_outer_cross(dsl.parse(expr))
    if isinstance(ast, dsl.Call):
        return ast.func
    return "<leaf>"


def base_columns(expr: str) -> str:
    """表达式里所有基础列，字母序用 + 拼接。"""
    ast = dsl.parse(expr)
    cols = sorted({n.name for n in dsl.walk(ast) if isinstance(n, dsl.Column)})
    return "+".join(cols)


def base_key(expr: str) -> str:
    return f"{main_operator(expr)}@{base_columns(expr)}"


# ------------------------------------------------------------ 并查集 ----
class DSU:
    def __init__(self):
        self.p: dict[str, str] = {}

    def find(self, x: str) -> str:
        self.p.setdefault(x, x)
        while self.p[x] != x:
            self.p[x] = self.p[self.p[x]]
            x = self.p[x]
        return x

    def union(self, a: str, b: str) -> None:
        ra, rb = self.find(a), self.find(b)
        if ra != rb:
            self.p[rb] = ra

    def groups(self) -> dict[str, list[str]]:
        out: dict[str, list[str]] = {}
        for x in list(self.p):
            out.setdefault(self.find(x), []).append(x)
        return out


def ic_equivalent(a: pd.Series, b: pd.Series, tol: float = 1e-9,
                  min_overlap: float = 0.80, rho_min: float = 0.9995) -> bool:
    """两条 IC 序列是否等价。

    D33（2026-11-16）修正：卡里原来写「逐点相同或逐点互为相反数」，这句**不可执行**——
    `ts_max(close,20)` 与 `ts_min(close,60)` 的 IC 不可能逐点相反（窗口不同），
    能成立的只有整体 |ρ|≈1。所以判据改为序列级相关，不再要求逐点。

    顺带解释了 D28 那句「截面单调变换对 RankIC 逐值零影响」为什么是近似：
    rank 给并列值平均秩、zscore 保留并列的微小差异 → ties 处 IC 差 1e-4 量级。
    """
    x = a.to_numpy(dtype=float)
    y = b.to_numpy(dtype=float)
    if x.shape != y.shape:
        # 索引不同（不同交易日覆盖）时先按日期对齐
        a, b = a.align(b, join="inner")
        x = a.to_numpy(dtype=float)
        y = b.to_numpy(dtype=float)
        if x.size == 0:
            return False
    na, nb = ~np.isnan(x), ~np.isnan(y)
    m = na & nb
    shorter = min(int(na.sum()), int(nb.sum()))
    if shorter == 0 or m.sum() < min_overlap * shorter:
        return False
    xx, yy = x[m], y[m]

    # 快速路径：逐点相同 / 逐点相反
    if np.allclose(xx, yy, atol=tol, rtol=0):
        return True
    if np.allclose(xx, -yy, atol=tol, rtol=0):
        return True

    # 序列级相关（主判据，D33）
    if xx.std() == 0 or yy.std() == 0:
        return False
    rho = float(np.corrcoef(xx, yy)[0, 1])
    return abs(rho) >= rho_min


@dataclass
class Family:
    name: str
    keys: list[str]
    members: list[str] = field(default_factory=list)      # trial_id（L0）
    skeletons: list[str] = field(default_factory=list)    # 覆盖的 L1 骨架 hash
    t_best: float = float("-inf")

    @property
    def n_l0(self) -> int:
        return len(self.members)

    @property
    def n_l1(self) -> int:
        return len(set(self.skeletons))

    @property
    def saturated(self) -> bool:
        """D33（2026-11-16）：饱和按 **L0 trial ≥ 12** 判定，不按 L1。

        卡里 12 的原始推导是「窗口 8 档全跑一遍 = 8 条，留 50% 余量 ⇒ 12」，
        这「8 条」是 8 条 trial。D31 把计数单位改成 L1 等于把门槛抬高 8 倍
        （12 条 L1 需要 12 个不同骨架），使条件永不满足——审计已自认并撤回。
        饱和的经济含义是「这个族别再投预算了」，衡量**投入量**；L1 衡量**新颖度**。
        """
        return self.n_l0 >= 12


# ------------------------------------------------------------ 主流程 ----
def build(trials: pd.DataFrame, ic_loader, t_map: dict[str, float] | None = None) -> dict:
    """输入带 trial_id / expr 的账本，返回 L0 / L1 / L2 三层计数与明细。"""
    t_map = t_map or {}
    dsu = DSU()
    by_base: dict[str, list[str]] = {}
    info: dict[str, dict] = {}

    for _, row in trials.iterrows():
        tid = str(row["trial_id"])
        expr = str(row["expr"])
        try:
            sk = skeleton_hash(expr)
            bk = base_key(expr)
        except dsl.DSLError as e:
            info[tid] = {"expr": expr, "error": str(e)}
            continue
        info[tid] = {"expr": expr, "skeleton": sk, "base_key": bk,
                     "t": t_map.get(tid, float("nan"))}
        dsu.find(tid)
        by_base.setdefault(bk, []).append(tid)

    # 组内按 IC 序列判等价 → 并查集合并
    # D33 修正：卡里写「同一初始族内两两比」不可执行——ts_max@close 与 ts_min@close
    # 是不同初始族，但 IC 互为相反数，D28 就实测过，审计要求合并。
    # 所以改为**全量两两比较**：同骨架直接合并，否则 ic_equivalent（|ρ|≥0.9995）。
    tids_all = [t for t in info if "skeleton" in info[t]]
    for i in range(len(tids_all)):
        for j in range(i + 1, len(tids_all)):
            a, b = tids_all[i], tids_all[j]
            if dsu.find(a) == dsu.find(b):
                continue
            if info[a].get("skeleton") == info[b].get("skeleton"):
                dsu.union(a, b)   # 同骨架必然同信号
                continue
            ia, ib = ic_loader(a), ic_loader(b)
            if ia is None or ib is None:
                continue
            if ic_equivalent(ia, ib):
                dsu.union(a, b)

    families: list[Family] = []
    for root, members in dsu.groups().items():
        keys = sorted({info[m]["base_key"] for m in members if m in info and "base_key" in info[m]})
        fam = Family(name="+".join(keys), keys=keys, members=sorted(members))
        fam.skeletons = sorted({info[m]["skeleton"] for m in members
                                if m in info and "skeleton" in info[m]})
        ts = [info[m]["t"] for m in members if m in info and np.isfinite(info[m].get("t", np.nan))]
        fam.t_best = max(ts) if ts else float("-inf")
        families.append(fam)
    families.sort(key=lambda f: (-f.n_l1, f.name))

    l1_map: dict[str, list[str]] = {}
    for tid, d in info.items():
        if "skeleton" in d:
            l1_map.setdefault(d["skeleton"], []).append(tid)

    return {
        "l0_trials": int(len(trials)),
        "l1_unique": len(l1_map),
        "l1_map": l1_map,
        "families": families,
        "l2_sum": sum(f.n_l1 for f in families),
        "info": info,
        "n_errors": sum(1 for d in info.values() if "error" in d),
    }


def load_ic(trial_id: str, ic_dir: Path = IC_DIR) -> pd.Series | None:
    """读日频 RankIC 序列，**按 date 列建索引**（不是行号）。

    2026-11-16 审计追问「日期对齐方式」时改的：原来返回 RangeIndex，
    靠「所有 IC 文件由同一个 panel.dates 生成、行序一致」这个隐含假设对齐。
    现在显式用 date 索引，两条序列按真实日期配对，不再依赖行序。
    """
    p = Path(ic_dir) / f"{trial_id}.parquet"
    if not p.exists():
        return None
    df = pd.read_parquet(p)
    if "date" in df.columns:
        return df.set_index("date")["rank_ic"]
    return df["rank_ic"]


def reconcile(result: dict) -> list[str]:
    """三数对账：L0 / L1 / sum(L2)。返回问题清单（空 = 通过）。"""
    bad = []
    if result["l2_sum"] != result["l1_unique"]:
        bad.append(f"sum(L2 各族 L1)={result['l2_sum']} ≠ L1 总数={result['l1_unique']}")
    if result["n_errors"]:
        bad.append(f"{result['n_errors']} 条表达式无法解析骨架")
    return bad


# ------------------------------------------------------------ 自检 ----
def selftest(verbose: bool = True) -> bool:
    cases = [
        ("S9  最外层截面链应被剥净", "rank(ts_max(close,20))", "min_max(ts_max(close,60))", True),
        ("S10 不同算子 → 骨架不同", "ts_max(close,20)", "ts_min(close,20)", False),
        ("S11 截面算子在时序内部 → 不剥", "ts_mean(rank(close),5)", "ts_mean(close,5)", False),
        ("S12 嵌套结构是结构差异", "ts_mean(ts_std(close,20),5)", "ts_mean(close,5)", False),
    ]
    ok = True
    for title, a, b, should_same in cases:
        ha, hb = skeleton_hash(a), skeleton_hash(b)
        same = ha == hb
        good = same == should_same
        ok &= good
        if verbose:
            print(f"  [{'PASS' if good else 'FAIL'}] {title}")
            print(f"         {a}  → {skeleton(a)}  ({ha})")
            print(f"         {b}  → {skeleton(b)}  ({hb})")
            print(f"         期望{'相同' if should_same else '不同'}，实际{'相同' if same else '不同'}")
    return bool(ok)


if __name__ == "__main__":
    import sys

    if "--selftest" in sys.argv:
        print("=" * 70)
        print("dedupe.py 自检（D31 骨架提取，S9–S12）")
        print("=" * 70)
        passed = selftest()
        print("-" * 70)
        print("4/4 PASS" if passed else "未通过")
        sys.exit(0 if passed else 1)

    print("用法：python -m engine.dedupe --selftest")
