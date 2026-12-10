# -*- coding: utf-8 -*-
"""P35 · 失联检测本身可信吗（崩溃不许伪装成「有失联」）

为什么有这条（2026-12-04 内部编号 实测事故）
--------------------------------------
`scripts/check_lost_issues.py` 从 内部编号 起**每次都崩**：

    TypeError: 'int' object is not iterable   (第 147 行 ids_of)
    裸 traceback 的退出码 = 1

而这条判据的语义是「1 = 有失联」。于是「脚本崩了」与「真有 175 条失联」
**退出码完全相同**，谁也分不出。项目宪法第 6 条「PASS 只认退出码」在这里
反过来咬人：退出码 1 看着像尽职尽责地在报红，实际是判据整支死掉。
更糟的是它死掉的方式很安静——报告里「失联 N」没人能读，就没人处理。

根因两条，本探针各给一组控制组：
  ① 结构：`recheck_*.json` 的 `closed` 写的是**计数整数**（r56=17 / r57=8），
     真 id 在 `closed_ids`。旧 `ids_of` 直接 `for it in 17` 抛 TypeError。
  ② 口径：`cur_round` 取 `loop_state.round`，而后者是「已过闸门」的轮次，
     滞后于已落盘快照（内部编号 实例 state.round=56 / issues 已在 57）——
     拿滞后值当当前轮，最新一轮的活跃条目会被**整体**判成失联（实测虚报量级：
     175 → 绝大多数是假象）。

判据（四组，全过才 GREEN）
--------------------------
  A 真账本：exit ∈ {0,1}，不得为 2、不得出现 traceback
  B 结构反例（有 closed_ids）：int 计数必须被正确解析成 closed，exit=0
  C 结构反例（缺 closed_ids）：必须 exit=2，且报错文本含文件名与字段名
  D 真失联反例：必须 exit=1 且输出里点名该 id（证明它还能抓到东西）

只认「脚本自己报的 exit + 可核对的字符串」，不认「我看它像修好了」。
"""
from __future__ import annotations

import json
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

QUANT = Path(__file__).resolve().parents[2]
SCRIPT = QUANT / "scripts" / "check_lost_issues.py"
REPRO = "python scripts/probes/p35_lost_issues_trust.py"


def emit(verdict: str, fact: str, extra: dict | None = None) -> None:
    d = {
        "probe": "p35_lost_issues_trust",
        "verdict": verdict,
        "title": "失联检测可信（崩溃/滞后不许伪装成有失联）",
        "fact": fact,
        "expect": "真账本 exit∈{0,1}；有 closed_ids 能解析；缺 closed_ids → exit=2 定位字段；真失联 → exit=1",
        "actual": fact,
        "source": str(SCRIPT),
        "repro": REPRO,
        "impact": ("崩溃与「有失联」同为 exit=1 时，失联判据静默失效："
                   "台账里丢掉的缺陷再也没人发现，而报告照样写「已检测」"),
    }
    if extra:
        d.update(extra)
    print(json.dumps(d, ensure_ascii=False))


def run(state_dir: Path):
    cp = subprocess.run(
        [sys.executable, str(SCRIPT), "--state-dir", str(state_dir)],
        cwd=str(QUANT), capture_output=True, text=True,
        encoding="utf-8", errors="replace", timeout=120)
    return cp.returncode, (cp.stdout or "") + (cp.stderr or "")


def write_json(p: Path, obj) -> None:
    p.write_text(json.dumps(obj, ensure_ascii=False, indent=1), encoding="utf-8")


def mk_fixture(root: Path, *, closed_int: bool, with_ids: bool, lost: bool) -> None:
    """造一个最小账本：第 1 轮有 X-A（open），第 2 轮空。"""
    write_json(root / "loop_state.json", {"round": 2, "must_carry": [], "consecutive_open": {}})
    write_json(root / "issues_1.json", {"round": 1, "issues": [{"id": "X-A", "status": "open", "escalate": "L1"}]})
    write_json(root / "issues_2.json", {"round": 2, "issues": []})
    if not lost:
        # 第 1 轮复核判 closed
        rc = {"round": 1, "generated_at": "2026-12-04T00:00:00+08:00",
              "items": [{"id": "X-A", "verdict": "closed"}]}
        if closed_int:
            rc["closed"] = 1
            if with_ids:
                rc["closed_ids"] = ["X-A"]
        write_json(root / "recheck_1.json", rc)
        write_json(root / "result_1.json", {"round": 1, "status": "ok"})


def main() -> int:
    if not SCRIPT.is_file():
        emit("BLOCKED", f"找不到 {SCRIPT.name}，判不出来（不当绿）")
        return 2

    # A 组：真账本
    rcA, outA = run(QUANT / "state" / "loop")
    if "Traceback" in outA:
        emit("RED", f"真账本仍抛裸 traceback（exit={rcA}）→ 崩溃与「有失联」不可区分")
        return 1
    if rcA not in (0, 1):
        emit("RED", f"真账本 exit={rcA}，期望 0 或 1（2=数据不全，不许当绿）")
        return 1

    tmp = Path(tempfile.mkdtemp(prefix="p35_"))
    try:
        # B 组：closed 是计数 + closed_ids → 必须认得出已收口
        b = tmp / "b"; b.mkdir()
        mk_fixture(b, closed_int=True, with_ids=True, lost=False)
        rcB, outB = run(b)
        if "Traceback" in outB:
            emit("RED", "B 组（closed=1 且有 closed_ids）仍崩 → 结构兼容没做对")
            return 1
        if rcB != 0:
            emit("RED", f"B 组（closed=int+closed_ids）exit={rcB}，期望 0（X-A 已被判 closed）", {"out": outB[-300:]})
            return 1

        # C 组：closed 是计数但没有 closed_ids → 必须 exit=2 且定位字段
        c = tmp / "c"; c.mkdir()
        mk_fixture(c, closed_int=True, with_ids=False, lost=False)
        rcC, outC = run(c)
        if "Traceback" in outC:
            emit("RED", "C 组（closed=int 缺 closed_ids）抛裸 traceback → 应 exit=2 并定位字段")
            return 1
        if rcC != 2:
            emit("RED", f"C 组（closed=int 缺 closed_ids）exit={rcC}，期望 2", {"out": outC[-300:]})
            return 1
        if "recheck_1.json" not in outC or "closed_ids" not in outC:
            emit("RED", "C 组 exit=2 但报错未定位到「文件名 + 字段名」→ 不符合宪法第 1 条", {"out": outC[-300:]})
            return 1

        # D 组：真失联 → 必须 exit=1 且点名
        d = tmp / "d"; d.mkdir()
        mk_fixture(d, closed_int=False, with_ids=False, lost=True)
        rcD, outD = run(d)
        if rcD != 1:
            emit("RED", f"D 组（X-A 真失联）exit={rcD}，期望 1 → 判据已抓不到东西", {"out": outD[-300:]})
            return 1
        if "X-A" not in outD:
            emit("RED", "D 组 exit=1 但输出里没有 X-A → 报了数却说不清是谁", {"out": outD[-300:]})
            return 1
    finally:
        shutil.rmtree(tmp, ignore_errors=True)

    emit("GREEN",
         f"真账本 exit={rcA}；B 组 closed=int+ids → 0；C 组缺 ids → 2 且定位字段；D 组真失联 → 1 且点名 X-A",
         {"real_exit": rcA, "b_exit": rcB, "c_exit": rcC, "d_exit": rcD})
    return 0


if __name__ == "__main__":
    sys.exit(main())
