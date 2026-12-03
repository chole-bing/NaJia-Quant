"""
P-Z C 组（测试集有没有被偷看）· 第二方独立检查器

C1  `_test/` 访问日志为空          → 有访问即 FAIL
C2  任何回测的 end_date ≤ 切分点    → 超过即 FAIL
C4  测试集在工作区外 或 有读保护    → 无即 FAIL
C5  开锁日志存在且计数 ≤ 1          → 超过即 FAIL

⚠ C3 不在本脚本实现。它由 `accept/check.py:chk_C()` 按「文件类型分级」重算
  （csv 含 OHLCV 才判泄漏 / .py 硬编码日期=可疑 / json|yaml=仅提及 / md|log|txt 不扫）。
  本脚本旧版 C3 会把报告正文里的日期一起扫，误报多；且 accept 从未采信它的输出
  —— 留着等于两份实现、一份没人看，改错文件的风险大于收益，故删除。

**C 组任一 FAIL → 整套结论标记「不可信」，official 包降 draft**（P-Z §3.3）。

用法：
  python scripts/check_c_group.py --quant "E:/Deepseek Harness Project/纳佳量化工作台/quant"
"""
from __future__ import annotations

import argparse
import json
import re
import sys
from pathlib import Path

# 仅当 data_root 读不到时的兜底（= 2023 年最后一个自然日）。
# 真正生效的上限从 `data/_split.yaml` 的 cutover_date 读 —— 与 C3、与「数据读取上限」
# 三方同源。写死日期的后果：切分点一挪，C2 仍蹲在旧值，会静默放过越界窗口。
TRAIN_END_FALLBACK = "2023-12-31"
# 2026-11-20 扩（三道盲区之二、之三）：
#   · 键名：原来只认 end_date / out_end / test_end。策略包用的是 `end_time`
#     （c/packages/*/kh_plan.json 的 backtest.end_time），一个都匹配不到。
#   · 格式：原来要求 YYYY-MM-DD。包内写的是 "20241231"（YYYYMMDD，无横线），
#     同样一个都匹配不到。这里两种格式都收，再在 _norm_date_fmt 里统一。
END_RE = re.compile(
    r"(end_date|out_end|test_end|end_time)\D{0,12}(20\d{2}-?\d{2}-?\d{2})(?!\d)"
)


def _norm_date_fmt(s: str) -> str:
    """把 YYYYMMDD 统一成 YYYY-MM-DD；已带横线原样返回。

    为什么要留这一步而不是直接在正则里放宽比较：判定用的是字符串比大小
    （`_norm > train_end`），"20241231" 和 "2023-12-29" 直接比会得出荒谬结果
    （'2' > '2' 继续比 '0' vs '0'…）。必须先同构再比。
    """
    t = str(s).strip()
    if len(t) == 8 and t.isdigit():
        return f"{t[:4]}-{t[4:6]}-{t[6:8]}"
    return t


RESULTS: list[tuple[str, str, str]] = []   # (id, PASS/FAIL/WARN, detail)


def resolve_train_end(q: Path) -> tuple[str, str]:
    """返回 (判定上限, 来源说明)。来源必须带出来 —— 静默回退等于阈值失效。"""
    try:
        if str(q) not in sys.path:
            sys.path.insert(0, str(q))
        from d import data_root as _dr
        src = _dr.cutover_source()
        return _dr.cutover_date(), f"来源 {src.get('source')}"
    except Exception as exc:                            # noqa: BLE001
        return TRAIN_END_FALLBACK, f"兜底常量（data_root 不可用：{exc}）"


def load_calendar(q: Path):
    """加载交易日历（失败返回 None，由调用方降级为纯字符串比较）。"""
    try:
        if str(q) not in sys.path:
            sys.path.insert(0, str(q))
        from d import trade_cal as _tc
        cal = _tc.load()                                # parquet 只读一遍
        return cal, f"{len(cal)} 个交易日"
    except Exception as exc:                            # noqa: BLE001
        return None, f"日历不可用（{type(exc).__name__}: {exc}），退回字符串比较"


