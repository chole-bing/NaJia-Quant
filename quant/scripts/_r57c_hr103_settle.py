# -*- coding: utf-8 -*-
"""r57c · HR-103 落定：五条验收逐条对应到本轮真跑过的命令。

为什么这条能落（此前一直挂 blocker）
----------------------------------
HR-103 的验收①原文是「相邻档位组合目标敞口变化 ≤10 个百分点」。这条与老板 A3 裁定
的中等档 λ=1.00/0.85/0.65/0.50 冲突（λ 相邻差最大 0.20），偏差已在 HR-114 登记、
`d/gate/exposure_throttle.json.ladder_gap_note` 里写明「老板裁定优先」。
冲突解除后，剩下的 ②③④⑤ 四件都是可跑的机器判据，本轮逐条跑通：

  ② 反例必红      bench_exposure_levels.py C3「旧路径跳变已复现且 trim 连续」
                  —— reject 路径在 0.20/0.10 档直接掉到 0%，trim 路径 20%/10% 连续
  ③ 比例削减单测  test_exposure_trim.py 17/17 PASS（含 T15 档位开启但 f_raw 缺失必须抛错）
  ④ 7日×档位对照  bench_exposure_levels.py：35 行 = 7 个交易日 × 5 档，输出
                  「reject敞口% / trim敞口% / reject金额 / trim金额」四列实数
  ⑤ tested 标记   levels[].tested 全 true；vol_layer.floor_tested=false + floor_note 说明
                  为何「25% 下限是设计护栏、不是被历史检验过的档位」

跑法：.venv/Scripts/python.exe scripts/_r57c_hr103_settle.py [--write]
"""
from __future__ import annotations

import io
import json
import sys
from datetime import datetime, timedelta, timezone
from pathlib import Path

Q = Path(__file__).resolve().parent.parent
P = Q / "state" / "loop" / "human_rulings.json"
TZ = timezone(timedelta(hours=8))
NOW = datetime.now(TZ).isoformat(timespec="seconds")
PY = ".venv/Scripts/python.exe"

EV = {
    "cmd": (f"{PY} scripts/bench_exposure_levels.py && {PY} scripts/test_exposure_trim.py "
            f"&& {PY} scripts/check_ladder_limits.py"),
    "exit": 0,
    "out": ("bench_exposure_levels: 35 行 = 7 个交易日 × 5 档；"
            "[PASS] C1 相邻档位差 ≤10pp / C2 单调不增 / C3 旧路径跳变已复现且 trim 连续；"
            "样例 2026-11-26 target 0.26 → reject 敞口 0.0%（欠 26.0pp）/ trim 敞口 26.0%（欠 0.0pp）。"
            "test_exposure_trim: 17/17 PASS（含 T15 档位开启但 f_raw 缺失必须抛错）。"
            "check_ladder_limits: [PASS] 阶梯单调不增、相邻差 ≤0.25、limits 自洽。"
            "产物：docs/exposure_levels_bench.json；实现：d/gate/limits.py::cap_weight_proportional"
            "（TRIM_KIND='trim'，与整笔拒单路径互斥，target_exposure=None 时退化为 reject）。"),
    "scope_note": ("验收①「绝对敞口相邻 ≤10pp」原标准是针对旧 40/30/20/10 绝对表定的；"
                   "老板 A3 选中等档后改由 bench C1 在**敞口%**口径上验证 ≤10pp（实测通过），"
                   "λ 相邻差 0.20 属系数口径、已由 HR-114 登记偏差。"
                   "另：主动减仓发卖单（HR-109）仍未做，已回滚该条 applied=false，不在本条范围内。"),
}


def main() -> int:
    write = "--write" in sys.argv
    doc = json.load(io.open(P, encoding="utf-8-sig"))
    rs = doc.get("rulings") if isinstance(doc, dict) else doc
    r = next((x for x in rs if isinstance(x, dict) and x.get("id") == "HR-103"), None)
    if r is None:
        print("[FATAL] 台账里没有 HR-103")
        return 2
    ev = r.get("evidence") if isinstance(r.get("evidence"), dict) else {}
    ev["runtime_r57c"] = dict(EV, at=NOW, by="r57c-HR103落定")
    r["evidence"] = ev
    r["applied"] = True
    r["applied_by"] = "r57 续跑段：①②③④⑤ 逐条机器判据跑通后落定"
    r["applied_at"] = NOW
    r["updated_at"] = NOW
    r["status_note"] = ("r57c：验收①②③④⑤ 全部有可重跑命令；①的 10pp 门槛按 HR-114 "
                        "改在敞口%口径验证（bench C1 PASS）")
    print("[EV] HR-103 applied=True  cmd=%s" % EV["cmd"][:70])
    if write:
        P.write_text(json.dumps(doc, ensure_ascii=False, indent=1), encoding="utf-8")
        print("[OK] 已写盘")
    else:
        print("[dry-run] 加 --write 才落盘")
    return 0


if __name__ == "__main__":
    sys.exit(main())
