# -*- coding: utf-8 -*-
"""F 折减传导口径的验收守卫：score（旧）与 post_cap（新）两条路径都必须可证。

为什么不能只靠 accept/check.py：那边只验「结果对不对」（42 条），
验不出「F 折减到底有没有接到发单上」——而后者正是 2026-12-02 发现的缺陷：
旧口径下 F 从 1.0 打到 0.70，发单金额一分不变，但所有验收照样全绿。

五条断言：
  T1 默认口径必须是 score（未审批不许悄悄换）
  T2 dry 期（f_total=1.0）两种口径输出逐值一致（换口径不能改变现状）
  T3 score 口径 F=0.9：发单金额与 F=1.0 相同 → 复现「折减无效」这个缺陷
  T4 post_cap 口径 F=0.9：发单金额 ≈ 基准 × 0.9（整手取整容差内）→ 证明修法有效
  T5 post_cap 不踢票：过 t_low 只数与 F=1.0 相同（风控不该污染 alpha 准入）
"""
from __future__ import annotations

import sys
from pathlib import Path

QUANT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(QUANT))

import d.gate as G  # noqa: E402

DATE = "2026-12-01"
ok = 0
bad = 0


def chk(name: str, cond: bool, detail: str) -> None:
    global ok, bad
    if cond:
        ok += 1
        print(f"  PASS  {name}  {detail}")
    else:
        bad += 1
        print(f"  FAIL  {name}  {detail}")


def run(f_total: float | None, mode: str | None) -> dict:
    """跑一次 run_day；f_total/mode 为 None 时走真实配置。"""
    orig_state, orig_cfg = G._f_state, None
    cfg_path = QUANT / "d" / "config.yaml"
    txt = cfg_path.read_text(encoding="utf-8")
    try:
        if f_total is not None:
            def fake(cfg, as_of, _f=f_total):
                d = orig_state(cfg, as_of)
                d["f_total"] = _f
                return d
            G._f_state = fake
        if mode is not None:
            cfg_path.write_text(
                txt.replace("default: score\n    range: [score, post_cap]",
                            f"default: {mode}\n    range: [score, post_cap]"),
                encoding="utf-8")
            G._CACHE.clear()
            G._VALUES_CACHE.clear()
        s = G.run_day(as_of=DATE, write=False)["scores"]
        e = s[s["emitted"]]
        return {"n": int(len(e)), "amount": float(e["amount"].sum()),
                "codes": sorted(e["code"].tolist()),
                "n_pass": int(s["t_low_pass"].sum()),
                "mode": str(s["f_apply_mode"].iloc[0])}
    finally:
        G._f_state = orig_state
        cfg_path.write_text(txt, encoding="utf-8")
        G._CACHE.clear()
        G._VALUES_CACHE.clear()


def main() -> int:
    print(f"F 折减口径守卫（{DATE}）")
    real = run(None, None)
    print(f"  真实配置：mode={real['mode']} 发单 {real['n']} 只 / {real['amount']:.0f} 元")

    chk("T1 默认口径 = score", real["mode"] == "score", f"实为 {real['mode']}")

    base_score = run(1.0, "score")
    base_post = run(1.0, "post_cap")
    chk("T2 dry 期两口径一致",
        base_score["amount"] == base_post["amount"] and base_score["codes"] == base_post["codes"],
        f"score {base_score['amount']:.0f} vs post_cap {base_post['amount']:.0f}")

    s09 = run(0.9, "score")
    chk("T3 旧口径 F=0.9 零影响（缺陷复现）",
        abs(s09["amount"] - base_score["amount"]) < 1.0,
        f"F=1.0 {base_score['amount']:.0f} → F=0.9 {s09['amount']:.0f}"
        f"（只踢票，不压仓位）")

    p09 = run(0.9, "post_cap")
    ratio = p09["amount"] / base_post["amount"] if base_post["amount"] else 0
    chk("T4 新口径 F=0.9 仓位 ×0.9",
        abs(ratio - 0.9) < 0.03,
        f"{base_post['amount']:.0f} → {p09['amount']:.0f}，实际比例 {ratio:.4f}"
        f"（整手取整容差 3%）")

    chk("T5 新口径不踢票（不污染 t_low 准入）",
        p09["n_pass"] == base_post["n_pass"],
        f"过 t_low {base_post['n_pass']} → {p09['n_pass']}；"
        f"对照旧口径 {s09['n_pass']}（被踢掉 {base_post['n_pass'] - s09['n_pass']} 只）")

    print(f"\n{ok} PASS / {bad} FAIL")
    return 0 if bad == 0 else 1


if __name__ == "__main__":
    raise SystemExit(main())
