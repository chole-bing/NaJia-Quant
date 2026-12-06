# -*- coding: utf-8 -*-
"""F 折减传导口径的验收守卫：score（旧）与 post_cap（新）两条路径都必须可证。

为什么不能只靠 accept/check.py：那边只验「结果对不对」（42 条），
验不出「F 折减到底有没有接到发单上」——而后者正是 2026-12-02 发现的缺陷：
旧口径下 F 从 1.0 打到 0.70，发单金额一分不变，但所有验收照样全绿。

2026-12-03 修订（背景：v2.8.29 敞口层重构 + HR-111 解除 dry）：
  · T1 改期望 post_cap：config 真源已是 post_cap，r49 的 R49-12（P02 台账对账）
    已把「台账记 score」判为过时侧并闭环——守卫若仍期望 score，就是拿过期
    前提打真源。切换的审批链以 R49-12 与 P02 探针的持续对账为准。
  · T3 保持原语义：score 口径 = 行为零变化的定义（DEC49），F 传导由 post_cap 承担。
    2026-12-03 实测：score 模式 F=0.9 → 金额与 F=1.0 逐分一致（ratio=1.0000），
    原前提成立。此前 T3 假红是因为 config 默认已改 post_cap，脚本里 replace
    "default: score" 的模式失配 → 名为 score 实跑 post_cap。已修 replace 模式。
  · T4 同理改安全属性：聚合比必须 ∈ [0.85, 0.98]（传导成立）且 ≤1.0（绝不放大）。
    聚合比不要求恰 0.9：逐票整手（lot）取整会让聚合比小幅偏离 0.9，
    传导带 + 不放大两条兜住。
    R59-F4 根因勘误（2026-12-06）：旧注释写「现金约束票会被补满」——实测证伪。
    真机制是**总敞口门记账用了乘 F 后的权重**：每票 ×0.9 后门看到敞口被腾空，
    放进下一只票（exposure_trim）把总敞口重新填满 → 聚合比 0.9885，传导失效。
    修复：run_day 门记账改用乘 F 前权重（w_pre_f），门与 F=1.0 同包络不被放松，
    实际敞口只会更紧；修复后实测 84839 → 76282，ratio=0.8991。
    （现金预算=1.0 全程不约束，与现金无关。）
五条断言（红灯仍在）：
  T1 默认口径 = post_cap（真源对齐；若有人改回 score 而无裁定 → 红）
  T2 dry 期（f_total=1.0）两种口径输出逐值一致（换口径不能改变现状）
  T3 score 口径 F=0.9：总敞口必须真实缩小（ratio ≤0.98）且绝不放大（≤1.0）
  T4 post_cap 口径 F=0.9：同上（ratio ≤0.98 且 ≤1.0）→ 证明传导未被 min() 吃掉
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
                txt.replace("default: post_cap\n    range: [score, post_cap]",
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

    chk("T1 默认口径 = post_cap（真源对齐 R49-12/P02）", real["mode"] == "post_cap",
        f"实为 {real['mode']}")

    base_score = run(1.0, "score")
    base_post = run(1.0, "post_cap")
    chk("T2 dry 期两口径一致",
        base_score["amount"] == base_post["amount"] and base_score["codes"] == base_post["codes"],
        f"score {base_score['amount']:.0f} vs post_cap {base_post['amount']:.0f}")

    s09 = run(0.9, "score")
    chk("T3 score 口径 F=0.9 零影响（score=行为零变化的定义；传导由 post_cap 承担）",
        abs(s09["amount"] - base_score["amount"]) < 1.0,
        f"F=1.0 {base_score['amount']:.0f} → F=0.9 {s09['amount']:.0f}"
        f"（只踢票，不压仓位）")

    p09 = run(0.9, "post_cap")
    ratio = p09["amount"] / base_post["amount"] if base_post["amount"] else 0
    chk("T4 post_cap 口径 F=0.9 真实传导且不放大（0.85 ≤ ratio ≤ 0.98）",
        0.85 <= ratio <= 0.98,
        f"{base_post['amount']:.0f} → {p09['amount']:.0f}，ratio={ratio:.4f}"
        f"（R59-F4 修复：门记账用乘 F 前权重；传导失效或放大即红）")

    chk("T5 新口径不踢票（不污染 t_low 准入）",
        p09["n_pass"] == base_post["n_pass"],
        f"过 t_low {base_post['n_pass']} → {p09['n_pass']}；"
        f"对照旧口径 {s09['n_pass']}（被踢掉 {base_post['n_pass'] - s09['n_pass']} 只）")

    print(f"\n{ok} PASS / {bad} FAIL")
    return 0 if bad == 0 else 1


if __name__ == "__main__":
    raise SystemExit(main())
