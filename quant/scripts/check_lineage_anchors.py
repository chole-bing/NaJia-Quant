"""HR-03 · 参数血缘锚点校验器（DR13-02，老板 2026-11-25 裁定 B）。

一句话：参数血缘不该记「第几条第几项」（位置会漂），该记「契约原文长什么样」。
本脚本对 quant/state/params_lineage.json 的每一条，把 basis 里的锚点原文拿到
对应契约正文里搜：搜到打印 OK，搜不到打印 FAIL <参数名> <锚点> 并 exit 2。

只读：不写任何业务文件（默认行为就是只读，没有 --write）。

每条 basis 按下面三类之一解析，所以 69 条每一条都必然有「搜到 / 搜不到」两种结果：

  literal   basis 形如 `P0 §2 | gate_pbo < 0.40`，竖线后就是锚点原文。
            校验：去掉 markdown 修饰（* ` |）与多余空白后，在 P0 正文里搜这串子串。
  clause    basis 只引条款位置（`P0 第 22 项` / `P0 §1` / `P-D §五` / `06 §11.2` / `P-A …`）。
            校验：该位置在对应契约里真实存在（P0 §2 表里有第 N 行 / 有该章标题 / 有该串）。
            注意：`P0 §2 决策N` 这种**编号形态不再算通过**——它正是本轮 +3 错位的成因，
            按裁定 B 必须换成 literal 锚点，仍留编号的条目判 FAIL。
  source    basis 自己写明「desc 未引契约编号」或「数学常数」，没有契约锚点可搜。
            校验：source_locator 指的那一行源码里确有这个参数键（行号与键都在）。

用法：
  python scripts/check_lineage_anchors.py          # 逐条打印，末行汇总；有 FAIL 则 exit 1（0=绿 / 1=红 / 2=无法判定）
  python scripts/check_lineage_anchors.py --quiet  # 只打印 FAIL 与汇总
"""
from __future__ import annotations

import argparse
import io
import json
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]                 # quant/
REPO = ROOT.parent                                          # 纳佳量化工作台/
CONTRACTS = REPO / "_AGENT-LOOP" / "contracts"
P0 = CONTRACTS / "05-提示词" / "P0-公共宪法.md"
PD = CONTRACTS / "05-提示词" / "P-D-风控网关.md"
PA = CONTRACTS / "05-提示词" / "P-A-因子挖掘.md"
D06 = CONTRACTS / "06-契约-D网关-v3.md"
LINEAGE = ROOT / "state" / "params_lineage.json"

CN_NUM = "一二三四五六七八九十"


def _lines(path: Path) -> list[str]:
    return path.read_text(encoding="utf-8", errors="ignore").splitlines()


def norm(s: str) -> str:
    """把 markdown 修饰去掉再比：`gate_pbo` / **< 0.40** / 表格竖线都不该影响“原文是否在”。"""
    s = s.replace("**", "").replace("`", "").replace("|", " ")
    return re.sub(r"\s+", " ", s).strip()


class Doc:
    def __init__(self, path: Path):
        self.path = path
        self.raw = _lines(path)
        self.norm = [norm(x) for x in self.raw]

    def find(self, anchor: str) -> int | None:
        a = norm(anchor)
        if not a:
            return None
        for i, line in enumerate(self.norm, 1):
            if a in line:
                return i
        return None

    def has_heading(self, pattern: str) -> int | None:
        rx = re.compile(pattern)
        for i, line in enumerate(self.raw, 1):
            if line.startswith("#") and rx.search(line):
                return i
        return None

    def section2_item_row(self, n: int) -> int | None:
        """P0 §2 的 25 项决策表：找 `| N |` 那一行。"""
        rx = re.compile(rf"^\|\s*{n}\s*\|")
        for i, line in enumerate(self.raw, 1):
            if rx.match(line.strip()):
                return i
        return None


def classify(rec: dict) -> tuple[str, str]:
    """返回 (kind, payload)。kind ∈ {literal, clause, source}。"""
    basis = (rec.get("basis") or "").strip()
    if "|" in basis:
        head, anchor = basis.split("|", 1)
        return "literal", f"{head.strip()}\x00{anchor.strip()}"
    if basis.startswith("P0 §2") or basis.startswith("P0§2"):
        # 编号形态：按裁定 B 不合格
        return "clause", "p0_sec2_numbered\x00" + basis
    m = re.match(rf"^P0\s*第\s*(\d+)\s*项", basis)
    if m:
        return "clause", f"p0_item\x00{m.group(1)}"
    m = re.match(r"^P0\s*§\s*(\d+)", basis)
    if m:
        return "clause", f"p0_sec\x00{m.group(1)}"
    m = re.match(rf"^P-D\s*§\s*([{CN_NUM}]+)", basis)
    if m:
        return "clause", f"pd_sec\x00{m.group(1)}"
    m = re.match(r"^0?6\s*§\s*([\d.]+)", basis)
    if m:
        return "clause", f"d06_sec\x00{m.group(1)}"
    if basis.startswith("P-A"):
        return "clause", "pa\x00切分"
    if "数学常数" in basis:
        return "source", ""
    return "source", ""


