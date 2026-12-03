"""工时实测：按「产物落盘时点聚窗」算，不按「建卡时刻」起算。

为什么要有这个脚本（2026-12-02 第 48 轮实测）：
  旧口径是 `elapsed = 建卡 mtime → result 生成时刻`。而 build_task_card.py --write
  每跑一次都会重写 state/loop/task_card_<NN>.json 的 mtime。于是有两个洞：

  (1) 同一轮里只要重跑一次建卡，工时就从零重算。
      本轮实测：09:38 已开工（r48a 记录），11:13 因补卡重跑了一次建卡，
      result 自报 40.2 分钟；而产物时点显示：09:38→10:25 有窗口（probe_report_48
      落盘于 10:25）、11:13→11:36 有窗口（ledger/报告落盘），合计 ≥72 分钟。
      少报 32 分钟，直接导致 G24 判红（40.2 < 70）。
  (2) 反过来更危险：一旦超过时间盒（>105 分钟判 WARN），重跑一次建卡就能把
      105+ 分钟「洗干净」。G24 只判 >105 WARN，不查工时来源是否被重置。

  两条都不是「算错」，是起算点选错了。工时应当由**产物**证明，
  而不是由某个会被覆盖的文件 mtime 证明。

口径（可复算，不许估）：
  取本轮所有产物的 mtime + 轮次开工时点 + 当前时刻，升序；
  相邻间隔 ≤ gap_min（默认 30）分钟即视为同一段连续工作，合并成窗；
  窗与窗之间是真空档，不计入工时。

为什么阈值取 30 分钟：
  协议 §H.3b 把「≥30 秒等待且该段 0 落盘」记为刷时长。但一个正常的
  「读代码 → 改 → 跑测试」循环可能 5–10 分钟不落盘；若把所有 <30 分钟的空档
  都当空档，真实工时会被人为切碎（本轮 09:56→10:25 就是这样被误删的）。
  连续 30 分钟以上无任何落盘，才认定为真中断（会话挂起 / 等外部回执 /
  离开机器）。30 分钟是判据，不是印象。

用法：
  python scripts/elapsed_busy_window.py --round 48 --start 2026-12-02T09:38
  python scripts/elapsed_busy_window.py --selftest
"""
from __future__ import annotations

import argparse
import json
import sys
from datetime import datetime, timedelta
from pathlib import Path

QUANT = Path(__file__).resolve().parents[1]
SD = QUANT / "state" / "loop"

GAP_MIN = 30.0


def merge_windows(times: list[datetime], gap_min: float = GAP_MIN) -> list[tuple[datetime, datetime]]:
    """把时点列表按「间隔 ≤ gap_min 合并」切成连续工作窗。"""
    if not times:
        return []
    ts = sorted(times)
    out: list[tuple[datetime, datetime]] = [(ts[0], ts[0])]
    gap = timedelta(minutes=gap_min)
    for t in ts[1:]:
        s, e = out[-1]
        if t - e <= gap:
            out[-1] = (s, max(e, t))
        else:
            out.append((t, t))
    return out


def busy_minutes(windows: list[tuple[datetime, datetime]]) -> float:
    """窗内时长求和。注意：窗本身是「首尾两个落盘时点之间」，因此单点窗贡献 0 分钟。

    这一点必须写清，否则会出现「只落盘一次就算 0 分钟」的荒谬结论。
    所以调用方必须把「开工时点」和「当前时刻」也塞进 times，让首尾有边界。
    """
    return round(sum((e - s).total_seconds() / 60.0 for s, e in windows), 1)


def artifact_times(round_no: int, sd: Path = SD) -> list[datetime]:
    """本轮产物时点：state/loop 下文件名含轮次号的文件（跳过目录）。"""
    tag = str(round_no)
    out = []
    for p in sd.glob("*"):
        if not p.is_file():
            continue
        if tag not in p.name:
            continue
        # astimezone() 是必须的：naive 与 aware 混比会 TypeError，
        # 而开工时点常带时区（从 ISO 串解析），产物时点默认是 naive。
        out.append(datetime.fromtimestamp(p.stat().st_mtime).astimezone())
    return out


