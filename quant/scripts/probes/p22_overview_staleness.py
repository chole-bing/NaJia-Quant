"""P22 · 整体落后天数必须按最差的块报，不许拿最新的一条线代表全部。

为什么有这条（2026-12-03 第 内部轮次实测，人工发现的 bug）
------------------------------------------------------
`/api/overview` 对外只说一个数：`staleness.behind_days = 1`（按 scores parquet
2026-12-02 算，今天是 2026-12-03）。老板看到「落后 1 个交易日」，以为全站就慢一天。

实测七块各自的真源：
    ov-advice            d/out/2026-11-27/health_report.json     → 落后 5 天
    ov-strategy-brief    d/out/2026-11-27/health_report.json     → 落后 5 天
    ov-event-analysis    （按文件修改时间 2026-11-25）            → 落后 7 天
    ov-events / ov-strategy-run / ov-market / ov-market-analysis → 2026-12-02，落后 0 天

也就是说「1」这个数对其中三块是假的：真实最差是 **7 天**。
一个整体数覆盖两条不同的数据线，就等于用最新的一条代表全部——
这正是老板反复说的「对外展示的数字最可能是假的」。

为什么不能只加一句 note
------------------------
上一版就是这么干的：把「reject 低档断崖」写成 note，机器不读、页面也可不渲染，
下次改前端就消失了（同一轮里 P21 已经踩过这个坑）。
所以本轮把每块的 data_date / behind_days / date_src 落成结构化字段，并加本探针。

判据（四条，全绿才 GREEN）
--------------------------
  1. 每块都必须有 data_date / date_src / behind_days / freshness 四个键
     （取不到日期要显式 unknown，不许省略键让消费方 KeyError）；
  2. `date_src` 只许是 path / mtime / None；用 mtime 推断的必须标出来
     （路径带日期最可信，mtime 只能算旁证，不许混为一谈）；
  3. `worst_behind_days` 必须等于各块 behind_days 的最大值（现算对撞）；
  4. 若最差块的 behind_days 严格大于整体 `staleness.behind_days`，
     则整体数必须被本探针判红——除非接口同时暴露了 worst_behind_days 与 worst_block。

口径：只读，直接调用适配器，不起服务，避免端口未起时假 BLOCKED。
"""
from __future__ import annotations

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from _common import BLOCKED, GREEN, QUANT, RED, blocked, emit  # noqa: E402

REPRO = "python scripts/probes/p22_overview_staleness.py"
KEYS = ("data_date", "date_src", "behind_days", "freshness")


def _overview():
    sys.path.insert(0, str(QUANT))
    sys.path.insert(0, str(QUANT / "ui"))
    from api import overview_sources as O
    return O


def _http_overview():
    """优先从真服务读（拿到与页面完全一致的 staleness）；读不到返回 None。"""
    try:
        import json as _json
        import urllib.request as _u
        with _u.urlopen("http://127.0.0.1:8877/api/overview", timeout=5) as r:
            return _json.loads(r.read().decode("utf-8")).get("data") or None
    except Exception:                                # noqa: BLE001
        return None


def _ref_from_disk():
    """兜底：从 d/out/scores_YYYYMMDD.parquet 里取最新日期当参照日。

    为什么允许这个兜底：探针不能因为服务没起就变绿。参照日只是为了算「落后几天」，
    取 scores 最新日期是与 /api/overview 同源的口径（它也是这么算 latest_artifact_date 的）。
    """
    try:
        names = sorted((QUANT / "d" / "out").glob("scores_*.parquet"))
        if not names:
            return None
        import re as _re
        m = _re.search(r"scores_(\d{4})(\d{2})(\d{2})", names[-1].name)
        return "{0}-{1}-{2}".format(*m.groups()) if m else None
    except Exception:                                # noqa: BLE001
        return None


