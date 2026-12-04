# -*- coding: utf-8 -*-
"""P37 · 配置层的开关必须显式声明（缺 enabled ≠ 故意关）

为什么有这条（2026-12-04 r57 实测）
----------------------------------
`d/gate/exposure_throttle.json` 里有两个「层」：

    vol_layer      : {target_vol, floor, cap, window, ...}        ← 没有 enabled
    upside_window  : {enabled: false, trigger, coefficient, ...}  ← 显式声明

而 `d/gate/__init__.py` 的读法是 `(th.get("vol_layer") or {}).get("enabled")`
—— 缺字段返回 None，falsy，于是「波动率目标层」**永远走不生效分支**。

后果分两层：
  ① 代码接了、配置写了、单测过了，HR-103 的「两层相乘」实际只有一层在跑；
  ② 从任何角度都看不出这是「忘开」还是「故意关」—— 配置里没有这个字段，
     报告里也不会提，只有把源码翻到那一行 `if (th.get("vol_layer") or {}).get("enabled")`
     才知道它被这个 None 悄悄挡掉了。

这与「多一条默认值静默兜底」是同一类病：**缺失与 false 混为一谈**。

判据
----
对每个「层」型配置块（dict，且含 target_vol/coefficient/trigger/lambda 之类的行为参数）：
  A 必须有 `enabled` 字段（true 或 false 都行 —— false 是合法声明）
  B 有 enabled=true 的层，必须能在源码里找到读取它的位置（否则开了也没人用）
缺 enabled → RED，并点名是哪一层。

控制组：造一个缺 enabled 的块 → 必须 RED；补上 enabled:false → 必须 GREEN。
"""
from __future__ import annotations

import json
import shutil
import sys
import tempfile
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from _common import BLOCKED, GREEN, QUANT, RED, emit  # noqa: E402

REPRO = "python scripts/probes/p37_switch_declared.py"
THROTTLE = QUANT / "d" / "gate" / "exposure_throttle.json"
GATE_SRC = QUANT / "d" / "gate" / "__init__.py"
# 行为参数（出现任一即认为这是一个「层」，不是纯元数据块）
BEHAVIOR_KEYS = {"target_vol", "coefficient", "trigger", "lambda", "lambda_",
                 "floor", "cap", "window", "levels", "steps"}
META_ONLY = {"note", "notes", "bench", "source", "desc", "description", "doc"}


def scan_layer(path: Path) -> tuple[list[str], list[str]]:
    """返回 (缺 enabled 的层, 声明 true 的层)。"""
    doc = json.loads(path.read_text(encoding="utf-8-sig"))
    missing, on = [], []
    for k, v in doc.items():
        if not isinstance(v, dict):
            continue
        keys = set(v.keys())
        if keys & META_ONLY and not (keys & BEHAVIOR_KEYS):
            continue                        # 纯说明块，不算层
        if not (keys & BEHAVIOR_KEYS):
            continue
        if "enabled" not in v:
            missing.append(k)
        elif v.get("enabled"):
            on.append(k)
    return missing, on


def main() -> int:
    if not THROTTLE.is_file():
        return emit("P37", BLOCKED, "配置开关显式声明",
                    fact=f"缺 {THROTTLE.name}", expect="配置可读", actual="文件不存在",
                    source=str(THROTTLE), repro=REPRO,
                    impact="无法判断各风控层是否生效")
    if not GATE_SRC.is_file():
        return emit("P37", BLOCKED, "配置开关显式声明",
                    fact=f"缺 {GATE_SRC.name}", expect="源码可读", actual="文件不存在",
                    source=str(GATE_SRC), repro=REPRO, impact="无法核对接线")

    missing, on = scan_layer(THROTTLE)
    src = GATE_SRC.read_text(encoding="utf-8", errors="replace")

    # 控制组：缺 enabled 的块必须被抓到；补上 false 必须放过
    tmp = Path(tempfile.mkdtemp(prefix="p37_"))
    try:
        f = tmp / "t.json"
        f.write_text(json.dumps({"layer_x": {"target_vol": 0.2, "floor": 0.25}}),
                     encoding="utf-8")
        m1, _ = scan_layer(f)
        f.write_text(json.dumps({"layer_x": {"enabled": False, "target_vol": 0.2}}),
                     encoding="utf-8")
        m2, _ = scan_layer(f)
        if m1 != ["layer_x"] or m2:
            return emit("P37", RED, "配置开关显式声明",
                        fact=f"控制组失效：缺 enabled 时抓到 {m1}；声明 false 后抓到 {m2}",
                        expect="缺→['layer_x']，声明 false→[]",
                        actual=f"{m1} / {m2}", source=str(tmp), repro=REPRO,
                        impact="判据本身不可信，红绿都不能当真")
    finally:
        shutil.rmtree(tmp, ignore_errors=True)

    # B：声明 true 的层，源码里必须有读取点
    unread = [k for k in on if f'"{k}"' not in src and f"'{k}'" not in src and k not in src]
    if missing:
        return emit("P37", RED, "配置开关显式声明",
                    fact=f"缺 enabled 的层：{missing}；已声明开启：{on or '无'}",
                    expect="每个行为层必须有 enabled 字段（true/false 均可，缺了不行）",
                    actual=f"{missing} 缺字段 → 读方 .get('enabled') 得到 None →"
                           f" 静默走不生效分支",
                    source=str(THROTTLE), repro=REPRO,
                    impact=("无法区分「忘开」与「故意关」；代码接了、配置写了、"
                            "测试过了，功能实际没生效，且账面上看不出来"))
    if unread:
        return emit("P37", RED, "配置开关显式声明",
                    fact=f"声明 enabled=true 但源码无读取点：{unread}",
                    expect="开了的层必须在源码里有读取处",
                    actual=f"{unread} 在 d/gate/__init__.py 里搜不到",
                    source=str(GATE_SRC), repro=REPRO,
                    impact="开关打开了也没人用，属「模块存在 ≠ 已接线」")

    emit("P37", GREEN, "配置开关显式声明",
         fact=f"{THROTTLE.name} 内所有行为层均显式声明 enabled；已声明开启 {on or '无'}",
         expect="每个行为层有 enabled 字段；true 的层源码有读取点",
         actual=f"缺失 0 层；开启 {len(on)} 层且均能在源码定位",
         source=str(THROTTLE), repro=REPRO,
         impact="不会再有「配置看着有、实际没开」的静默失效")
    return 0


if __name__ == "__main__":
    sys.exit(main())
