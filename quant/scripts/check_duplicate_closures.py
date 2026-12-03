#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""check_duplicate_closures.py — 同一轮 closed 里的「同义条」检测

═══ 为什么需要 ═══

第 34 轮实测：`result_34.json` 报 `closed_count=14`，但 14 条里有 6 条在讲同一件事：

  A 组（4 条，同一件事的四种说法）
    R34-02 假供给现象消失：distinct=12>1
    R34-06 供给前提已满足：distinct_pkg_sha=12
    R34-07 数据与契约落盘已具备：12 包双哈希落盘
    R34-09 出包与双 sha 签名已具备：12/12 双双落盘
    → 全是「distinct 1→12 + 双 sha 落盘」这一个动作

  B 组（2 条，同一条命令的输出）
    R33-01 auto-ingest 落地 20 PASS
    R34-10 FUNC-01 auto_ingest 20 PASS

协议 I.2 明令「禁拆同义条」，但**没有任何闸门在查这件事**——G01 查的是 id 唯一，
不是内容唯一。于是它稳定地虚增闭环数，并让 `min_per_close` 掉到 0.85（判「在刷碎活」）。

═══ 判据为什么用「证据命令」而不是「文本相似度」═══

先试过文本相似度（difflib.SequenceMatcher），**抓不到 A 组**：
  · B 组 R33-01~R34-10 = 0.51（能抓）
  · A 组 4 条彼此只有 0.2–0.4（措辞差异太大，抓不到）
叙述可以换个写法，但「验的是哪条命令」改不了。所以判据落在证据上。

═══ 关键设计：白名单，否则一定假红 ═══

`verify_board.py --round 34` 被 3 条闭环共用、`accept/check.py --all` 被 2 条共用 ——
但它们是**全量验证器**，多条闭环共用是合理的（一条命令验多个不同断言）。
若不设白名单，G21 一上线就会假红，然后所有人都学会忽略它（§六.3 那条老教训）。

所以：全局验证器不计入「唯一证据」。一条闭环若有多条独立命令，说明验了多个方面，也不算重复。

═══ 三态退出码 ═══
  0 = 无重复
  1 = 有重复（同一条命令被 ≥2 条闭环当作唯一证据）
  2 = 无法判定（缺 recheck 文件）

用法：
  python scripts/check_duplicate_closures.py --round 34
  python scripts/check_duplicate_closures.py --round 34 --json out.json
