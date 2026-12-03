# coding: utf-8
"""R45 · PT 反例一键复现（两种「改坏」都必须在 trace 里留下痕迹，且自动还原）。

为什么要有这一条
----------------
HR-44 的 PT 最小闭环有三件：trace 落盘 / 看板「运行追踪」页 / **一条非法值反例**。
第三件过去是「有人手工改一下 params.yaml 再跑一次」——这种事只要没人复跑就会静默
失效：读取路径一旦变成「静默回落默认值」，trace 里痕迹消失、run 也不再标红，而账面
上「反例已验证」还挂着。

第一版脚本把 `value` 和 `default` 一起改成 5000，结果 trace 判 source=yaml_default
（因为 value==default），`--assert-override` 直接判「反控制失败」。这不是系统 bug，
是**我对「改坏」的语义没分清**——params.yaml 里 `default` 是声明的默认值、`value`
是当前生效值：

  改 value 不动 default  → 运行时值 ≠ 声明默认 → source=override（人为覆盖）
  改 default 也改 value  → 运行时值 == 声明默认 → source=yaml_default（只是默认值坏了）

两种都是真实的坏人手法，所以本脚本各跑一次，判据分别写死：
  反例A（override）：只改 value  → exit=1 / verdict=red / source=override / in_range=false
  反例B（坏默认）  ：value=default 一起改 → exit=1 / verdict=red / source=yaml_default / in_range=false
两者都成立，才算「改坏一定留痕」；只成立一种说明标签系统有洞。

安全护栏（无人值守必须）：
  每次跑之前算 sha256 存证、备份到 state/loop/_bak_params_pt_<时间>.yaml，
  **finally 里无条件还原**并核对 sha256，还原失败就大声报错，绝不留下被改坏的参数表。

用法：python scripts/pt_counterexample.py
退出码：0 两种反例都成立且参数已还原 / 1 任一反例不成立或还原失败
"""
from __future__ import annotations

import hashlib
import json
import shutil
import subprocess
import sys
from datetime import datetime
from pathlib import Path

QUANT = Path(__file__).resolve().parents[1]
PARAMS = QUANT / "accept" / "params.yaml"
BAK_DIR = QUANT / "state" / "loop"
TRACE_DIR = QUANT / "state" / "run_trace"
PY = QUANT / ".venv" / "Scripts" / "python.exe"
PATH_KEY = "chain.total_asset"
BAD_VALUE = 5000          # range 是 [10000, 100000000]，5000 必然越界
BAK: Path | None = None   # 反例运行期间的参数表备份（main 里赋值）

BLOCK = ("- path: chain.total_asset\n"
         "  source: d/config.yaml\n"
         "  locator: chain.total_asset.default\n"
         "  value: 100000\n"
         "  default: 100000\n")


def sha(p: Path) -> str:
    return hashlib.sha256(p.read_bytes()).hexdigest()


def corrupt(mode: str) -> bool:
    """按 mode 改坏参数表。返回是否成功改到。"""
    text = PARAMS.read_text(encoding="utf-8")
    if BLOCK not in text:
        print("FAIL 找不到 chain.total_asset 参数块（参数表结构变了？）")
        return False
    if mode == "value":
        new = BLOCK.replace("value: 100000", f"value: {BAD_VALUE}")
    else:                                   # both
        new = BLOCK.replace("value: 100000", f"value: {BAD_VALUE}") \
                     .replace("default: 100000", f"default: {BAD_VALUE}")
    PARAMS.write_text(text.replace(BLOCK, new), encoding="utf-8")
    return True


def run_case(mode: str, want_source: str) -> tuple[bool, dict]:
    run_id = f"PT-R45-{'001-override' if mode == 'value' else '002-bad-default'}-total-asset"
    rc = 1
    try:
        if not corrupt(mode):
            return False, {}
        print(f"\n--- 反例 {mode}：把 {PATH_KEY} 改成 {BAD_VALUE}"
              f"{'（只改 value）' if mode == 'value' else '（value 与 default 一起改）'} ---")
        argv = [str(PY), "scripts/trace_run.py", "--run-id", run_id]
        if mode == "value":
            # 只有「改 value 不动 default」才能用 --assert-override 判：语义是
            # 「运行值 ≠ 声明默认」。改坏 default 的情形由 in_range 判红（见反例B）。
            argv += ["--assert-override", PATH_KEY]
        r = subprocess.run(argv, cwd=str(QUANT), capture_output=True, text=True,
                           encoding="utf-8", errors="replace", timeout=300)
        rc = r.returncode
        for line in (r.stdout + r.stderr).strip().splitlines()[-3:]:
            print("   ", line)
        tf = TRACE_DIR / f"{run_id}.json"
        doc = json.loads(tf.read_text(encoding="utf-8-sig")) if tf.is_file() else {}
        eff = next((e for e in (doc.get("effective_params") or [])
                    if e.get("path") == PATH_KEY), {})
        checks = {
            "trace 存在": bool(doc),
            "trace_run 退出码=1": rc == 1,
            "verdict=red": doc.get("verdict") == "red",
            "invalid=true": doc.get("invalid") is True,
            f"source={want_source}": eff.get("source") == want_source,
            "值=改坏值": eff.get("value") == BAD_VALUE,
            "in_range=false": eff.get("in_range") is False,
            "callsite 形如 文件:行": ":" in str(eff.get("callsite") or ""),
        }
        for k, v in checks.items():
            print(f"   {'PASS' if v else 'FAIL'} {k}")
        return all(checks.values()), {"run_id": run_id, "checks": checks,
                                      "exit": rc, "source": eff.get("source")}
    finally:
        shutil.copy2(BAK, PARAMS)


def main() -> int:
    global BAK
    if not PARAMS.is_file():
        print(f"缺参数文件：{PARAMS}")
        return 1
    orig_sha = sha(PARAMS)
    ts = datetime.now().strftime("%Y%m%d-%H%M%S")
    BAK = BAK_DIR / f"_bak_params_pt_{ts}.yaml"
    BAK.parent.mkdir(parents=True, exist_ok=True)
    shutil.copy2(PARAMS, BAK)
    print(f"备份：{BAK.name}  orig_sha256={orig_sha[:16]}…")

    results = {}
    try:
        okA, infoA = run_case("value", "override")
        okB, infoB = run_case("both", "yaml_default")
        results = {"A_override": infoA, "B_bad_default": infoB}
    finally:
        shutil.copy2(BAK, PARAMS)
        now_sha = sha(PARAMS)
        restored = now_sha == orig_sha
        print(f"\n已还原 params.yaml：sha256 {now_sha[:16]}… "
              f"{'==原值（还原成功）' if restored else '!= 原值（还原失败！）'}")
        if not restored:
            print(f"必须手工处理：备份在 {BAK}")
            return 1

    ok = okA and okB
    (QUANT / "state" / "loop" / "pt_counterexample_45.json").write_text(
        json.dumps({"round": 45, "params_sha": now_sha[:16], "results": results,
                    "verdict": "PASS" if ok else "FAIL"}, ensure_ascii=False, indent=1),
        encoding="utf-8")
    print(f"\nPT 反例 {'PASS：改 value 记 override、改 default 记 yaml_default，两种都标红' if ok else 'FAIL：有反例没成立'}")
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main())
