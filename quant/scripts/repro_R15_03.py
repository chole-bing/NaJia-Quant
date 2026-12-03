"""R15-03 复现/验收脚本（HR-09 A_STRICT）。

三种坏数据各跑一次，要求每次：打印「文件路径 + 字段名 + 期望 vs 实际」且退出码非 0。

  A. 文件缺失（bars_research.csv 与 bars_train.csv 都不在，只剩 bars.csv）
  B. 字段缺失（缺 close 列）
  C. 类型错（close 列出现 'abc'）

用法：.venv/Scripts/python.exe scripts/repro_R15_03.py
"""
from __future__ import annotations

import pathlib
import shutil
import sys
import tempfile
from unittest import mock

ROOT = pathlib.Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

import pandas as pd  # noqa: E402

from b import batch  # noqa: E402


def _mk(root: pathlib.Path, *, drop: str | None = None, dirty: bool = False,
        missing_all: bool = False) -> None:
    src = ROOT / "b" / "_ledger"
    root.mkdir(parents=True, exist_ok=True)
    for f in ("bars_research.csv", "bars_train.csv", "bars.csv"):
        p = src / f
        if p.exists():
            shutil.copy2(p, root / f)
    if drop:
        for f in ("bars_research.csv", "bars_train.csv"):
            p = root / f
            if p.exists():
                d = pd.read_csv(p, encoding="utf-8-sig")
                d = d.drop(columns=[drop])
                d.to_csv(p, index=False, encoding="utf-8-sig")
    if dirty:
        for f in ("bars_research.csv", "bars_train.csv"):
            p = root / f
            if p.exists():
                d = pd.read_csv(p, encoding="utf-8-sig")
                d["close"] = d["close"].astype(object)
                d.loc[d.index[0], "close"] = "abc"
                d.to_csv(p, index=False, encoding="utf-8-sig")


def _case(name: str, **kw) -> bool:
    tmp = pathlib.Path(tempfile.mkdtemp(prefix=f"r1503_{name}_")) / "ledger"
    _mk(tmp, **kw)
    if kw.get("missing_all"):
        for f in ("bars_research.csv", "bars_train.csv"):
            p = tmp / f
            if p.exists():
                p.unlink()
    try:
        with mock.patch.object(batch, "LEDGER", tmp):
            try:
                batch._load_bars()
            except batch.BarsConfigError as e:
                msg = str(e)
                print(f"[{name}] BarsConfigError:")
                for line in msg.split("；"):
                    print("    " + line.strip())
                has_path = str(tmp) in msg or ".csv" in msg
                has_field = any(k in msg for k in ("字段", "close", "date"))
                has_va = ("期望" in msg and "实际" in msg)
                ok = has_path and has_field and has_va
                print(f"[{name}] 断言 路径={has_path} 字段={has_field} 期望vs实际={has_va} -> {'PASS' if ok else 'FAIL'}")
                return ok
            print(f"[{name}] FAIL：未抛 BarsConfigError（静默通过了）")
            return False
    finally:
        shutil.rmtree(tmp.parent, ignore_errors=True)


def main() -> int:
    r_a = _case("A_file_missing", missing_all=True)
    r_b = _case("B_column_missing", drop="close")
    r_c = _case("C_type_error", dirty=True)

    # 退出码：main() 必须把 BarsConfigError 转成非 0，而不是 traceback
    def _boom(*_a, **_k):
        raise batch.BarsConfigError("测试用：文件/path/x.csv；期望 close 存在；实际 缺失字段 ['close']")

    with mock.patch.object(batch, "cmd_run_to_s2", _boom):
        rc = batch.main(["run", "--to", "S2"])
    print(f"[D_exit_code] main() 返回 {rc} -> {'PASS' if rc != 0 else 'FAIL'}")
    ok = r_a and r_b and r_c and rc != 0
    print("RESULT:", "ALL_PASS" if ok else "HAS_FAIL")
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main())
