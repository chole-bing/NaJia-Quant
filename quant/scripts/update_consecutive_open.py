#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""维护 `loop_state.consecutive_open`：同一条 issue 连续开了几轮。

为什么需要（r15 的教训）
------------------------
跨轮熔断的判据是「同一条 issue 连续 N 轮没闭环」。它成立的前提是 **id 跨轮稳定**：
  · 老 id 不许在新一轮被改成新编号（改了就会被当成「新开」的，计数永远归 1）；
  · 已经闭环的 id 必须从计数里消失（留着就永远在「快熔断」名单上）。
第二轮这个前提被破坏过：issues_44→45 有一批 id 被重编号，`consecutive_open` 于是每轮重置。
更隐蔽的是另一种：id 闭环后没人把它从计数表里删掉，表里就长期挂着
`R15-09: 12 / R16-04: 12 / R15-02: 11` 这类早已关闭的历史条目——**熔断名单变成化石**。

本脚本只做一件事：拿「上一轮 issues」与「本轮 issues」两本账现算，
不做任何猜测：
  · 本轮仍 open 且上一轮也 open  → 计数 +1
  · 本轮仍 open 但上一轮没有/已闭 → 记 1（新开）
  · 本轮已 closed / 不在本轮账里 → 从表中删除

先跑一遍对照再写盘；`--check` 只比对不写，`--write` 才落盘（写前备份 loop_state）。
退出码：0 = 表与两本账一致；1 = 表是陈的（与账不符）；2 = 前置缺失。

用法：
  python scripts/update_consecutive_open.py --check     # 只对照
  python scripts/update_consecutive_open.py --write     # 重算并写回 loop_state
