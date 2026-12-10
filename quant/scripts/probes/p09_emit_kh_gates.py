"""P09 · emit_kh 出包源头必须自带 8 键 G 门块（元规则 35 固化探针 / 内部编号②）。

为什么需要
----------
内部编号 01 三轮 deferred：B 线出包（b/batch.py::_build_package，即 emit_kh 出包路径）
曾不写 gates，靠 c/backfill_b_gates.py 事后回填兜着。内部编号 起源头已写（FIX-内部编号 01，
b/batch.py:1445 附近），但「源头写」没有独立探针盯着——一旦有人改掉这段写入，
新包又会变回 gates 键数=0，而盘上旧包因为回填过仍是 8 键，check B1 察觉不了。

判据（事实全部从现场文件算，不认声明）
----
1. 扫 quant/b/packages/*/package.json：
   · 一个包都没有 → BLOCKED；
   · 任一包 gates 键数 != 8 → RED（报出包名与实际键数）；
   · 任一包 gates.G2.status != RETIRED 或 passed != None → RED；
   · official 包若带 gates_backfill 标记（回填产物）→ RED（内部编号：不许靠回填兜着，
     official 包必须是源头写入；回填标记只允许出现在历史 draft/存档上）；
2. 源头写入代码存在性：b/batch.py 必须含 `"gates": {f"G{i}"` 源头写入模式
   （注释掉该块 = 反例已证 check B1 会红，探针在这里提前拦）→ 找不到 → RED。

退出码三态沿用 _common 硬规矩：0=GREEN 1=RED 2=BLOCKED。
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from _common import GREEN, QUANT, RED, blocked, emit  # noqa: E402

REPRO = "python scripts/probes/p09_emit_kh_gates.py"
PKG_GLOB = "b/packages/*/package.json"
SRC = QUANT / "b" / "batch.py"
SRC_MARK = '"gates": {f"G{i}"'


def main() -> int:
    pkgs = sorted(QUANT.glob(PKG_GLOB))
    if not pkgs:
        return blocked("P09", "emit_kh 出包 8 键 G 门块",
                       why="b/packages/ 下没有任何 package.json",
                       source=str(QUANT / "b" / "packages"),
                       repro=REPRO, impact="B 线无包可验，出包线是否带门块无法判定")

    bad: list[str] = []
    facts: list[str] = []
    for p in pkgs:
        try:
            pj = json.loads(p.read_text(encoding="utf-8"))
        except Exception as exc:                    # noqa: BLE001
            bad.append(f"{p.relative_to(QUANT)} 不可解析：{exc}")
            continue
        g = pj.get("gates")
        if not isinstance(g, dict) or len(g) != 8:
            bad.append(f"{p.relative_to(QUANT)} gates 键数={len(g) if isinstance(g, dict) else type(g).__name__}（应 8）")
            continue
        g2 = g.get("G2", {})
        if g2.get("status") != "RETIRED" or g2.get("passed") is not None:
            bad.append(f"{p.relative_to(QUANT)} G2 status={g2.get('status')!r} "
                       f"passed={g2.get('passed')!r}（应 RETIRED + null）")
        if g2.get("status") == "RETIRED" and g2.get("passed") is None:
            passed_bad = [k for k, v in g.items()
                          if k != "G2" and v.get("passed") is not None]
            if passed_bad:
                bad.append(f"{p.relative_to(QUANT)} 出包时 passed 应全 null，非 null：{passed_bad}")
        rel = p.relative_to(QUANT)
        if pj.get("rank") == "official" and "gates_backfill" in pj:
            bad.append(f"{rel} 是 official 包却带 gates_backfill 回填标记"
                       f"（backfilled_by={pj['gates_backfill'].get('backfilled_by')}）——"
                       "内部编号：不许靠验收侧回填兜着，须由 emit_kh 源头重出")
        facts.append(f"{rel}: {len(g)}键/G2={g2.get('status')}")

    if not SRC.is_file():
        return blocked("P09", "emit_kh 出包 8 键 G 门块", why=f"缺 {SRC}",
                       source=str(SRC), repro=REPRO, impact="无法核对源头写入代码")
    src_txt = SRC.read_text(encoding="utf-8", errors="replace")
    # 只查非注释行：门块写入被注释掉（内部编号 反例场景）必须红
    has_src_write = any(
        SRC_MARK in line and not line.lstrip().startswith("#")
        for line in src_txt.splitlines())
    if not has_src_write:
        bad.append(f"b/batch.py 中找不到非注释的源头写入模式 {SRC_MARK}"
                   "（emit_kh 门块写入被删/被注释 = 内部编号 01 根因复发）")

    fact = f"{len(pkgs)} 个包：{'；'.join(facts)}；b/batch.py 源头写入标记存在={has_src_write}"
    if bad:
        return emit("P09", RED, "emit_kh 出包 8 键 G 门块",
                    fact=fact,
                    expect="每个包 gates 恰 8 键、G2=RETIRED+passed=null、"
                           "official 包无回填标记、b/batch.py 含源头写入",
                    actual="；".join(bad),
                    source=f"{PKG_GLOB} + b/batch.py",
                    repro=REPRO,
                    impact="B 线包缺门块会让 B1 验收红/或靠回填假绿，"
                           "内部编号 01 根因复发")
    return emit("P09", GREEN, "emit_kh 出包 8 键 G 门块",
                fact=fact,
                expect="每个包 gates 恰 8 键、G2=RETIRED+passed=null、"
                       "official 包无回填标记、b/batch.py 含源头写入",
                actual="全部满足",
                source=f"{PKG_GLOB} + b/batch.py",
                repro=REPRO,
                impact="内部编号 01 源头修复保持，无回填依赖")


if __name__ == "__main__":
    sys.exit(main())