def main() -> int:
    try:
        O = _overview()
    except Exception as exc:                         # noqa: BLE001
        return blocked("P22", "总览源适配器跑不起来，无法判定：{0}".format(exc),
                       source="ui/api/overview_sources.build", repro=REPRO)

    ov = _http_overview()
    ref = None
    overall = None
    if isinstance(ov, dict):
        ref = ov.get("latest_artifact_date") or ov.get("as_of")
        overall = (ov.get("staleness") or {}).get("behind_days")
    ref_src = "api/overview.latest_artifact_date" if ref else None
    if not ref:
        ref = _ref_from_disk()
        ref_src = "d/out/scores_*.parquet 最新日期（兜底）" if ref else None
    if not ref:
        return blocked("P22", "取不到参照日（服务未起且 d/out 无 scores_*.parquet），"
                              "无法计算各块落后天数", source="d/out/scores_*.parquet",
                       repro=REPRO)

    try:
        src = O.build(ref_date=str(ref)[:10])
    except Exception as exc:                         # noqa: BLE001
        return blocked("P22", "build(ref_date=) 跑不起来：{0}".format(exc),
                       source="ui/api/overview_sources.build", repro=REPRO)

    blocks = src.get("blocks") or {}
    if not blocks:
        return blocked("P22", "七块声明为空，无法判定", source="overview_sources.BLOCKS",
                       repro=REPRO)

    # 判据 1：四个键必须齐
    missing_keys = []
    for bid, v in blocks.items():
        lack = [k for k in KEYS if k not in v]
        if lack:
            missing_keys.append("{0} 缺 {1}".format(bid, ",".join(lack)))

    # 判据 2：date_src 取值合法
    bad_src = [("{0}={1!r}".format(k, v.get("date_src")))
               for k, v in blocks.items() if v.get("date_src") not in ("path", "mtime", None)]

    # 判据 3：worst 必须等于现算最大值
    ints = [v["behind_days"] for v in blocks.values() if isinstance(v.get("behind_days"), int)]
    recomputed_worst = max(ints) if ints else None
    declared_worst = src.get("worst_behind_days")
    worst_ok = (recomputed_worst == declared_worst)

    # 判据 4：最差块 vs 整体数——整体数不得小于最差块（否则就是「拿最新的代表全部」）
    exposed = ("worst_behind_days" in src) and ("worst_block" in src)
    overall_ok = True
    detail4 = "参照日 {0}（{1}）；整体 staleness.behind_days={2!r}；worst={3!r}".format(
        ref, ref_src, overall, declared_worst)
    if isinstance(overall, int) and isinstance(declared_worst, int):
        if declared_worst > overall and not exposed:
            overall_ok = False
    elif not exposed:
        overall_ok = False

    checks = [
        ("① 每块都有 data_date/date_src/behind_days/freshness", not missing_keys,
         "；".join(missing_keys) or "{0} 块四个键齐全".format(len(blocks))),
        ("② date_src 只允许 path/mtime/None", not bad_src,
         "；".join(bad_src) or "全部合法"),
        ("③ worst_behind_days == 各块最大值（现算对撞）", worst_ok,
         "声明={0!r} / 现算={1!r}".format(declared_worst, recomputed_worst)),
        ("④ 整体落后数不小于最差块，或已暴露 worst_block", overall_ok, detail4),
    ]

    # 判据 5：今日有数据的块数必须单独给，且与 today_data 互补。
    # 病根：status=ok 的语义是「源存在可读」，七块全 ok 与 today_artifact=missing
    # 可以同时成立——读 status 的人会得出「今天正常」。所以「今天几块有数据」
    # 必须是一个独立字段，不许靠消费方去二次推断。
    n_today = src.get("today_data_count")
    want_today = sum(1 for v in blocks.values() if v.get("today_data"))
    today_ok = (isinstance(n_today, int) and n_today == want_today
                and isinstance(src.get("blocks_without_today"), list)
                and len(src["blocks_without_today"]) == len(blocks) - want_today)
    checks.append((
        "⑤ 今日有数据的块数单独给出且与逐块一致", today_ok,
        "today_data_count={0!r} / 逐块合计={1} / without_today={2!r}".format(
            n_today, want_today, len(src.get("blocks_without_today") or []))))

    failed = [c for c in checks if not c[1]]
    fact = "；".join("{0} → {1}（{2}）".format(c[0], "ok" if c[1] else "FAIL", c[2])
                     for c in checks)
    per = "，".join("{0} {1}={2}".format(
        k, v.get("data_date"), v.get("behind_days")) for k, v in blocks.items())

    if failed:
        return emit("P22", RED, "整体落后天数掩盖了个别块的严重落后（拿最新的一条线代表全部）",
                    fact=fact,
                    expect="每块单独给 data_date/behind_days，整体数不得小于最差块",
                    actual=per,
                    source="GET /api/overview → ui/api/overview_sources.build(ref_date=)",
                    repro=REPRO,
                    impact="老板看到「落后 1 个交易日」，实际有块落后 5–7 天；"
                           "按「落后 1 天」做决策会用到一周前的建议")
    return emit("P22", GREEN, "每块落后天数单独可查，整体结论按最差块报",
                fact=fact,
                expect="四键齐全 / date_src 合法 / worst 与现算一致 / 整体数不低于最差块",
                actual=per,
                source="GET /api/overview",
                repro=REPRO,
                impact="无：老板能直接看到哪块落后几天，而不再被一个整体数糊住")


if __name__ == "__main__":
    sys.exit(main())
