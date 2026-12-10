# -*- coding: utf-8 -*-
"""rank 推进判据脚本（内部编号 B1）：draft → official 的唯一合法入口。

    python -m c.migrate_pkg_rank --pkg <包目录> --by <推进人> [--note 依据]
    python -m c.migrate_pkg_rank --selftest     # 反例测试（6 条，全部要"拦得住"）

为什么必须有这个脚本（内部编号 B1 的事实）
------------------------------------
12 个候选包 rank 全是 draft，仓库里却没有任何一个"按判据推进"的入口：
`c/build.py --rank official` 只在**出包时**生效，对已出的包无能为力；
于是唯一的"推进方式"退化成手改 package.json —— 没有判据、没有记录、
没有反例拦截，rank 字段变成谁改谁算。

本脚本把推进变成**判据驱动的状态迁移**，判据全部复用 c.build.check_pkg
的现成口径，一个字都不另发明：

  M1 包目录存在且 package.json 可解析，rank 当前必须是 "draft"
     （已是 official → 拒绝，推进不是幂等空转，重复操作要显式报错）
  M2 mode != "freeform"（B12：自由草稿包不许 official，与 C10 同口径）
  M3 check_pkg 全量复判 verdict=PASS（含 C6 重渲、C8 行为级 Q12、
     C11 非自签 —— 塞进去的 rank=official 会在这里被 C10/C13 打回）
  M4 assumed_fields > 0 时，assumed_review 必须 CONFIRMED 且
     confirmed_by 非执行方自签标识（C13/D55 口径，复用 _NO_SELF_SIGN）
  M5 --by 必填且不得是执行方标识（推进这个动作本身也不许自签）

通过后写盘（write_text 统一 LF，与包内 sha 口径一致）：
  rank: "official"
  promotion 记录：{from_rank, promoted_at, promoted_by, note,
                   check_verdict, config_sha256, strategy_sha256}
  —— 推进前后的双 sha 落进记录，事后可对账（被推进的包不许悄悄变）。

退出码：0 推进成功 / 1 判据不满足（M1-M4）/ 2 参数错（M5）/ 3 契约缺口。
"""
from __future__ import annotations

import argparse
import json
import sys
import tempfile
import shutil
from pathlib import Path

from c.build import (EXIT_OK, EXIT_FAIL, EXIT_ARG, EXIT_CONTRACT,
                     ContractGap, check_pkg, write_text, _NO_SELF_SIGN,
                     PKGS, _now)

PROMOTION_KEY = "promotion"


def _load(pj_path: Path) -> dict:
    try:
        return json.loads(pj_path.read_text(encoding="utf-8-sig"))
    except Exception as exc:                                # noqa: BLE001
        raise ContractGap(f"{pj_path} 不是合法 JSON：{exc}")


def promote_pkg(pkg: Path, *, by: str, note: str = "",
                verbose: bool = True) -> tuple[int, str]:
    """把一个 draft 包推进到 official。返回 (exit_code, 消息)。"""
    by = (by or "").strip()
    if not by:
        return EXIT_ARG, "M5 --by 必填：推进人必须留名（推进不许匿改）"
    if by.lower() in _NO_SELF_SIGN:
        return EXIT_ARG, f"M5 --by={by!r} 是执行方标识，推进不许自签（与 C11 同精神）"

    pkg = Path(pkg)
    pj_path = pkg / "package.json"
    if not pj_path.exists():
        return EXIT_FAIL, f"M1 {pkg} 缺 package.json，不是包目录"
    try:
        pj = _load(pj_path)
    except ContractGap as e:
        return EXIT_FAIL, str(e)

    rank = pj.get("rank")
    if rank != "draft":
        return EXIT_FAIL, f"M1 rank 当前是 {rank!r}，只有 draft 可推进（重复推进拒绝）"

    mode = pj.get("mode")
    if mode == "freeform":
        return EXIT_FAIL, "M2 mode=freeform 的自由草稿包不许 official（B12/C10 口径）"

    ck = check_pkg(pkg)
    if ck.get("verdict") != "PASS":
        fails = [f"{r['id']}: {r['detail']}" for r in ck.get("detail", [])
                 if r.get("ok") is False]
        return EXIT_FAIL, "M3 check_pkg 复判未 PASS：" + "；".join(fails[:6])

    n_as = len(pj.get("assumed_fields") or [])
    if n_as > 0:
        ar = pj.get("assumed_review") or {}
        cb = str(ar.get("confirmed_by") or "").strip()
        ok13 = (ar.get("status") == "CONFIRMED" and bool(cb)
                and cb.lower() not in _NO_SELF_SIGN)
        if not ok13:
            return EXIT_FAIL, (f"M4 rank=official 要求 {n_as} 个 assumed 全部核对，"
                               f"当前 assumed_review={ar.get('status')}，"
                               f"by={cb or '空'}（C13/D55 口径）")

    pj["rank"] = "official"
    pj[PROMOTION_KEY] = {
        "from_rank": "draft",
        "promoted_at": _now(),
        "promoted_by": by,
        "note": note,
        "check_verdict": "PASS",
        "n_assumed": n_as,
        "config_sha256": pj.get("config_sha256"),
        "strategy_sha256": pj.get("strategy_sha256"),
    }
    write_text(pj_path, json.dumps(pj, ensure_ascii=False, indent=2) + "\n")
    msg = f"已推进 {pkg.name}：draft → official，by={by}" + (f"（{note}）" if note else "")
    if verbose:
        print(msg)
    return EXIT_OK, msg


