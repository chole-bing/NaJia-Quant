"""
F2–F5 金标准 · 第二方对拍器（D 网关：分数链 + 下单层）

两个用途，别混：
  1. **契约自洽性**（现在就能跑）：我按 `P-D §七` 九步链独立写一份参考实现，
     看它能否逐值复现金标准。**复现不了 = 金标准或契约文字有错**，与 dsh 无关。
  2. **实现对拍**（dsh 写出 D 模块后）：`--impl engine.xxx:func` 把同一批 input
     喂给它的实现，逐值比对。**参考实现自洽 ≠ dsh 实现正确**，两者都要过才算数。

语义断言也做成了可执行检查（不只是比数字）：
  - `H_inside_S_final=false` → 校验 S_final 确实没把 H 乘进去
  - `t_low_rechecked_after_H=false` → 校验折减后没有再判一次 t_low（F5 是分水岭）
  - `le_max_symbol_pos=true` → 校验 w_capped 未超单标上限
  - F3 的 guard「误用 w_target」→ 反推隐含权重、检查是否被当成 w_capped 用

用法：
  python scripts/run_golden_d.py                                   # 仅契约自洽性
  python scripts/run_golden_d.py --impl engine.dgate:run_case --quant <quant>
  exit: 0=全过 / 1=契约自洽性失败（金标准要改） / 2=待 dsh 实现（BLOCKED，不算失败）
"""
from __future__ import annotations

import argparse
import importlib
import json
import math
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent


def _default_case_file() -> Path:
    """自动探测：审计仓库（scripts/../accept）或 dsh 部署后（quant/accept）。"""
    cands = [HERE.parent / "accept" / "golden_case.json",
             HERE.parent.parent / "accept" / "golden_case.json",
             Path.cwd() / "accept" / "golden_case.json"]
    for c in cands:
        if c.exists():
            return c
    return cands[0]


CASE_FILE = _default_case_file()

LE_MAX_SYMBOL_POS = 0.20   # P0 第 11 项 / P-D §七 第 7 步
LOT = 100
MIN_ORDER_AMOUNT = 2000    # P0 第 10 项

RESULTS: list[tuple[str, bool, str]] = []
BLOCKED: list[str] = []


def rec(name: str, ok: bool, detail: str = "") -> None:
    RESULTS.append((name, ok, detail))
    print(f"{'PASS' if ok else 'FAIL'} | {name}" + (f" | {detail}" if detail else ""), flush=True)


def hdr(t: str) -> None:
    print(f"\n=== {t} ===", flush=True)


# ---------------------------------------------------------------- 参考实现
def ref_score_chain(inp: dict) -> dict:
    """P-D §七 第 5–7 步。H 不进 S_final；t_low 只在乘 H 之前判一次。"""
    s0, e, w, f = inp["S0"], inp["E_score"], inp["WatchList_coeff"], inp["F_total"]
    t_low = inp["t_low"]
    h_s, h_r = inp["H_strategy"], inp["H_regime"]

    s_final = s0 * e * w * f                      # 第 5 步
    t_low_pass = s_final >= t_low                  # 第 6 步（只在此判一次）
    w_target = s_final if t_low_pass else 0.0
    w_target *= h_s * h_r                          # 第 6b 步：H 在此乘，折减后不再判 t_low
    w_capped = min(w_target, LE_MAX_SYMBOL_POS)    # 第 7 步
    return dict(S_final=s_final, w_target=w_target, w_capped=w_capped,
                t_low_pass=t_low_pass, h_in_s_final=False)


def ref_from_s_final(inp: dict) -> dict:
    """F4/F5 的入口：S_final 已给，从第 6 步接着跑。"""
    s_final, t_low = inp["S_final"], inp["t_low"]
    t_low_pass = s_final >= t_low
    w_target = s_final if t_low_pass else 0.0
    w_target *= inp["H_strategy"] * inp["H_regime"]
    w_capped = min(w_target, LE_MAX_SYMBOL_POS)
    return dict(S_final=s_final, w_target=w_target, w_capped=w_capped,
                t_low_pass=t_low_pass, h_in_s_final=False)