"""

import argparse
import json
import re
import sys
from pathlib import Path

QUANT = Path(__file__).resolve().parent.parent
DEFAULT_STATE = QUANT / "state" / "loop"

# 全量验证器：跑一次覆盖整个系统，多条闭环共用是合理的，不计入唯一证据。
GLOBAL_VERIFIERS = (
    "verify_board.py",
    "accept/check.py",
    "accept\\check.py",
    "_loop_gate.py",
    "preflight.py",
    "check_lost_issues.py",
    "run_probes.py",
    "build_task_card.py",
)


def norm_cmd(c) -> str:
    return re.sub(r"\s+", " ", str(c or "")).strip()


def is_global(cmd: str) -> bool:
    return any(g in cmd for g in GLOBAL_VERIFIERS)


def cmds_of(item: dict):
    """取一条闭环条目里的全部证据命令。

    兼容两种 recheck 条目格式（R37-01）：
      · evidence 结构：evidence 为 list（元素 dict 含 cmd）或 dict（含 cmd）；
      · 扁平格式：条目顶层直接带 cmd 字段（字符串或命令列表）。
    去重判据本身不动，只修命令来源。
    """
    out = []

    def _collect(cmd_val):
        if isinstance(cmd_val, list):
            out.extend(norm_cmd(c) for c in cmd_val if c)
        elif cmd_val:
            out.append(norm_cmd(cmd_val))

    ev = item.get("evidence")
    if isinstance(ev, list):
        for e in ev:
            if isinstance(e, dict) and e.get("cmd"):
                _collect(e["cmd"])
    elif isinstance(ev, dict) and ev.get("cmd"):
        _collect(ev["cmd"])
    # 扁平格式：顶层 cmd（字符串或列表）
    _collect(item.get("cmd"))
    return out


def analyze(items) -> dict:
    """给定 recheck.items（全量，含 non-closed），返回同义条分析结果。

    抽成函数是为了让 make_result_mechanical.py 复用同一套判据——
    如果两处各写一遍，迟早会出现「探测器说有 2 组、收轮脚本算出 0 组」的分裂。
    """
    closed_items = [it for it in items
                    if isinstance(it, dict) and str(it.get("verdict")) == "closed"]

    # 每条闭环的「主命令」= 第一条非全局命令。
    #
    # 为什么用第一条、而不是要求「只有一条非全局命令」：
    #   首版要求「唯一」时，R34-02（p03 + 一条内联 python -c）因为有两段命令被排除，
    #   于是 p03 组只剩 R34-06 一条 → 漏判。而这两条讲的正是同一件事。
    #   多跑一条补充命令，不改变「它验的是 p03 这一件事」。
    #
    # 会不会误伤：一条闭环若先跑全量验证器再跑自己的命令，剔除全局后第一条就是它自己的，
    #   不同闭环的主命令自然不同 → 不误伤。
    primary, multi = {}, {}
    for it in closed_items:
        cs = [c for c in cmds_of(it) if not is_global(c)]
        iid = str(it.get("id"))
        if cs:
            primary[iid] = cs[0]
            if len(cs) > 1:
                multi[iid] = cs

    groups = {}
    for iid, c in primary.items():
        groups.setdefault(c, []).append(iid)
    dup = {c: ids for c, ids in groups.items() if len(ids) >= 2}

    # 独立闭环数 = 总闭环数 - 每组重复中多出来的条数
    distinct = len(closed_items) - sum(len(ids) - 1 for ids in dup.values())

    return {
        "closed_count": len(closed_items),
        "distinct_close_count": distinct,
        "duplicate_groups": [{"cmd": c[:120], "ids": ids} for c, ids in dup.items()],
        "multi_evidence": {k: len(v) for k, v in multi.items()},
        "no_primary": sorted(set(str(i.get("id")) for i in closed_items)
                             - set(primary) - set(multi)),
    }


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--round", type=int, required=True)
    ap.add_argument("--state-dir", default=None)
    ap.add_argument("--json", dest="json_out", default=None)
    args = ap.parse_args()

    sd = Path(args.state_dir) if args.state_dir else DEFAULT_STATE
    f = sd / f"recheck_{args.round}.json"
    if not f.is_file():
        print(f"[BLOCKED] 缺 {f.name} → 无法判定（不要当通过）")
        return 2
    doc = json.loads(f.read_text(encoding="utf-8-sig"))
    res = analyze(doc.get("items") or [])
    dup = res["duplicate_groups"]

    out = {"round": args.round, **res}

    print(f"round={args.round}  closed_count={res['closed_count']}  "
          f"distinct_close_count={res['distinct_close_count']}  重复组={len(dup)}")
    if dup:
        print("\n同一条命令被 ≥2 条闭环当作唯一证据（疑似同义条）：")
        for g in dup:
            print(f"  x{len(g['ids'])}  {g['cmd'][:100]}")
            print(f"       → {g['ids']}")
        print("\n处理：要么合并成一条闭环，要么给每条补一条独立的验证命令。")
        print("注意：全量验证器（verify_board / check.py / _loop_gate …）已排除，")
        print("      被它共用的闭环不算重复——那是合理分工，不是拆条。")
    else:
        print("未发现同义条。")

    if args.json_out:
        Path(args.json_out).write_text(json.dumps(out, ensure_ascii=False, indent=2),
                                       encoding="utf-8")
    return 1 if dup else 0


if __name__ == "__main__":
    sys.exit(main())
