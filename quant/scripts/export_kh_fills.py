"""HR-05 · kh 成交明细导出 + 签名栏 + 每轮自动复核。

老板裁定 Q03=B：抽样人工核对，但导出成结构化表格（日期/代码/方向/价格/数量）
+ 一个「已人工核对」签名栏，让机器以后每轮能自动复核。

铁律：kh 结果目录没有逐笔成交时**不许编数据**——写只有表头的 csv、打印 0 行 + 显式原因、
退出码 0。有数据才逐行写。

用法：
  python scripts/export_kh_fills.py                      # 导出 → quant/reports/kh_fills_check.csv
  python scripts/export_kh_fills.py --force               # 覆盖已有表（会清空签名栏）
  python scripts/export_kh_fills.py --check               # 比对 sha256：GREEN=0 / RED=1
  python scripts/export_kh_fills.py --limit 200           # 只导出最近 N 笔（抽样核对用）

文件：
  quant/reports/kh_fills_check.csv       9 列 = 5 数据列 + 4 签名列
  quant/reports/kh_fills_manifest.json   sha256 / 行数 / 来源 run，供下一轮自动比对
"""
from __future__ import annotations

import argparse
import csv
import hashlib
import json
import sys
from datetime import datetime
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from d.kh_paths import KH_RESULT_ROOT, resolve_result_dir  # noqa: E402

OUT_CSV = ROOT / "reports" / "kh_fills_check.csv"
MANIFEST = ROOT / "reports" / "kh_fills_manifest.json"
LEDGER = ROOT / "b" / "_ledger" / "runs.csv"

DATA_COLS = ["date", "code", "side", "price", "qty"]
SIGN_COLS = ["reviewer", "reviewed_at", "verdict", "mismatch_count"]
HEADER = DATA_COLS + SIGN_COLS

# kh trades.csv 列名 → 本表固定列（只做重命名，不做换算、不补空值）
ALIASES = {
    "date": ["date", "datetime", "trade_date", "成交日期", "时间"],
    "code": ["code", "symbol", "证券代码", "代码"],
    "side": ["side", "action", "direction", "买卖", "方向"],
    "price": ["price", "成交价", "成交价格"],
    "qty": ["qty", "volume", "数量", "成交量"],
}
SIDE_MAP = {"buy": "buy", "sell": "sell", "买": "buy", "卖": "sell",
            "买入": "buy", "卖出": "sell", "B": "buy", "S": "sell"}