def ref_order(inp: dict) -> dict:
    """P-D §七 第 8–9 步：必须用 w_capped；min_order_amount 只过滤碎单，不是仓位地板。"""
    w_capped = inp["w_capped"]
    asset, price = inp["total_asset"], inp["price"]
    lot = int(inp.get("lot", LOT))
    floor_amt = float(inp.get("min_order_amount", MIN_ORDER_AMOUNT))

    qty = int(math.floor(w_capped * asset / price / lot)) * lot if w_capped > 0 else 0
    amount = qty * price
    emitted = bool(qty > 0 and amount >= floor_amt)
    return dict(qty=qty, amount=amount, emitted=emitted, order_count=1 if emitted else 0)


def ref_run_case(case: dict) -> dict:
    """一条金标准走完整链。"""
    inp = case["input"]
    if "S0" in inp:
        r = ref_score_chain(inp)
    elif "S_final" in inp:
        r = ref_from_s_final(inp)
    else:
        r = dict(S_final=None, w_target=inp.get("w_target"), w_capped=inp["w_capped"],
                 t_low_pass=None, h_in_s_final=None)
    # 只有给齐下单参数才走第 8–9 步（F2 是 score_chain 层，止于 w_capped）
    if "total_asset" in inp and "price" in inp:
        r.update(ref_order({**inp, "w_capped": r["w_capped"]}))
    return r


# ---------------------------------------------------------------- 对拍
def compare(case: dict, got: dict, tol: float) -> None:
    cid = case["id"]
    for k, want in case["expected_outputs"].items():
        if k not in got:
            rec(f"{cid}.{k}", False, "实现未返回该字段")
            continue
        g = got[k]
        if isinstance(want, bool) or isinstance(want, str):
            rec(f"{cid}.{k}", g == want, f"期望 {want} / 实得 {g}")
            continue
        d = abs(float(g) - float(want))
        rec(f"{cid}.{k}", d <= tol, f"期望 {want} / 实得 {g}（Δ{d:.3e}，容差 {tol:g}）")


def check_assertions(case: dict, out: dict) -> None:
    """把 assertions 变成可执行检查；无法区分的情形记 INDET（不算 PASS 也不算 FAIL）。"""
    cid, a, inp = case["id"], case["assertions"], case["input"]
    for k, want in a.items():
        if k == "H_inside_S_final":
            if out.get("S_final") is None:
                continue
            s_expected_no_h = (inp["S0"] * inp["E_score"] * inp["WatchList_coeff"] * inp["F_total"]
                               if "S0" in inp else inp["S_final"])
            ok = abs(float(out["S_final"]) - s_expected_no_h) <= case["tolerance"]
            rec(f"{cid}.{k}", ok == (want is False),
                f"S_final 应不含 H（期望 {s_expected_no_h:.6f}，实得 {out['S_final']:.6f}）")
        elif k == "t_low_rechecked_after_H":
            # 只有当折减后确实跌破 t_low 时，这条断言才有区分力
            w, t_low = float(out.get("w_target") or 0.0), float(inp["t_low"])
            if w > 0 and w < t_low:
                ok = bool(out.get("emitted"))
                rec(f"{cid}.{k}", ok == (want is False),
                    f"折减后 w_target={w:.6f} < t_low={t_low} 但 emitted={out.get('emitted')}"
                    "（说明未二次判 t_low）")
            else:
                print(f"INDET | {cid}.{k} | 该 case 折减后未跌破 t_low，此断言无区分力", flush=True)
        elif k == "t_low_pass_on_S_final":
            if out.get("S_final") is None:
                continue
            ok = (float(out["S_final"]) >= float(inp["t_low"])) == bool(want)
            rec(f"{cid}.{k}", ok, f"S_final={out['S_final']:.6f} vs t_low={inp['t_low']}")
        elif k == "le_max_symbol_pos":
            ok = float(out.get("w_capped") or 0.0) <= LE_MAX_SYMBOL_POS + 1e-12
            rec(f"{cid}.{k}", ok == bool(want), f"w_capped={out.get('w_capped')}")
        elif k == "emitted":
            rec(f"{cid}.{k}", bool(out.get("emitted")) == bool(want),
                f"期望 {want} / 实得 {out.get('emitted')}")
        else:
            print(f"SKIP | {cid}.{k} | 无自动检查器，需人工判读（guard: {case.get('guards', '')[:40]}…）",
                  flush=True)


