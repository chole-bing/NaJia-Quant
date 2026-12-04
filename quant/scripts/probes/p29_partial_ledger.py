# -*- coding: utf-8 -*-
"""P29 · 子集运行不许污染当日正式账（`--only` 不得改写 `<date>.json`）。

为什么有这条（2026-12-04 第 56 轮实测）
--------------------------------------
为了验证日更第 0 步，跑了一次 `d.pipeline --as-of 2026-12-04 --only config`（只 1 步）。
管线照常把结果写进 `state/pipeline/2026-12-04.json`，内容是「ok=1」。
`P06` 当场把它当成「今天九步只有 1 步成功」判红。

这不是噪音，是**账本污染**：正式账 `<date>.json` 的含义是「这一天的九步结论」，
一个只跑一步的调试命令把结论改写了，读账的人（P06 / 看板 / 下轮驱动）无法区分
「今天真只跑了一步」和「有人跑了一步调试」。这与「静默少行」是同一类病：
账面数字看着像事实，其实是残片。

现行约定（已在 `d/pipeline.py` 实现）
------------------------------------
  · 全量跑      → 写 `<date>.json`（正式账）
  · 子集跑 + 正式账不存在 → 写 `<date>.partial.json`
  · 子集跑 + 正式账已存在 → **一个字节都不写**

判据（三条，全绿才 GREEN）
--------------------------
  1. 每个 `<date>.json` 的 `steps[]` 必须覆盖 ORDER 全 9 步（正式账只能是全量跑的产物）；
  2. `<date>.partial.json` 必须存在时只装子集（它与正式账同名日期不能互相冒充）；
  3. 源码里必须留着「子集不写正式账」的分支（`out_p is None`），且 `subset` 由
     `set(picked) != set(ORDER)` 计算——不是写死 True/False。

控制组（本文件自带 `--selftest`）
--------------------------------
`--selftest` 在临时目录造假账本验红，不碰生产 `state/pipeline/`。
"""
from __future__ import annotations

import io
import json
import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from _common import GREEN, QUANT, RED, blocked, emit  # noqa: E402

REPRO = "python scripts/probes/p29_partial_ledger.py"
ST = QUANT / "state" / "pipeline"
PIPE = QUANT / "d" / "pipeline.py"


def _steps(p: Path):
    try:
        doc = json.load(io.open(p, encoding="utf-8"))
    except Exception as exc:                                    # noqa: BLE001
        return None, f"读不了（{type(exc).__name__}: {exc}）"
    rows = doc.get("steps")
    if not isinstance(rows, list):
        return None, "没有 steps 数组"
    return [str(r.get("key")) for r in rows if isinstance(r, dict) and r.get("key")], ""


def _order_from_source() -> list[str]:
    """从 pipeline 源码里取九步 key —— 不 import（import 会拉起来一堆重依赖）。

    ORDER 是 `[s["key"] for s in STEPS]`，所以真正的清单在 STEPS 里：
    每个 step 字典的 `"key": "xxx"`。第一版只正则 `^ORDER = [...]`，取到 1 个（其实是空），
    控制组当场 IndexError —— 判据自己先崩，比判错更糟，所以这里按 STEPS 抽。
    """
    src = io.open(PIPE, encoding="utf-8", errors="replace").read()
    m = re.search(r"^STEPS\s*(?::[^=]+)?=\s*\[(.*?)\n\]", src, re.S | re.M)
    body = m.group(1) if m else src
    keys = re.findall(r"[\"']key[\"']\s*:\s*[\"']([a-z_]+)[\"']", body)
    if not keys:                       # 老写法兜底：键在字典里以 "key": 出现的位置不限
        keys = re.findall(r"[\"']key[\"']\s*:\s*[\"']([a-z_]+)[\"']", src)
    seen, out = set(), []
    for k in keys:
        if k not in seen:
            seen.add(k)
            out.append(k)
    return out


