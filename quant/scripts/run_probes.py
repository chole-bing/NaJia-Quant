"""探针总运行器（v2.8.14）。

用法
  python scripts/run_probes.py                 # 跑全部探针，打印表
  python scripts/run_probes.py --round 34 --write   # 另写 state/loop/probe_report_34.json
  python scripts/run_probes.py --selftest      # 额外注入一条必然 RED 的假探针，验证有区分力

退出码（给闸门 G20 用）
  0  全 GREEN
  1  有 RED          ← 产品有真问题，必须立账
  2  没有 RED 但有 BLOCKED  ← 无法判定，不许当通过
"""
from __future__ import annotations

import argparse
import json
import subprocess
import sys
from pathlib import Path

PROBE_DIR = Path(__file__).resolve().parent / "probes"
QUANT = Path(__file__).resolve().parents[1]


def _parse(stdout: str):
    """探针可能 print 多行，取最后一个完整 JSON 对象。"""
    dec = json.JSONDecoder()
    for i in range(len(stdout) - 1, -1, -1):
        if stdout[i] == "{":
            try:
                obj, _ = dec.raw_decode(stdout[i:])
                if isinstance(obj, dict) and "verdict" in obj:
                    return obj
            except json.JSONDecodeError:
                continue
    return None


def _interp_guard() -> int | None:
    """解释器自检：跑探针必须用 .venv 里那个 python。

    为什么（r50 实测）
    ------------------
    用系统 python 跑本脚本时，`pyarrow`/`fastparquet` 缺失，P05/P08/P11/P14/P15 五条
    探针从 GREEN 静默退成 **BLOCKED（无法判定）**，另有一条直接 BROKEN。
    表面上退出码是 2（"没有 RED 但有 BLOCKED"），但没人会去看退出码——
    实测就是这么发生了一次：`python scripts/run_probes.py` 打出 11 GREEN / 5 BLOCKED，
    而同一个仓库 `.venv/Scripts/python.exe scripts/run_probes.py` 是 17/17 GREEN。
    **探针的结论依赖解释器**，这本身必须变成硬失败，否则「17/17」是个可以说谎的数字。
    """
    try:
        import pyarrow  # noqa: F401
    except Exception:  # noqa: BLE001
        print("[FATAL] 当前解释器缺 pyarrow/fastparquet，跑探针会得到 5 条假 BLOCKED。\n"
              f"        现在用的是：{sys.executable}\n"
              "        请改用：.venv/Scripts/python.exe scripts/run_probes.py …",
              file=sys.stderr)
        return 2
    exe = str(Path(sys.executable).resolve()).lower().replace("\\", "/")
    if "/.venv/" not in exe and "/venv/" not in exe:
        print(f"[WARN] 当前解释器不在 .venv 内：{sys.executable}（本轮 pyarrow 恰好可用，继续）",
              file=sys.stderr)
    return None


def main() -> int:
    if not ({"-h", "--help"} & set(sys.argv)) and (g := _interp_guard()) is not None:
        return g
    ap = argparse.ArgumentParser()
    ap.add_argument("--round", type=int, default=None)
    ap.add_argument("--write", action="store_true")
    ap.add_argument("--selftest", action="store_true")
    ap.add_argument("--only", default=None, help="只跑名字含该子串的探针")
    args = ap.parse_args()

    files = sorted(p for p in PROBE_DIR.glob("p*.py"))
    if args.selftest:
        files += sorted(PROBE_DIR.glob("_selftest*.py"))
    if args.only:
        files = [f for f in files if args.only in f.name]
    if not files:
        print(f"没有找到探针（{PROBE_DIR}）", file=sys.stderr)
        return 2

    results = []
    for f in files:
        cp = subprocess.run([sys.executable, str(f)], capture_output=True,
                            text=True, encoding="utf-8", errors="replace", timeout=180)
        obj = _parse(cp.stdout)
        if obj is None:
            results.append({
                "probe": f.stem, "verdict": "BROKEN", "title": "探针自身崩溃或未输出结论",
                "fact": (cp.stderr or cp.stdout or "")[-400:],
                "expect": "输出一条 JSON 结论", "actual": "无输出",
                "source": str(f), "repro": f"python scripts/probes/{f.name}",
                "impact": "探针坏了等于没有探针，必须修",
            })
            continue
        obj["exit_code"] = cp.returncode
        results.append(obj)

    order = {"RED": 0, "BROKEN": 1, "BLOCKED": 2, "GREEN": 3}
    results.sort(key=lambda r: order.get(r.get("verdict"), 9))

    n_red = sum(1 for r in results if r.get("verdict") in ("RED", "BROKEN"))
    n_blk = sum(1 for r in results if r.get("verdict") == "BLOCKED")
    n_gre = sum(1 for r in results if r.get("verdict") == "GREEN")

    print(f"{'='*78}")
    for r in results:
        print(f"[{r.get('verdict'):7s}] {r.get('probe'):28s} {str(r.get('title'))[:34]}")
        if r.get("verdict") != "GREEN":
            print(f"          事实: {str(r.get('fact'))[:150]}")
            print(f"          影响: {str(r.get('impact'))[:150]}")
    print(f"{'='*78}")
    print(f"合计 {len(results)} 条：RED/BROKEN {n_red} / BLOCKED {n_blk} / GREEN {n_gre}")

    if args.write:
        sd = QUANT / "state" / "loop"
        sd.mkdir(parents=True, exist_ok=True)
        name = f"probe_report_{args.round}.json" if args.round else "probe_report.json"
        payload = {
            "round": args.round,
            "total": len(results),
            "red": n_red, "blocked": n_blk, "green": n_gre,
            "results": results,
        }
        (sd / name).write_text(json.dumps(payload, ensure_ascii=False, indent=1), encoding="utf-8")
        print(f"已写 {sd / name}")

    if n_red:
        return 1
    if n_blk:
        return 2
    return 0


if __name__ == "__main__":
    sys.exit(main())
