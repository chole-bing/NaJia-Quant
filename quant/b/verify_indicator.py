# -*- coding: utf-8 -*-
"""指标类公式的**数值对拍**（B 类：纯指标，无买卖信号）。

为什么需要一条独立产线
----------------------
现有 Q9（`b.verify.compare`）验的是「**买卖点是否一致**」：
原公式触发买入的日子，翻译后的策略是不是也在同一天买。
这对交易系统（A 类，如 KDJ）成立，对**纯指标**（B 类，如布林带宽槽）毫无意义 ——
后者 132 行零个买卖条件，输出全是 DRAWBAND / DRAWTEXT，压根不产生信号。
拿「买卖点一致」去验它，只能得出「一致率 0%」这种既对又无用的结论。

B 类要验的是**数值**：同一个指标（K、D、J、布林上下轨、带宽），
原公式算出的序列与翻译代码算出的序列，**逐日相减**，差值要小到可以忽略。

判据（为什么是 1e-9 而不是 0）
------------------------------
两边都是 IEEE754 double，同样的算式换个求和顺序末位就会差 1 ulp。
要求逐位相等等于要求「翻译方必须复刻原实现的浮点顺序」，那是苛求；
但 1e-9 的相对误差对价格量级的指标来说，比任何交易决策的粒度都小 3 个数量级，
足以证明「不是一个算错、一个算对」。

    max |a-b| / max(|a|, 1e-12)  <  1e-9   且   超标天数 == 0

三个必须处理的口径（踩过才知道）
--------------------------------
1. **日期对齐**：只比两边都有的日期。翻译侧多出/缺失的日期单独列为 `missing`，
   不参与误差统计，但会在结论里报出来 —— 缺日期本身就说明有一边算错了。
2. **NaN**：两边都 NaN 算一致（指标在窗口不足时本就该是 NaN）；
   一边 NaN 另一边有值 **算不一致**，那是实打实的错，不是"缺失"。
3. **分母**：用 `max(|a|, 1e-12)` 而不是 `|a|`。指标穿过 0 时分母趋零，
   直接除会炸出 inf，把「几乎相等」判成灾难。

用法
----
    from b.verify_indicator import compare
    r = compare(orig, transp, names=["K","D","J"])
    # orig / transp: pandas.DataFrame，含 date 列 + 各指标列

命令行（对已有产物）：
    python -m b.verify_indicator --orig a.csv --trans b.csv --names K,D,J
"""
from __future__ import annotations

import json
from pathlib import Path
from typing import Any, Dict, List, Optional, Sequence

TOL = 1e-9
DENOM_FLOOR = 1e-12


def _to_frame(obj: Any):
    import pandas as pd
    if isinstance(obj, pd.DataFrame):
        return obj.copy()
    if isinstance(obj, (str, Path)):
        p = Path(obj)
        if p.suffix.lower() in (".parquet", ".pq"):
            return pd.read_parquet(p)
        return pd.read_csv(p, encoding="utf-8-sig")
    raise TypeError(f"不支持的输入类型：{type(obj).__name__}")


def _normalize(df, date_col: str = "date"):
    """日期统一成 YYYY-MM-DD 字符串，排序去重（同一天两行是数据错误，先报出来）。"""
    import pandas as pd
    if date_col not in df.columns:
        raise ValueError(f"缺日期列 {date_col!r}，现有列：{list(df.columns)}")
    out = df.copy()
    out[date_col] = pd.to_datetime(out[date_col]).dt.strftime("%Y-%m-%d")
    dup = int(out[date_col].duplicated().sum())
    out = out.drop_duplicates(subset=[date_col], keep="last").sort_values(date_col)
    return out.reset_index(drop=True), dup


