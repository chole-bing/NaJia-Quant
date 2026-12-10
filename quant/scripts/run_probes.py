"""探针总运行器（v2.8.14）。

用法
  python scripts/run_probes.py                 # 跑全部探针，打印表
  python scripts/run_probes.py --内部轮次 --write   # 另写 内部状态目录/probe_report_34.json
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
import time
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

    为什么（内部编号 实测）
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
    # 内部编号：`--round` 一律写盘（原来是「带 round 但不写」→ 报告永远停在旧轮，
    # build_task_card / P30 静默回退到 4 天前的 probe_report.json，两边互相打脸）。
    ap.add_argument("--write", action="store_true",
                    help="兼容旧调用；给了 --round 时默认就写，无需再传")
    ap.add_argument("--no-write", action="store_true", help="只打印，不落盘（调试用）")
    ap.add_argument("--selftest", action="store_true")
    ap.add_argument("--only", default=None, help="只跑名字含该子串的探针")
    ap.add_argument("--no-serve", action="store_true",
                    help="内部编号：不起临时 UI 服务（用于验「服务没起时是否诚实判 BLOCKED」）")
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
    # 内部编号 · 内部编号 COLDSTART-EVIDENCE-RED：真打 HTTP 的探针（P27 等）以前依赖开发方会话里
    # 手工起的 8877，进程一停就 URLError 10061 假红。这里自己起临时服务、跑完自己收；
    # 已在监听就复用，绝不重复 bind（内部编号 8991 教训）。--no-serve 保留「证明会诚实判
    # BLOCKED」的反例路径。
    import contextlib

    if str(Path(__file__).resolve().parent) not in sys.path:
        sys.path.insert(0, str(Path(__file__).resolve().parent))
    from _uilive import ui_live

    @contextlib.contextmanager
    def _maybe_live():
        if args.no_serve:
            yield None
        else:
            with ui_live() as (base, own):
                print(f"[serve] 8877 复用/临时：{base}（{'本进程起，收尾会关' if own else '已有实例，复用'}）")
                yield base

    # R59seg8（p39）：p39 验的是「客户入口 8877 是否真的常驻在跑」。
    # 若本运行器为它起一个临时 8877，就变成「验自己拉起的服务」——
    # 正是 verify_board.py 那些「页面可达 10/10」的假绿来源。故对它不起临时服务。
    NO_AUTOSERVE = {"p39_entry_port_alive"}

    for f in files:
        cm = contextlib.nullcontext() if f.stem in NO_AUTOSERVE else _maybe_live()
        # 内部编号 Q6（复核裁定）：每条探针必须带 duration_ms 落报告——
        # 「探针耗时过半是开机税」此前是推断不是实测，先补数据采集。
        _t0 = time.perf_counter()
        with cm:
            cp = subprocess.run([sys.executable, str(f)], capture_output=True,
                                text=True, encoding="utf-8", errors="replace", timeout=180)
            obj = _parse(cp.stdout)
        _dur_ms = round((time.perf_counter() - _t0) * 1000)
        if obj is None:
            results.append({
                "probe": f.stem, "verdict": "BROKEN", "title": "探针自身崩溃或未输出结论",
                "fact": (cp.stderr or cp.stdout or "")[-400:],
                "expect": "输出一条 JSON 结论", "actual": "无输出",
                "source": str(f), "repro": f"python scripts/probes/{f.name}",
                "impact": "探针坏了等于没有探针，必须修",
                "duration_ms": _dur_ms,
            })
            continue
        obj["exit_code"] = cp.returncode
        obj["duration_ms"] = _dur_ms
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
    print(f"合计 {len(results)} 条：RED/BROKEN {n_red} / BLOCKED {n_blk} / GREEN {n_gre} "
          f"/ 总耗时 {round(sum(r.get('duration_ms', 0) for r in results) / 1000, 1)}s（内部编号 Q6 计时字段）")

    if args.write or (args.round and not args.no_write):
        sd = QUANT / "state" / "loop"
        sd.mkdir(parents=True, exist_ok=True)
        name = f"probe_report_{args.round}.json" if args.round else "probe_report.json"
        # 内部编号：`--only` 是子集运行，**不许**覆盖当轮正式报告。
        # 实测：`--内部轮次 --only p30` 把 39 条的正式报告写成了 1 条，
        # 之后 P30/卡片/G23 全部读到这份残缺账（与 R29「子集运行另落 .partial.json」同型）。
        if args.only:
            name = name.replace(".json", ".partial.json")
        payload = {
            "round": args.round,
            "total": len(results),
            "red": n_red, "blocked": n_blk, "green": n_gre,
            "subset_only": args.only,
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
