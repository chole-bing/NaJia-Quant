# -*- coding: utf-8 -*-
"""HR-07 负向验证：往池子里手工塞一只 513xxx，必须抛 CrossBorderForbidden 且退出码≠0。

这条测的是"有人硬塞会不会报警"，不是"过滤得好不好看"：
  · 若实现是静默过滤，本脚本会打印"被静默过滤"并 exit 1；
  · 只有抛异常并列出代码清单，才 exit 0。
"""
from __future__ import annotations

import shutil
import sys
import tempfile
from pathlib import Path

import pandas as pd

Q = Path(__file__).resolve().parents[1]
if str(Q) not in sys.path:
    sys.path.insert(0, str(Q))

from d import gate as G  # noqa: E402


def main() -> int:
    etf = pd.read_parquet(Q / "data" / "etf_list.parquet")
    tmp = Path(tempfile.mkdtemp(dir=r"E:\_NAJIA_TMP", prefix="cb_"))
    row = etf.iloc[[0]].copy()
    row["code"] = "sh513050"                      # 中概互联：教科书级跨境
    row["name"] = "易方达中证海外中国互联网50(QDII-ETF)"
    row["is_cross_border"] = True
    pd.concat([etf, row], ignore_index=True).to_parquet(tmp / "etf_list.parquet", index=False)

    old = G.DATA_DIR
    G.DATA_DIR = tmp
    try:
        G.build_pool("2026-11-25", G.load_config())
        print("[FAIL] build_pool 没有报错 —— 513xxx 被静默放行/静默过滤")
        return 1
    except G.CrossBorderForbidden as exc:
        print("[PASS] 抛 CrossBorderForbidden")
        print("      ", str(exc)[:220])
        ok = "513050" in str(exc) and "1 只" in str(exc)
        print("[PASS] 异常里带代码清单" if ok else "[FAIL] 异常里没有代码清单")
        return 0 if ok else 1
    finally:
        G.DATA_DIR = old
        shutil.rmtree(tmp, ignore_errors=True)


if __name__ == "__main__":
    raise SystemExit(main())
