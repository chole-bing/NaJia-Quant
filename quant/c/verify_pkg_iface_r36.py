# coding: utf-8
"""R36-A · PKG-SHA4 四步闭环：第 3 个不同配置包（注册表 3 号，breakout，
P20261130-C-0003，config_sha256=eeeadb65…，r35 四步只走过注册表 1 号 ma_cross，
本包是尚未走过四步闭环的 distinct sha 包）。

四步（复用 r35 的 verify_pkg_iface_r35 管线，不重造）：
  STEP1 后端接口可调用：注册表→validate_cfg→render
  STEP2 数据与契约落盘：包内 config.json/kh_plan.json 契约文件在、
        RenderResult 契约字段齐、渲染产物落盘 c/verify/
  STEP3 反例测试：坏 cfg（白名单外函数 / 描述性语言 / 必填槽位 None）必须报错
  STEP4 双 sha 签名：config_sha256（config.json 文件 sha）+ logic_sha
        （strategy.py 渲染 sha）两次渲染一致、与盘上包一致、与 package.json
        gate_extra.Q11 一致

用法：python -m c.verify_pkg_iface_r36 [1|2|3|4|all]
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

REG_IDX = 3
PKG_DIR = QUANT / "c" / "packages" / "P20261130-C-0003"
VERIFY_OUT = C_ROOT / "verify" / "r36_pkg_sha4_P20261130-C-0003"


def step1() -> bool:
    cfg = SR.cfg_for_package(REG_IDX)
    print(f"STEP1 注册表 {REG_IDX} 号包 strategy_type={cfg['strategy_type']} "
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
    cfg = SR.cfg_for_package(REG_IDX)
    need_files = ["config.json", "kh_plan.json", "strategy.py", "package.json"]
    missing = [f for f in need_files if not (PKG_DIR / f).exists()]
    if missing:
        print(f"STEP2 FAIL 包内契约文件缺失：{missing}")
        return False
    plan = json.loads((PKG_DIR / "kh_plan.json").read_text(encoding="utf-8-sig"))
    res = R.render(cfg)
    need = ("cfg_id", "template_id", "sha256", "code")
    missing_f = [k for k in need if not getattr(res, k, None)]
    if missing_f:
        print(f"STEP2 FAIL RenderResult 缺字段：{missing_f}")
        return False
    VERIFY_OUT.mkdir(parents=True, exist_ok=True)
    (VERIFY_OUT / "strategy.py").write_text(res.code, encoding="utf-8", newline="\n")
    (VERIFY_OUT / "render_trace.json").write_text(
        json.dumps(res.as_dict(), ensure_ascii=False, indent=1), encoding="utf-8")
    disk = hashlib.sha256((VERIFY_OUT / "strategy.py").read_bytes()).hexdigest()
    print(f"STEP2 PASS 契约文件 {need_files} 齐；RenderResult 字段齐 "
          f"{sorted(res.as_dict().keys())}；渲染产物落盘 {VERIFY_OUT} "
          f"（strategy.py sha={disk[:16]}…，trace 行数={len(res.trace)}）；"
          f"kh_plan 回测窗 {plan['backtest'].get('start_time')}~{plan['backtest'].get('end_time')}")
    return True


def step3() -> bool:
    ok = True
    cfgA = SR.cfg_for_package(REG_IDX)
    cfgA["slots"]["entry"]["value"] = "FAKE(CLOSE,5)"
    errsA = CB.validate_cfg(cfgA)
    okA = bool(errsA)
    print(f"STEP3 反例A entry=FAKE(CLOSE,5) → validate_cfg {'拦下' if okA else '放行!!'} "
          f"errors={errsA[:1]}")
    ok = ok and okA
    cfgB = SR.cfg_for_package(REG_IDX)
    cfgB["slots"]["exit"]["value"] = "我觉得要涨就卖"
    errsB = CB.validate_cfg(cfgB)
    okB = bool(errsB)
    print(f"STEP3 反例B exit=『我觉得要涨就卖』→ {'拦下' if okB else '放行!!'} "
          f"errors={errsB[:1]}")
    ok = ok and okB
    cfgC = SR.cfg_for_package(REG_IDX)
    cfgC["slots"]["entry"]["value"] = None
    errsC = CB.validate_cfg(cfgC)
    okC = bool(errsC)
    print(f"STEP3 反例C entry=None → {'拦下' if okC else '放行!!'} "
          f"errors={errsC[:1]}")
    ok = ok and okC
    return ok


def step4() -> bool:
    r1 = R.render(SR.cfg_for_package(REG_IDX))
    r2 = R.render(SR.cfg_for_package(REG_IDX))
    same = r1.code == r2.code and r1.sha256 == r2.sha256
    disk_strat = hashlib.sha256((PKG_DIR / "strategy.py").read_bytes()).hexdigest()
    disk_cfg = hashlib.sha256((PKG_DIR / "config.json").read_bytes()).hexdigest()
    pj = json.loads((PKG_DIR / "package.json").read_text(encoding="utf-8-sig"))
    q11 = (pj.get("gate_extra") or {}).get("Q11") or {}
    sig = {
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
    (VERIFY_OUT / "dual_sha_signature.json").write_text(
        json.dumps(sig, ensure_ascii=False, indent=1), encoding="utf-8")
    print(f"STEP4 双 sha 签名：config_sha256={sig['config_sha256'][:16]}… "
          f"logic_sha={sig['logic_sha'][:16]}…；两次渲染一致={same}；"
          f"渲染==盘上 strategy.py={sig['logic_vs_disk']}；"
          f"config_sha256==package.json={sig['config_sha256_matches_pkg']}；"
          f"Q11.sha_a/b==盘上={sig['q11_sha_a_matches']}/{sig['q11_sha_b_matches']}；"
          f"签名落盘 {VERIFY_OUT / 'dual_sha_signature.json'}")
    return (same and sig["logic_vs_disk"] and sig["config_sha256_matches_pkg"]
            and sig["q11_sha_a_matches"] and sig["q11_sha_b_matches"])


STEPS = {"1": ("STEP1 接口可调用", step1), "2": ("STEP2 数据与契约落盘", step2),
         "3": ("STEP3 反例必败", step3), "4": ("STEP4 双 sha 签名", step4)}


def main() -> int:
    todo = sys.argv[1:] or list(STEPS)
    if todo == ["all"]:
        todo = list(STEPS)
    n_ok = 0
    for s in todo:
        name, fn = STEPS[s]
        print(f"--- {name} ---")
        n_ok += 1 if fn() else 0
    print(f"\n{n_ok}/{len(todo)} 步 PASS")
    return 0 if n_ok == len(todo) else 1


if __name__ == "__main__":
    sys.exit(main())
