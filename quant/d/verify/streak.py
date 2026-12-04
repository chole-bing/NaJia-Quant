# -*- coding: utf-8 -*-
"""连续交易日九步达标（streak）机械判定。

为什么要有它
--------------------------------------------------------------------------
「state/pipeline 下连续三个交易日 9/9 ok」（R30-01 口径）此前没有任何代码
机械计算过——只能靠人翻文件。后果：

1. **口径漂移**：11-28 是周六（非交易日），却留了 state 文件且只有 1 步，
   人眼判读时很容易把它误算进"连续交易日"。
2. **缺日不可见**：某交易日压根没跑（没有 state 文件）和"跑了但有步失败"
   在口径上都是断点，但没有工具能把断在哪、为什么断一次说清。
3. **skipped 算不算**：flow/ingest 是当日采集步，补历史日必然 skip。
   机械口径明确规定：skipped ≠ ok，9/9 必须九步全 ok——不因"skip 有理由"
   而放宽，否则"连续达标"可被任意解释。

判定口径（写死，不许参数放宽）
--------------------------------------------------------------------------
· 从 --upto（默认 trade_cal 最新交易日）往前逐个**交易日**检查
  state/pipeline/<日期>.json；
· 一天达标 = 九步（d.pipeline.STEPS 的 9 个 key）全部 status=="ok"，步骤
  集合恰好是九步（少一步、多一步、顺序无关都不算）；
· 非交易日完全忽略（它的 state 文件若有，列入 ignored_non_trade_days 供诊断，
  2026-11-28 周六的文件就在这里）；
· 遇到第一个不达标的交易日即停止，把该天的缺口逐条列进 break；
· 数据缺口如实呈现：缺文件 / 缺哪步 / 为什么 skip，**不做任何补数或推断**。

用法
--------------------------------------------------------------------------
    ./.venv/Scripts/python.exe -m d.verify.streak
    ./.venv/Scripts/python.exe -m d.verify.streak --upto 2026-11-30
    ./.venv/Scripts/python.exe -m d.verify.streak --json state/loop/streak_now.json
"""
from __future__ import annotations

import argparse
import datetime as dt
import json
import os
from pathlib import Path
from typing import Any, Optional

ROOT = Path(__file__).resolve().parents[2]        # quant/
PIPELINE_DIR = ROOT / "state" / "pipeline"

#: 达标要求的连续交易日数（R30-01 口径：连续三个交易日 9/9 ok）
TARGET = 3


def _now_iso() -> str:
    return dt.datetime.now().isoformat(timespec="seconds")


def _atomic_write(path: Path, payload: dict) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_suffix(path.suffix + ".tmp")
    tmp.write_text(json.dumps(payload, ensure_ascii=False, indent=2), encoding="utf-8")
    os.replace(tmp, path)


def _required_keys() -> list[str]:
    """九步的 key（从 d.pipeline 取，保持单一口径）。"""
    from d.pipeline import ORDER

    return list(ORDER)


def day_report(as_of: str, state_dir: Path | None = None,
               required: Optional[list[str]] = None) -> dict[str, Any]:
    """单个交易日的达标明细。达标与否看 `ok` 字段。"""
    state_dir = state_dir or PIPELINE_DIR
    required = required or _required_keys()
    p = state_dir / f"{as_of}.json"
    rep: dict[str, Any] = {"date": as_of, "state_file": str(p), "ok": False}

    if not p.exists():
        rep["reason"] = "missing_state"
        rep["detail"] = "该交易日没有 state/pipeline 状态文件（九步没跑过）"
        return rep

    try:
        doc = json.loads(p.read_text(encoding="utf-8"))
    except Exception as e:                       # noqa: BLE001 —— 坏文件也是断点
        rep["reason"] = "unreadable_state"
        rep["detail"] = f"{type(e).__name__}: {e}"
        return rep

    steps = {str(s.get("key")): s for s in (doc.get("steps") or []) if s.get("key")}
    rep["steps_present"] = len(steps)
    rep["steps_required"] = len(required)

    missing = [k for k in required if k not in steps]
    not_ok = {k: str(steps[k].get("status")) for k in required
              if k in steps and steps[k].get("status") != "ok"}
    extra = sorted(set(steps) - set(required))

    if missing or not_ok or extra:
        rep["reason"] = "steps_not_all_ok"
        if missing:
            rep["missing_steps"] = missing
        if not_ok:
            rep["non_ok_steps"] = not_ok
        if extra:
            rep["extra_steps"] = extra
        gaps = [f"{k}=缺失" for k in missing] + \
               [f"{k}={v}" for k, v in not_ok.items()] + \
               [f"{k}=多余" for k in extra]
        rep["detail"] = "；".join(gaps)[:600]
        return rep

    rep["ok"] = True
    rep["detail"] = f"9/9 ok（updated_at={doc.get('updated_at')}）"
    return rep


