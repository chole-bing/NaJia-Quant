"""G27 反向控制组（HR-87 acceptance 的「控制组下红绿正确」）。

为什么要这个脚本
----------------
HR-87 的验收不是「G27 写进去了」，而是「造五类脏数据它真能拦、造一条真交付它真放行」。
判据内联在 main() 里就无法在 fixture 上验红验绿（G18 当年硬编码目录 → 永不可测，同一个坑）。

用法
----
    python scripts/gate_g27_selftest.py        # 全过 exit=0；任一不过 exit=1
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

QUANT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(QUANT / "accept"))

from _loop_gate import FAIL, PASS, g27_judge  # noqa: E402

CARD_MT = 1_000_000.0          # 任务卡落盘时刻（基准）


def case(name, closed, closed_count, ev, wl, expect):
    v, d = g27_judge(closed, CARD_MT, ev, closed_count, wl)
    ok = (v == expect)
    print(f"[{'OK ' if ok else 'BAD'}] {name}\n      verdict={v}（期望 {expect}）\n      {d[:180]}")
    return ok


def main() -> int:
    res = []
    # ① 说明类条目：名字里带「顺延」——r41 真实出现过的那一条
    res.append(case("① 说明类「HR-65..77 applied=false 顺延(本轮入卡8+顺延7)」",
                    ["HR-65..77 applied=false 顺延(本轮入卡8+顺延7)"], 1, [], {}, FAIL))
    # ② 非交付前缀：REG-* / MC-*
    res.append(case("② REG-KEEP48 + MC-C3-PROTOCOL 进 closed",
                    ["REG-KEEP48", "MC-C3-PROTOCOL"], 2, [], {}, FAIL))
    # ③ 审计镜像条
    res.append(case("③ HR-43-AUDIT 审计镜像条进 closed",
                    ["HR-43-AUDIT"], 1, [], {}, FAIL))
    # ④ 先干活后补卡：evidence 比任务卡早 6 分钟（r43 实测形态）
    res.append(case("④ evidence 早于 task_card 6 分钟",
                    ["FUNC-10"], 1, [("evidence_48_agentA.json", CARD_MT - 360)], {}, FAIL))
    # ⑤ closed_count 手写放大
    res.append(case("⑤ closed_count=20 但只有 3 条不同 id",
                    ["FUNC-10", "FUNC-10", "FUNC-11"], 20, [], {}, FAIL))
    # ⑥ 真交付必须放行（否则闸门变成「全红即通过」）
    res.append(case("⑥ 真交付 FUNC-10 + FUNC-11，evidence 晚于卡",
                    ["FUNC-10", "FUNC-11"], 2,
                    [("evidence_48_agentA.json", CARD_MT + 60)], {}, PASS))
    # ⑦ 白名单显式登记的保留条：理由齐 → 放行
    res.append(case("⑦ REG-KEEP48 在白名单里且写了理由",
                    ["REG-KEEP48"], 1, [], {"REG-KEEP48": "老板 2026-12-02 回执保留"}, PASS))

    # ⑧ r41 真实历史形态回放（r49 新增）：夹具是 r49 修复前的原样名单，
    #    10 条非交付（1 说明类 + 5 REG/MC + 2 HR-* + 1 审计镜像 + 1 MC-遗留）
    #    必须被判红，且**明细不许静默截断**（原 [:8] 把第 9 条切掉了）。
    fx_p = QUANT / "state" / "loop" / "fixtures" / "r41_closed_original.json"
    if fx_p.is_file():
        fx = json.loads(fx_p.read_text(encoding="utf-8-sig"))
        v, det = g27_judge(fx["closed"], None, [], fx.get("closed_count"), whitelist={})
        ok = (v == FAIL and "顺延" in det and "共 9 条" in det)
        print("[%s] ⑧ r41 历史形态回放（10 条非交付）" % ("OK  " if ok else "FAIL"))
        print("      verdict=%s（期望 %s）明细含条数提示=%s" % (v, FAIL, "共 9 条" in det))
        print("      %s" % det[:220])
        res.append(ok)
    else:
        print("[SKIP] ⑧ 夹具缺失：%s" % fx_p)
        res.append(False)

    n_bad = sum(1 for x in res if not x)
    print(f"\n控制组 {len(res)} 个，失败 {n_bad} 个")
    return 1 if n_bad else 0


if __name__ == "__main__":
    sys.exit(main())
