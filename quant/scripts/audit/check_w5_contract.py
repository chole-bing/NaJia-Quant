#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""
check_w5_contract.py —— W5 风控网关「交付前静态契约校验器」（第二方，只验不写）

定位
----
本脚本**不实现任何 W5 业务逻辑**，只按契约(P-D / 06 / 09)对 dsh 交上来的 `quant/d/`
做静态核对：目录树、34 源登记表、16 因子登记表、函数签名、禁止清单、输出列。
它替代的是"人肉一条条看"，不是替代 dsh 写代码。

用法
----
    python scripts/audit/check_w5_contract.py                    # 校验 <quant>/d
    python scripts/audit/check_w5_contract.py --root <quant目录>
    python scripts/audit/check_w5_contract.py --self-test        # 自测：3 份合成样本

退出码：0=全过（可能有 WARN）  1=有 FAIL  2=脚本/路径错误

设计原则
--------
1. **能静态确证的判 FAIL，只能启发式判的判 WARN**，并在输出里注明"启发式"。不许把猜测写成结论。
2. 单元不存在时给 `SKIP(未交付)`，不判 FAIL 也不假装 PASS —— 缺件本身由 D1 目录树检查兜住。
3. 每条结果必须带「契约出处」，dsh 才能自己回去对照。
"""

from __future__ import annotations

import argparse
import ast
import json
import re
import shutil
import sys
import tempfile
from pathlib import Path

try:
    import yaml
except ImportError:  # pragma: no cover
    yaml = None

# ----------------------------------------------------------------------------
# 契约常量（全部来自 P-D，勿凭记忆改）
# ----------------------------------------------------------------------------

# P-D §二 交付物目录树
REQUIRED_FILES = [
    "sources/registry.yaml",
    "sources/base.py",
    "sources/_probe.py",
    "f/registry.yaml",
    "f/compute.py",
    "f/anomaly.py",
    "events/manual.csv",
    "events/resolve.py",
    "gate/score.py",
    "gate/orders.py",
    "gate/__init__.py",
    "config.yaml",
]

# P-D §三 三档 34 源
SOURCES_MUST = ["腾讯财经", "通达信盘后包", "baostock", "上交所", "深交所", "中证指数", "国证指数"]
SOURCES_SHOULD = ["财联社", "华尔街见闻", "央视网", "巨潮公告", "东财 datacenter", "同花顺热点"]
SOURCES_OPT = [
    "新浪", "中债", "货币网", "人民银行", "统计局", "中金所", "上金所", "上期所", "上期能源",
    "郑商所", "广期所", "北交所", "申万", "同花顺 hsgt", "东财 push2", "百度股市通",
    "iwencai", "mootdx", "东财 reportapi", "同花顺 basic", "上证 e 互动",
]
N_SOURCES = 34

# P-D §四 16 因子 / 默认开 3
F_ACTIVE = ["F_volume", "F_breadth", "F_limit"]
F_ALL = F_ACTIVE + [
    "F_oil", "F_fx", "F_rate", "F_credit", "F_vix", "F_commodity",
    "F_north", "F_margin", "F_news", "F_liquid", "F_share", "F_valuation", "F_basis",
]

# P-D §七 第 10 步：scores 十列
SCORE_COLS = ["s0", "e_score", "watch", "f_total", "s_final",
              "w_target", "w_capped", "qty", "amount", "suppressed_reason"]

# P-D §二·B 签名（参数名一字不差）
SIGNATURES = {
    "gate/score.py": {
        "score_chain": ["S0", "E_score", "WatchList_coeff", "F_total",
                        "H_strategy", "H_regime", "t_low"],
    },
    "gate/orders.py": {
        "order_layer": ["w_capped", "total_asset", "price", "lot", "min_order_amount"],
    },
    "gate/__init__.py": {
        "run_case": ["inp"],
    },
}

# P-D §三.4 限流铁律：(标签, 匹配用 id/名称片段, 期望 min_interval, 期望 max_concurrency, 额外标记)
# 说明：P-D 把「腾讯财经」记作 1 个源，但限流按 tencent_quote / tencent_kline 两个端点评；
# 登记表怎么命名契约没规定，所以「定位不到」判 WARN（无法核对），「定位到但数值不对」判 FAIL。
RATE_RULES = [
    ("baostock", ["baostock"], 0.0, 1, "batch_only"),
    ("tencent_quote", ["tencent", "腾讯"], 0.25, 5, None),
    ("eastmoney", ["eastmoney", "东财", "em_"], 1.5, 1, None),
    ("sina", ["sina", "新浪"], 0.3, 2, None),
    ("exchange", ["sse", "szse", "上交所", "深交所"], 1.0, 1, None),
]

# 登记表里可能出现的 id 键名（各实现命名不一，逐个兜）
ID_KEYS = ("sid", "source_id", "key", "id")

# ----------------------------------------------------------------------------
# 结果收集
# ----------------------------------------------------------------------------

class Findings:
    def __init__(self):
        self.rows = []   # (level, check, detail)

    def add(self, level, check, detail):
        assert level in ("PASS", "FAIL", "WARN", "SKIP"), level
        self.rows.append((level, check, detail))

    def count(self, level):
        return sum(1 for r in self.rows if r[0] == level)

    @property
    def failed(self):
        return self.count("FAIL")


def _rel(root: Path, p: Path) -> str:
    try:
        return str(p.relative_to(root))
    except ValueError:
        return str(p)


# ----------------------------------------------------------------------------
# D1 目录树
# ----------------------------------------------------------------------------

def check_tree(root: Path, f: Findings):
    d = root / "d"
    if not d.is_dir():
        f.add("FAIL", "D1 目录树", f"`{_rel(root, d)}/` 不存在（W5 未交付）")
        return
    missing = [p for p in REQUIRED_FILES if not (d / p).exists()]
    if missing:
        f.add("FAIL", "D1 目录树", f"缺 {len(missing)}/{len(REQUIRED_FILES)} 个文件：{', '.join(missing)}")
    else:
        f.add("PASS", "D1 目录树", f"{len(REQUIRED_FILES)} 个必需文件齐全（P-D §二）")


# ----------------------------------------------------------------------------
# S1/S2 源登记表
# ----------------------------------------------------------------------------

def _load_yaml(p: Path):
    if yaml is None:
        return None, "pyyaml 未安装，无法解析"
    if not p.exists():
        return None, f"文件不存在：{p}"
    try:
        with open(p, encoding="utf-8") as fh:
            return yaml.safe_load(fh), None
    except Exception as e:  # noqa: BLE001
        return None, f"YAML 解析失败：{e}"


def _flatten_sources(doc):
    """把 registry 里各种可能的嵌套形状拍平成 list[dict]。

    允许三种常见写法：顶层 list / {sources: [...]} / {must: [...], should: [...]}。
    不做猜测式修补之外的任何变更 —— 拍平失败就报错，由调用方判 FAIL。
    """
    if doc is None:
        return None
    if isinstance(doc, list):
        return [x for x in doc if isinstance(x, dict)]
    if isinstance(doc, dict):
        if isinstance(doc.get("sources"), list):
            out = []
            for x in doc["sources"]:
                if isinstance(x, dict):
                    out.append(x)
            return out
        out = []
        for tier in ("must", "should", "optional", "必选", "建议", "可选"):
            if isinstance(doc.get(tier), list):
                for x in doc[tier]:
                    if isinstance(x, dict):
                        y = dict(x)
                        y.setdefault("tier", tier)
                        out.append(y)
        if out:
            return out
    return None


def check_sources(root: Path, f: Findings):
    p = root / "d" / "sources" / "registry.yaml"
    if not p.exists():
        f.add("SKIP", "S1 源登记表", "sources/registry.yaml 未交付")
        f.add("SKIP", "S2 限流铁律", "sources/registry.yaml 未交付")
        return

    doc, err = _load_yaml(p)
    if err:
        f.add("FAIL", "S1 源登记表", err)
        f.add("SKIP", "S2 限流铁律", "登记表不可解析")
        return

    rows = _flatten_sources(doc)
    if rows is None:
        f.add("FAIL", "S1 源登记表", "结构无法识别：既不是 list，也没有 sources/must/should/optional 键")
        f.add("SKIP", "S2 限流铁律", "登记表结构不可识别")
        return

    n = len(rows)
    if n != N_SOURCES:
        f.add("FAIL", "S1 源登记表", f"源数 {n} != {N_SOURCES}（P-D §三）")
    else:
        f.add("PASS", "S1 源登记表", f"源数 {n} == {N_SOURCES}")

    # tier 计数
    def tier_of(r):
        t = str(r.get("tier", "")).strip().lower()
        return {"must": "必选", "should": "建议", "optional": "可选",
                "必选": "必选", "建议": "建议", "可选": "可选"}.get(t, t)

    tiers = [tier_of(r) for r in rows]
    got = {k: tiers.count(k) for k in ("必选", "建议", "可选")}
    want = {"必选": len(SOURCES_MUST), "建议": len(SOURCES_SHOULD), "可选": len(SOURCES_OPT)}
    if got == want:
        f.add("PASS", "S1 档位分布", f"必选/建议/可选 = {got['必选']}/{got['建议']}/{got['可选']}")
    else:
        f.add("FAIL", "S1 档位分布", f"实测 {got} != 期望 {want}（P-D §三.1–3.3）")

    # 名称集合（宽松匹配：子串）
    names = " ".join(" ".join(str(r.get(k, "")) for k in ID_KEYS + ("name",)) for r in rows)
    miss = [x for x in (SOURCES_MUST + SOURCES_SHOULD + SOURCES_OPT)
            if x.replace(" ", "") not in names.replace(" ", "")]
    if miss:
        f.add("WARN", "S1 源名称覆盖", f"{len(miss)} 个契约源名未在登记表出现：{', '.join(miss[:8])}"
                                      + ("…" if len(miss) > 8 else "") + "（启发式：按名称/ID 子串匹配）")
    else:
        f.add("PASS", "S1 源名称覆盖", "34 个契约源名全部可匹配")

    # S2 限流
    bad, unlocated = [], []
    for label, pats, want_iv, want_cc, tag in RATE_RULES:
        hit = None
        for pat in pats:
            for r in rows:
                blob = " ".join(str(r.get(k, "")) for k in ID_KEYS + ("name",)).lower()
                if pat.lower() in blob:
                    hit = r
                    break
            if hit:
                break
        if hit is None:
            unlocated.append(label)
            continue
        iv = hit.get("min_interval", hit.get("minInterval"))
        cc = hit.get("max_concurrency", hit.get("maxConcurrency"))
        if iv is None or abs(float(iv) - want_iv) > 1e-9:
            bad.append(f"{label}.min_interval={iv} 期望 {want_iv}")
        if cc is None or int(cc) != want_cc:
            bad.append(f"{label}.max_concurrency={cc} 期望 {want_cc}")
        if tag and not hit.get(tag):
            bad.append(f"{label}.{tag} 缺失/为假")
    if bad:
        f.add("FAIL", "S2 限流铁律", "; ".join(bad[:6]) + ("…" if len(bad) > 6 else "") + "（P-D §三.4）")
    elif unlocated:
        f.add("WARN", "S2 限流铁律",
              f"未定位到 {unlocated}，无法核对（登记表命名与契约不同，需人工确认）；其余匹配（启发式）")
    else:
        f.add("PASS", "S2 限流铁律", f"{len(RATE_RULES)} 条限流规则全部匹配")

    # S2b 端点级细节：K 线限流、东财 403 不重试
    def _find(pats):
        for pat in pats:
            for r in rows:
                blob = " ".join(str(r.get(k, "")) for k in ID_KEYS + ("name",)).lower()
                if pat.lower() in blob:
                    return r
        return None

    det = []
    t = _find(["tencent", "腾讯"])
    if t is not None:
        kiv = t.get("kline_min_interval")
        if kiv is None:
            det.append("tencent.kline_min_interval 缺失（期望 0.5，P-D §三.4 tencent_kline）")
        elif abs(float(kiv) - 0.5) > 1e-9:
            det.append(f"tencent.kline_min_interval={kiv} 期望 0.5")
    em = _find(["eastmoney", "东财", "em_"])
    if em is not None and not em.get("no_retry_403"):
        det.append("eastmoney.no_retry_403 缺失/为假（契约：403 不重试，越重试封越久，可达 20h）")
    if det:
        f.add("FAIL", "S2b 端点级限流", "; ".join(det))
    else:
        f.add("PASS", "S2b 端点级限流", "K 线 0.5s 与东财 403 不重试均已登记")


def check_adapters(root: Path, f: Findings):
    """P-D §二：每个源一个适配器（s_xxx.py）。"""
    sd = root / "d" / "sources"
    if not sd.is_dir():
        f.add("SKIP", "S3 适配器数量", "d/sources/ 未交付")
        return
    adapters = sorted(sd.glob("s_*.py"))
    if len(adapters) != N_SOURCES:
        f.add("FAIL", "S3 适配器数量",
              f"s_*.py 共 {len(adapters)} 个 != {N_SOURCES}（P-D §二：每个源一个适配器）")
    else:
        f.add("PASS", "S3 适配器数量", f"s_*.py {len(adapters)} 个 == {N_SOURCES}")


# ----------------------------------------------------------------------------
# F1/F2 因子登记表与合成规则
# ----------------------------------------------------------------------------

def check_factors(root: Path, f: Findings):
    p = root / "d" / "f" / "registry.yaml"
    if not p.exists():
        f.add("SKIP", "F1 因子登记表", "f/registry.yaml 未交付")
    else:
        doc, err = _load_yaml(p)
        if err:
            f.add("FAIL", "F1 因子登记表", err)
        else:
            rows = doc if isinstance(doc, list) else (
                doc.get("factors") if isinstance(doc, dict) and isinstance(doc.get("factors"), list) else None)
            if rows is None:
                f.add("FAIL", "F1 因子登记表", "结构无法识别（期望 list 或 {factors: [...]}）")
            else:
                names = [str((r or {}).get("name", "")).strip() for r in rows if isinstance(r, dict)]
                n = len(names)
                if n != len(F_ALL):
                    f.add("FAIL", "F1 因子登记表", f"因子数 {n} != {len(F_ALL)}（P-D §四）")
                else:
                    f.add("PASS", "F1 因子登记表", f"因子数 {n} == {len(F_ALL)}")
                miss = [x for x in F_ALL if x not in names]
                if miss:
                    f.add("FAIL", "F1 因子名", f"缺契约因子：{', '.join(miss)}")
                # 默认启用
                enabled = [str((r or {}).get("name", "")) for r in rows
                           if isinstance(r, dict) and (r.get("enabled") is True or r.get("默认开启") is True)]
                if sorted(enabled) == sorted(F_ACTIVE):
                    f.add("PASS", "F1 默认开启", f"默认启用恰为 {', '.join(F_ACTIVE)}")
                else:
                    f.add("FAIL", "F1 默认开启",
                          f"默认启用 {sorted(enabled)} != 期望 {sorted(F_ACTIVE)}（P-D §四.1）")

    # F2 合成规则（源码静态）
    comp = root / "d" / "f" / "compute.py"
    if not comp.exists():
        f.add("SKIP", "F2 F_total 合成", "f/compute.py 未交付")
        return
    src = comp.read_text(encoding="utf-8", errors="replace")

    if re.search(r"F_total\s*=\s*min\(", src):
        f.add("PASS", "F2 F_total 合成", "发现 `F_total = min(...)`（P-D §四.3 硬规则）")
    else:
        f.add("FAIL", "F2 F_total 合成", "未见 `F_total = min(...)`；契约要求 min()，禁止连乘")

    # 连乘启发式：同一行出现两个不同 F_ 标识符用 * 连接
    mul = []
    for i, line in enumerate(src.splitlines(), 1):
        if "*" not in line:
            continue
        ids = set(re.findall(r"\bF_[a-z]+\b", line))
        if len(ids) >= 2:
            mul.append(f"L{i}:{'/'.join(sorted(ids))}")
    if mul:
        f.add("FAIL", "F2 禁止连乘", f"疑似连乘 {len(mul)} 处：{', '.join(mul[:4])}（启发式：同行多 F_ 相乘）")
    else:
        f.add("PASS", "F2 禁止连乘", "未发现同行 F_ 相乘（启发式）")

    # dry 期强制 1.0
    if re.search(r"dry", src, re.I) and re.search(r"F_total\s*=\s*1\.0|f_total\s*=\s*1\.0", src, re.I):
        f.add("PASS", "F2 dry 强制", "发现 dry 分支把系数覆盖为 1.0（P-D §四.4 代码层强制）")
    else:
        f.add("FAIL", "F2 dry 强制",
              "未见 dry 期把 F_total 覆盖为 1.0 的代码；契约要求代码层强制，不靠'记得别用'")


# ----------------------------------------------------------------------------
# G1/G2 签名与硬约束
# ----------------------------------------------------------------------------

def _func_params(path: Path, fname: str):
    try:
        tree = ast.parse(path.read_text(encoding="utf-8", errors="replace"))
    except SyntaxError as e:
        return None, f"语法错误：{e}"
    for node in ast.walk(tree):
        if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)) and node.name == fname:
            args = [a.arg for a in node.args.args]
            return args, None
    return None, "未找到该函数"


def check_signatures(root: Path, f: Findings):
    for rel, funcs in SIGNATURES.items():
        p = root / "d" / rel
        if not p.exists():
            f.add("SKIP", f"G1 签名 {rel}", "文件未交付")
            continue
        for fname, want in funcs.items():
            got, err = _func_params(p, fname)
            if err:
                f.add("FAIL", f"G1 签名 {rel}::{fname}", err)
                continue
            if got == want:
                f.add("PASS", f"G1 签名 {rel}::{fname}", f"参数名一字不差 {got}")
            else:
                extra = [x for x in got if x not in want]
                miss = [x for x in want if x not in got]
                detail = f"实测 {got} != 契约 {want}"
                if miss:
                    detail += f"；缺 {miss}"
                if extra:
                    detail += f"；多 {extra}"
                f.add("FAIL", f"G1 签名 {rel}::{fname}", detail + "（P-D §二·B，改名即视为未实现）")

    # G2 硬约束
    sp = root / "d" / "gate" / "score.py"
    if sp.exists():
        src = sp.read_text(encoding="utf-8", errors="replace")
        if re.search(r"(s_final|S_final)\s*=\s*max\(", src) or \
           re.search(r"max\([^)\n]*\b(s_final|S_final)\b", src):
            f.add("FAIL", "G2 禁止 S_final 下限", "发现对 s_final 取 max() 夹取；契约禁止给分数加下限（P-D §七）")
        else:
            f.add("PASS", "G2 禁止 S_final 下限", "未发现对 s_final 的 max() 夹取（启发式）")
        hits = len(re.findall(r"t_low", src))
        if hits <= 2:
            f.add("PASS", "G2 t_low 只判一次", f"t_low 出现 {hits} 次（启发式：≤2 视为只判一次）")
        else:
            f.add("WARN", "G2 t_low 只判一次",
                  f"t_low 出现 {hits} 次，需人工确认折减后没有再判一次（启发式，P-D §七 第 6b 步）")
    op = root / "d" / "gate" / "orders.py"
    if op.exists():
        src = op.read_text(encoding="utf-8", errors="replace")
        if re.search(r"\bw_target\b", src):
            f.add("FAIL", "G2 orders 误用 w_target", "orders.py 出现 w_target；契约要求只用 w_capped（P-D §二·B）")
        else:
            f.add("PASS", "G2 orders 只用 w_capped", "orders.py 未出现 w_target")


# ----------------------------------------------------------------------------
# C1 config.yaml
# ----------------------------------------------------------------------------

def check_config(root: Path, f: Findings):
    p = root / "d" / "config.yaml"
    if not p.exists():
        f.add("SKIP", "C1 config 三字段", "config.yaml 未交付")
        return
    doc, err = _load_yaml(p)
    if err:
        f.add("FAIL", "C1 config 三字段", err)
        return
    flat = []

    def walk(node, prefix=""):
        if isinstance(node, dict):
            keys = set(node.keys())
            if {"default", "range", "desc"} <= keys or {"default", "range", "description"} <= keys:
                flat.append((prefix, "OK"))
                return
            for k, v in node.items():
                walk(v, f"{prefix}.{k}" if prefix else str(k))
        elif isinstance(node, list):
            for i, v in enumerate(node):
                walk(v, f"{prefix}[{i}]")

    walk(doc)
    if not flat:
        f.add("FAIL", "C1 config 三字段", "未发现任何含 default/range/desc 的参数项（P-D §九）")
    else:
        f.add("PASS", "C1 config 三字段", f"{len(flat)} 个参数含 default/range/desc")


# ----------------------------------------------------------------------------
# O1/O2 输出产物（若已存在则校验，未跑过则 SKIP）
# ----------------------------------------------------------------------------

def check_outputs(root: Path, f: Findings):
    out = root / "d" / "out"
    if not out.is_dir():
        f.add("SKIP", "O1 scores 十列", "d/out/ 未生成（尚未跑过）")
        f.add("SKIP", "O2 orders 原因列", "d/out/ 未生成（尚未跑过）")
        return
    scores = sorted(out.glob("scores_*.parquet"))
    if not scores:
        f.add("SKIP", "O1 scores 十列", "无 scores_*.parquet")
    else:
        try:
            import pandas as pd  # noqa: PLC0415
            df = pd.read_parquet(scores[-1])
            cols = list(df.columns)
            miss = [c for c in SCORE_COLS if c not in cols]
            if miss:
                f.add("FAIL", "O1 scores 十列", f"{scores[-1].name} 缺列 {miss}（P-D §七 第 10 步）")
            else:
                f.add("PASS", "O1 scores 十列", f"{scores[-1].name} 十列齐全")
                # dry 期 f_total 全 1.0
                if "f_total" in cols and df["f_total"].notna().any():
                    if (df["f_total"].dropna() == 1.0).all():
                        has_raw = "f_raw" in cols and (df["f_raw"].dropna() != 1.0).any()
                        if has_raw:
                            f.add("PASS", "O1 dry 自证", "f_total 全 1.0 且 f_raw 有非 1.0（P-D §四.4 自证）")
                        else:
                            f.add("WARN", "O1 dry 自证",
                                  "f_total 全 1.0，但未见 f_raw 非 1.0；可能处于非 dry 期或列名不符")
                    else:
                        f.add("WARN", "O1 dry 自证", "f_total 存在非 1.0 值（若非 dry 期则正常，需确认 f_dry_run）")
        except Exception as e:  # noqa: BLE001
            f.add("FAIL", "O1 scores 十列", f"读取失败：{e}")

    orders = sorted(out.glob("orders_*.csv"))
    if not orders:
        f.add("SKIP", "O2 orders 原因列", "无 orders_*.csv")
    else:
        head = orders[-1].read_text(encoding="utf-8", errors="replace").splitlines()[0]
        if "suppressed_reason" in head:
            f.add("PASS", "O2 orders 原因列", f"{orders[-1].name} 含 suppressed_reason")
        else:
            f.add("FAIL", "O2 orders 原因列", f"{orders[-1].name} 缺 suppressed_reason 列（P-D §八 第 11 条）")

    # O3 _probe.py 自证：34 行逐源，不可用的必须写明原因（P-D §九 第 1 条）
    probes = sorted(out.glob("probe_*.csv"))
    if not probes:
        f.add("SKIP", "O3 34源自证", "无 probe_*.csv（_probe.py 尚未跑过）")
        return
    try:
        import pandas as pd  # noqa: PLC0415
        df = pd.read_csv(probes[-1])
        if len(df) != N_SOURCES:
            f.add("FAIL", "O3 34源自证", f"{probes[-1].name} 行数 {len(df)} != {N_SOURCES}")
        else:
            f.add("PASS", "O3 34源自证", f"{probes[-1].name} 34 行逐源输出")
        for col in ("available", "verdict", "note"):
            if col not in df.columns:
                f.add("FAIL", "O3 34源自证", f"缺列 {col}（需列明可用/不可用及原因）")
        if {"available", "note"} <= set(df.columns):
            bad = df[(df["available"] == False) & (df["note"].isna())]  # noqa: E712
            if len(bad):
                f.add("FAIL", "O3 34源自证", f"{len(bad)} 条不可用源未写原因：{list(bad.iloc[:, 1])[:5]}")
            else:
                f.add("PASS", "O3 不可用原因", "所有不可用源均写明原因")

            # 时点污染：月末/快照类数据用于历史回测会引入前视偏差（启发式，只提示不判决）
            key = "非历史时点|月末|快照日期|月频"
            stale = df[df["note"].astype(str).str.contains(key, na=False, regex=True)]
            if len(stale):
                names = list(stale.get("name", stale.iloc[:, 1]))[:3]
                f.add("WARN", "O3 时点污染风险",
                      f"{len(stale)} 条源自陈使用月末/快照数据：{names}；"
                      f"仅用于当日监控可接受，若进历史回测需改为时点成分")
    except Exception as e:  # noqa: BLE001
        f.add("FAIL", "O3 34源自证", f"读取失败：{e}")


# ----------------------------------------------------------------------------
# 主流程
# ----------------------------------------------------------------------------

def run(root: Path) -> Findings:
    f = Findings()
    check_tree(root, f)
    check_sources(root, f)
    check_adapters(root, f)
    check_factors(root, f)
    check_signatures(root, f)
    check_config(root, f)
    check_outputs(root, f)
    return f


def render(f: Findings, root: Path) -> str:
    lines = []
    lines.append("=" * 78)
    lines.append("W5 风控网关 · 交付前静态契约校验（第二方，只验不写）")
    lines.append(f"被校根目录：{root}")
    lines.append("=" * 78)
    w = max(len(r[1]) for r in f.rows) if f.rows else 10
    for level, check, detail in f.rows:
        lines.append(f"[{level:4}] {check:<{w}}  {detail}")
    lines.append("-" * 78)
    lines.append(f"PASS {f.count('PASS')}  FAIL {f.count('FAIL')}  "
                 f"WARN {f.count('WARN')}  SKIP {f.count('SKIP')}")
    if f.failed == 0:
        lines.append("结论：无硬性不合规（WARN 需人工确认；SKIP 表示该单元尚未交付）")
    else:
        lines.append(f"结论：{f.failed} 项硬性不合规，详见上方 FAIL 行")
    lines.append("=" * 78)
    return "\n".join(lines)


# ----------------------------------------------------------------------------
# 自测：合成 3 份样本
# ----------------------------------------------------------------------------

def _build_good_registry() -> dict:
    """构造一份符合契约的 34 源登记表（仅用于自测）。"""
    must = [
        ("tencent_quote", "腾讯财经", 0.25, 5, None),
        ("tdx_day", "通达信盘后包", 0.0, 1, None),
        ("baostock", "baostock", 0.0, 1, "batch_only"),
        ("sse", "上交所", 1.0, 1, None),
        ("szse", "深交所", 1.0, 1, None),
        ("csindex", "中证指数", 1.0, 1, None),
        ("cnindex", "国证指数", 1.0, 1, None),
    ]
    rows = []
    for sid, nm, iv, cc, tag in must:
        r = {"source_id": sid, "name": nm, "tier": "must", "min_interval": iv, "max_concurrency": cc}
        if tag:
            r[tag] = True
        rows.append(r)
    for i, nm in enumerate(SOURCES_SHOULD):
        rows.append({"source_id": f"should{i}", "name": nm, "tier": "should",
                     "min_interval": 1.5 if "东财" in nm else 1.0, "max_concurrency": 1})
    for i, nm in enumerate(SOURCES_OPT):
        sid = f"opt{i}"
        iv, cc = 1.0, 1
        if "新浪" in nm:
            sid, iv, cc = "sina", 0.3, 2
        elif "东财" in nm:
            sid, iv = f"eastmoney_{i}", 1.5
        rows.append({"source_id": sid, "name": nm, "tier": "optional",
                     "min_interval": iv, "max_concurrency": cc})
    # 端点级细节（P-D §三.4）
    for r in rows:
        if r["name"] == "腾讯财经":
            r["kline_min_interval"] = 0.5
        if "东财" in r["name"]:
            r["no_retry_403"] = True
    return {"sources": rows}


_GOOD_REG = _build_good_registry()

_GOOD_FREG = {"factors": [{"name": n, "enabled": (n in F_ACTIVE)} for n in F_ALL]}

_GOOD_COMPUTE = '''
def compute(d, dry=False):
    vals = [f_volume(d), f_breadth(d), f_limit(d)]
    F_total = min(vals)
    if dry:
        F_total = 1.0
    return F_total
'''

_GOOD_SCORE = '''
def score_chain(S0, E_score, WatchList_coeff, F_total, H_strategy, H_regime, t_low=0.26):
    s = S0 * E_score * WatchList_coeff * F_total
    w = s if s >= t_low else 0.0
    return {"S_final": s, "w_target": w * H_strategy * H_regime, "w_capped": w}
'''

_GOOD_ORDERS = '''
def order_layer(w_capped, total_asset, price, lot=100, min_order_amount=2000):
    qty = int(w_capped * total_asset / price / lot) * lot
    amount = qty * price
    return {"qty": qty, "amount": amount, "emitted": amount >= min_order_amount}
'''

_GOOD_INIT = '''
def run_case(inp):
    return {}
'''

_GOOD_CONFIG = '''
t_low:
  default: 0.26
  range: [0.1, 0.5]
  desc: 准入门槛
max_pos:
  default: 0.20
  range: [0.05, 0.5]
  desc: 单标上限
'''


def _make_fixture(base: Path, variant: str) -> Path:
    d = base / "d"
    for sub in ("sources", "f", "events", "gate", "out"):
        (d / sub).mkdir(parents=True, exist_ok=True)
    for p in REQUIRED_FILES:
        (d / p).parent.mkdir(parents=True, exist_ok=True)

    reg = json.loads(json.dumps(_GOOD_REG))
    freg = json.loads(json.dumps(_GOOD_FREG))
    compute, score, orders, init = _GOOD_COMPUTE, _GOOD_SCORE, _GOOD_ORDERS, _GOOD_INIT

    if variant == "bad_mul":
        compute = '''
def compute(d):
    F_total = F_volume(d) * F_breadth(d)
    return F_total
'''
        orders = '''
def order_layer(w_capped, total_asset, price, lot=100, min_order_amount=2000):
    w = w_target
    return {"qty": 0, "amount": 0, "emitted": False}
'''
        score = '''
def score_chain(S0, E_score, WatchList_coeff, F_total, H_strategy, H_regime, t_low=0.26):
    s = S0 * F_total
    S_final = max(s, 0.05)
    return {"S_final": S_final}
'''
    if variant == "bad_short":
        reg["sources"] = reg["sources"][:20]
        freg = {"factors": [{"name": n, "enabled": False} for n in F_ALL]}
        init = '''
def run_case(case):
    return {}
'''

    (d / "sources" / "registry.yaml").write_text(
        yaml.safe_dump(reg, allow_unicode=True), encoding="utf-8")
    (d / "f" / "registry.yaml").write_text(
        yaml.safe_dump(freg, allow_unicode=True), encoding="utf-8")
    (d / "f" / "compute.py").write_text(compute, encoding="utf-8")
    (d / "gate" / "score.py").write_text(score, encoding="utf-8")
    (d / "gate" / "orders.py").write_text(orders, encoding="utf-8")
    (d / "gate" / "__init__.py").write_text(init, encoding="utf-8")
    (d / "config.yaml").write_text(_GOOD_CONFIG, encoding="utf-8")
    for p in ("sources/base.py", "sources/_probe.py", "f/anomaly.py", "events/resolve.py"):
        (d / p).write_text("# stub\n", encoding="utf-8")
    # 34 个适配器（P-D §二：每个源一个）
    for i in range(N_SOURCES):
        (d / "sources" / f"s_src{i:02d}.py").write_text("# stub adapter\n", encoding="utf-8")
    (d / "events" / "manual.csv").write_text("event_id,theme_id,level,w,date\n", encoding="utf-8")
    return base


def self_test() -> int:
    if yaml is None:
        print("SELF-TEST 无法进行：pyyaml 缺失")
        return 2
    print("=" * 78)
    print("SELF-TEST：构造 3 份合成样本（1 合规 + 2 缺陷），逐份校验")
    print("=" * 78)
    ok = 0
    tmp = Path(tempfile.mkdtemp(prefix="w5chk_"))
    try:
        # 1 合规
        r1 = run(_make_fixture(tmp / "good", "good"))
        exp1 = (0, 0)  # FAIL, WARN
        got1 = (r1.count("FAIL"), r1.count("WARN"))
        passed = got1 == exp1
        print(f"  [1/3] 完全合规样本        期望 FAIL=0 WARN=0 | 实际 FAIL={got1[0]} WARN={got1[1]} | "
              f"{'PASS' if passed else 'FAIL'}")
        if not passed:
            for lv, ck, dt in r1.rows:
                if lv in ("FAIL", "WARN"):
                    print(f"         ↳ [{lv}] {ck}: {dt}")
        ok += passed

        # 2 连乘 + w_target + S_final 下限
        r2 = run(_make_fixture(tmp / "bad_mul", "bad_mul"))
        names2 = {ck for lv, ck, _ in r2.rows if lv == "FAIL"}
        need2 = {"F2 禁止连乘", "G2 orders 误用 w_target", "G2 禁止 S_final 下限", "F2 F_total 合成", "F2 dry 强制"}
        got2 = need2 <= names2
        print(f"  [2/3] 连乘+w_target+分数下限  期望命中 {len(need2)} 类 FAIL | 实际命中 "
              f"{len(need2 & names2)}/{len(need2)} | {'PASS' if got2 else 'FAIL'}")
        if not got2:
            print(f"         ↳ 漏检：{sorted(need2 - names2)}")
        ok += got2

        # 3 源数不足 + 默认全关 + 签名改名
        r3 = run(_make_fixture(tmp / "bad_short", "bad_short"))
        names3 = {ck for lv, ck, _ in r3.rows if lv == "FAIL"}
        need3 = {"S1 源登记表", "F1 默认开启", "G1 签名 gate/__init__.py::run_case"}
        got3 = need3 <= names3
        print(f"  [3/3] 源数不足+默认全关+签名改名  期望命中 {len(need3)} 类 FAIL | 实际命中 "
              f"{len(need3 & names3)}/{len(need3)} | {'PASS' if got3 else 'FAIL'}")
        if not got3:
            print(f"         ↳ 漏检：{sorted(need3 - names3)}")
        ok += got3
    finally:
        shutil.rmtree(tmp, ignore_errors=True)

    print("-" * 78)
    if ok == 3:
        print("SELF-TEST 3/3 PASS")
        return 0
    print(f"SELF-TEST {ok}/3 PASS")
    return 1


def main() -> int:
    ap = argparse.ArgumentParser(description="W5 风控网关交付前静态契约校验（只验不写）")
    ap.add_argument("--root", default=None, help="quant 根目录，默认取本脚本上两级")
    ap.add_argument("--self-test", action="store_true", help="跑 3 份合成样本自测")
    ap.add_argument("--json", default=None, help="把结果另存为 JSON")
    a = ap.parse_args()

    if a.self_test:
        return self_test()

    if a.root:
        root = Path(a.root).resolve()
    else:
        root = Path(__file__).resolve().parents[2]
    if not root.is_dir():
        print(f"ERROR: 根目录不存在：{root}")
        return 2

    f = run(root)
    print(render(f, root))
    if a.json:
        Path(a.json).write_text(
            json.dumps([{"level": l, "check": c, "detail": d} for l, c, d in f.rows],
                       ensure_ascii=False, indent=1), encoding="utf-8")
    return 0 if f.failed == 0 else 1


if __name__ == "__main__":
    sys.exit(main())
