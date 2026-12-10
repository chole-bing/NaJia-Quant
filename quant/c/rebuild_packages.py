"""内部编号 · 按 c/strategy_registry.PACKAGE_PLAN 重建 12 个出包线包。

用法：
    python -m c.rebuild_packages            # 重建 12 包到 c/packages

前置：旧包（同一份配置复制 12 份的假供给）已归档到
    quant/_bak/r34_agentA_20261130/packages_before/

每个包 = 注册表 cfg_for_package(i) 的确定性函数：
    校验（validate_cfg，含行情库标的实存 D55）→ 渲染 → Q8/Q11/Q12 → 出包 →
    check_pkg 11 项独立校验。任何一步失败即退出非 0，不静默跳过。
"""
from __future__ import annotations

import sys
from pathlib import Path

from c import build as B
from c import strategy_registry as SR


def main() -> int:
    n_ok = 0
    for i in range(1, len(SR.PACKAGE_PLAN) + 1):
        cfg = SR.cfg_for_package(i)
        errs = B.validate_cfg(cfg)
        if errs:
            print(f"P{i:02d} 校验失败：{errs}")
            return 1
        rc, summary = B.build(cfg, package=True, rank="draft", verbose=False)
        if rc != B.EXIT_OK:
            print(f"P{i:02d} 出包失败 rc={rc} summary={summary}")
            return 1
        pkg = Path(summary["package_dir"])
        ck = B.check_pkg(pkg)
        if ck["verdict"] != "PASS":
            print(f"P{i:02d} 包校验非 PASS：{ck['n_pass']}pass {ck['n_fail']}fail "
                  f"{ck.get('fails')}")
            return 1
        n_ok += 1
        print(f"P{i:02d} {summary['package_id']} type={cfg['strategy_type']} "
              f"cfg_sha={summary['config_sha256'][:12] if 'config_sha256' in summary else ''} "
              f"check=PASS({ck['n_pass']})")
    distinct, by_sha = SR.distinct_shas(B.PKGS)
    print(f"\n重建完成 {n_ok}/{len(SR.PACKAGE_PLAN)}；"
          f"c/packages distinct config_sha256 = {distinct}")
    if distinct <= 1:
        print("!! distinct <= 1：仍是假供给，拒绝以成功退出")
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
