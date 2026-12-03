"""P21 · 档位控件不许藏退化档（HR-103 收口的机器守卫）。

为什么有这条（2026-12-03 第 53 轮实测，人工发现的 bug）
------------------------------------------------------
老板看到的是一根「敞口档位」滑条：40% / 30% / 20% / 10% / 0%，五个档。

实测 reject（全收或全拒）模式在 7 个交易日上的平均敞口是：
  40.0% / 29.9% / **0.0% / 0.0% / 0.0%**
也就是 **声明 5 档、实际只有 3 档不同**；后三档拨过去没有任何区别。
老板以为自己有 5 档风控，其实只有 3 档 —— 这是「控件在说谎」。

为什么不能只写进说明文字
------------------------
第 53 轮初版就是这么干的：把「reject 低档断崖」写成一句 note 放进接口。
但 note 是给人看的散文，**机器不读它**，页面也可以选择不渲染它。
下一次有人改前端、或者换一版 UI，这句话就消失了，而退化档位还在。
所以必须在接口里落成结构化的 `effective_levels` / `degenerate_pairs`，
并且页面必须真的把它显示出来。

判据（三条，全绿才 GREEN）
--------------------------
  1. 每个模式都声明了 effective_levels，且**等于实测去重后的敞口档数**
     （声明值与真源重算值不一致 → 说明有人在编声明，红）；
  2. 退化档位必须被点到名（degenerate_pairs 覆盖全部相邻且 |Δ|<1pp 的档）；
  3. 页面 risk.html 必须渲染「有效档位」（只把数塞进 JSON 不算交付）。

口径：只读，直接调用适配器 + 读静态页，不起服务，避免端口未起时假 BLOCKED。
"""
from __future__ import annotations

import io
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from _common import BLOCKED, GREEN, QUANT, RED, blocked, emit  # noqa: E402

REPRO = "python scripts/probes/p21_exposure_ladder.py"
PAGE = QUANT / "ui" / "static" / "pages" / "risk.html"


def _levels():
    sys.path.insert(0, str(QUANT))
    sys.path.insert(0, str(QUANT / "ui"))
    from api import exposure_api as E
    return E.get_levels()


def main() -> int:
    try:
        d = _levels()
    except Exception as exc:                      # noqa: BLE001
        return blocked("P21", "敞口适配器跑不起来，无法判定：{0}".format(exc),
                       source="ui/api/exposure_api.get_levels", repro=REPRO)

    if not d.get("ok"):
        return blocked("P21", "敞口实测数据缺失：{0}".format(d.get("message")),
                       source="docs/exposure_levels_bench.json", repro=REPRO)

    checks = []
    bad_declare, bad_degen = [], []
    for mode in ("trim", "reject"):
        rows = d["modes"].get(mode) or []
        v = d["modes"].get(mode + "_verdict") or {}
        if not rows:
            bad_declare.append("{0}: 无实测行".format(mode))
            continue

        # 判据 1：声明的 effective_levels 必须等于按实测重算的去重档数
        recomputed = len(sorted({round(r["mean_pct"], 1) for r in rows}))
        declared = v.get("effective_levels")
        if not isinstance(declared, int) or isinstance(declared, bool):
            bad_declare.append("{0}: 未声明 effective_levels".format(mode))
        elif declared != recomputed:
            bad_declare.append("{0}: 声明 {1} ≠ 实测 {2}".format(mode, declared, recomputed))

        # 判据 2：所有 |Δ|<1pp 的相邻档都要被 degenerate_pairs 点到
        expect = [(rows[i - 1]["lambda"], rows[i]["lambda"])
                  for i in range(1, len(rows))
                  if abs(rows[i - 1]["mean_pct"] - rows[i]["mean_pct"]) < 1.0]
        got = [(x.get("lambda_hi"), x.get("lambda_lo"))
               for x in (v.get("degenerate_pairs") or [])]
        missing = [p for p in expect if p not in got]
        if missing:
            bad_degen.append("{0}: 漏报退化档 {1}".format(mode, missing))

    checks.append(("① 有效档数声明与实测一致", not bad_declare,
                   "；".join(bad_declare) or "trim/reject 声明值全部等于重算值"))
    checks.append(("② 退化档位必须点名", not bad_degen,
                   "；".join(bad_degen) or "全部 |Δ|<1pp 的相邻档均已列入 degenerate_pairs"))

    # 判据 3：页面必须真的显示「有效档位」
    if not PAGE.is_file():
        return blocked("P21", "风控页不存在，无法判定是否渲染有效档位",
                       source=str(PAGE), repro=REPRO)
    src = io.open(PAGE, encoding="utf-8", errors="ignore").read()
    rendered = ("effective_levels" in src) and ("有效档位" in src)
    checks.append(("③ 页面渲染「有效档位」", rendered,
                   "risk.html 含 effective_levels={0} / 有效档位={1}".format(
                       "effective_levels" in src, "有效档位" in src)))

    failed = [c for c in checks if not c[1]]
    fact = "；".join("{0} → {1}（{2}）".format(c[0], "ok" if c[1] else "FAIL", c[2])
                     for c in checks)
    summary = []
    for mode in ("trim", "reject"):
        v = d["modes"].get(mode + "_verdict") or {}
        summary.append("{0} {1}/{2} 档有效".format(
            mode, v.get("effective_levels"), v.get("declared_levels")))
    actual = "；".join(summary)

    if failed:
        return emit("P21", RED, "敞口档位控件存在退化档却未声明/未显示（假控件）",
                    fact=fact,
                    expect="每个模式声明 effective_levels 并与实测一致；退化档点名；页面渲染",
                    actual=actual,
                    source="GET /api/exposure/levels → ui/api/exposure_api.py + risk.html",
                    repro=REPRO,
                    impact="老板看到 5 档滑条，实际只有 2-3 档不同；"
                           "他按「调到 20% 降风险」操作时敞口会直接归零，且没有任何提示")
    return emit("P21", GREEN, "敞口档位控件如实声明有效档数并显示退化档",
                fact=fact,
                expect="声明值=实测去重档数；退化档点名；页面可见",
                actual=actual,
                source="GET /api/exposure/levels",
                repro=REPRO,
                impact="无：老板能看到「5 档里只有 3 档真不同」，不会误以为有 5 档")


if __name__ == "__main__":
    sys.exit(main())
