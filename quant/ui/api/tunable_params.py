# -*- coding: utf-8 -*-
"""内部编号 / 老板 2026-12-02 裁定：参数台补 11 条可调参数。

为什么要独立模块而不是改 save_d_config：
    save_d_config 的写回是针对 d/config.yaml 的行级替换，明确拒绝 registry.yaml。
    6 条 F 因子阈值真源在 d/f/registry.yaml，直接改它要同时处理两套文件格式，
    风险高且违犯「不越权直写」纪律。这里用**显式清单 + 双真源写入**实现，
    每条都写清来源、范围、校验，不靠 UI 猜。

11 条清单（events.w_min 不在其中——它是 unset=true 的未定义量）：
    anomaly.cusum_h / drift_threshold / z_threshold       → d/config.yaml
    signal.min_history / momentum_window                    → d/config.yaml
    f.F_liquid.L1_pct / L2_ratio / L3_vs_median            → d/f/registry.yaml
    f.F_volume.vol_diverge / vol_panic_pct / vol_panic_drop → d/f/registry.yaml

硬约束（反例必须能红）：
    R1 越界值必须被拒
    R2 events.w_min 必须仍不可保存
    R3 改值后不跑 --params 校验必须不落盘
"""
from __future__ import annotations

import re
import shutil
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

QUANT = Path(__file__).resolve().parents[2]
CFG = QUANT / "d" / "config.yaml"
REG = QUANT / "d" / "f" / "registry.yaml"

# ⚠ 2026-12-03 实测修正：registry.yaml 的实际行格式是 flow 写法
#     `L1_pct:        {value: 0.10, range: [0.05, 0.20], desc: "…"}`
#   而本表最初写的是 `L1_pct: 0.1 0.`（猜想格式）。后果：六条 F 阈值**一条都定位不到**，
#   保存一律返回「真源中定位不到 default 行」——即「模块写了但从未跑通」。
#   现在按真实文本写：`(\s*L1_pct:\s*\{value:\s*)(数字)(,)`，第三组保留逗号原样。
# (path, 源文件, 正则定位)
# 内部编号 扩容 11→14（TASK-16 PARAMS-PAGE-GAP 收口）：新增 anomaly.tracking_fast/mid/slow。
# 依元规则 47，正则按 d/config.yaml 真实文本写（`tracking_fast:\n    default: 3` 块式），
# 不猜格式。anomaly.sources_registry 属结构路径（单值 range、登记表位置固定），无校准语义，
# 不进本表 → validate() 显式拒绝（见 STRUCT_NO_ADJUST），页面六段说明如实标注。
TUNABLE_REG: Tuple[Tuple[str, str, str], ...] = (
    ("anomaly.cusum_h", "config", r"(?m)^(\s*cusum_h:\s*\n\s*default:\s*)([0-9.]+)"),
    ("anomaly.drift_threshold", "config", r"(?m)^(\s*drift_threshold:\s*\n\s*default:\s*)([0-9.]+)"),
    ("anomaly.z_threshold", "config", r"(?m)^(\s*z_threshold:\s*\n\s*default:\s*)([0-9.]+)"),
    ("anomaly.tracking_fast", "config", r"(?m)^(\s*tracking_fast:\s*\n\s*default:\s*)([0-9]+)"),
    ("anomaly.tracking_mid", "config", r"(?m)^(\s*tracking_mid:\s*\n\s*default:\s*)([0-9]+)"),
    ("anomaly.tracking_slow", "config", r"(?m)^(\s*tracking_slow:\s*\n\s*default:\s*)([0-9]+)"),
    ("signal.min_history", "config", r"(?m)^(\s*min_history:\s*\n\s*default:\s*)([0-9.]+)"),
    ("signal.momentum_window", "config", r"(?m)^(\s*momentum_window:\s*\n\s*default:\s*)([0-9.]+)"),
    ("f.F_liquid.L1_pct", "registry", r"(?m)^(\s*L1_pct:\s*\{value:\s*)([0-9.]+)(,)"),
    ("f.F_liquid.L2_ratio", "registry", r"(?m)^(\s*L2_ratio:\s*\{value:\s*)([0-9.]+)(,)"),
    ("f.F_liquid.L3_vs_median", "registry", r"(?m)^(\s*L3_vs_median:\s*\{value:\s*)([0-9.]+)(,)"),
    ("f.F_volume.vol_diverge", "registry", r"(?m)^(\s*vol_diverge:\s*\{value:\s*)([0-9.]+)(,)"),
    ("f.F_volume.vol_panic_pct", "registry", r"(?m)^(\s*vol_panic_pct:\s*\{value:\s*)([0-9.]+)(,)"),
    ("f.F_volume.vol_panic_drop", "registry", r"(?m)^(\s*vol_panic_drop:\s*\{value:\s*)(-?[0-9.]+)(,)"),
)

# 旧名别名：内部编号 前为 11 条，供仍引用旧名的代码平滑过渡（本仓库引用已同步改 TUNABLE_REG）。
TUNABLE_11 = TUNABLE_REG

FORBIDDEN = frozenset({"events.w_min"})

# 内部编号：结构路径显式拒绝（不是漏支持，是无校准语义——单值 range，改它=换登记表位置）。
STRUCT_NO_ADJUST = frozenset({"anomaly.sources_registry"})


