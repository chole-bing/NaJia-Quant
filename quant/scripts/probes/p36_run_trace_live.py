# -*- coding: utf-8 -*-
"""P36 · 运行追踪必须由「真跑」产生，不许只有手造测试件。

为什么有这条（2026-12-04 内部编号 实测）
----------------------------------
`state/run_trace/` 里原有 7 个文件，全部是 R34/R45/内部编号 手造的测试件
（steps=5，generator 写的是测试脚本）。`ui/server.py` 能读、`check_run_trace.py`
能验、页面上「运行追踪」看着很正常 —— 但 **`d/` 与 `e/` 下 0 处引用 run_trace**，
即：没有任何一次真实运行会留下记录。

这比「功能没做」更危险：功能没做，页面是空的，一眼看得出；
而这次是页面有数据、校验全绿、每一轮都 PASS，唯独数据是假的。
元规则 47 那句话在这里是字面意思 —— 台上看得见 ≠ 能存。

判据（只认文件事实）
--------------------
  真跑件 = `generator` 含 `pipeline` 且 `steps` 长度 ≥ 9（全量九步）
          （手造测试件是 5 步，且 generator 不含 pipeline）
  A 至少 1 条真跑件 → 否则 RED：看板展示的全是手造件
  B 真跑件的 callsite 必须指向真实存在的文件（防止拼路径骗校验）
  C 控制组：只有手造件的目录 → 必须判 RED（证明这条不是恒绿）

环境变量 NAJIA_TRACE_DIR 可覆盖目录（控制组用）。
"""
from __future__ import annotations

import json
import os
import shutil
import sys
import tempfile
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from _common import BLOCKED, GREEN, QUANT, RED, emit  # noqa: E402

REPRO = "python scripts/probes/p36_run_trace_live.py"
EXPECTED_STEPS = 9


def _trace_dir(over: str | None = None) -> Path:
    if over:
        return Path(over)
    env = os.environ.get("NAJIA_TRACE_DIR")
    return Path(env) if env else (QUANT / "state" / "run_trace")


def _scan(d: Path) -> dict:
    """返回 {total, live:[run_id], fake:n, bad_callsite:[...]}"""
    out = {"total": 0, "live": [], "fake": 0, "bad_callsite": [], "unreadable": []}
    if not d.is_dir():
        return out
    for f in sorted(d.glob("*.json")):
        try:
            doc = json.loads(f.read_text(encoding="utf-8-sig"))
        except Exception as e:  # noqa: BLE001
            out["unreadable"].append(f"{f.name}: {type(e).__name__}")
            continue
        out["total"] += 1
        gen = str(doc.get("generator") or "")
        steps = doc.get("steps") or []
        is_live = ("pipeline" in gen.lower()) and len(steps) >= EXPECTED_STEPS
        if not is_live:
            out["fake"] += 1
            continue
        out["live"].append(str(doc.get("run_id") or f.stem))
        for st in steps:
            cs = str((st or {}).get("callsite") or "")
            fp = cs.rsplit(":", 1)[0]
            if fp and not (QUANT / fp).is_file():
                out["bad_callsite"].append(f"{doc.get('run_id')}:{cs}")
                break
    return out


def main() -> int:
    d = _trace_dir()
    if not d.is_dir():
        return emit("P36", BLOCKED, "运行追踪",
                    fact=f"目录不存在：{d}",
                    expect="state/run_trace/ 至少 1 条真跑件",
                    actual="目录都没有",
                    source=str(d), repro=REPRO,
                    impact="看板 /trace 页会一直显示「本次运行未记录」")

    s = _scan(d)
    fact = (f"{d.name} 共 {s['total']} 条：真跑件 {len(s['live'])} 条"
            f"{s['live'][:3] if s['live'] else ''}；手造/非真跑 {s['fake']} 条；"
            f"callsite 失效 {len(s['bad_callsite'])} 条")

    # 控制组：只放一个手造件 → 必须判成 0 条真跑件（证明判据不是恒绿）
    tmp = Path(tempfile.mkdtemp(prefix="p36_"))
    try:
        fake = {"schema": "njquant.run_trace/v1", "run_id": "FAKE-1",
                "generator": "scripts/handmade_test.py",
                "steps": [{"seq": 1, "name": "a", "callsite": "d/pipeline.py:1"}],
                "effective_params": [], "verdict": "green"}
        (tmp / "FAKE-1.json").write_text(json.dumps(fake), encoding="utf-8")
        ctl = _scan(tmp)
        if ctl["live"]:
            return emit("P36", RED, "运行追踪",
                        fact=f"控制组失效：手造件被当成真跑件 {ctl['live']}",
                        expect="手造件（steps<9 / generator 不含 pipeline）不算真跑件",
                        actual="被判成真跑件", source=str(tmp), repro=REPRO,
                        impact="判据恒绿，等于没查")
    finally:
        shutil.rmtree(tmp, ignore_errors=True)

    if s["bad_callsite"]:
        return emit("P36", RED, "运行追踪",
                    fact=fact, expect="真跑件的 callsite 必须指向存在的文件",
                    actual=f"失效 callsite：{s['bad_callsite'][:3]}",
                    source=str(d), repro=REPRO,
                    impact="callsite 指向不存在的文件 = 反查参数来源时点空")
    if s["unreadable"]:
        return emit("P36", RED, "运行追踪",
                    fact=fact, expect="所有 trace 文件可解析",
                    actual=f"读不了：{s['unreadable'][:3]}",
                    source=str(d), repro=REPRO, impact="坏文件会让页面静默少一条")
    if not s["live"]:
        return emit("P36", RED, "运行追踪",
                    fact=fact,
                    expect="至少 1 条由 d/pipeline.py 真跑产生的 trace（九步）",
                    actual=f"全是手造测试件（{s['fake']} 条），真跑件 0 条",
                    source=str(d), repro=REPRO,
                    impact=("看板上「运行追踪」有数据、校验全绿，但没有任何一次真实运行"
                            "会写进来 —— 页面展示的是测试件，不是发生过的事"))

    emit("P36", GREEN, "运行追踪",
         fact=fact,
         expect="至少 1 条真跑件且 callsite 有效",
         actual=f"真跑件 {len(s['live'])} 条，callsite 全有效，控制组判别正常",
         source=str(d), repro=REPRO,
         impact="运行追踪有真实数据来源；反查失败原因与参数来源可用")
    return 0


if __name__ == "__main__":
    sys.exit(main())
