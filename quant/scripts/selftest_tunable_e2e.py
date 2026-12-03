#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""11 条可调参数的端到端验收（元规则 47 / 48：入口 → 落盘 → 回读一致，越界必须被拒）。

为什么要有这个脚本
------------------
元规则 47 的原案：`ui/api/tunable_params.py` 交付了 11 条参数 + 三个反例，
但全项目 0 处引用 —— 是死代码；而且它的正则**是猜的格式**（写 `L1_pct: 0.1 0.`，
真实文本是 `L1_pct: {value: 0.10, range: …}`），11 条里 6 条一条都定位不到。
死代码 + 猜位置，两件事叠在一起时，「控制组 11/11」是可以同时成立的假绿。

所以本脚本不测「函数返回 ok」，而是逐条测**能不能在真源里定位到那一行**：
  A. 11 条逐条 dry-run：定位得到才算通（dry_run 不写盘，安全）
  B. 真落盘各一条（config / registry 各一）：值不变写回，**字节必须不变**
  C. 越界必须被拒（两条，config 与 registry 各一）
  D. 未 verified 必须拒绝落盘（R3）
  E. 回读 accept/params.yaml：值与写入值一致

安全：全程用**当前值**写入（同值），因此文件字节不应变化；脚本结束时断言
sha256 与开始时一致，不一致即 exit=2（说明写法把格式改了）。

退出码：0 = 全过；1 = 有判据失败；2 = 前置缺失或文件被意外改动。
"""
from __future__ import annotations

import hashlib
import json
import sys
from pathlib import Path

QUANT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(QUANT / "ui" / "api"))
sys.path.insert(0, str(QUANT))

import tunable_params as tp  # noqa: E402

CFG = QUANT / "d" / "config.yaml"
REG = QUANT / "d" / "f" / "registry.yaml"


def _sha(p: Path) -> str:
    return hashlib.sha256(p.read_bytes()).hexdigest()[:16]


def main() -> int:
    fails: list[str] = []
    idx = tp._params_index()
    names = [p for p, _s, _r in tp.TUNABLE_11]
    print(f"清单 {len(names)} 条：{names}")

    before = (_sha(CFG), _sha(REG))
    print(f"\n写前 sha：config={before[0]} registry={before[1]}")

    # ---- A. 逐条定位（dry-run，不写盘）----
    print("\nA. 逐条定位（dry_run=True，不落盘）")
    for p in names:
        cur = (idx.get(p) or {}).get("value")
        if cur is None:
            print(f"  [FAIL] {p}: 台账里没有这个参数")
            fails.append(f"A {p} 台账缺失")
            continue
        r = tp.apply_tunable({p: cur}, verified=True, dry_run=True)
        ch = r.get("changes") or []
        if r.get("rejected"):
            print(f"  [FAIL] {p}: {r['rejected'][0].get('reason')}")
            fails.append(f"A {p} 定位失败")
        elif len(ch) != 1:
            print(f"  [FAIL] {p}: 期望 1 条变更，实得 {len(ch)}")
            fails.append(f"A {p} 变更条数异常")
        else:
            print(f"  [ OK ] {p}: 定位到 {ch[0]['source']}，{ch[0]['from']} → {ch[0]['to']}")

    # ---- B. 真落盘（config 与 registry 各一条，同值）----
    print("\nB. 真落盘（同值写回，字节必须不变）")
    for p, expect_src in ((names[0], "config.yaml"), ("f.F_liquid.L1_pct", "registry.yaml")):
        cur = (idx.get(p) or {}).get("value")
        r = tp.apply_tunable({p: cur}, verified=True)
        ok = bool(r.get("saved")) and not r.get("rejected")
        print(f"  [{' OK ' if ok else 'FAIL'}] {p}: saved={r.get('saved')} "
              f"source={(r.get('changes') or [{}])[0].get('source')}")
        if not ok:
            fails.append(f"B {p} 落盘失败")

    # ---- C. 越界必须被拒 ----
    print("\nC. 越界必须被拒")
    for p, bad in ((names[0], 9999), ("f.F_liquid.L1_pct", 99)):
        r = tp.apply_tunable({p: bad}, verified=True)
        ok = (not r.get("ok")) and bool(r.get("rejected")) and not r.get("saved")
        reason = (r.get("rejected") or [{}])[0].get("reason", "")
        print(f"  [{' OK ' if ok else 'FAIL'}] {p}={bad}: {reason[:80]}")
        if not ok:
            fails.append(f"C {p} 越界未被拒")

    # ---- D. 未 verified 不许落盘 ----
    print("\nD. 未 verified 不许落盘（R3）")
    r = tp.apply_tunable({names[0]: (idx.get(names[0]) or {}).get("value")}, verified=False)
    ok = (r.get("ok") is False) and (r.get("error_code") == "PARAMS_CHECK_NOT_RUN") \
        and not r.get("saved")
    print(f"  [{' OK ' if ok else 'FAIL'}] ok={r.get('ok')} code={r.get('error_code')} saved={r.get('saved')}")
    if not ok:
        fails.append("D 未 verified 仍落了盘")

    # ---- E. 回读一致 + 字节未变 ----
    print("\nE. 回读一致")
    idx2 = tp._params_index()
    for p in names:
        a, b = (idx.get(p) or {}).get("value"), (idx2.get(p) or {}).get("value")
        if a != b:
            print(f"  [FAIL] {p}: 写前 {a!r} ≠ 写后 {b!r}")
            fails.append(f"E {p} 回读不一致")
    print(f"  11 条回读完成；不一致 {len([f for f in fails if f.startswith('E ')])} 条")

    after = (_sha(CFG), _sha(REG))
    print(f"\n写后 sha：config={after[0]} registry={after[1]}")
    if after != before:
        print("  [FAIL] 同值写入却改了字节 —— 写法把格式动了（小位数/引号/顺序）")
        print("        这类改动每次保存都会在 diff 里出现，审计时会被当成真改动")
        return 2
    print("  [ OK ] 字节未变：同值写入不产生噪音 diff")

    print()
    if fails:
        print(f"RESULT=FAIL（{len(fails)} 项）")
        for f in fails:
            print("  -", f)
        return 1
    print(f"RESULT=PASS：{len(names)} 条全部可定位、可落盘、可回读，越界与未验证均被拒，字节无噪音")
    return 0


if __name__ == "__main__":
    sys.exit(main())