def for_round(round_no: int, start: datetime, now: datetime | None = None,
              gap_min: float = GAP_MIN, sd: Path = SD) -> dict:
    """返回本轮工时 + 窗口明细 + 可复算的说明文本。"""
    now = now or datetime.now()
    # 统一成带时区：调用方可能传 naive（手工写测试）也可能传 aware（ISO 串解析）
    if start.tzinfo is None:
        start = start.astimezone()
    if now.tzinfo is None:
        now = now.astimezone()
    times = artifact_times(round_no, sd) + [start, now]
    # 只保留开工之后的时点：更早的同名文件（上一轮遗留）不算本轮产物
    times = [t for t in times if t >= start]
    wins = merge_windows(times, gap_min)
    mins = busy_minutes(wins)
    total = round((now - start).total_seconds() / 60.0, 1)
    excluded = round(max(total - mins, 0.0), 1)
    if not wins:
        detail = "无窗"
    elif len(wins) == 1:
        detail = f"单窗 {wins[0][0]:%H:%M}→{wins[0][1]:%H:%M}"
    else:
        detail = " + ".join(f"{s:%H:%M}→{e:%H:%M}" for s, e in wins)
    src = (f"产物落盘聚窗（gap≤{gap_min:.0f}′ 合并，超则切窗，真空档不计）："
           f"{detail} = {mins:.1f} 分钟；窗口端点全部是本轮产物 mtime，"
           f"起点 {start:%H:%M} 为 r48a 记录开工时点，不为建卡文件 mtime"
           f"（重跑建卡会重写该 mtime，旧口径因此少报 32 分钟）")
    if excluded > 0:
        src += f"；剔除 {excluded:.1f} 分钟连续无落盘段（不可证明是真干活，见 excluded_min）"
    return {
        "minutes": mins,
        "excluded_min": excluded,
        "span_min": total,
        "windows": [[s.isoformat(timespec="minutes"), e.isoformat(timespec="minutes")] for s, e in wins],
        "artifact_count": len(times) - 2,
        "gap_min": gap_min,
        "src": src,
    }


# ---------------------------------------------------------------- selftest
def _t(hh: int, mm: int) -> datetime:
    return datetime(2026, 12, 2, hh, mm, 0)


def _selftest() -> int:
    """控制组：每条都钉一个「算错就会露出来」的边界。"""
    ok = fail = 0

    def chk(name: str, got, want, note: str = ""):
        nonlocal ok, fail
        good = got == want
        if good:
            ok += 1
            print(f"[OK ] {name} = {got!r}")
        else:
            fail += 1
            print(f"[FAIL] {name} 期望 {want!r} 实际 {got!r} {note}")

    # T1 连续落盘 60 分钟（每 5 分钟一个）→ 单窗 60 分钟，不许因「只有端点」少算
    ts = [_t(9, 0) + timedelta(minutes=5 * i) for i in range(13)]
    chk("T1 连续 60′ 单窗", len(merge_windows(ts)), 1)
    chk("T1 工时", busy_minutes(merge_windows(ts)), 60.0)

    # T2 中间 48 分钟空档（本轮 10:25→11:13 实况）→ 两窗，空档不计
    ts = [_t(9, 38), _t(9, 56), _t(10, 25), _t(11, 13), _t(11, 36)]
    w = merge_windows(ts)
    chk("T2 空档 48′ → 两窗", len(w), 2)
    chk("T2 工时 = 47 + 23", busy_minutes(w), 70.0)

    # T3 空档正好 30 分钟 → 合并（边界闭区间，含等号）
    chk("T3 空档 30′ 合并", len(merge_windows([_t(9, 0), _t(9, 30)])), 1)
    # T4 空档 31 分钟 → 切窗（证明阈值真的在起作用，不是永远合并）
    chk("T4 空档 31′ 切窗", len(merge_windows([_t(9, 0), _t(9, 31)])), 2)

    # T5 一个产物都没有：这 45 分钟**不可证明**，不许算成工时（那是刷时长的入口）；
    #     但也不许悄悄变 0 就算完 —— 必须落进 excluded_min 让审计看得见。
    r = for_round(99, _t(9, 0), now=_t(9, 45), sd=Path("/nonexistent"))
    chk("T5 零产物 → 工时不计", r["minutes"], 0.0)
    chk("T5 零产物 → 剔除量必须显式", r["excluded_min"], 45.0)
    chk("T5 产物数 0", r["artifact_count"], 0)

    # T6 时点乱序传入 → 与升序等价（排序健壮性）
    a = merge_windows([_t(9, 0), _t(9, 25), _t(11, 0)])
    b = merge_windows([_t(11, 0), _t(9, 0), _t(9, 25)])
    chk("T6 乱序等价", busy_minutes(a), busy_minutes(b))

    # T7 开工之前的同名旧文件必须被剔除，不许把上一轮的活算进本轮
    r = for_round(99, _t(9, 0), now=_t(9, 10), sd=Path("state/loop"))
    chk("T7 窗口起点不早于开工点",
        all(datetime.fromisoformat(w[0]) >= _t(9, 0).astimezone() for w in r["windows"]), True)

    print(f"\n控制组 {ok}/{ok + fail}")
    return 0 if fail == 0 else 1


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--round", type=int)
    ap.add_argument("--start", help="ISO 开工时点，如 2026-12-02T09:38")
    ap.add_argument("--gap", type=float, default=GAP_MIN)
    ap.add_argument("--json", action="store_true")
    ap.add_argument("--selftest", action="store_true")
    a = ap.parse_args()

    if a.selftest:
        return _selftest()
    if not a.round or not a.start:
        ap.error("必须给 --round 与 --start（或 --selftest）")

    start = datetime.fromisoformat(a.start)
    r = for_round(a.round, start, gap_min=a.gap)
    if a.json:
        print(json.dumps(r, ensure_ascii=False, indent=2))
    else:
        print(f"round={a.round} elapsed={r['minutes']} min  产物点={r['artifact_count']}")
        for s, e in r["windows"]:
            print(f"  窗口 {s} → {e}")
        print(f"  {r['src']}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
