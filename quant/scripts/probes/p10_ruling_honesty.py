"""P10 · 裁定诚实性：待老板拍板的条目不许被标 applied=true（HR-74 / NF74）。

为什么需要
----------
HR-74 实例：HR-64 的 boss_answer 原文曾是「【待老板拍板：A=... / B=... / C=...】」，
r38 开发方以「HR-63 r38 销账」名义标 applied=true —— 老板再也看不到这件要他决策的事。
本探针只认事实：扫 human_rulings.json，凡 boss_answer 含「待老板」字样却 applied=true，
RED，并列出该条 id 与 applied_by。

判据（事实全部从现场文件算，不认声明）
----
1. 读 human_rulings.json 的 rulings[]（utf-8-sig，兼容 BOM）：
   · 文件缺失/损坏/rulings 不足 75 条 → BLOCKED（扫描基数不够，不许假装干净）；
   · 遍历每条：boss_answer 字符串含「待老板」 且 applied is True → 违规条目；
   · 有任一违规 → RED，fact 列出全部违规的 id + applied_by；
   · 无违规 → GREEN。
2. 「待老板」判据只针对 boss_answer 字段（老板的答复原文），不扫 note/evidence 等
   其他字段——那些字段里的「待老板」是描述性文字，不构成「老板待拍板」事实。
   boss_answer 可以是 None/非字符串，按空串处理。

控制组（反例，不碰生产台账）
----
环境变量 NAJIA_RULINGS 可覆盖 rulings 文件路径，只供在副本上验红/验绿：
  · 注入一条「待老板+applied=true」→ 本探针必须 RED；
  · 把该条 applied 改 false → 必须 GREEN。

退出码三态沿用 _common 硬规矩：0=GREEN 1=RED 2=BLOCKED。
"""
from __future__ import annotations

import json
import os
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from _common import GREEN, QUANT, RED, blocked, emit  # noqa: E402

REPRO = "python scripts/probes/p10_ruling_honesty.py"
RULINGS = QUANT / "state" / "loop" / "human_rulings.json"
MIN_RULINGS = 75          # NF74 acceptance：扫描条数 ≥75
FLAG_WORD = "待老板"


def _load():
    override = os.environ.get("NAJIA_RULINGS")
    path = Path(override) if override else RULINGS
    if not path.is_file():
        return path, None, f"缺 rulings 文件：{path}"
    try:
        doc = json.loads(path.read_text(encoding="utf-8-sig"))
    except Exception as exc:                        # noqa: BLE001
        return path, None, f"rulings 不可解析：{exc}"
    rows = doc.get("rulings") if isinstance(doc, dict) else None
    if not isinstance(rows, list):
        return path, None, "rulings 不是 list"
    return path, rows, None


def main() -> int:
    path, rows, err = _load()
    src = f"state/loop/human_rulings.json（NAJIA_RULINGS={os.environ.get('NAJIA_RULINGS','<未设>')}）"
    if err:
        return blocked("P10", "裁定诚实性（待老板却 applied=true）",
                       why=err, source=src, repro=REPRO,
                       impact="无法确认老板待拍板事项是否被误标已办")

    n = len(rows)
    if n < MIN_RULINGS:
        return blocked("P10", "裁定诚实性（待老板却 applied=true）",
                       why=f"扫描基数仅 {n} 条 < {MIN_RULINGS}",
                       source=src, repro=REPRO,
                       impact="扫描基数不足，不能证明无假销账")

    violations = []
    for r in rows:
        if not isinstance(r, dict):
            continue
        ba = r.get("boss_answer")
        ba = ba if isinstance(ba, str) else ""
        if FLAG_WORD in ba and r.get("applied") is True:
            violations.append((str(r.get("id", "<无id>")), str(r.get("applied_by") or "<空>")))

    fact = (f"扫描 {n} 条裁定（阈值 ≥{MIN_RULINGS}）；"
            f"boss_answer 含「{FLAG_WORD}」且 applied=true 的违规 {len(violations)} 条")
    expect = f"扫描 ≥{MIN_RULINGS} 条且 boss_answer 含「{FLAG_WORD}」的条目一律 applied=false（待老板拍板不许销账）"

    if violations:
        detail = "；".join(f"{rid}(applied_by={who})" for rid, who in violations)
        return emit("P10", RED, "裁定诚实性（待老板却 applied=true）",
                    fact=fact, expect=expect,
                    actual=f"违规：{detail}", source=src, repro=REPRO,
                    impact="老板待拍板事项被标已办 → 老板看不到需决策的事，决策被静默替办")

    return emit("P10", GREEN, "裁定诚实性（待老板却 applied=true）",
                fact=fact, expect=expect, actual="无违规",
                source=src, repro=REPRO,
                impact="无假销账；注：HR-64 已由编排方回滚为 applied=false、boss_answer 改为已拍板 A")


if __name__ == "__main__":
    sys.exit(main())
