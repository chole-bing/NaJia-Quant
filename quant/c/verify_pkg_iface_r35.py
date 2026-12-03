# coding: utf-8
"""R35-A · PKG-SHA1-1..4：第 1 个不同配置包（注册表 1 号，ma_cross 5/20/510300.SH）
的后端接口可调用性验证，4 个子步骤，每步独立退出码，可直接重跑：

    python -m c.verify_pkg_iface_r35 1      # STEP1 可调用：注册表→validate→render
    python -m c.verify_pkg_iface_r35 2      # STEP2 反例：坏 cfg 必须报错而非静默通过
    python -m c.verify_pkg_iface_r35 3      # STEP3 输出字段：RenderResult 契约字段齐
    python -m c.verify_pkg_iface_r35 4      # STEP4 幂等：两次渲染与磁盘包三处 sha 一致
    python -m c.verify_pkg_iface_r35        # 全部 4 步
"""
from __future__ import annotations

import hashlib
import json
import sys
from pathlib import Path

C_ROOT = Path(__file__).resolve().parent
QUANT = C_ROOT.parent
sys.path.insert(0, str(QUANT))

from c import build as CB                       # noqa: E402
from c import strategy_registry as SR           # noqa: E402
from c.render import render as R                # noqa: E402

PKG_DIR = QUANT / "c" / "packages" / "P20261130-C-0001"


def step1() -> bool:
    cfg = SR.cfg_for_package(1)
    print(f"STEP1 注册表 1 号包 strategy_type={cfg['strategy_type']} "
          f"slots={sorted(cfg['slots'].keys())}")
    errs = CB.validate_cfg(cfg)
    if errs:
        print(f"STEP1 FAIL validate_cfg 报错：{errs}")
        return False
    res = R.render(cfg)
    print(f"STEP1 PASS validate_cfg=0 错误，render 成功：cfg_id={res.cfg_id} "
          f"template_id={res.template_id} sha256={res.sha256[:16]}… "
          f"n_lines={len(res.code.splitlines())}")
    return True


def step2() -> bool:
    """反例：喂故意损坏的 config 给校验入口 validate_cfg，必须报错而非静默通过。
    （render 是内部层，只信任已过 validate_cfg 的 config；损坏 config 的把关层
    是 build.validate_cfg —— 反例打在把关层上。）"""
    ok = True
    # 反例 A：白名单外函数 FAKE
    cfgA = SR.cfg_for_package(1)
    cfgA["slots"]["entry"]["value"] = "FAKE(CLOSE,5)"
    errsA = CB.validate_cfg(cfgA)
    okA = bool(errsA)
    print(f"STEP2 反例A entry=FAKE(CLOSE,5) → validate_cfg {'拦下' if okA else '放行!!'} "
          f"errors={errsA[:1]}")
    ok = ok and okA
    # 反例 B：描述性语言
    cfgB = SR.cfg_for_package(1)
    cfgB["slots"]["exit"]["value"] = "我觉得要涨就卖"
    errsB = CB.validate_cfg(cfgB)
    okB = bool(errsB)
    print(f"STEP2 反例B exit=『我觉得要涨就卖』→ {'拦下' if okB else '放行!!'} "
          f"errors={errsB[:1]}")
    ok = ok and okB
    # 反例 C：必填槽位 entry 置 None
    cfgC = SR.cfg_for_package(1)
    cfgC["slots"]["entry"]["value"] = None
    errsC = CB.validate_cfg(cfgC)
    okC = bool(errsC)
    print(f"STEP2 反例C entry=None → {'拦下' if okC else '放行!!'} "
          f"errors={errsC[:1]}")
    ok = ok and okC
    return ok


def step3() -> bool:
    res = R.render(SR.cfg_for_package(1))
    need = ("cfg_id", "template_id", "sha256", "code")
    missing = [k for k in need if not getattr(res, k, None)]
    if missing:
        print(f"STEP3 FAIL RenderResult 缺字段：{missing}")
        return False
    if len(res.sha256) != 64:
        print(f"STEP3 FAIL sha256 非 64 hex：{res.sha256!r}")
        return False
    d = res.as_dict()
    print(f"STEP3 PASS RenderResult 契约字段齐 {sorted(d.keys())}；"
          f"trace 行数={len(res.trace)}（Q8 逐行来源）")
    return True


def step4() -> bool:
    r1 = R.render(SR.cfg_for_package(1))
    r2 = R.render(SR.cfg_for_package(1))
    same = r1.code == r2.code and r1.sha256 == r2.sha256
    disk = PKG_DIR / "strategy.py"
    disk_sha = hashlib.sha256(disk.read_bytes()).hexdigest()
    vs_disk = r1.sha256 == disk_sha
    print(f"STEP4 两次渲染一致={same}（sha256={r1.sha256[:16]}…）；"
          f"vs 磁盘包 P20261130-C-0001/strategy.py sha={disk_sha[:16]}… 一致={vs_disk}")
    return same and vs_disk


STEPS = {"1": ("STEP1 可调用", step1), "2": ("STEP2 反例必败", step2),
         "3": ("STEP3 输出字段", step3), "4": ("STEP4 幂等", step4)}


def main() -> int:
    todo = sys.argv[1:] or list(STEPS)
    n_ok = 0
    for s in todo:
        name, fn = STEPS[s]
        print(f"--- {name} ---")
        n_ok += 1 if fn() else 0
    print(f"\n{n_ok}/{len(todo)} 步 PASS")
    return 0 if n_ok == len(todo) else 1


if __name__ == "__main__":
    sys.exit(main())
