# -*- coding: utf-8 -*-
"""P41 · 验证口径必须与被测数据的 dividend_type 一致（元规则 51 的执行抓手，内部编号 新增）。

为什么有这条（2026-12-09 内部编号）
------------------------------
内部编号 15 从 内部编号 挂到 内部编号，不是因为数据坏了，而是因为**抽验单的尺子和被测数据不是一把**：
抽验单要求「kh 价落在通达信**不复权**区间」，kh 跑批配置却是 `dividend_type: front`。
同一批价，换口径就从「2 笔造假」变成「3 笔正常」。这类错误不会报错、只会得出反向结论，
所以必须有一台机器每轮盯着「口径是否同源」。

判据（四条，都只认文件与命令事实）
--------------------------------
  A 口径同源：`reports/r2315_samples_v2.json` 的 `dividend_type` 必须等于
     `b/packages/<最新 official 包>/package.json` 里 `config.kh.dividend_type` 的值。
  B 判据可跑：`scripts/r2315_judge.py --selftest` exit=0（4/4）。
  C 区间证据在档：`reports/r2315_range_check.json` 存在，且 3 笔全部 in_range=true。
  D 反例还活着：把样本价对**不复权**收盘比，必须至少 2 笔 FAIL——
     证明「同口径才过」不是恒绿判据。

RED 的 impact：口径错配会让外部对照得出相反结论（好数据被判成造假，或坏数据被判成正常），
比不验更危险——不验只是没结论，错验会做错决策。
"""
from __future__ import annotations

import glob
import json
import subprocess
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from _common import BLOCKED, GREEN, QUANT, RED, emit  # noqa: E402

REPRO = "python scripts/probes/p41_caliber_consistency.py"
SAMPLES = QUANT / "reports" / "r2315_samples_v2.json"
RANGE = QUANT / "reports" / "r2315_range_check.json"
JUDGE = QUANT / "scripts" / "r2315_judge.py"
PKGS = QUANT / "b" / "packages"


def _kh_dividend_type():
    """取最新 official 包里的 kh 复权口径；读不到就返回 (None, 原因)。"""
    cands = sorted(glob.glob(str(PKGS / "*" / "package.json")))
    for p in reversed(cands):
        try:
            d = json.loads(Path(p).read_text(encoding="utf-8-sig"))
        except Exception:  # noqa: BLE001
            continue
        # 真源形状：package.json → config_json → data.dividend_type
        cj = d.get("config_json") or {}
        dt = ((cj.get("data") or {}) if isinstance(cj, dict) else {}).get("dividend_type")
        if dt:
            return str(dt), Path(p).parent.name
    return None, "b/packages 下没有带 config.kh.dividend_type 的包"


def main() -> int:
    problems = []
    if not SAMPLES.is_file():
        emit("P41", BLOCKED, "验证口径与被测数据同源",
             fact=f"样本文件缺失：{SAMPLES.name}", expect="samples/range/judge 三件在档",
             actual="缺件", source=str(SAMPLES), repro=REPRO,
             impact="口径一致性无法判定（不当绿）")
        return 2

    doc = json.loads(SAMPLES.read_text(encoding="utf-8-sig"))
    sample_dt = str(doc.get("dividend_type") or "")
    kh_dt, pkg = _kh_dividend_type()
    if kh_dt is None:
        problems.append(f"A 取不到 kh 口径：{pkg}")
    elif sample_dt != kh_dt:
        problems.append(f"A 口径不一致：抽验样本 dividend_type={sample_dt!r}，"
                        f"kh 配置={kh_dt!r}（{pkg}）")

    cp = subprocess.run([sys.executable, str(JUDGE), "--selftest"],
                        capture_output=True, text=True, encoding="utf-8", timeout=120)
    if cp.returncode != 0:
        problems.append("B 判据控制组未过：" + " | ".join((cp.stdout or "").strip().splitlines()[-3:]))

    if not RANGE.is_file():
        problems.append("C 区间证据缺失（r2315_range_check.json）")
    else:
        r = json.loads(RANGE.read_text(encoding="utf-8-sig"))
        rows = r.get("rows") or []
        out = [x["code"] for x in rows if not x.get("in_range")]
        if len(rows) < 3:
            problems.append(f"C 区间证据只 {len(rows)} 笔（应 3 笔）")
        elif out:
            problems.append(f"C 有笔不在前复权区间：{out}")

    # D 反例：对不复权收盘比，必须 ≥2 笔 FAIL（判据有区分力）
    try:
        sys.path.insert(0, str(QUANT))
        from scripts.r2315_judge import judge  # type: ignore
        raw_fail = sum(1 for s in doc["samples"]
                       if judge(s["kh_price"], s.get("raw_close"))["verdict"] == "FAIL")
        if raw_fail < 2:
            problems.append(f"D 反例失效：不复权口径只 {raw_fail} 笔 FAIL（应 ≥2）")
    except Exception as exc:  # noqa: BLE001
        problems.append(f"D 反例无法执行：{type(exc).__name__}: {exc}")

    if problems:
        emit("P41", RED, "验证口径与被测数据同源",
             fact="; ".join(problems)[:600],
             expect=f"samples.dividend_type == kh 配置（{kh_dt!r}）+ 判据控制组过 + 区间 3/3 + 反例≥2",
             actual=f"{len(problems)} 项问题", source=str(SAMPLES), repro=REPRO,
             impact="口径错配会让外部对照得出相反结论（好数据被判造假），比不验更危险")
        return 1

    emit("P41", GREEN, "验证口径与被测数据同源",
         fact=(f"samples.dividend_type={sample_dt!r} == kh 配置 {kh_dt!r}（{pkg}）；"
               f"判据控制组 4/4；前复权区间 3/3 IN-RANGE；不复权反例仍有 ≥2 笔必红"),
         expect="同口径 + 判据可跑 + 区间证据 + 反例活",
         actual="四项全满足", source=str(SAMPLES), repro=REPRO,
         impact="内部编号 15 类「错验」不会静默复发")
    return 0


if __name__ == "__main__":
    sys.exit(main())