def compare(orig: Any, transp: Any, names: Sequence[str], *,
            tol: float = TOL, date_col: str = "date") -> Dict[str, Any]:
    """逐指标逐日比数值。返回可直接落盘的结果字典。"""
    import math

    import pandas as pd

    a, dup_a = _normalize(_to_frame(orig), date_col)
    b, dup_b = _normalize(_to_frame(transp), date_col)

    only_a = sorted(set(a[date_col]) - set(b[date_col]))
    only_b = sorted(set(b[date_col]) - set(a[date_col]))
    common = sorted(set(a[date_col]) & set(b[date_col]))

    ai = a.set_index(date_col).reindex(common)
    bi = b.set_index(date_col).reindex(common)

    items: List[Dict[str, Any]] = []
    for name in names:
        if name not in a.columns:
            items.append({"name": name, "status": "MISSING_IN_ORIG",
                          "detail": f"原公式侧没有列 {name}（现有：{list(a.columns)}）"})
            continue
        if name not in b.columns:
            items.append({"name": name, "status": "MISSING_IN_TRANSP",
                          "detail": f"翻译侧没有列 {name}（现有：{list(b.columns)}）"})
            continue
        sa = pd.to_numeric(ai[name], errors="coerce")
        sb = pd.to_numeric(bi[name], errors="coerce")
        both_nan = sa.isna() & sb.isna()
        one_nan = sa.isna() ^ sb.isna()
        valid = (~sa.isna()) & (~sb.isna())

        over: List[Dict[str, Any]] = []
        max_err = 0.0
        for d in common:
            if both_nan.loc[d]:
                continue                       # 两边都空 = 一致
            if one_nan.loc[d]:
                over.append({"date": d, "orig": _j(sa.loc[d]), "transp": _j(sb.loc[d]),
                             "rel_err": None, "kind": "NAN_MISMATCH"})
                continue
            va, vb = float(sa.loc[d]), float(sb.loc[d])
            if math.isinf(va) or math.isinf(vb):
                if va != vb:
                    over.append({"date": d, "orig": va, "transp": vb,
                                 "rel_err": None, "kind": "INF_MISMATCH"})
                continue
            den = max(abs(va), DENOM_FLOOR)
            err = abs(va - vb) / den
            max_err = max(max_err, err)
            if err > tol:
                over.append({"date": d, "orig": va, "transp": vb,
                             "rel_err": err, "kind": "OVER_TOL"})
        n_valid = int(valid.sum())
        items.append({
            "name": name,
            "status": "PASS" if not over else "FAIL",
            "compared_days": n_valid,
            "nan_both": int(both_nan.sum()),
            "nan_mismatch": int(one_nan.sum()),
            "over_tol_days": len([o for o in over if o["kind"] == "OVER_TOL"]),
            "max_rel_err": max_err if n_valid else None,
            "tol": tol,
            "samples": over[:20],
        })

    judged = [i for i in items if i.get("status") in ("PASS", "FAIL")]
    verdict = "PASS" if judged and all(i["status"] == "PASS" for i in judged) else "FAIL"
    if not judged:
        verdict = "NO_OBJECT"

    return {
        "verdict": verdict,
        "tol": tol,
        "days_common": len(common),
        "days_only_orig": only_a[:20],
        "days_only_transp": only_b[:20],
        "n_only_orig": len(only_a),
        "n_only_transp": len(only_b),
        "dup_dates_orig": dup_a,
        "dup_dates_transp": dup_b,
        "items": items,
        "note": ("数值对拍：判据 max|a-b|/max(|a|,1e-12) < tol 且超标天数 0。"
                 "两边都 NaN 算一致；一边 NaN 算不一致（NAN_MISMATCH）。"
                 "缺失日期不计误差但要单独看 —— 缺日期本身就说明有一边算错了。"),
    }


def _j(v: Any) -> Any:
    try:
        import math
        f = float(v)
        return None if math.isnan(f) else f
    except Exception:                                           # noqa: BLE001
        return None


