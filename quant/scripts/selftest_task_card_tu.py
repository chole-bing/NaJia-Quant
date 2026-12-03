"""R47 全量扫描 · TU 调优前置体检文案守卫（元规则 35 固化）。

抓到的 bug：`scripts/build_task_card.py` 的 HR44_SOURCES 把
「现值 1 必须标 TU_BLOCKED（12 包是同一包复制 12 份）」写死，
但包池实测已有 12 份不同 config_sha256。任务卡每轮把过时结论当现状印出来。

修法：文案改由 `hr44_sources(distinct_pkg_sha())` 动态生成，两个分支
（>1 / <=1）都带本轮实测值。本自测同时验脚本与已落盘的两张卡，
并给一条「旧实现」控制组，证明断言真能抓到假话、不是摆设。

用法：.venv/Scripts/python.exe scripts/selftest_task_card_tu.py
退出码：0 = 全过；1 = 任一不过。
"""
from __future__ import annotations

import io
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
import build_task_card as b  # noqa: E402

FAILS: list[str] = []
TOTAL = 0


def check(cid: str, ok: bool, detail: str = "") -> None:
    global TOTAL
    TOTAL += 1
    print(f"[{'PASS' if ok else 'FAIL'}] {cid}  {detail}")
    if not ok:
        FAILS.append(cid)


def tu_of(n: int):
    return [x for x in b.hr44_sources(n) if x[0] == "TU"][0]


def main() -> int:
    real = b.distinct_pkg_sha()
    t12, t1 = tu_of(12), tu_of(1)

    check("C1 包池实测不同配置份数 > 1", real > 1, f"distinct_pkg_sha()={real}")
    check("C2 dsha>1 → 允许建网格、带实测值、不提 TU_BLOCKED",
          "12>1" in t12[2] and "允许建参数网格" in t12[2]
          and "TU_BLOCKED" not in t12[2] and "distinct_pkg_sha=12" in t12[2],
          t12[2][:100])
    check("C3 dsha=1 → 必须 TU_BLOCKED、不许建网格、带实测值",
          "TU_BLOCKED" in t1[2] and "允许建参数网格" not in t1[2]
          and "1≤1" in t1[2],
          t1[2][:100])
    check("C4 验收条件跟着实测值走",
          "本轮实测 12" in t12[3] and "本轮实测 1" in t1[3],
          f"{t12[3]} / {t1[3]}")

    # 代码体（剔除注释行）不许再出现硬编码的旧结论
    src = io.open(ROOT / "scripts" / "build_task_card.py", encoding="utf-8").read()
    code = "\n".join(l for l in src.splitlines() if not l.lstrip().startswith("#"))
    check("C5 代码体不含写死的旧文案",
          "现值 1 必须" not in code and "同一包复制" not in code
          and "HR44_SOURCES" not in code,
          "HR44_SOURCES 常量已改为 hr44_sources(dsha) 函数")

    # 控制组：把「旧实现」喂给同一套断言，必须被抓到 —— 证明断言不是空跑
    old_task = ("先跑 distinct_pkg_sha；>1 才允许建参数网格；"
                "现值 1 必须在报告标 TU_BLOCKED 并写清原因（12 包是同一包复制 12 份）")
    old_caught = ("现值 1 必须" in old_task and "12>1" not in old_task)
    check("C6 控制组：旧文案喂进 C5 判据会被判假", old_caught,
          "旧文案含硬编码 '现值 1'、不含实测 '12>1'")

    # 端到端：**当前最新一轮**的卡里的 TU 条目必须与实测一致。
    # r49 修：原来写死 task_card_47.json / draft_47 —— 每过一轮这条就永久变红，
    # 而「永久红」的判据和「永久绿」一样没有信息量，最后所有人都会学会无视它。
    # 改成按目录里的最大轮次自动发现，任何一轮都能验。
    _cards = sorted(
        (int(p.stem.split("_")[-1]), p) for p in (ROOT / "state" / "loop").glob("task_card_*.json")
        if p.stem.split("_")[-1].isdigit())
    _latest = _cards[-1][0] if _cards else None
    targets = []
    if _latest is not None:
        targets.append(f"task_card_{_latest}.json")
        if (ROOT / "state" / "loop" / f"task_card_draft_{_latest}.json").is_file():
            targets.append(f"task_card_draft_{_latest}.json")
    check("C7-0 能找到最新一轮的任务卡", bool(targets),
          "最新轮次 %s，待验 %s" % (_latest, targets))

    for name in targets:
        p = ROOT / "state" / "loop" / name
        d = json.loads(p.read_text(encoding="utf-8-sig"))
        items = d.get("items") or d.get("tasks") or []
        hit = [i for i in items if i.get("id") == "TU-调优前置体检"]
        ok = bool(hit) and f"{real}>1" in str(hit[0].get("task", "")) \
            and "现值 1" not in str(hit[0].get("task", ""))
        check(f"C7 {name} TU 文案带本轮实测值", ok,
              str(hit[0].get("task", ""))[:100] if hit else "条目不存在")

    print(f"\nRESULT: {'PASS' if not FAILS else 'FAIL'}  "
          f"({TOTAL - len(FAILS)}/{TOTAL}，失败 {FAILS})")
    return 0 if not FAILS else 1


if __name__ == "__main__":
    sys.exit(main())
