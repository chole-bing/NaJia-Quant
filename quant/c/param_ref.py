# -*- coding: utf-8 -*-
"""C 层的参数读取口：唯一真源 accept/params.yaml。

M1（参数单一真源）要求 c/ 出包链与 kh 计划不再写死佣金/本金，而是从这里读。
读不到就抛错——**不许静默回退到某个写死的数字**，否则又变成"两个真值都说得通"。

用法：
    from c.param_ref import COMMISSION_RATE, INIT_CAPITAL, SLIPPAGE_TICKS

为什么不用环境变量兜底：R17-01 的教训是副本能跑就没人发现它是副本。
真源缺失时让出包直接失败，比悄悄用旧值出包更安全。
"""
from __future__ import annotations

from functools import lru_cache
from pathlib import Path

import yaml

TRUE_SOURCE = Path(__file__).resolve().parents[1] / "accept" / "params.yaml"


@lru_cache(maxsize=1)
def _params() -> dict:
    if not TRUE_SOURCE.exists():
        raise FileNotFoundError(f"参数唯一真源不存在：{TRUE_SOURCE}")
    doc = yaml.safe_load(TRUE_SOURCE.read_text(encoding="utf-8")) or {}
    return {row["path"]: row.get("value") for row in doc.get("params", []) if "path" in row}


def get(path: str):
    """按 params.yaml 的 path 取当前值；不存在即抛错。"""
    values = _params()
    if path not in values:
        raise KeyError(f"params.yaml 里没有 {path}，拒绝用硬编码兜底")
    return values[path]


def _first(paths: tuple[str, ...]):
    """按优先级取第一个存在的路径；都不在才抛错，且错误里列全候选。

    为什么要这个：HR-17 / DR29-3 规定成本四项的唯一真源是 `d/config.yaml` 的 `cost.*`
    （locked），`e/config.py` 的同名常量只是启动期镜像，**params.yaml 里不会再有
    `e.config.*` 这一行**（生成器按 HR-17 丢弃）。本文件却一直读 `e.config.*`，
    于是「按 HR-17 重建 params.yaml」会把整个 C 包链路弄挂（C6 全 FAIL，r48 实测）。
    正确做法不是把镜像塞回真源，而是读真源 `cost.*`；保留 `e.config.*` 作为
    向后兼容的第二候选，只为不在这一处制造新的断点。
    """
    missing = []
    for path in paths:
        try:
            return get(path)
        except KeyError:
            missing.append(path)
    raise KeyError(f"params.yaml 里这些路径都不存在：{missing}，拒绝用硬编码兜底")


def commission_rate() -> float:
    """佣金率（万分之三 = 0.0003）。真源 cost.COMMISSION_RATE（HR-17）。"""
    return float(_first(("cost.COMMISSION_RATE", "e.config.COMMISSION_RATE")))


def init_capital() -> float:
    """kh 回测初始本金（10 万，来自 chain.total_asset）。"""
    return float(get("chain.total_asset"))


def slippage_ticks() -> int:
    return int(_first(("cost.SLIPPAGE_TICKS", "e.config.SLIPPAGE_TICKS")))


#: 模块级常量，供 SlotDef 默认值这类"必须在 import 时就有值"的场合使用。
COMMISSION_RATE = commission_rate()
INIT_CAPITAL = init_capital()
SLIPPAGE_TICKS = slippage_ticks()

if __name__ == "__main__":
    print(f"source={TRUE_SOURCE}")
    print(f"COMMISSION_RATE={COMMISSION_RATE}")
    print(f"INIT_CAPITAL={INIT_CAPITAL}")
    print(f"SLIPPAGE_TICKS={SLIPPAGE_TICKS}")