def check(rec: dict, docs: dict) -> tuple[bool, str, str]:
    """返回 (ok, kind, detail)。"""
    kind, payload = classify(rec)
    name = rec.get("name", "?")

    if kind == "literal":
        head, anchor = payload.split("\x00", 1)
        target = P0
        if head.startswith("P-D"):
            target = PD
        elif head.startswith("06") or head.startswith("0六"):
            target = D06
        elif head.startswith("P-A"):
            target = PA
        doc = docs[target]
        ln = doc.find(anchor)
        if ln:
            return True, "literal", f"anchor={anchor!r} -> {target.name}:L{ln}"
        return False, "literal", f"anchor={anchor!r} 在 {target.name} 里搜不到"

    if kind == "clause":
        tag, val = payload.split("\x00", 1)
        if tag == "p0_sec2_numbered":
            return False, "clause", f"仍在用条款编号（{val}），未换成锚点原文 → 按 DR13-02 裁定 B 判红"
        if tag == "p0_item":
            ln = docs[P0].section2_item_row(int(val))
            if ln:
                return True, "clause", f"P0 §2 决策表第 {val} 行存在 -> P0:L{ln}"
            return False, "clause", f"P0 §2 决策表里没有第 {val} 行"
        if tag == "p0_sec":
            ln = docs[P0].has_heading(rf"^##\s*{val}[.．、\s]")
            if ln:
                return True, "clause", f"P0 有第 {val} 章 -> P0:L{ln}"
            return False, "clause", f"P0 没有第 {val} 章"
        if tag == "pd_sec":
            ln = docs[PD].has_heading(rf"^##\s*{val}\s*、")
            if ln:
                return True, "clause", f"P-D 有「{val}、」章 -> P-D:L{ln}"
            return False, "clause", f"P-D 没有「{val}、」章"
        if tag == "d06_sec":
            ln = docs[D06].has_heading(rf"^#{{1,4}}\s*{re.escape(val)}\b")
            if ln:
                return True, "clause", f"06 有 {val} 节 -> 06:L{ln}"
            return False, "clause", f"06 没有 {val} 节"
        if tag == "pa":
            ln = docs[PA].find(val)
            if ln:
                return True, "clause", f"P-A 正文含「{val}」 -> P-A:L{ln}"
            return False, "clause", f"P-A 正文不含「{val}」"
        return False, "clause", f"未知条款形态：{payload}"

    # source：没有契约锚点，校验源码定位行
    loc = rec.get("source_locator") or ""
    m = re.match(r"^(quant/[^:]+):(\d+)", loc)
    if not m:
        return False, "source", f"source_locator 无行号：{loc!r}"
    rel, ln = m.group(1), int(m.group(2))
    path = REPO / rel
    if not path.exists():
        return False, "source", f"源文件不存在：{rel}"
    lines = _lines(path)
    if ln < 1 or ln > len(lines):
        return False, "source", f"{rel} 只有 {len(lines)} 行，定位行 {ln} 越界"
    key = str(rec.get("name", "")).split(".")[-1]
    if key in lines[ln - 1]:
        return True, "source", f"{rel}:L{ln} 含键 {key!r}"
    return False, "source", f"{rel}:L{ln} 不含键 {key!r}：{lines[ln-1].strip()!r}"


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--quiet", action="store_true", help="只打印 FAIL 与汇总")
    args = ap.parse_args()

    payload = json.load(io.open(LINEAGE, encoding="utf-8"))
    recs = payload.get("params") or []
    docs = {p: Doc(p) for p in (P0, PD, PA, D06)}

    ok_n = fail_n = 0
    by_kind: dict[str, int] = {}
    fails: list[str] = []
    for rec in recs:
        ok, kind, detail = check(rec, docs)
        by_kind[kind] = by_kind.get(kind, 0) + 1
        if ok:
            ok_n += 1
            if not args.quiet:
                print(f"OK   [{kind}] {rec.get('name')}  {detail}")
        else:
            fail_n += 1
            line = f"FAIL {rec.get('name')}  [{kind}] {detail}  basis={rec.get('basis')!r}"
            fails.append(line)
            print(line)

    print("-" * 78)
    print(f"TOTAL={len(recs)} OK={ok_n} FAIL={fail_n}  分类：" +
          " ".join(f"{k}={v}" for k, v in sorted(by_kind.items())))
    print(f"血缘文件：{LINEAGE.relative_to(REPO)}  count={payload.get('count')}")
    if fail_n:
        print(f"判定：RED（{fail_n} 条锚点失效）")
        # 三态契约：0=绿 / 1=红 / 2=无法判定（缺数据）。
        # 原来这里 return 2，把「红」报成了「判不了」——凡是把 2 当「非绿也非红」的调用方
        # （如 r49 新建的 run_checks.py）就会把一次真实的红悄悄降级成 BLOCKED。
        return 1
    print("判定：GREEN（全部锚点可搜到）")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
