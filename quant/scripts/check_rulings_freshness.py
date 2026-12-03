# -*- coding: utf-8 -*-
"""R23-04 / 整改 4：`human_rulings.json` 的「账本 vs 事实」新鲜度自检。

问题背景：该文件是老板裁定总账，`updated_at` 用来判断「最后一次改动是什么时候」。
已第 3 次复发：文件 mtime 已前进，顶层 `updated_at` 仍停在旧值，导致所有按
`updated_at` 判断「裁定有没有推进」的检查读到过期结论。

判据：**文件 mtime 与顶层 updated_at 相差 > 5 分钟 → exit=1（红）**，否则 exit=0。

用法（quant/ 下）：
  .venv\\Scripts\\python.exe scripts/check_rulings_freshness.py
  .venv\\Scripts\\python.exe scripts/check_rulings_freshness.py --selftest
  .venv\\Scripts\\python.exe scripts/check_rulings_freshness.py --stamp   # 写方收尾用

`--stamp` 是给「会写 human_rulings.json 的代码路径」用的单点工具：把顶层
`updated_at` 刷成当前真实时间，避免再靠人记得。
"""
from __future__ import annotations

import argparse
import datetime as dt
import json
import os
import shutil
import sys
import tempfile
from pathlib import Path

QUANT = Path(__file__).resolve().parents[1]
DEFAULT = QUANT / "state" / "loop" / "human_rulings.json"
TOLERANCE_SECONDS = 300  # 5 分钟


def _parse(ts: str) -> dt.datetime:
    v = dt.datetime.fromisoformat(str(ts).replace("Z", "+00:00"))
    if v.tzinfo is None:
        v = v.replace(tzinfo=dt.datetime.now().astimezone().tzinfo)
    return v


def check(path: Path) -> tuple[bool, str]:
    """返回 (是否通过, 人话说明)。文件不存在/字段缺失 → 不通过。"""
    if not path.is_file():
        return False, f"文件不存在：{path}"
    try:
        doc = json.loads(path.read_text(encoding="utf-8"))
    except ValueError as e:
        return False, f"JSON 解析失败：{e}"
    raw = doc.get("updated_at")
    if not raw:
        return False, "顶层缺 updated_at（无法判断账本新鲜度）"
    try:
        upd = _parse(raw)
    except ValueError as e:
        return False, f"updated_at 不是合法 ISO 时间：{raw!r}（{e}）"
    mtime = dt.datetime.fromtimestamp(path.stat().st_mtime, tz=dt.timezone.utc)
    diff = abs((mtime - upd.astimezone(dt.timezone.utc)).total_seconds())
    ok = diff <= TOLERANCE_SECONDS
    msg = (f"file={path}\n  mtime     = {mtime.astimezone().isoformat(timespec='seconds')}\n"
           f"  updated_at= {upd.isoformat(timespec='seconds')}\n"
           f"  相差      = {diff:.0f}s（阈值 {TOLERANCE_SECONDS}s） → "
           f"{'OK' if ok else 'STALE（红）'}")
    return ok, msg


def stamp(path: Path) -> str:
    """把顶层 updated_at 刷成当前真实时间（写方调用；保留其余内容）。"""
    doc = json.loads(path.read_text(encoding="utf-8"))
    now = dt.datetime.now().astimezone().replace(microsecond=0).isoformat()
    doc["updated_at"] = now
    path.write_text(json.dumps(doc, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    return now


def selftest() -> int:
    """控制组：临时副本改旧 updated_at → 必须红；还原 → 必须绿。"""
    if not DEFAULT.is_file():
        print(f"[FAIL] 源文件不存在：{DEFAULT}")
        return 1
    tmpdir = Path(tempfile.mkdtemp(prefix="rulings_fresh_"))
    tmp = tmpdir / "human_rulings.json"
    try:
        shutil.copy2(DEFAULT, tmp)                       # 保留原 mtime
        doc = json.loads(tmp.read_text(encoding="utf-8"))
        mtime = dt.datetime.fromtimestamp(tmp.stat().st_mtime).astimezone()
        old = (mtime - dt.timedelta(minutes=30)).replace(microsecond=0).isoformat()
        doc["updated_at"] = old
        tmp.write_text(json.dumps(doc, ensure_ascii=False, indent=2), encoding="utf-8")
        set_mtime = mtime                                   # 写文件会改 mtime，下面复原
        os.utime(tmp, (set_mtime.timestamp(), set_mtime.timestamp()))
        red_ok, red_msg = check(tmp)
        print("[selftest] 故意改旧 updated_at（-30min）：")
        print(red_msg)

        doc["updated_at"] = mtime.replace(microsecond=0).isoformat()
        tmp.write_text(json.dumps(doc, ensure_ascii=False, indent=2), encoding="utf-8")
        os.utime(tmp, (set_mtime.timestamp(), set_mtime.timestamp()))
        green_ok, green_msg = check(tmp)
        print("[selftest] 还原 updated_at：")
        print(green_msg)

        if red_ok is False and green_ok is True:
            print("\n[OK] 控制组通过：改旧会红、还原会绿")
            return 0
        print("\n[FAIL] 控制组不成立（改旧未红 或 还原未绿）")
        return 1
    finally:
        shutil.rmtree(tmpdir, ignore_errors=True)


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description="human_rulings.json 新鲜度自检")
    ap.add_argument("--path", default=str(DEFAULT))
    ap.add_argument("--selftest", action="store_true", help="用临时副本证明会红也会绿")
    ap.add_argument("--stamp", action="store_true", help="把 updated_at 刷成当前时间")
    a = ap.parse_args(argv)
    path = Path(a.path).resolve()
    if a.selftest:
        return selftest()
    if a.stamp:
        print(f"updated_at → {stamp(path)}")
    ok, msg = check(path)
    print(msg)
    print("[OK] 新鲜度通过" if ok else "[FAIL] 账本与事实脱节")
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main())
