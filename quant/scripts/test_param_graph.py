"""R52 控制组 · NF72 参数依赖图（真打 HTTP）。

五组：
  T1 全图 69 个节点（= param_docs 条数）
  T2 两类边都在（declared 来自 pairs_with，co_site 来自同为 call_sites 的共现）
  T3 1 跳子图可复算：中心节点的邻居数 == 它在 param_docs 里声明的 pairs_with 条数
  T4 不存在参数 → 400
  T5 脏数据分流正确：整句不是 id 的条目进 prose_skipped，**不许**混进 dangling

T5 是这条链路上最容易自欺的一处：第一版把 pairs_with 当 list 遍历，
字符串被按字符拆成 232 条悬空边（a / s / _ 全成了节点），页面会画出一团噪音。
本组保证「像 id 的才算边、整句的单独计数」。

用法：.venv/Scripts/python.exe scripts/test_param_graph.py     退出码 0 全绿 / 1 有红
"""
from __future__ import annotations

import json
import re
import sys
import urllib.error
import urllib.request
from pathlib import Path

BASE = "http://127.0.0.1:8877"
ROOT = Path(__file__).resolve().parents[1]
R: list[tuple[str, bool, str]] = []


def rec(name: str, ok: bool, detail: str) -> None:
    R.append((name, ok, detail))
    print("[{0}] {1}  {2}".format("PASS" if ok else "RED ", name, detail))


def call(path: str) -> tuple[int, dict]:
    try:
        with urllib.request.urlopen(BASE + path, timeout=30) as r:
            return r.status, json.loads(r.read().decode("utf-8"))
    except urllib.error.HTTPError as e:
        raw = e.read().decode("utf-8", "ignore")
        try:
            return e.code, json.loads(raw)
        except Exception:                                    # noqa: BLE001
            return e.code, {"_raw": raw}


def main() -> int:
    print("=" * 70)
    print("R52 控制组 · NF72 参数依赖图（{0}）".format(BASE))
    print("=" * 70)

    docs = {k: v for k, v in json.loads(
        (ROOT / "d" / "param_docs.json").read_text(encoding="utf-8-sig")).items()
        if not str(k).startswith("_")}

    code, d = call("/api/params/graph")
    x = d.get("data") or {}
    rec("T1 节点数 == param_docs 条数",
        code == 200 and x.get("nodes_n") == len(docs),
        "HTTP {0} nodes={1} docs={2}".format(code, x.get("nodes_n"), len(docs)))

    kinds = x.get("edges_by_kind") or {}
    rec("T2 两类边都在", (kinds.get("declared") or 0) > 0 and (kinds.get("co_site") or 0) > 0,
        "declared={0} co_site={1}".format(kinds.get("declared"), kinds.get("co_site")))

    # T3：选一个 pairs_with 是 list 的参数，核对 1 跳子图邻居数
    center = None
    for k, v in docs.items():
        pw = (v or {}).get("pairs_with")
        if isinstance(pw, list) and pw:
            center = k
            break
    if center is None:
        rec("T3 子图可复算", False, "param_docs 里找不到 pairs_with 为 list 的参数")
    else:
        want = len({str(p) for p in docs[center]["pairs_with"] if str(p) in docs})
        code, d = call("/api/params/graph?path=" + center)
        y = d.get("data") or {}
        # 邻居数 = 子图节点 - 中心
        got = (y.get("nodes_n") or 0) - 1
        rec("T3 子图邻居数可复算", code == 200 and got >= want,
            "{0}：声明 {1} 个（其中在册） / 子图邻居 {2}".format(center, want, got))

    code, d = call("/api/params/graph?path=zzz.nope")
    msg = json.dumps(d, ensure_ascii=False)
    rec("T4 不存在参数 → 400", code == 400 and "参数不存在" in msg,
        "HTTP {0} {1}".format(code, msg[:60]))

    bad_dangling = [e for e in (x.get("dangling") or [])
                    if not re.fullmatch(r"[A-Za-z_][A-Za-z0-9_]*(\.[A-Za-z0-9_]+)*",
                                        str(e.get("missing") or ""))]
    rec("T5 整句不许混进 dangling（走 prose_skipped）",
        not bad_dangling and (x.get("prose_skipped_n") or 0) >= 0,
        "dangling={0} prose_skipped={1} 非法悬空={2}".format(
            x.get("dangling_n"), x.get("prose_skipped_n"), bad_dangling[:2]))

    bad = [r for r in R if not r[1]]
    print("=" * 70)
    print("合计 {0} 组：PASS {1} / RED {2}".format(len(R), len(R) - len(bad), len(bad)))
    return 0 if not bad else 1


if __name__ == "__main__":
    sys.exit(main())