def _params_index() -> Dict[str, Dict[str, Any]]:
    import yaml
    doc = yaml.safe_load(QUANT.joinpath("accept", "params.yaml").read_text(encoding="utf-8")) or {}
    return {str(r.get("path")): r for r in (doc.get("params") or []) if isinstance(r, dict)}


def validate(path: str, value: Any) -> Tuple[bool, str]:
    """三道校验：禁改清单 / 真源存在 / 区间内。任何一项失败都拒绝。"""
    if path in FORBIDDEN:
        return False, f"{path} 是未定义量（unset=true，等 06 文档），禁止保存"
    if path in STRUCT_NO_ADJUST:
        return False, (f"{path} 是结构路径（单值 range，登记表位置固定），无校准语义，"
                       f"参数台拒绝写入；如确需迁移登记表，属结构改造，须走代码变更流程")
    idx = _params_index()
    rec = idx.get(path)
    if rec is None:
        return False, f"参数真源中找不到 {path}"
    rng = rec.get("range")
    try:
        v = float(value)
    except (TypeError, ValueError):
        return False, f"{path} 必须是数字，收到 {value!r}"
    if not isinstance(rng, list) or len(rng) != 2:
        return False, f"{path} 缺有效 range，拒绝写入（不猜边界）"
    if not (float(rng[0]) <= v <= float(rng[1])):
        return False, f"{path}={v} 越界 [{rng[0]}, {rng[1]}]"
    if str(rec.get("tier") or "").lower() == "hard" or rec.get("locked"):
        return False, f"{path} 是硬约束/锁定项，禁止通过参数台修改"
    return True, ""


def apply_tunable(payload: Dict[str, Any], *, verified: bool = False,
                  dry_run: bool = False) -> Dict[str, Any]:
    """校验并写入 11 条参数。verified=False 时只校验不落盘（R3）。"""
    rejected: List[Dict[str, str]] = []
    changes: List[Dict[str, Any]] = []
    patches: Dict[str, List[Tuple[str, str, str, str]]] = {"config": [], "registry": []}
    table = {p: (src, pat) for p, src, pat in TUNABLE_REG}

    for path, raw in payload.items():
        ok, why = validate(path, raw)
        if not ok:
            rejected.append({"field": path, "reason": why})
            continue
        src, pat = table[path]
        target = CFG if src == "config" else REG
        text = target.read_text(encoding="utf-8")
        m = re.search(pat, text)
        if not m:
            rejected.append({"field": path, "reason": f"真源中定位不到 {path} 的 default 行，拒绝猜测位置"})
            continue
        old = m.group(2)
        # 小数位数随原值：registry 里是 0.10 这种两位写法，写成 0.1 会让 diff 里
        # 每次保存都多一条无意义改动（值没变、格式变了），审计时容易被当成真改动。
        _dec = len(old.split(".")[1]) if "." in old else 0
        new = ("{0:.{1}f}".format(float(raw), _dec) if _dec else str(int(float(raw))))
        patches[src].append((path, pat, old, new))
        changes.append({"field": path, "source": target.name, "from": old, "to": new})

    result: Dict[str, Any] = {
        "ok": not rejected, "saved": False, "changes": changes,
        "rejected": rejected, "verified": bool(verified), "dry_run": bool(dry_run),
    }
    if rejected or dry_run or not changes:
        result["message"] = ("校验未通过，未落盘" if rejected else
                             "dry-run 或空变更，未落盘")
        return result
    if not verified:
        result["ok"] = False
        result["error_code"] = "PARAMS_CHECK_NOT_RUN"
        result["message"] = ("必须先跑 accept/check.py --all 并传入 verified=true，否则不落盘（R3）。"
                             "注意：原文写的 `--params` 这个开关**不存在**（2026-12-03 实测 "
                             "check.py 只认 --all/--groups/--modules/--json），照它跑会直接报错。")
        return result

    for src, items in patches.items():
        if not items:
            continue
        target = CFG if src == "config" else REG
        backup = target.with_name(f"{target.name}.bak-tunable-{len(changes)}")
        shutil.copy2(target, backup)
        text = target.read_text(encoding="utf-8")
        for _path, pat, old, new in items:
            text, n = re.subn(pat, lambda m: m.group(1) + new + (m.group(3) if m.lastindex and m.lastindex >= 3 else ""), text, count=1)
            if n != 1:
                result.update({"ok": False, "error_code": "PATCH_FAIL",
                               "message": f"写入 {_path} 失败（匹配 {n} 处），已中止"})
                return result
        target.write_text(text, encoding="utf-8")
        # 写后回读：只改到内存不算落盘。回读不到新值就回滚，绝不留下「以为改了」。
        back = target.read_text(encoding="utf-8")
        for _path, pat, old, new in items:
            m2 = re.search(pat, back)
            if not m2 or m2.group(2) != new:
                shutil.copy2(backup, target)
                result.update({"ok": False, "error_code": "VERIFY_FAIL",
                               "message": f"{_path} 回读不是 {new}（实际 {m2 and m2.group(2)}），"
                                          f"已回滚到 {backup.name}"})
                return result
        result.setdefault("backups", []).append(str(backup))
    result["saved"] = True
    result["message"] = f"已写入 {len(changes)} 条参数（备份已留）"
    return result