# ---------------------------------------------------------------------------
# 反例测试：六条"同类操作必须拦得住"，拦不住任何一条 → selftest 失败
# ---------------------------------------------------------------------------

def _selftest() -> list[tuple[str, bool, str]]:
    res: list[tuple[str, bool, str]] = []

    def check(name: str, cond: bool, detail: str = "") -> None:
        res.append((name, bool(cond), str(detail)))

    src = PKGS / "P20261130-C-0001"      # 0 个 assumed、mode=guided、check PASS 的原型
    if not (src / "package.json").exists():
        return [("SETUP", False, f"原型包不存在：{src}")]

    def sandbox(tag: str) -> Path:
        d = Path(tempfile.mkdtemp(prefix=f"migrank_{tag}_")) / src.name
        shutil.copytree(src, d)
        return d

    pj_of = lambda d: json.loads((d / "package.json").read_text(encoding="utf-8-sig"))

    # CE1 freeform 包不许推进（B12）
    d = sandbox("freeform")
    p = pj_of(d); p["mode"] = "freeform"
    (d / "package.json").write_text(json.dumps(p, ensure_ascii=False, indent=2),
                                    encoding="utf-8")
    rc, msg = promote_pkg(d, by="老板")
    check("CE1 freeform 拒绝推进且 rank 不变",
          rc != 0 and pj_of(d)["rank"] == "draft", msg)

    # CE2 assumed 未核对不许推进（C13）
    d = sandbox("assumed")
    p = pj_of(d)
    p["assumed_fields"] = ["slippage_ticks"]
    p["assumed_review"] = {"status": "PENDING", "confirmed_by": None}
    (d / "package.json").write_text(json.dumps(p, ensure_ascii=False, indent=2),
                                    encoding="utf-8")
    rc, msg = promote_pkg(d, by="老板")
    check("CE2 assumed 未核对拒绝推进", rc != 0 and pj_of(d)["rank"] == "draft", msg)

    # CE2b assumed 被执行方自签也不许推进
    p["assumed_review"] = {"status": "CONFIRMED", "confirmed_by": "c.build"}
    (d / "package.json").write_text(json.dumps(p, ensure_ascii=False, indent=2),
                                    encoding="utf-8")
    rc, msg = promote_pkg(d, by="老板")
    check("CE2b assumed 执行方自签拒绝推进", rc != 0 and pj_of(d)["rank"] == "draft", msg)

    # CE3 篡改 strategy.py → C6 重渲对不上 → M3 拦下
    d = sandbox("tamper")
    sp = d / "strategy.py"
    sp.write_text(sp.read_text(encoding="utf-8") + "\n# tampered\n", encoding="utf-8")
    rc, msg = promote_pkg(d, by="老板")
    check("CE3 篡改产物后 check_pkg FAIL 拒绝推进",
          rc != 0 and "M3" in msg and pj_of(d)["rank"] == "draft", msg)

    # CE4 匿名推进（缺 --by）
    d = sandbox("noby")
    rc, msg = promote_pkg(d, by="")
    check("CE4 缺 --by 拒绝推进", rc == EXIT_ARG and pj_of(d)["rank"] == "draft", msg)

    # CE5 执行方标识推进
    rc, msg = promote_pkg(sandbox("selfsign"), by="c.build")
    check("CE5 执行方标识拒绝推进", rc == EXIT_ARG, msg)

    # CE6 已是 official 的包重复推进
    d = sandbox("already")
    p = pj_of(d); p["rank"] = "official"
    (d / "package.json").write_text(json.dumps(p, ensure_ascii=False, indent=2),
                                    encoding="utf-8")
    rc, msg = promote_pkg(d, by="老板")
    check("CE6 重复推进拒绝", rc != 0 and pj_of(d)["rank"] == "official", msg)

    # 正例：sandbox 里的干净原型应当推得动（判据是活的，不是只拦）
    d = sandbox("happy")
    rc, msg = promote_pkg(d, by="老板", note="selftest 正例")
    check("CE7 干净包可推进且留下 promotion 记录",
          rc == 0 and pj_of(d)["rank"] == "official"
          and "promotion" in pj_of(d), msg)
    shutil.rmtree(d.parent, ignore_errors=True)

    return res


def _main() -> int:
    ap = argparse.ArgumentParser(prog="python -m c.migrate_pkg_rank",
                                 description="draft → official 的唯一推进入口")
    ap.add_argument("--pkg", help="包目录")
    ap.add_argument("--by", help="推进人（必填，不许执行方标识）")
    ap.add_argument("--note", default="")
    ap.add_argument("--selftest", action="store_true")
    a = ap.parse_args()

    if a.selftest:
        rows = _selftest()
        for name, ok, det in rows:
            print(f"{'PASS' if ok else 'FAIL'} {name}" + (f"  | {det}" if det else ""))
        n = sum(1 for _, ok, _ in rows if ok)
        print(f"\n{n}/{len(rows)} PASS")
        return EXIT_OK if n == len(rows) else EXIT_FAIL

    if not a.pkg:
        ap.print_help()
        return EXIT_ARG
    try:
        rc, msg = promote_pkg(Path(a.pkg), by=a.by or "", note=a.note)
    except ContractGap as e:
        print(f">>> 契约缺口：{e}")
        return EXIT_CONTRACT
    if rc != EXIT_OK:
        print(f"!! 推进被拒（exit={rc}）：{msg}")
    return rc


if __name__ == "__main__":
    sys.exit(_main())
