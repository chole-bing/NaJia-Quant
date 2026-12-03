# coding: utf-8
"""读老板从「Q02 核验台」导出的 txt 回执，写回结构化表格。

为什么要有它（前因）
--------------------------------------------------------------------------
核验台让老板逐笔点「一致/不一致/存疑」，导出成 txt。如果再由人工把 98 行抄回
CSV，一定会抄错——这正是这个项目被坑过多次的「数字对上了、事实没发生」。
所以回执必须由脚本解析，人只负责点，机器负责记账。

严格到什么程度（老板 2026-11-25 的要求：「任何问题都要报错，通过报错反推」）
--------------------------------------------------------------------------
- 缺 `reviewer` 或 `verdict_summary` → exit 2，不写任何文件
- 有任何一笔没判 → exit 1，把没判的日期列出来，**仍然写文件**（但 status=pending）
- 结论是「通过」但有 disagree>0 → exit 3，逻辑自相矛盾，拒收
- 全部正常 → exit 0，写 csv + md，并打印 sha256（供下一轮比对「样本未变」）

用法
    python scripts/q02_parse_receipt.py <回执.txt>
    python scripts/q02_parse_receipt.py <回执.txt> --out reports/kh_fills_check_3t.csv
"""
from __future__ import annotations

import argparse
import csv
import hashlib
import io
import sys
from pathlib import Path

QUANT = Path(__file__).resolve().parents[1]
DEF_OUT = QUANT / "reports" / "kh_fills_check_3t.csv"
DEF_MD = QUANT / "reports" / "kh_fills_check_3t.md"

VALID_VERDICTS = {"ok", "bad", "unsure"}
# 2026-11-25 R15-07 / ruling_15 DR15-02=A：回执必须写回 reviewer / reviewed_at /
# verdict / mismatch_count 四列，mismatch_count 逐笔口径为 1=本笔不一致或存疑，0=一致。
COLS = ["date", "code", "side", "price", "qty", "local_front", "diff_pct",
        "verdict", "note", "reviewer", "reviewed_at", "mismatch_count"]


def parse(path: Path) -> dict:
    raw = path.read_text(encoding="utf-8-sig")
    lines = [ln.rstrip("\n") for ln in raw.splitlines()]
    head: dict[str, str] = {}
    fills: list[list[str]] = []
    section = "head"
    for ln in lines:
        s = ln.strip()
        if s.startswith("--- FILLS ---"):
            section = "fills"
            continue
        if s.startswith("--- SUMMARY ---"):
            section = "summary"
            continue
        if s.startswith("=== END"):
            section = "done"
            continue
        if not s or s.startswith("==="):
            continue
        if section == "head":
            if ":" in s:
                k, v = s.split(":", 1)
                head[k.strip()] = v.strip()
        elif section == "fills":
            if s.startswith("code,"):
                continue          # 列名行
            fills.append([c for c in s.split(",")])
    return {"head": head, "fills": fills}


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("receipt")
    ap.add_argument("--out", default=str(DEF_OUT))
    args = ap.parse_args()

    p = Path(args.receipt)
    if not p.exists():
        print(f"回执文件不存在：{p}", file=sys.stderr)
        return 2

    d = parse(p)
    head, fills = d["head"], d["fills"]

    reviewer = head.get("reviewer", "").strip()
    summary = head.get("verdict_summary", "").strip()
    if not reviewer:
        print("拒收：回执里没有 reviewer（核对人签名）。", file=sys.stderr)
        return 2
    if not summary:
        print("拒收：回执里没有 verdict_summary（总体结论）。", file=sys.stderr)
        return 2
    if not fills:
        print("拒收：回执里没有任何成交行。", file=sys.stderr)
        return 2

    bad_rows = [r for r in fills if len(r) < 8]
    if bad_rows:
        print(f"拒收：有 {len(bad_rows)} 行字段不足 8 列，第一行：{bad_rows[0]}", file=sys.stderr)
        return 2

    undecided = [r for r in fills if r[7].strip().lower() not in VALID_VERDICTS]
    n_ok = sum(1 for r in fills if r[7].strip().lower() == "ok")
    n_bad = sum(1 for r in fills if r[7].strip().lower() == "bad")
    n_unsure = sum(1 for r in fills if r[7].strip().lower() == "unsure")

    if summary == "通过" and (n_bad or n_unsure):
        print(f"拒收：结论写「通过」，但有 {n_bad} 笔不一致 / {n_unsure} 笔存疑，逻辑矛盾。",
              file=sys.stderr)
        return 3

    out = Path(args.out)
    out.parent.mkdir(parents=True, exist_ok=True)
    reviewed_at = head.get("exported_at", "")
    with out.open("w", encoding="utf-8-sig", newline="") as f:
        w = csv.writer(f)
        w.writerow(COLS)
        for r in fills:
            date, code, side, qty, kh, front, diff, verdict, *rest = r[:9]
            note = ",".join(rest).strip() if rest else ""
            v = verdict.strip().lower()
            mismatch = 1 if v in ("bad", "unsure") else 0
            w.writerow([date, code, side, kh, qty, front, diff,
                        v, note, reviewer, reviewed_at, mismatch])

    sha = hashlib.sha256(out.read_bytes()).hexdigest()

    md = DEF_MD
    with md.open("w", encoding="utf-8") as f:
        f.write(f"""# Q02 核验回执（脚本解析结果）

- 回执源文件：`{p.name}`
- 核对人：**{reviewer}**
- 核对日期：{head.get('review_date', '')}
- 总体结论：**{summary}**
- 导出时间：{reviewed_at}

## 逐笔统计

| 项 | 数 |
|---|---|
| 总笔数 | {len(fills)} |
| 一致 | {n_ok} |
| 不一致 | {n_bad} |
| 存疑 | {n_unsure} |
| 未判 | {len(undecided)} |
| mismatch_count 合计（不一致+存疑） | {n_bad + n_unsure} |

## 老板的三个回答

**A（本地价 vs 通达信）**：{head.get('qA', '')}

**B（kh 的价能否找到对应）**：{head.get('qB', '')}

**C（510500 是否份额折算/大比例分红）**：{head.get('qC', '')}

## 产出

- 明细：`{out.name}`（sha256 `{sha[:16]}…`）
- 本文件：`{md.name}`
""")

    print(f"总笔数 {len(fills)}｜一致 {n_ok}｜不一致 {n_bad}｜存疑 {n_unsure}｜未判 {len(undecided)}")
    print(f"明细写入：{out}")
    print(f"说明写入：{md}")
    print(f"sha256：{sha}")

    if undecided:
        print(f"\n还有 {len(undecided)} 笔没判，日期如下（回核验台补）：")
        for r in undecided[:30]:
            print(f"  {r[1]} {r[0]} {r[2]}")
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