def _sha256(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def _now() -> str:
    return datetime.now().astimezone().strftime("%Y-%m-%dT%H:%M:%S%z")[:-2] + ":" + \
        datetime.now().astimezone().strftime("%z")[-2:]


def _candidate_dirs() -> list[tuple[Path, str]]:
    """台账 runs.csv 的 result_dir 优先（真实跑批来源），其次扫结果根下最新 trades.csv。"""
    out: list[tuple[Path, str]] = []
    if LEDGER.is_file():
        with LEDGER.open(encoding="utf-8-sig", newline="") as f:
            for row in csv.DictReader(f):
                raw = (row.get("result_dir") or "").strip()
                if not raw:
                    continue
                with_trades = row.get("exit_code", "") in ("0", "0.0", "")
                if not with_trades:
                    continue
                p = resolve_result_dir(raw)
                if p and (p / "trades.csv").is_file():
                    out.append((p, f"runs.csv result_dir={raw}"))
    base = KH_RESULT_ROOT / "backtest_results"
    if base.is_dir():
        for d in base.iterdir():
            if d.is_dir() and (d / "trades.csv").is_file():
                out.append((d, f"scan backtest_results/{d.name}"))
    out.sort(key=lambda it: (it[0] / "trades.csv").stat().st_mtime, reverse=True)
    return out


def _pick_headers(fieldnames: list[str]) -> dict[str, str]:
    low = {n.strip().lower(): n for n in fieldnames if n}
    mapping: dict[str, str] = {}
    for target, names in ALIASES.items():
        for n in names:
            if n in fieldnames:
                mapping[target] = n
                break
            if n.lower() in low:
                mapping[target] = low[n.lower()]
                break
    return mapping


def _portable(path: Path) -> str:
    """来源文件只存相对标识（DR13-01=A）：相对 KH_RESULT_ROOT；不在其下只存文件名。

    旧写法存 `C:\\Users\\…\\trades.csv`，换台机器既指不到、又暴露本机用户目录。
    """
    try:
        return (Path(path).resolve().relative_to(KH_RESULT_ROOT.resolve())
                .as_posix())
    except ValueError:
        return Path(path).name


def load_rows(limit: int | None) -> tuple[list[list[str]], str, str]:
    """返回 (rows, source_desc, source_file)；无数据返回 ([], 原因, "")。"""
    cands = _candidate_dirs()
    if not cands:
        return [], "kh 结果根下未发现任何含 trades.csv 的回测目录（KH_RESULT_ROOT/backtest_results 无子目录带 trades.csv，runs.csv 里也没有已成功的 result_dir）", ""
    for d, why in cands:
        path = d / "trades.csv"
        with path.open(encoding="utf-8-sig", newline="") as f:
            rdr = csv.DictReader(f)
            mapping = _pick_headers(rdr.fieldnames or [])
            missing = [c for c in DATA_COLS if c not in mapping]
            if missing:
                continue
            rows = []
            for r in rdr:
                date = (r.get(mapping["date"]) or "").strip().split(" ")[0]
                rows.append([
                    date,
                    (r.get(mapping["code"]) or "").strip(),
                    SIDE_MAP.get((r.get(mapping["side"]) or "").strip(), (r.get(mapping["side"]) or "").strip()),
                    (r.get(mapping["price"]) or "").strip(),
                    (r.get(mapping["qty"]) or "").strip(),
                ])
        if not rows:
            return [], f"{_portable(path)} 存在但 0 条成交记录", _portable(path)
        if limit:
            rows = rows[-limit:]
        return rows, why, _portable(path)
    return [], "候选目录里的 trades.csv 均缺少 date/code/side/price/qty 必需列", ""


def write_csv(rows: list[list[str]]) -> None:
    OUT_CSV.parent.mkdir(parents=True, exist_ok=True)
    with OUT_CSV.open("w", encoding="utf-8", newline="") as f:
        w = csv.writer(f, lineterminator="\n")
        w.writerow(HEADER)
        w.writerows(rows)


def write_manifest(row_count: int, source: str, source_file: str) -> None:
    payload = {
        "schema": "kh_fills_manifest/v1",
        "csv": str(OUT_CSV.relative_to(ROOT.parent)).replace("\\", "/"),
        "sha256": _sha256(OUT_CSV),
        "row_count": row_count,
        "header": HEADER,
        "source": source,
        "source_file": source_file or None,
        "generated_at": _now(),
        "review_protocol": "签名列 reviewer/reviewed_at/verdict/mismatch_count 由人填写；"
                           "填完后本文件 sha256 即为冻结值，之后每轮 --check 只允许 GREEN。",
    }
    MANIFEST.write_text(json.dumps(payload, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")


def do_check() -> int:
    if not MANIFEST.is_file():
        print("RED 未找到 quant/reports/kh_fills_manifest.json（尚未导出过）")
        return 1
    man = json.loads(MANIFEST.read_text(encoding="utf-8"))
    if not OUT_CSV.is_file():
        print("RED csv 不存在：quant/reports/kh_fills_check.csv")
        return 1
    now_sha = _sha256(OUT_CSV)
    with OUT_CSV.open(encoding="utf-8-sig", newline="") as f:
        rows = list(csv.reader(f))
    n = max(0, len(rows) - 1)
    ok = True
    if now_sha != man.get("sha256"):
        ok = False
        print(f"RED sha256 不一致：manifest={man.get('sha256')[:12]} 当前={now_sha[:12]}（样本被改动）")
    if n != man.get("row_count"):
        ok = False
        print(f"RED 行数不一致：manifest={man.get('row_count')} 当前={n}")
    if not rows or list(rows[0]) != HEADER:
        ok = False
        print(f"RED 表头不一致：当前={rows[0] if rows else '空文件'} 期望={HEADER}")
    if ok:
        print(f"GREEN 样本未变（{n} 行，sha256={now_sha[:12]}…，来源：{man.get('source')}）")
        return 0
    return 1


def do_seal() -> int:
    """人工填完签名列后重新冻结：只重算 manifest，不重写 csv（不丢签名）。"""
    if not OUT_CSV.is_file():
        print("RED csv 不存在，先导出：python scripts/export_kh_fills.py")
        return 1
    with OUT_CSV.open(encoding="utf-8-sig", newline="") as f:
        rows = list(csv.reader(f))
    if not rows or list(rows[0]) != HEADER:
        print(f"RED 表头不符合约定：{rows[0] if rows else '空文件'}")
        return 1
    n = len(rows) - 1
    old = {}
    if MANIFEST.is_file():
        old = json.loads(MANIFEST.read_text(encoding="utf-8"))
    signed = sum(1 for r in rows[1:] if len(r) >= 6 and r[5].strip())
    write_manifest(n, f"seal（人工签名后重冻结；签署行 {signed}/{n}）",
                   old.get("source_file") or "")
    print(f"SEALED {n} 行（已签名 {signed} 行）sha256={_sha256(OUT_CSV)[:12]}…")
    print("RESULT: OK（后续 --check 以此为新基线）")
    return 0


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--check", action="store_true", help="比对 sha256，未变 GREEN/0，变了 RED/1")
    ap.add_argument("--seal", action="store_true", help="人工签名后重冻结 manifest（不改 csv）")
    ap.add_argument("--force", action="store_true", help="覆盖已有表（会清空签名栏）")
    ap.add_argument("--limit", type=int, default=0, help="只导最近 N 笔")
    args = ap.parse_args()

    if args.check:
        return do_check()
    if args.seal:
        return do_seal()

    if OUT_CSV.is_file() and not args.force:
        with OUT_CSV.open(encoding="utf-8-sig", newline="") as f:
            rows = list(csv.reader(f))
        if len(rows) > 1:
            print(f"SKIP 已存在 {len(rows) - 1} 行且未加 --force：保留人工签名栏不覆盖")
            print(f"     如需重导：python scripts/export_kh_fills.py --force")
            return 0

    rows, source, src_file = load_rows(args.limit or None)
    write_csv(rows)
    write_manifest(len(rows), source, src_file)

    print(f"CSV   {OUT_CSV.relative_to(ROOT.parent)}")
    print(f"ROWS  {len(rows)}")
    if not rows:
        print(f"REASON {source}")
        print("RESULT: OK（0 行，只有表头；按裁定不编数据）")
    else:
        print(f"SOURCE {source}")
        print(f"FILE   {src_file}")
        print(f"SHA256 {_sha256(OUT_CSV)[:16]}…")
        print("RESULT: OK（待人工抽样核对并在 4 个签名列填写）")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
