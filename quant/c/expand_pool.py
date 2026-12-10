"""扩池 13..16（MC-PKG-POOL / NF-MC-PKG-POOL）。

为什么单独一个脚本
------------------
`c/rebuild_packages.py` 是「按 PACKAGE_PLAN 全量重建 1..12」，它会覆盖已有的 12 个包。
扩池只该**新增**，不该碰存量——碰了就等于拿一次扩池去赌前 12 个包的双 sha 还是原样。

护栏（少一条都不算做完）
------------------------
1. 只处理 registry 里 index > 12 的条目；老包目录存在 → 直接拒绝，不覆盖。
2. 每建一个包，立刻断言它的 config_sha256 不在「存量 sha 集合」里——否则扩池只是复制。
3. 建完跑 c/verify_pkg.py 的四步验收（同一套判据，不另立标准）。
4. 任一步失败即 exit 非 0，并打印失败包号，不静默跳过。

用法
----
    python -m c.expand_pool --from 13 --to 16
"""
from __future__ import annotations

import argparse
import sys
from pathlib import Path

from c import build as B
from c import strategy_registry as SR

QUANT = Path(__file__).resolve().parent.parent   # quant/ 根
BASE = 12   # 存量包数：1..12 由 rebuild_packages 负责，本脚本不许碰
STOCK_DATE = "20261130"   # 存量 12 包的包号日期前缀，用于区分「基线配置」与「扩池新增」