"""
from __future__ import annotations

import argparse
import json
import shutil
import sys
from datetime import datetime, timezone, timedelta
from pathlib import Path

QUANT = Path(__file__).resolve().parents[1]
SD = QUANT / "state" / "loop"
TZ = timezone(timedelta(hours=8))


#: 00 §2.1 的闭环状态枚举。注意 `closed` 本身不是合法值——它是历史写法，
#: 闸门 G15 会判红；这里一并认，避免「刚改完枚举就把已闭环算成还开着」。
CLOSED_STATES = ("closed", "closed_by_dev", "done", "terminal", "deferred")


def _open_ids(path: Path) -> set[str]:
    doc = json.loads(path.read_text(encoding="utf-8-sig"))
    issues = doc["issues"] if isinstance(doc, dict) else doc
    return {str(i["id"]) for i in issues
            if str(i.get("status") or "").lower() not in CLOSED_STATES}


def compute(prev: set[str], cur: set[str], table: dict[str, int]) -> dict[str, int]:
    """按两本账现算新表。table 里陈的条目自然被丢掉（它不在 cur 里）。

    注意：这个函数**依赖上一版表**，所以跑第二次会 +1 两次。因此正式路径用
    `counts_from_history()`（纯函数、幂等），本函数只保留给 `--from-table` 兼容与对照。
    """
    return {i: (int(table.get(i, 0)) + 1 if i in prev else 1) for i in sorted(cur)}


def counts_from_history(files: list[Path], upto: int) -> dict[str, int]:
    """从历史 issues 文件**倒推**每条 issue 已经连续开了几轮。

    为什么不用「上一版表 + 1」：
      那个写法是有状态的，`--write` 跑两次会变成 +2，跨轮熔断的门槛就成了
      「跑了几次脚本」的函数，不是「开了几轮」的函数。本轮实测踩到了这一点
      （连跑两次，HR103 从 4 变 5 又变 6）。
    倒推法把表变成 issues 文件的**纯函数**：同样的输入永远同样的输出，重复跑没有副作用。
    """
    cache: dict[Path, set[str]] = {}

    def opens(p: Path) -> set[str]:
        if p not in cache:
            cache[p] = _open_ids(p)
        return cache[p]

    counts: dict[str, int] = {}
    for iid in opens(files[upto]):
        n, j = 0, upto
        while j >= 0 and iid in opens(files[j]):
            n += 1
            j -= 1
        counts[iid] = n
    return dict(sorted(counts.items()))


def diff(cur_table: dict, new_table: dict) -> tuple[list[str], list[str], list[str]]:
    stale = sorted(set(cur_table) - set(new_table))          # 表里有、账里没有 → 化石
    missing = sorted(set(new_table) - set(cur_table))        # 账里有、表里没有 → 漏登
    drift = sorted(k for k in set(cur_table) & set(new_table)
                   if int(cur_table[k]) != int(new_table[k]))
    return stale, missing, drift


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--check", action="store_true")
    ap.add_argument("--write", action="store_true")
    ap.add_argument("--prev", default=None, help="上一轮 issues，默认自动取最大编号-1")
    ap.add_argument("--cur", default=None, help="本轮 issues，默认取最大编号")
    a = ap.parse_args()

    files = sorted(SD.glob("issues_[0-9]*.json"),
                   key=lambda p: int(p.stem.split("_")[1]))
    if len(files) < 2:
        print("[FAIL] 找不到两轮 issues 可用于对照")
        return 2
    prev_p = Path(a.prev) if a.prev else files[-2]
    cur_p = Path(a.cur) if a.cur else files[-1]
    prev, cur = _open_ids(prev_p), _open_ids(cur_p)

    state_p = SD / "loop_state.json"
    state = json.loads(state_p.read_text(encoding="utf-8-sig"))
    table = dict(state.get("consecutive_open") or {})
    upto = files.index(cur_p)
    new_table = counts_from_history(files, upto)
    stale, missing, drift = diff(table, new_table)

    print(f"上一轮 {prev_p.name} open={len(prev)}｜本轮 {cur_p.name} open={len(cur)}")
    print(f"历史 issues {len(files)} 份，倒推至 {cur_p.name}（第 {upto + 1} 份）")
    print(f"现表 {len(table)} 条｜按历史倒推应为 {len(new_table)} 条")
    if stale:
        print(f"  化石（表里有、账里已无）{len(stale)} 条：{stale[:8]}")
    if missing:
        print(f"  漏登（账里有、表里无）{len(missing)} 条：{missing[:8]}")
    if drift:
        print(f"  计数不符 {len(drift)} 条：" +
              ", ".join(f"{k} {table.get(k)}→{new_table[k]}" for k in drift[:8]))
    if not (stale or missing or drift):
        print("RESULT=PASS：consecutive_open 与两本账一致")
        return 0

    if a.check and not a.write:
        print("RESULT=FAIL：consecutive_open 是陈的（见上）；加 --write 重算")
        return 1

    bak = state_p.with_name(f"_bak_loop_state_{datetime.now(TZ):%H%M%S}.json")
    shutil.copy2(state_p, bak)
    state["consecutive_open"] = new_table
    state["consecutive_open_src"] = (
        f"scripts/update_consecutive_open.py --write 现算：{prev_p.name}(open {len(prev)}) → "
        f"{cur_p.name}(open {len(cur)})；化石 {len(stale)} 条已剔除"
    )
    state_p.write_text(json.dumps(state, ensure_ascii=False, indent=2), encoding="utf-8")

    # 回读校验：写完立刻把落盘的表和「应该长成的表」比一遍。
    # 注意不能拿 again 再喂回 compute()——那会二次 +1，是自己造出来的假不一致。
    again = json.loads(state_p.read_text(encoding="utf-8-sig"))["consecutive_open"]
    s2, m2, d2 = diff(again, new_table)
    if s2 or m2 or d2:
        print(f"[FAIL] 写后回读仍不一致：stale={s2} missing={m2} drift={d2}")
        return 2
    print(f"写了 {len(new_table)} 条（备份 {bak.name}）｜回读一致")
    print("RESULT=PASS")
    return 0


if __name__ == "__main__":
    sys.exit(main())
