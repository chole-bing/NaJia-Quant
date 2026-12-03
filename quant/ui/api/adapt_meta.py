# -*- coding: utf-8 -*-
"""meta/enums 的真实来源：从两份 registry 读出枚举，不再用 stubs 的样例值。

为什么必须这样做
----------------
`/api/meta/enums` 是**所有下拉的唯一真源**（P-UI §四：页面不许写死选项）。
以前它返回 `stubs.ENUMS`（人工抄的样例），结果有两个真问题：
  1. 参数台 `f_enabled` 的因子标签用的是 ENUMS.factor，而真实因子表是
     `d/f/registry.yaml`（16 个，带 enabled）；样例里多一个 F_liquid 的说明、
     少一份启用状态，选出来的因子和 D 侧实际算的不是同一批。
  2. 策略类型真源是 `c/templates/registry.yaml`（3 个），样例里却是 5 个
     （multi_factor / mean_revert / rotation 在 C 侧并未注册，选了也渲不出包）。

接真口径
--------
* `factor`         ← `d/f/registry.yaml` 的 `factors[]`
* `strategy_type`  ← `c/templates/registry.yaml` 的 `strategies{}`
* 其余分组（status / level / channel / verdict / rank / side / alert_level /
  mode / gate / suppressed_reason / timeframe）是**界面渲染用的契约常量**
  （徽章语义、通道权限），不是"从产物里统计出来的数"，代码里定义一次即可；
  它们在响应里逐组标注 `provenance=ui_contract`，不和 registry 派生组混为一谈。

读不到 registry 就返回 `_unavailable`，**绝不拿样例枚举顶上**——
理由同上：枚举一旦是假的，用户选到的值下游根本不存在，页面还不报错。
"""
from __future__ import annotations

from datetime import datetime
from pathlib import Path
from typing import Any, Dict, List, Optional

from api import stubs

QUANT = Path(__file__).resolve().parents[2]
F_REGISTRY = QUANT / "d" / "f" / "registry.yaml"
C_REGISTRY = QUANT / "c" / "templates" / "registry.yaml"

try:                                                # yaml 在 .venv 里有；缺了也不能静默
    import yaml
except ImportError:                                 # pragma: no cover
    yaml = None                                      # type: ignore


def _load_yaml(path: Path) -> Optional[Dict[str, Any]]:
    if yaml is None or not path.is_file():
        return None
    try:
        data = yaml.safe_load(path.read_text(encoding="utf-8"))
    except Exception:
        return None
    return data if isinstance(data, dict) else None


def _factors() -> Optional[List[Dict[str, Any]]]:
    reg = _load_yaml(F_REGISTRY)
    if not reg:
        return None
    rows = reg.get("factors")
    if not isinstance(rows, list) or not rows:
        return None
    out = []
    for f in rows:
        if not isinstance(f, dict) or not f.get("id"):
            continue
        cat = f.get("category") or ""
        out.append({
            "value": str(f["id"]),
            "label": "{0} {1}".format(f["id"], cat).strip(),
            "category": cat or None,
            "enabled": bool(f.get("enabled")),
            "n_params": len(f.get("params") or {}),
        })
    return out or None


def _strategy_types() -> Optional[List[Dict[str, Any]]]:
    reg = _load_yaml(C_REGISTRY)
    if not reg:
        return None
    st = reg.get("strategies")
    if not isinstance(st, dict) or not st:
        return None
    out = []
    for name, ent in st.items():
        ent = ent if isinstance(ent, dict) else {}
        out.append({
            "value": str(name),
            "label": ent.get("name") or str(name),
            "desc": ent.get("desc"),
            "skeleton": ent.get("skeleton"),
        })
    return out or None


def adapt_meta_enums(_params: Optional[Dict[str, Any]] = None) -> Dict[str, Any]:
    """registry 派生枚举 + 契约枚举。任一 registry 读不动 → 该组不出，并说明原因。"""
    factors = _factors()
    types = _strategy_types()

    if factors is None and types is None:
        return {
            "_unavailable": True,
            "reason": "两份 registry 都读不到：{0} / {1}".format(F_REGISTRY, C_REGISTRY),
            "enums": {},
            "_adapter": "d/f/registry.yaml + c/templates/registry.yaml（均不可读）",
        }

    enums: Dict[str, List[Dict[str, Any]]] = {k: [dict(x) for x in v]
                                              for k, v in stubs.ENUMS.items()}
    provenance: Dict[str, str] = {k: "ui_contract" for k in enums}
    missing: List[Dict[str, str]] = []

    # 读不到就**整组不出现**，而不是留着 stubs 的样例值：
    # 假枚举比空下拉更糟——用户能选到一个下游根本不存在的值，且页面不报错。
    if types is not None:
        enums["strategy_type"] = types
        provenance["strategy_type"] = "c/templates/registry.yaml"
    else:
        enums.pop("strategy_type", None)
        provenance.pop("strategy_type", None)
        missing.append({"group": "strategy_type",
                        "reason": "c/templates/registry.yaml 不可读，该组已移除（不回填样例值）"})

    if factors is not None:
        enums["factor"] = factors
        provenance["factor"] = "d/f/registry.yaml"
    else:
        enums.pop("factor", None)
        provenance.pop("factor", None)
        missing.append({"group": "factor",
                        "reason": "d/f/registry.yaml 不可读，该组已移除（不回填样例值）"})

    freg = _load_yaml(F_REGISTRY) or {}
    return {
        "_source": "real",
        "enums": enums,
        "provenance": provenance,
        "groups_missing": missing,
        "as_of": freg.get("updated") or datetime.now().strftime("%Y-%m-%d"),
        "note": "factor 与 strategy_type 从 registry 真读；其余分组是界面契约常量"
                "（徽章语义 / 通道权限），provenance 里逐组标注来源。",
        "_adapter": "d/f/registry.yaml + c/templates/registry.yaml",
    }