def f3_guard_check(case: dict, out: dict) -> None:
    """F3 的 guard：若误用 w_target 会算成另一个数量级——反推隐含权重卡住它。"""
    if case["id"] != "F3":
        return
    inp = case["input"]
    implied_w = float(out["qty"]) * float(inp["price"]) / float(inp["total_asset"])
    rec("F3.guard_未误用_w_target（反推隐含权重 ≤ 单标上限）",
        implied_w <= LE_MAX_SYMBOL_POS + 1e-9,
        f"隐含权重={implied_w:.6f}（qty={out['qty']} × price / 总资产）")


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--impl", default=None, help="dsh 实现入口 module:func")
    ap.add_argument("--quant", default=None, help="dsh quant 目录（加进 sys.path）")
    ap.add_argument("--case", default=None, help="只跑指定 case（F2/F3/F4/F5）")
    ap.add_argument("--case-file", default=None, help="金标准文件（默认自动探测 accept/golden_case.json）")
    a = ap.parse_args()

    data = json.loads(Path(a.case_file or CASE_FILE).read_text(encoding="utf-8"))
    cases = [c for c in data["cases"] if c["id"] != "F1"]      # F1 属算子层，由 run_golden_f1 管
    if a.case:
        cases = [c for c in cases if c["id"] == a.case]

    hdr("① 契约自洽性（参考实现 vs 金标准）")
    for c in cases:
        out = ref_run_case(c)
        compare(c, out, float(c["tolerance"]))
        check_assertions(c, out)
        f3_guard_check(c, out)

    hdr("② 与 dsh 实现对拍")
    if not a.impl:
        # 自动探测，命中则直接对拍
        if a.quant:
            sys.path.insert(0, str(Path(a.quant).resolve()))
        cands = ["engine.dgate:run_case", "engine.d_gate:run_case", "engine.risk:run_case",
                 "engine.score:run_case", "engine.gates:run_case", "engine.dgate:score_chain",
                 "engine.score:score_chain", "engine.risk:score_chain"]
        hit = None
        for spec in cands:
            mod, fn = spec.split(":")
            try:
                m = importlib.import_module(mod)
                if hasattr(m, fn):
                    hit = spec
                    break
            except Exception:
                continue
        if hit is None:
            BLOCKED.append("dsh 侧未发现 D 网关实现（试过 8 个候选入口名）")
            print("BLOCKED | dsh 侧无 D 网关实现：F2–F5 的对拍要等 engine 出现分数链/下单层代码\n"
                  "        建议接口签名（写进 P-D 卡，dsh 按此实现即可直接对拍）：\n"
                  "          engine/dgate.py: def run_case(inp: dict) -> dict\n"
                  "            入参：金标准 input 原样（S0/E_score/.../total_asset/price）\n"
                  "            出参：至少含 S_final, w_target, w_capped, qty, amount, emitted\n"
                  "        另需单项入口（便于单元测试）：\n"
                  "          def score_chain(S0, E_score, WatchList_coeff, F_total, H_strategy, H_regime, t_low) -> dict\n"
                  "          def order_layer(w_capped, total_asset, price, lot=100, min_order_amount=2000) -> dict",
                  flush=True)
            a.impl = None
        else:
            print(f"探测到候选实现：{hit}", flush=True)
            a.impl = hit

    if a.impl:
        if a.quant:
            sys.path.insert(0, str(Path(a.quant).resolve()))
        mod, fn = a.impl.split(":")
        impl = getattr(importlib.import_module(mod), fn)
        for c in cases:
            try:
                got = impl(dict(c["input"]))
            except TypeError:
                got = impl(**c["input"])
            except Exception as e:  # 实现报错也是 FAIL，但要留下异常类型
                rec(f"{c['id']} 实现可执行", False, f"{type(e).__name__}: {e}")
                continue
            compare(c, got, float(c["tolerance"]))
            check_assertions(c, got)
            f3_guard_check(c, got)

    return summary()


def summary() -> int:
    hdr("汇总")
    bad = [x for x in RESULTS if not x[1]]
    print(f"共 {len(RESULTS)} 项，PASS {len(RESULTS) - len(bad)}，FAIL {len(bad)}", flush=True)
    for n, _, d in bad:
        print(f"  ✗ {n} | {d}", flush=True)
    for b in BLOCKED:
        print(f"  ⏸ BLOCKED: {b}", flush=True)
    if bad:
        print("FAIL（契约自洽性或实现对拍未通过）", flush=True)
        return 1
    if BLOCKED:
        print("SELF-CONSISTENT（金标准与契约自洽；dsh 实现待补，非失败）", flush=True)
        return 2
    print("PASS", flush=True)
    return 0


if __name__ == "__main__":
    sys.exit(main())
