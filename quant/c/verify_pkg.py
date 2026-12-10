# coding: utf-8
"""统一包线验收器（内部编号 · 取代 r35/r36/r37a/r37b/r37c 五个同构包装）。

为什么要有这一个文件
--------------------
r35–内部编号 每验一个包就新建一个 `verify_pkg_iface_r3x.py`，文件正文只有一行
`run(<包号>)`。结果是：**12 个包的验收要靠 5 个文件、5 个入口、5 次复制粘贴**，
`PKG-SHA10/11/12` 想验还必须先写第 6、7、8 个包装。这不是交付，是记账。

本文件做三件事：
  1. `--index N` 验单个包（1..12，对应盘上 P20261130-C-00NN 包线）；
  2. `--all` 一次验完 12 个包，把矩阵落 `c/verify/pkg_matrix.json`（一条命令验全池）；
  3. `--selftest` 验「验收器本身会不会漏」：复制一个包、改坏它的 config.json，
     必须被判 FAIL；改不坏就说明验收器是空转的。

四步判据沿用 r37（不改判据，只改入口形态）：
  STEP1 后端接口可调用   STEP2 数据与契约落盘
  STEP3 反例必败         STEP4 双 sha 签名

用法：
  python -m c.verify_pkg --index 10
  python -m c.verify_pkg --all
  python -m c.verify_pkg --selftest
退出码：0 全 PASS / 1 有 FAIL / 2 用法错误
"""
from __future__ import annotations

import argparse
import json
import shutil
import sys
import tempfile
from pathlib import Path

C_ROOT = Path(__file__).resolve().parent
QUANT = C_ROOT.parent
sys.path.insert(0, str(QUANT))

from c import strategy_registry as SR                        # noqa: E402
from c.verify_pkg_iface_r37 import step1, step2, step3, step4  # noqa: E402

PKG_ROOT = C_ROOT / "packages"
VERIFY_ROOT = C_ROOT / "verify"
MATRIX = VERIFY_ROOT / "pkg_matrix.json"


def pkg_dir_of(reg_idx: int) -> Path:
    """注册表包号 → 盘上包目录。不存在即抛，不猜、不回退到别的包。

    内部编号 修：原实现写死 `P20261130-C-{idx:04d}`，扩池后 13..16 号包落在
    `P20261202-C-*`（包号按创建日递增，不由注册表编号决定）。写死前缀会让
    `--index 13` 读到 20261130 那批里的 0013 号（它其实是 1 号包的重复配置），
    于是 STEP4 判「渲染≠盘上」——**看起来像包坏了，其实是验收器指错了目录**。
    现在优先读 c/expand_pool.py 落的 state/pkg_pool_map.json，再退回老前缀。
    """
    map_p = QUANT / "state" / "pkg_pool_map.json"
    if map_p.is_file():
        try:
            m = json.loads(map_p.read_text(encoding="utf-8-sig"))
            rel = (m.get("map") or {}).get(str(reg_idx))
            if rel:
                p = QUANT / rel
                if p.is_dir():
                    return p
        except Exception:  # noqa: BLE001
            pass
    p = PKG_ROOT / f"P20261130-C-{reg_idx:04d}"
    if not p.is_dir():
        raise FileNotFoundError(f"注册表 {reg_idx} 号对应的包目录不存在：{p}")
    return p


def run_one(reg_idx: int, pkg_dir: Path | None = None, quiet: bool = False) -> dict:
    """跑四步，返回结果字典（不改任何盘上包文件）。"""
    d = pkg_dir or pkg_dir_of(reg_idx)
    out = VERIFY_ROOT / f"r45_pkg_{reg_idx}"
    steps = [
        ("STEP1 接口可调用", lambda: step1(reg_idx)),
        ("STEP2 数据与契约落盘", lambda: step2(reg_idx, d, out)),
        ("STEP3 反例必败", lambda: step3(reg_idx)),
        ("STEP4 双 sha 签名", lambda: step4(reg_idx, d, out)),
    ]
    detail = {}
    for name, fn in steps:
        if not quiet:
            print(f"--- 包 {reg_idx} · {name} ---")
        ok = False
        try:
            ok = bool(fn())
        except Exception as exc:  # 异常＝该步失败，不吞成 PASS
            print(f"{name} 抛异常：{type(exc).__name__}: {exc}")
        detail[name] = ok
    n_ok = sum(detail.values())
    return {
        "reg_idx": reg_idx,
        "pkg_dir": str(d),
        "strategy_type": SR.cfg_for_package(reg_idx)["strategy_type"],
        "steps": detail,
        "passed": n_ok,
        "total": len(steps),
        "verdict": "PASS" if n_ok == len(steps) else "FAIL",
    }