def streak(state_dir: Path | None = None, cal=None,
           upto: Optional[str] = None, max_lookback: int = 30) -> dict[str, Any]:
    """机械计算「连续 N 个交易日 9/9 ok」。

    返回 dict：streak（当前连续达标天数，从 upto 往前数）、met（是否 ≥ TARGET）、
    days（本次检查过的交易日明细）、break（断点那天的明细，达标即无）、
    ignored_non_trade_days（区间内留有 state 文件的非交易日——如 11-28 周六）。
    """
    if cal is None:
        from d import trade_cal
        # 不许裸 load()：日历落后时 latest_trade_day() 会返回一个「看起来正常」的旧日期，
        # 于是「连续 N 日达标」被静默算成上一周的数（P28 / P31 同源病）。
        # 这里先自证日历是今天的，建不出来就抛，交给调用方判 BLOCKED。
        cal, _note = trade_cal.ensure_fresh()
        # _note 只是「skip/rebuilt」的说明串，不参与判定：建不出来时 ensure_fresh 自己抛，
        # 调用方据此判 BLOCKED，不许拿旧日历继续算。

    required = _required_keys()
    end = dt.date.fromisoformat(upto) if upto else cal.latest_trade_day()
    if end is None:
        raise RuntimeError("trade_cal 为空，无法确定起始交易日")

    # 从 end 往前收 max_lookback 个交易日（足够覆盖 TARGET 的判定窗口）
    days_back: list[str] = []
    cur = end
    while len(days_back) < max_lookback:
        if cal.is_trade_day(cur):
            days_back.append(cur.isoformat())
        prev_d = cal.prev(cur)
        if prev_d is None:
            break
        cur = prev_d

    # 区间内留有 state 文件的非交易日（诊断用：说明有人补跑过非交易日）
    lo, hi = cur, end
    ignored: list[dict[str, str]] = []
    if state_dir is None:
        state_dir = PIPELINE_DIR
    for f in sorted(state_dir.glob("*.json")):
        d = f.stem
        try:
            dd = dt.date.fromisoformat(d)
        except ValueError:
            continue                        # ALERT_*.json / .acceptD.json 等，跳过
        if lo <= dd <= hi and not cal.is_trade_day(dd):
            ignored.append({"date": d, "note": "非交易日的 state 文件，不计入口径"})

    days: list[dict[str, Any]] = []
    n = 0
    brk: Optional[dict[str, Any]] = None
    for d in days_back:
        rep = day_report(d, state_dir, required)
        days.append(rep)
        if rep["ok"]:
            n += 1
            if n >= TARGET:
                break                     # 已连续达标 TARGET 天，判定完成，不再往回扫
        else:
            brk = rep
            break

    return {
        "criterion": "state/pipeline/<交易日>.json 九步全部 status=ok（skipped≠ok）",
        "target": TARGET,
        "upto": end.isoformat(),
        "checked_at": _now_iso(),
        "streak": n,
        "met": n >= TARGET,
        "days": days,
        "break": brk,
        "ignored_non_trade_days": ignored,
    }


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description="连续交易日九步达标机械判定")
    ap.add_argument("--upto", default=None, help="判到哪天（默认 trade_cal 最新交易日）")
    ap.add_argument("--json", dest="json_out", default=None,
                    help="结果落盘路径（同时打印）")
    a = ap.parse_args(argv)

    res = streak(upto=a.upto)

    print(f"口径：{res['criterion']}")
    print(f"判至 {res['upto']}（含），目标连续 {res['target']} 个交易日")
    for d in res["days"]:
        mark = "✓" if d["ok"] else "✗"
        print(f"  {mark} {d['date']}  {d['detail']}")
    for w in res["ignored_non_trade_days"]:
        print(f"  - {w['date']}（非交易日，忽略）")
    print(f"→ streak={res['streak']}  met={res['met']}")

    if a.json_out:
        _atomic_write(ROOT / a.json_out, res)
        print(f"→ {a.json_out}")
    return 0


if __name__ == "__main__":
    try:
        import sys
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    except Exception:                            # noqa: BLE001
        pass
    import sys
    sys.exit(main())