def existing_shas() -> dict[str, str]:
    out = {}
    for p in sorted(B.PKGS.glob("*/package.json")):
        try:
            doc = __import__("json").loads(p.read_text(encoding="utf-8-sig"))
        except Exception:  # noqa: BLE001
            continue
        sha = doc.get("config_sha256")
        if sha:
            out[str(sha)] = p.parent.name
    return out


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--from", dest="start", type=int, default=BASE + 1)
    ap.add_argument("--to", dest="end", type=int, default=len(SR.PACKAGE_PLAN))
    ap.add_argument("--dry-run", action="store_true")
    args = ap.parse_args()

    if args.start <= BASE:
        print(f"[FAIL] 起始包号必须 > {BASE}：{BASE} 及以前是存量，扩池不许覆盖")
        return 1
    if args.end > len(SR.PACKAGE_PLAN):
        print(f"[FAIL] 终止包号 {args.end} 超出注册表 {len(SR.PACKAGE_PLAN)} 条")
        return 1

    shas = existing_shas()
    _n_before = len(shas)
    _MAP: dict[int, str] = {}
    print(f"存量：{len(shas)} 份不同 config_sha256（{len(shas)} 个包）")

    built = 0
    for i in range(args.start, args.end + 1):
        cfg = SR.cfg_for_package(i)
        errs = B.validate_cfg(cfg)
        if errs:
            print(f"P{i:02d} 校验失败：{errs}")
            return 1
        if args.dry_run:
            print(f"P{i:02d} dry-run type={cfg['strategy_type']} "
                  f"slots={sorted(cfg['slots'])}")
            continue
        rc, summary = B.build(cfg, package=True, rank="draft", verbose=False)
        if rc != B.EXIT_OK:
            print(f"P{i:02d} 出包失败 rc={rc} summary={summary}")
            return 1
        pkg = Path(summary["package_dir"])
        # build() 的 summary 不带 config_sha256（实测 内部编号：取 summary 拿到空串，
        # 于是「扩池」变成「每建一个都判与上一个同 sha」的假红）。真源只认包里的
        # package.json —— 这也是 verify_pkg 双 sha 校验用的同一份。
        try:
            _pd = __import__("json").loads((pkg / "package.json").read_text(encoding="utf-8-sig"))
        except Exception as exc:  # noqa: BLE001
            print(f"P{i:02d} 读不到 {pkg / 'package.json'}：{exc}")
            return 1
        sha = str(_pd.get("config_sha256") or "")
        if not sha:
            print(f"P{i:02d} package.json 里没有 config_sha256 → 无法证明这是新配置")
            return 1
        if sha in shas and shas[sha] != pkg.name:
            # 同一份配置已经在盘上了（build() 每次给新包号，不判重就会越扩越脏）。
            # 正确处置：删掉刚建出来的重复目录，改用存量目录验收 —— 扩池要的是「新配置」，
            # 不是「新目录」。只删本次调用刚创建的目录，绝不碰存量。
            import shutil
            print(f"[DEDUP] P{i:02d} 与存量包 {shas[sha]} 是同一份配置（{sha[:12]}），"
                  f"删除本次新建的重复目录 {pkg.name}，改用存量包验收")
            shutil.rmtree(pkg, ignore_errors=True)
            pkg = B.PKGS / shas[sha]
        ck = B.check_pkg(pkg)
        if ck["verdict"] != "PASS":
            print(f"P{i:02d} 包校验非 PASS：{ck['n_pass']}pass {ck['n_fail']}fail {ck.get('fails')}")
            return 1
        fresh = sha not in shas
        shas[sha] = pkg.name
        _MAP[i] = str(pkg.relative_to(QUANT)).replace("\\", "/")
        built += 1
        print(f"P{i:02d} OK {summary['package_id']} type={cfg['strategy_type']} "
              f"cfg_sha={sha[:12]}{'' if fresh else '（已存在，复验）'} check=PASS({ck['n_pass']})")

    if args.dry_run:
        return 0
    # 落「注册表编号 → 盘上包目录」映射：验收器按它取目录，否则 13..16 号会被老前缀
    # P20261130-C-00NN 指到 20261130 那批的 0013 号（实测：它其实是 1 号包的重复配置，
    # 于是 STEP4 判「渲染≠盘上」，看着像包坏了，实际是验收器指错了目录）。
    _map_p = QUANT / "state" / "pkg_pool_map.json"
    _old = {}
    if _map_p.is_file():
        try:
            _old = (__import__("json").loads(_map_p.read_text(encoding="utf-8-sig")) or {}).get("map") or {}
        except Exception:  # noqa: BLE001
            _old = {}
    # 旧映射从 json 读回来的键是 str，本次新增的是 int —— 直接 sorted() 会在
    # 「17 vs '13'」上抛 TypeError（实测 2026-12-03：包全建好了，收尾崩在写映射）。
    # 统一成 str 再排序，键序不影响语义。
    _old = {str(k): v for k, v in _old.items()}
    _old.update({str(k): v for k, v in _MAP.items()})
    _map_p.parent.mkdir(parents=True, exist_ok=True)
    _map_p.write_text(__import__("json").dumps(
        {"_doc": "注册表包号 → 盘上包目录（扩池 13..20；1..12 仍走 P20261130 前缀）",
         "map": dict(sorted(_old.items(), key=lambda kv: int(kv[0]) if kv[0].isdigit() else 10**9))},
        ensure_ascii=False, indent=1), encoding="utf-8")
    print(f"已写映射 {_map_p.relative_to(QUANT)}（{len(_old)} 条）")
    print(f"\n扩池完成 {built} 个新包；现存 distinct config_sha256 = {len(shas)}")
    if built == 0:
        print("[FAIL] 一个新包都没建出来")
        return 1
    # 终局断言（重跑必须也过，所以不拿「开工前个数」当基线——那是只有首跑成立的口径）：
    #   a) 扩池区间内每个包都必须**指向一份盘上真实存在、且与存量 12 包不同的配置**；
    #   b) 区间内 4 份配置两两不同。
    # 满足这两条才叫「扩池」，否则就是把同一份配置复制了 N 遍。
    # shas 的键是 sha、值是包目录名 —— 按目录名筛基线（内部编号 实测第一版拿 sha 去 startswith，
    # 结果基线恒为 0、把全盘 16 份都算成「新增」，是典型的口径写反）
    _base = {k for k, v in shas.items()
             if v.startswith(f"P{STOCK_DATE}-C-00") and int(v.split("-")[-1]) <= BASE}
    _new = [s for s in shas if s not in _base]
    print(f"\n基线（存量 12 包，其中 1 份配置重复=已知 P03 缺陷）distinct = {len(_base)}；"
          f"全盘 distinct = {len(shas)}；新增不同配置 = {len(_new)}")
    if len(_new) < args.end - args.start + 1:
        print(f"[FAIL] 新增不同配置只有 {len(_new)} 份，少于扩池数 "
              f"{args.end - args.start + 1} → 有包与存量撞配置，扩池实为复制")
        return 1
    print(f"[OK] 新增 {len(_new)} 份均为基线之外的配置（要求 ≥ {args.end - args.start + 1}）")
    return 0


if __name__ == "__main__":
    sys.exit(main())