def _selftest() -> List[tuple]:
    """合成数据自检：能不能抓住「算错」、会不会误伤「浮点末位」。"""
    import pandas as pd
    res: List[tuple] = []
    dates = [f"2023-01-{i:02d}" for i in range(1, 11)]
    base = [1.0 + 0.1 * i for i in range(10)]

    # ① 完全一致 → PASS
    r = compare(pd.DataFrame({"date": dates, "K": base}),
                pd.DataFrame({"date": dates, "K": base}), ["K"])
    res.append(("完全一致判 PASS", r["verdict"] == "PASS", f"verdict={r['verdict']}"))

    # ② 末位浮点差（1e-15 相对）→ 仍 PASS（不许误伤）
    tiny = [v * (1 + 1e-15) for v in base]
    r = compare(pd.DataFrame({"date": dates, "K": base}),
                pd.DataFrame({"date": dates, "K": tiny}), ["K"])
    res.append(("浮点末位差不误判", r["verdict"] == "PASS",
                f"verdict={r['verdict']} max_err={r['items'][0].get('max_rel_err')}"))

    # ③ 真算错（差 10%）→ FAIL，且指出超标 1 天
    wrong = list(base)
    wrong[4] *= 1.1
    r = compare(pd.DataFrame({"date": dates, "K": base}),
                pd.DataFrame({"date": dates, "K": wrong}), ["K"])
    it = r["items"][0]
    res.append(("真算错能抓住", r["verdict"] == "FAIL" and it["over_tol_days"] == 1,
                f"verdict={r['verdict']} 超标={it['over_tol_days']} 天"))

    # ④ 一边 NaN 一边有值 → FAIL 且归为 NAN_MISMATCH（不是"缺失"）
    nanmis = list(base)
    nanmis[2] = float("nan")
    r = compare(pd.DataFrame({"date": dates, "K": base}),
                pd.DataFrame({"date": dates, "K": nanmis}), ["K"])
    it = r["items"][0]
    kinds = {s["kind"] for s in it["samples"]}
    res.append(("单边 NaN 判不一致", r["verdict"] == "FAIL" and "NAN_MISMATCH" in kinds,
                f"nan_mismatch={it['nan_mismatch']} kinds={kinds}"))

    # ⑤ 两边都 NaN → PASS（窗口不足本就该空）
    bothnan = [float("nan")] * 10
    r = compare(pd.DataFrame({"date": dates, "K": bothnan}),
                pd.DataFrame({"date": dates, "K": bothnan}), ["K"])
    res.append(("两边 NaN 算一致", r["verdict"] == "PASS",
                f"verdict={r['verdict']} nan_both={r['items'][0]['nan_both']}"))

    # ⑥ 缺日期不计误差但被报出来
    r = compare(pd.DataFrame({"date": dates, "K": base}),
                pd.DataFrame({"date": dates[:8], "K": base[:8]}), ["K"])
    res.append(("缺日期单独报备", r["n_only_orig"] == 2 and r["verdict"] == "PASS",
                f"only_orig={r['n_only_orig']} verdict={r['verdict']}"))

    # ⑦ 指标穿过 0 不会炸 inf（分母兜底）
    zero = [0.0] * 10
    near = [1e-13] * 10
    r = compare(pd.DataFrame({"date": dates, "K": zero}),
                pd.DataFrame({"date": dates, "K": near}), ["K"])
    err = r["items"][0].get("max_rel_err")
    res.append(("过零点不炸 inf", err is not None and err < float("inf"),
                f"max_rel_err={err}"))

    # ⑧ 缺列直接报 MISSING_IN_ORIG，不当成 PASS
    r = compare(pd.DataFrame({"date": dates, "K": base}),
                pd.DataFrame({"date": dates, "D": base}), ["K"])
    res.append(("缺列不静默通过", r["verdict"] == "NO_OBJECT"
                and r["items"][0]["status"] == "MISSING_IN_TRANSP",
                f"verdict={r['verdict']} status={r['items'][0]['status']}"))
    return res


def main(argv: Optional[List[str]] = None) -> int:
    import argparse
    ap = argparse.ArgumentParser(description="指标类公式数值对拍")
    ap.add_argument("--orig", help="原公式指标序列（csv/parquet）")
    ap.add_argument("--trans", help="翻译代码算出的序列（csv/parquet）")
    ap.add_argument("--names", help="要比的指标列，逗号分隔（如 K,D,J）")
    ap.add_argument("--tol", type=float, default=TOL)
    ap.add_argument("--out", help="结果 JSON 落盘路径")
    ap.add_argument("--selftest", action="store_true")
    a = ap.parse_args(argv)

    if a.selftest or not (a.orig and a.trans and a.names):
        rows = _selftest()
        n = sum(1 for r in rows if r[1])
        for name, ok, detail in rows:
            print(f"{'PASS' if ok else 'FAIL'} | {name} | {detail}")
        print(f"\n{n}/{len(rows)} PASS")
        return 0 if n == len(rows) else 1

    r = compare(a.orig, a.trans, [x.strip() for x in a.names.split(",") if x.strip()],
                tol=a.tol)
    print(json.dumps(r, ensure_ascii=False, indent=2)[:4000])
    if a.out:
        Path(a.out).write_text(json.dumps(r, ensure_ascii=False, indent=2),
                               encoding="utf-8", newline="\n")
    return 0 if r["verdict"] == "PASS" else 1


if __name__ == "__main__":
    import sys
    sys.exit(main(sys.argv[1:]))
