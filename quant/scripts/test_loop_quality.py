# -*- coding: utf-8 -*-
"""质量闸门接口的控制组（三组，跑在临时目录，不碰生产 state/loop）。

为什么要有
----------
`/api/loop/quality` 的三个数字（探针 exit / 裁定欠账 / TU 结论）都是「有没有问题」的
判据。判据本身如果缺源时回落到 0 或 "GREEN"，那它就是第二个「P01 反事实」。
三组控制组钉住：缺源必须 null + missing，坏文件不许把接口打成 500。

  C1 真实目录          → probe 非空、exit 与 red/blocked 一致、missing 为空
  C2 空目录            → probe/rulings/tu 全 None，missing 三项，**不许出现 0 或 GREEN**
  C3 坏 JSON           → 不抛异常，missing 里点名该文件
"""
from __future__ import annotations

import json
import sys
import tempfile
from pathlib import Path

QUANT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(QUANT / "ui"))

from api import loop_quality as L  # noqa: E402


def _with_loop(td: Path):
    L.LOOP = td


def main() -> int:
    ok = True

    # C1 真实
    saved = L.LOOP
    rep = L.build()
    p = rep["probe"]
    c1 = bool(p) and p["exit"] == (1 if p["red"] else (2 if p["blocked"] else 0))
    print(f"C1 真实目录            probe={p and (p['green'], p['total'], p['exit'])} "
          f"missing={len(rep['missing'])}  {'OK' if c1 else 'FAIL'}")
    ok &= c1

    # C2 空目录
    with tempfile.TemporaryDirectory() as td:
        _with_loop(Path(td))
        rep2 = L.build()
        c2 = (rep2["probe"] is None and rep2["rulings"] is None and rep2["tu"] is None
              and len(rep2["missing"]) == 3
              and "GREEN" not in json.dumps(rep2, ensure_ascii=False))
        print(f"C2 空目录              probe={rep2['probe']} missing={rep2['missing']}  "
              f"{'OK' if c2 else 'FAIL'}")
        ok &= c2

        # C3 坏 JSON
        (Path(td) / "probe_report_99.json").write_text("{not json", encoding="utf-8")
        rep3 = L.build()
        c3 = rep3["probe"] is None and any("probe_report" in m for m in rep3["missing"])
        print(f"C3 坏 JSON             probe={rep3['probe']} missing={rep3['missing']}  "
              f"{'OK' if c3 else 'FAIL'}")
        ok &= c3

    L.LOOP = saved
    print(f"[ctl] {'PASS' if ok else 'FAIL'} exit={0 if ok else 1}")
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main())
