"""P02 · 参数台账与真源对撞：accept/params.yaml 记的每个 value，必须能从它声明的
source 文件 + locator 现场解析出同一个数。

背景
----
`accept/params.yaml` 自称「唯一真源 · 自动生成」，69 条参数各带 source（哪个文件）和
locator（yaml 路径）。但如果源文件被改过而台账没重生成，台账就会指着一个不存在的值，
或者指着一个和真源不同的值——下游所有「按参数跑」的逻辑都跟着错。

这条探针不做别的，就是把台账每一条拿回源文件重新解析一遍。
"""
from __future__ import annotations

import sys
from pathlib import Path

import yaml

sys.path.insert(0, str(Path(__file__).resolve().parent))
from _common import BLOCKED, GREEN, QUANT, RED, blocked, emit  # noqa: E402

REPRO = "python scripts/probes/p02_params_vs_source.py"


def _walk(doc, locator: str):
    """支持 `chain.t_low.default` 与 `factors[F_volume].params.vol_pct.value` 两种写法。

    ⚠ 2026-11-30 首版只支持点号，把 12 条合法 locator 误报成「源文件里不存在」——
    那是探针的缺陷，不是产品的缺陷。所以这里必须把方括号下标也实现掉，
    否则探针自己就成了新的假红源。
    """
    import re
    cur = doc
    for part in locator.split("."):
        m = re.match(r"^([^\[\]]+)((?:\[[^\]]+\])*)$", part)
        if not m:
            raise KeyError(part)
        name, idxs = m.group(1), m.group(2)
        if name:
            if isinstance(cur, dict) and name in cur:
                cur = cur[name]
            else:
                raise KeyError(name)
        for raw in re.findall(r"\[([^\]]+)\]", idxs):
            key = raw.strip().strip("'\"")
            if isinstance(cur, dict):
                if key not in cur:
                    raise KeyError(key)
                cur = cur[key]
            elif isinstance(cur, list):
                try:
                    cur = cur[int(key)]
                except ValueError:
                    # 列表按下标找不到时，按 `id` / `name` / `path` 字段找条目
                    # （registry.yaml 的 factors 就是列表，locator 写 factors[F_volume]）
                    hit = [x for x in cur if isinstance(x, dict)
                           and key in (str(x.get("id")), str(x.get("name")), str(x.get("path")))]
                    if not hit:
                        raise KeyError(f"列表里没有 id/name/path == {key!r} 的条目")
                    cur = hit[0]
                except IndexError:
                    raise KeyError(key)
            else:
                raise KeyError(key)
    return cur


def main() -> int:
    p = QUANT / "accept" / "params.yaml"
    if not p.is_file():
        return blocked("P02", "参数台账与真源对撞", why=f"缺 {p}",
                       source=str(p), repro=REPRO, impact="参数是否与真源一致无法判定")
    doc = yaml.safe_load(p.read_text(encoding="utf-8-sig"))
    rows = doc.get("params") or []
    if not rows:
        return blocked("P02", "参数台账与真源对撞", why="params.yaml 里 params 为空",
                       source=str(p), repro=REPRO, impact="参数是否与真源一致无法判定")

    cache: dict[str, object] = {}
    mismatch, unresolved, checked = [], [], 0
    for row in rows:
        path = row.get("path")
        src = str(row.get("source") or "")
        loc = str(row.get("locator") or "")
        rec = row.get("value")
        # 非「值路径」的 locator，按设计就不做逐值比对（不是缺陷）：
        #   · 聚合谓词：factors[].enabled==true  → 「所有 enabled 的因子」
        #   · 源是 python（e/config.py），本探针不解析 python 字面量
        if "==" in loc or "[]" in loc:
            unresolved.append((path, f"聚合谓词型 locator：{loc}"))
            continue
        if not src.endswith((".yaml", ".yml")):
            unresolved.append((path, f"源非 yaml（{src}），本探针不解析"))
            continue
        f = QUANT / src
        if not f.is_file():
            mismatch.append((path, src, loc, rec, "源文件不存在"))
            continue
        if src not in cache:
            cache[src] = yaml.safe_load(f.read_text(encoding="utf-8-sig"))
        try:
            real = _walk(cache[src], loc)
        except KeyError as e:
            mismatch.append((path, src, loc, rec, f"locator 解析失败（{e}）"))
            continue
        checked += 1
        if isinstance(rec, (int, float)) and isinstance(real, (int, float)):
            if abs(float(rec) - float(real)) > 1e-9:
                mismatch.append((path, src, loc, rec, f"真源值 {real}"))
        elif str(rec) != str(real):
            mismatch.append((path, src, loc, rec, f"真源值 {real!r}"))

    fact = (f"台账 {len(rows)} 条；可比对 {checked} 条；"
            f"不一致 {len(mismatch)} 条；不解析 {len(unresolved)} 条"
            + (f"；首三条不一致 {mismatch[:3]}" if mismatch else ""))

    if mismatch:
        return emit("P02", RED, "参数台账与真源不一致",
                    fact=fact,
                    expect="台账每条 value == 从 source+locator 现场解析的值",
                    actual=f"{len(mismatch)} 条不一致，例：{mismatch[:3]}",
                    source="quant/accept/params.yaml vs 各 source 文件",
                    repro=REPRO,
                    impact="下游按台账参数跑，实际用的是源文件的另一组数；"
                           "所有「按参数复现」的结论都不可复现")

    if checked == 0:
        return blocked("P02", "参数台账与真源对撞",
                       why="没有一条参数可解析到真源（全部源非 yaml）",
                       source="quant/accept/params.yaml", repro=REPRO,
                       impact="参数是否与真源一致无法判定")

    return emit("P02", GREEN, "参数台账与真源一致（可比对部分）",
                fact=fact, expect="不一致 0 条", actual=f"不一致 0 条 / 可比对 {checked} 条",
                source="quant/accept/params.yaml", repro=REPRO, impact="无")


if __name__ == "__main__":
    sys.exit(main())