def run_all() -> int:
    rows = []
    for i in range(1, len(SR.PACKAGE_PLAN) + 1):
        r = run_one(i, quiet=True)
        rows.append(r)
        flags = "".join("1" if v else "0" for v in r["steps"].values())
        print(f"包 {i:>2} {r['pkg_dir'].split('packages')[-1]:>12} "
              f"{r['strategy_type']:<10} steps={flags} {r['passed']}/4 {r['verdict']}")
    bad = [r["reg_idx"] for r in rows if r["verdict"] != "PASS"]
    VERIFY_ROOT.mkdir(parents=True, exist_ok=True)
    MATRIX.write_text(json.dumps(
        {"round": 45, "n_pkg": len(rows), "n_pass": len(rows) - len(bad),
         "failed_idx": bad, "rows": rows}, ensure_ascii=False, indent=1), encoding="utf-8")
    print(f"\n合计 {len(rows)} 个包：PASS {len(rows) - len(bad)} / FAIL {len(bad)}"
          + (f"（失败包号 {bad}）" if bad else "（全绿）"))
    print(f"矩阵落盘：{MATRIX}")
    return 0 if not bad else 1


def selftest() -> int:
    """验收器自身的反例：把包复制到临时目录并改坏 config.json，必须被判 FAIL。

    只在临时副本上动手，绝不碰盘上真包（这也是本条能被无人值守跑的前提）。
    """
    src = pkg_dir_of(1)
    with tempfile.TemporaryDirectory(prefix="verify_selftest_") as td:
        dst = Path(td) / src.name
        shutil.copytree(src, dst)
        cfgp = dst / "config.json"
        data = json.loads(cfgp.read_text(encoding="utf-8-sig"))
        data["__tampered__"] = "内部编号 selftest"
        cfgp.write_text(json.dumps(data, ensure_ascii=False, indent=1), encoding="utf-8")
        r = run_one(1, pkg_dir=dst, quiet=True)
        caught = r["verdict"] == "FAIL" and not r["steps"]["STEP4 双 sha 签名"]
        print(f"selftest 改坏 config.json → verdict={r['verdict']} "
              f"STEP4={'拦下' if not r['steps']['STEP4 双 sha 签名'] else '放行!!'}")
        # 对照组：未改坏的原包必须 PASS，否则说明上面的「拦下」只是全红
        r0 = run_one(1, quiet=True)
        print(f"selftest 对照组原包 → verdict={r0['verdict']}")
        ok = caught and r0["verdict"] == "PASS"
        print("selftest " + ("PASS：改坏能拦、原包能过" if ok else "FAIL：验收器空转或全红"))
        return 0 if ok else 1


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description="统一包线验收器（四步 / 矩阵 / 自测）")
    ap.add_argument("--index", type=int, help="注册表包号 1..12")
    ap.add_argument("--all", action="store_true", help="验全部包并落矩阵")
    ap.add_argument("--selftest", action="store_true", help="验收器自身的反例测试")
    a = ap.parse_args(argv)
    if a.selftest:
        return selftest()
    if a.all:
        return run_all()
    if a.index:
        r = run_one(a.index)
        print(f"\n包 {a.index}：{r['passed']}/{r['total']} 步 PASS → {r['verdict']}")
        return 0 if r["verdict"] == "PASS" else 1
    ap.print_help()
    return 2


if __name__ == "__main__":
    sys.exit(main())