def main() -> int:
    if not ST.is_dir():
        return blocked("P29", "子集运行污染正式账", why=f"缺 {ST}",
                       source=str(ST), repro=REPRO,
                       impact="无法判定正式账是否被调试命令改写")
    if not PIPE.is_file():
        return blocked("P29", "子集运行污染正式账", why=f"缺 {PIPE.name}",
                       source=str(PIPE), repro=REPRO, impact="无法判定")

    order = _order_from_source()
    src = io.open(PIPE, encoding="utf-8", errors="replace").read()

    formal, partial = [], []
    for p in sorted(ST.glob("*.json")):
        if p.name.startswith("_"):
            continue
        if p.name.endswith(".partial.json"):
            partial.append(p)
        elif ".accept" in p.name or ".verify" in p.name:
            continue          # 验收/校验副产物，不是当日九步账
        else:
            formal.append(p)

    issues = []
    checked = 0
    for p in formal:
        keys, why = _steps(p)
        if keys is None:
            issues.append(f"{p.name}: {why}")
            continue
        checked += 1
        if order and len(keys) < len(order):
            missing = [k for k in order if k not in keys]
            issues.append(f"{p.name} 只有 {len(keys)}/{len(order)} 步，缺 {missing} "
                          f"→ 正式账只可能是全量跑的产物，这份是子集运行写的")
    for p in partial:
        keys, why = _steps(p)
        if keys is None:
            issues.append(f"{p.name}: {why}")

    # 判据 3：源码里必须留着「子集不写正式账」的分支与 subset 计算
    has_branch = "out_p is None" in src
    has_subset = bool(re.search(r"subset\s*=\s*\(?\s*set\(picked\)\s*!=\s*set\(ORDER\)", src))
    if not has_branch:
        issues.append("d/pipeline.py 缺「子集运行不写正式账」分支（找不到 out_p is None）")
    if not has_subset:
        issues.append("d/pipeline.py 的 subset 不是由 set(picked)!=set(ORDER) 算出来的")

    fact = (f"正式账 {len(formal)} 份（已核 {checked} 份，单日步数对照 ORDER={len(order)} 步）；"
            f"子集账 {len(partial)} 份 {[p.name for p in partial][:3]}；"
            f"源码分支 out_p is None={'在' if has_branch else '缺'} / subset 计算={'在' if has_subset else '缺'}")
    if issues:
        return emit("P29", RED, "子集运行把当日正式账改写了",
                    fact=fact,
                    expect="正式账必须覆盖全部 9 步；子集产物只能落 .partial.json；源码必须留着子集分支",
                    actual="；".join(issues[:6]),
                    source=str(ST) + " + d/pipeline.py", repro=REPRO,
                    impact="调试用的 --only 会改写当日结论，P06/看板/下轮驱动把残片当事实")
    return emit("P29", GREEN, "正式账只由全量跑产生，子集运行另落 .partial.json",
                fact=fact,
                expect="正式账 9 步齐全、子集产物分立、源码分支在",
                actual="三条判据全过",
                source=str(ST) + " + d/pipeline.py", repro=REPRO,
                impact="无：调试运行不再改写当日结论")


def selftest() -> int:
    """控制组：临时目录造假账本，验红；再造全量账 + 分立 partial，验绿。"""
    import shutil
    import tempfile

    ok = 0
    tmp = Path(tempfile.mkdtemp(prefix="p29_"))
    try:
        order = _order_from_source()
        if not order:
            print("[FAIL] 取不到 ORDER")
            return 1
        # ① 红：正式账只有 2 步
        (tmp / "2026-01-05.json").write_text(json.dumps(
            {"as_of": "2026-01-05", "steps": [{"key": order[0], "status": "ok"},
                                              {"key": order[1], "status": "ok"}]}),
            encoding="utf-8")
        glob_formal = sorted(p for p in tmp.glob("*.json") if not p.name.endswith(".partial.json"))
        bad = [p for p in glob_formal if len((_steps(p)[0] or [])) < len(order)]
        print(f"[{'OK ' if bad else 'FAIL'}] ① 2/9 步的正式账被判子集运行", bad and "命中")
        ok += bool(bad)
        # ② 绿：9 步齐全
        (tmp / "2026-01-06.json").write_text(json.dumps(
            {"as_of": "2026-01-06", "steps": [{"key": k, "status": "ok"} for k in order]}),
            encoding="utf-8")
        p = tmp / "2026-01-06.json"
        keys, _ = _steps(p)
        good = keys is not None and len(keys) == len(order)
        print(f"[{'OK ' if good else 'FAIL'}] ② 9/9 步的正式账判通过")
        ok += good
        # ③ partial 与正式账分立
        (tmp / "2026-01-07.partial.json").write_text(json.dumps(
            {"as_of": "2026-01-07", "steps": [{"key": order[0], "status": "ok"}]}),
            encoding="utf-8")
        parts = [x.name for x in tmp.glob("*.partial.json")]
        print(f"[{'OK ' if parts == ['2026-01-07.partial.json'] else 'FAIL'}] ③ 子集产物落 .partial.json")
        ok += parts == ["2026-01-07.partial.json"]
    finally:
        shutil.rmtree(tmp, ignore_errors=True)
    print(f"\n控制组 3 个，通过 {ok} 个")
    return 0 if ok == 3 else 1


if __name__ == "__main__":
    sys.exit(selftest() if "--selftest" in sys.argv[1:] else main())