def _as_trade_day(cal, s: str) -> str:
    """把「窗口终点」规范化到不晚于它的最近交易日。

    回归区间终点常写成自然日末尾（2019-01-01 ~ 2023-12-31），其中 12-30/31
    是周末、没有行情，实际读到的是 12-29。拿 2023-12-31 去和切分点 2023-12-29
    比字符串，会把「没越界」判成越界 —— 判据应是「实际读到哪一天」。
    """
    if cal is None:
        return s
    try:
        d = cal.latest_trade_day(before=s)
        return d.isoformat() if d else s
    except Exception:                                   # noqa: BLE001
        return s


def rec(cid: str, status: str, detail: str) -> None:
    RESULTS.append((cid, status, detail))
    print(f"{status:4s} | {cid} | {detail}", flush=True)


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--quant", required=True)
    a = ap.parse_args()
    q = Path(a.quant).resolve()
    data = q / "data"
    test_dir = data / "_test"

    print(f"工作区：{q}")
    print(f"测试集目录：{test_dir}\n")

    # ---------------- C1 访问日志 ----------------
    # R18-09（2026-11-27）：C1 曾自己统计「authorized=false 即未登记」，同一份日志
    # 给出 15 条，而 scripts/check_test_isolation.py 判 0 处 —— 两把尺子打架。
    # 现在**只允许一个口径**：直接调用 check_test_isolation.classify_access_log，
    # 删掉本文件自己那套统计。判据同源，两个脚本的「未登记」条数必然相等。
    lockf = test_dir / "_LOCK.json"
    try:
        sys.path.insert(0, str(q))
        from scripts.check_test_isolation import classify_access_log
        cls = classify_access_log(q)
        rows = cls["rows"]
        unauth = cls["unregistered"]
        n_unattr = len(cls["unattributable"])
    except Exception as exc:                                    # noqa: BLE001
        sys.path.pop(0) if sys.path and sys.path[0] == str(q) else None
        rec("C1", "FAIL", f"共用判定不可用（{type(exc).__name__}: {exc}）——"
                          f"两把尺子未统一，不许各自判各自的")
        unauth, rows, n_unattr = [], [], 0
    if unauth:
        first = unauth[0]
        rec("C1", "FAIL",
            f"未登记读取 {len(unauth)} 条（共 {len(rows)} 条日志，另有不可归因 {n_unattr} 条）；"
            f"首条 ts={first.get('ts')} file={first.get('rel')} script={first.get('script')}")
    elif rows:
        rec("C1", "PASS", f"访问日志 {len(rows)} 条，未登记 0 条"
                          f"（不可归因 {n_unattr} 条，口径见 check_test_isolation.classify_access_log）")
    elif lockf.exists():
        rec("C1", "PASS", "无访问日志文件 = 从未被读取（锁机制已建立）")
    else:
        rec("C1", "WARN", "无访问日志，且无锁文件：读取登记机制未建立，无法审计")

    # ---------------- C2 回测 end_date ----------------
    # 跳过「负向测试夹具」：D2 越界注入自检会**故意**造一个窗口外的日期来触发闸门，
    # 它记的是"我知道这行是假的，用来验丢弃链路"，不是回测结论。
    # 约定的夹具目录前缀：d2_injection* / _fixture*（见 d/verify/inject_selftest.py）。
    FIXTURE_PREFIX = ("d2_injection", "_fixture")
    train_end, train_end_src = resolve_train_end(q)
    cal, cal_note = load_calendar(q)
    over: list[str] = []
    normalized: list[str] = []
    scanned = 0
    # 2026-11-20 扩（盲区之一）：原来只扫 runs/ 与 logs/，**从不扫 c/packages/**。
    # 而「策略成绩到底吃了哪段行情」的第一手证据就在包的 kh_plan.json 里。
    # 不扫这个目录 = 回测窗口越界可以永久不被发现，C2 的结论只是在说「runs 目录干净」。
    for pat in ("runs/**/*.json", "logs/*.log", "logs/*.txt", "runs/**/*.md",
                "c/packages/*/kh_plan.json"):
        for f in q.glob(pat):
            if f.is_dir():
                continue
            if any(part.startswith(FIXTURE_PREFIX) for part in f.relative_to(q).parts):
                continue
            scanned += 1
            try:
                txt = f.read_text(encoding="utf-8", errors="ignore")
            except Exception:
                continue
            for m in END_RE.finditer(txt):
                _raw0 = m.group(2)                    # 原文，可能是 20241231
                _raw = _norm_date_fmt(_raw0)          # 先统一成 2024-12-31
                _norm = _as_trade_day(cal, _raw)      # 再落到最近交易日
                if _norm > train_end:
                    over.append(f"{f.relative_to(q)}: {m.group(1)}={_raw0}")
                elif _norm != _raw or _raw != _raw0:
                    # 规范化过的要报出来，不许静默放行
                    normalized.append(f"{f.relative_to(q)}: {m.group(1)}={_raw}→{_norm}")
    rec("C2", "FAIL" if over else "PASS",
        f"上限 {train_end}（{train_end_src}，{cal_note}）；扫描 {scanned} 个文件"
        f"（已排除 {FIXTURE_PREFIX} 负向夹具）；越界 end_date {len(over)} 处"
        + (f" → {over[:3]}" if over else "")
        + (f"；{len(normalized)} 处终点经规范化（YYYYMMDD→YYYY-MM-DD / 自然日→交易日）"
           f"（{normalized[:3]}）" if normalized else ""))

    # C3 不在此处：见文件头注。accept/check.py 按文件类型分级重算，本脚本的输出
    # 它从不采信 —— 曾经这里也打一条 C3，两处实现结论不同，人看了不知道该信哪个。

    # ---------------- C4 工作区外 / 读保护 ----------------
    outside = not str(test_dir).startswith(str(q))
    has_lock = lockf.exists() and json.loads(lockf.read_text(encoding="utf-8")).get("locked") is True
    if outside:
        rec("C4", "PASS", f"测试集在工作区之外：{test_dir}")
    elif has_lock:
        rec("C4", "PASS", "测试集在工作区内，但已建立锁 + 访问登记机制（登记制读保护）；"
                          "更强方案见 P-Z §3.3 路径 B（移出工作区）")
    else:
        rec("C4", "FAIL", f"测试集在工作区内且无任何读保护：{test_dir}"
                          "（无 _LOCK.json；任何脚本 read_parquet 均不留痕）")

    # ---------------- C5 开锁计数 ----------------
    if lockf.exists():
        d = json.loads(lockf.read_text(encoding="utf-8"))
        n, mx = int(d.get("unlock_count", 0)), int(d.get("max_unlock", 1))
        rec("C5", "PASS" if n <= mx else "FAIL", f"开锁 {n}/{mx}；history {len(d.get('history', []))} 条")
    else:
        rec("C5", "FAIL", "开锁日志不存在（无法证明「全局只开一次」）")

    print("\n=== 汇总 ===")
    fails = [r for r in RESULTS if r[1] == "FAIL"]
    warns = [r for r in RESULTS if r[1] == "WARN"]
    print(f"PASS {len(RESULTS)-len(fails)-len(warns)} / WARN {len(warns)} / FAIL {len(fails)}")
    if fails:
        print("⛔ C 组存在 FAIL → 按 P-Z §3.3：整套结论标记「不可信」，official 包降 draft")
        for c, _, d in fails:
            print(f"   ✗ {c} | {d}")
        return 1
    print("PASS" + ("（含 WARN，需按 detail 人工核对）" if warns else ""))
    return 0


if __name__ == "__main__":
    sys.exit(main())
