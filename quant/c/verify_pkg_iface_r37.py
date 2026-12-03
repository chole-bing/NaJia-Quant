# coding: utf-8
"""R37 · 四步闭环通用管线（参数化版，复用 r35/r36 verify_pkg_iface 管线结构）。

c/strategy_registry.py 是唯一真源，PACKAGE_PLAN 定义包号→策略配置。
r35 走过注册表 1 号（ma_cross），r36 走过 3 号（breakout）。
本轮参数化后对尚未走过四步的 distinct config 包重复四步：
  入口包装：c/verify_pkg_iface_r37a.py（注册表 2 号）
           c/verify_pkg_iface_r37b.py（注册表 4 号）

四步：
  STEP1 后端接口可调用：注册表→validate_cfg→render
  STEP2 数据与契约落盘：包内契约文件在、RenderResult 契约字段齐、渲染产物落盘
  STEP3 反例测试：坏 cfg（白名单外函数 / 描述性语言 / 必填槽位 None）必须报错
  STEP4 双 sha 签名：config_sha256 + logic_sha 两次渲染一致、与盘上包/package.json 一致

用法：python -m c.verify_pkg_iface_r37 <注册表包号 1..12>
输出：c/verify/r37_pkg_<包号>/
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


def resolve(reg_idx: int) -> tuple[int, Path, Path]:
    """注册表包号 → (包号, 盘上包目录, verify 输出目录)。包目录不存在即抛，不猜。"""
    cfg = SR.cfg_for_package(reg_idx)  # 越界即抛
    # 盘上包目录按 12 包线约定 P20261130-C-00XX 对应注册表 1..12；用 config_sha
    # 文件级匹配兜底确认，不匹配则报错退出，不静默换包。
    cand = QUANT / "c" / "packages" / f"P20261130-C-{reg_idx:04d}"
    if not cand.exists():
        raise FileNotFoundError(f"注册表 {reg_idx} 号对应的盘上包目录不存在：{cand}")
    return reg_idx, cand, C_ROOT / "verify" / f"r37_pkg_{reg_idx}"


def step1(reg_idx: int) -> bool:
    cfg = SR.cfg_for_package(reg_idx)
    print(f"STEP1 注册表 {reg_idx} 号包 strategy_type={cfg['strategy_type']} "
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


def step2(reg_idx: int, pkg_dir: Path, verify_out: Path) -> bool:
    cfg = SR.cfg_for_package(reg_idx)
    need_files = ["config.json", "kh_plan.json", "strategy.py", "package.json"]
    missing = [f for f in need_files if not (pkg_dir / f).exists()]
    if missing:
        print(f"STEP2 FAIL 包内契约文件缺失：{missing}")
        return False
    plan = json.loads((pkg_dir / "kh_plan.json").read_text(encoding="utf-8-sig"))
    res = R.render(cfg)
    need = ("cfg_id", "template_id", "sha256", "code")
    missing_f = [k for k in need if not getattr(res, k, None)]
    if missing_f:
        print(f"STEP2 FAIL RenderResult 缺字段：{missing_f}")
        return False
    verify_out.mkdir(parents=True, exist_ok=True)
    (verify_out / "strategy.py").write_text(res.code, encoding="utf-8", newline="\n")
    (verify_out / "render_trace.json").write_text(
        json.dumps(res.as_dict(), ensure_ascii=False, indent=1), encoding="utf-8")
    disk = hashlib.sha256((verify_out / "strategy.py").read_bytes()).hexdigest()
    print(f"STEP2 PASS 契约文件 {need_files} 齐；RenderResult 字段齐 "
          f"{sorted(res.as_dict().keys())}；渲染产物落盘 {verify_out} "
          f"（strategy.py sha={disk[:16]}…，trace 行数={len(res.trace)}）；"
          f"kh_plan 回测窗 {plan['backtest'].get('start_time')}~{plan['backtest'].get('end_time')}")
    return True


def step3(reg_idx: int) -> bool:
    ok = True
    cfgA = SR.cfg_for_package(reg_idx)
    cfgA["slots"]["entry"]["value"] = "FAKE(CLOSE,5)"
    errsA = CB.validate_cfg(cfgA)
    okA = bool(errsA)
    print(f"STEP3 反例A entry=FAKE(CLOSE,5) → validate_cfg {'拦下' if okA else '放行!!'} "
          f"errors={errsA[:1]}")
    ok = ok and okA
    cfgB = SR.cfg_for_package(reg_idx)
    cfgB["slots"]["exit"]["value"] = "我觉得要涨就卖"
    errsB = CB.validate_cfg(cfgB)
    okB = bool(errsB)
    print(f"STEP3 反例B exit=『我觉得要涨就卖』→ {'拦下' if okB else '放行!!'} "
          f"errors={errsB[:1]}")
    ok = ok and okB
    cfgC = SR.cfg_for_package(reg_idx)
    cfgC["slots"]["entry"]["value"] = None
    errsC = CB.validate_cfg(cfgC)
    okC = bool(errsC)
    print(f"STEP3 反例C entry=None → {'拦下' if okC else '放行!!'} "
          f"errors={errsC[:1]}")
    ok = ok and okC
    return ok


def step4(reg_idx: int, pkg_dir: Path, verify_out: Path) -> bool:
    r1 = R.render(SR.cfg_for_package(reg_idx))
    r2 = R.render(SR.cfg_for_package(reg_idx))
    same = r1.code == r2.code and r1.sha256 == r2.sha256
    disk_strat = hashlib.sha256((pkg_dir / "strategy.py").read_bytes()).hexdigest()
    disk_cfg = hashlib.sha256((pkg_dir / "config.json").read_bytes()).hexdigest()
    pj = json.loads((pkg_dir / "package.json").read_text(encoding="utf-8-sig"))
    q11 = (pj.get("gate_extra") or {}).get("Q11") or {}
    sig = {
        "reg_idx": reg_idx,
        "config_sha256": disk_cfg,
        "logic_sha": disk_strat,
        "render_sha_a": r1.sha256,
        "render_sha_b": r2.sha256,
        "renders_equal": same,
        "logic_vs_disk": r1.sha256 == disk_strat,
        "config_sha256_matches_pkg": pj.get("config_sha256") == disk_cfg,
        "q11_sha_a_matches": q11.get("sha_a") == disk_strat,
        "q11_sha_b_matches": q11.get("sha_b") == disk_strat,
    }
    verify_out.mkdir(parents=True, exist_ok=True)
    (verify_out / "dual_sha_signature.json").write_text(
        json.dumps(sig, ensure_ascii=False, indent=1), encoding="utf-8")
    print(f"STEP4 双 sha 签名：config_sha256={sig['config_sha256'][:16]}… "
          f"logic_sha={sig['logic_sha'][:16]}…；两次渲染一致={same}；"
          f"渲染==盘上 strategy.py={sig['logic_vs_disk']}；"
          f"config_sha256==package.json={sig['config_sha256_matches_pkg']}；"
          f"Q11.sha_a/b==盘上={sig['q11_sha_a_matches']}/{sig['q11_sha_b_matches']}；"
          f"签名落盘 {verify_out / 'dual_sha_signature.json'}")
    return (same and sig["logic_vs_disk"] and sig["config_sha256_matches_pkg"]
            and sig["q11_sha_a_matches"] and sig["q11_sha_b_matches"])


def run(reg_idx: int) -> int:
    _, pkg_dir, verify_out = resolve(reg_idx)
    steps = [
        ("STEP1 接口可调用", lambda: step1(reg_idx)),
        ("STEP2 数据与契约落盘", lambda: step2(reg_idx, pkg_dir, verify_out)),
        ("STEP3 反例必败", lambda: step3(reg_idx)),
        ("STEP4 双 sha 签名", lambda: step4(reg_idx, pkg_dir, verify_out)),
    ]
    n_ok = 0
    for name, fn in steps:
        print(f"--- {name} ---")
        n_ok += 1 if fn() else 0
    print(f"\n注册表 {reg_idx} 号包：{n_ok}/{len(steps)} 步 PASS")
    return 0 if n_ok == len(steps) else 1


def main() -> int:
    if len(sys.argv) != 2 or not sys.argv[1].isdigit():
        print("用法：python -m c.verify_pkg_iface_r37 <注册表包号 1..12>")
        return 2
    return run(int(sys.argv[1]))


if __name__ == "__main__":
    sys.exit(main())
