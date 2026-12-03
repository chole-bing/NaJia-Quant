# -*- coding: utf-8 -*-
"""PT-运行追踪最小闭环 · 剩余验收：**反例 run 确实标红**，且必须可重跑。

为什么必须重写一遍而不是引用历史产物
------------------------------------
state/run_trace/ 里已经有 5 份 trace，其中 PT-R34-002 / PT-R45-002 是 12-01 人工造的
「非法值反例」。问题是：

  1. 它们是一次性快照。`scripts/replay_risk.py` 现在没有 `--total-asset` 入口了，
     PT-R34-002 记录的那个 -50000 override **已经无法再产生**。产物在、路径没了。
  2. 「标红」本身不能自证。如果一个 run 恒红，那份红不带信息量 ——
     要证明「标红」有分辨力，必须有「同一路径、只把值改合法、结果必须变绿」的对照组。
  3. 手工改 accept/params.yaml 再改回来，没有恢复保证。中途失败就把生产配置留在坏状态。

本脚本做三件事：
  C1  非法值（chain.total_asset = 5000，低于 range 下界 10000）→ trace 必须
      verdict=red / invalid=true，并且**记录下来的值就是 5000**，不是回落到 100000。
  C2  同一路径、只把值改成合法 100000 → verdict 必须 green / invalid=false。
      这条是反恒红对照：证明 C1 的红是真判出来的。
  C3  恢复校验：无论成败，accept/params.yaml 的 sha256 必须回到运行前。
  C4  yaml 结构性坏掉（非法语法）→ 必须抛异常，禁止静默回默认值。

安全措施：只做**字节级备份 + 写回**，不做 yaml round-trip（round-trip 会把整份文件
重排格式，等于顺手改了别的字段）。恢复放在 finally，失败则 exit=2 并打印备份路径。

用法（cwd=quant）：
    .venv/Scripts/python.exe scripts/selftest_trace_illegal_yaml.py
    .venv/Scripts/python.exe scripts/selftest_trace_illegal_yaml.py --keep   # 不删临时 trace
退出码：0 全绿 / 1 有控制组失败 / 2 配置恢复失败（必须先人工处理）
"""
from __future__ import annotations

import argparse
import hashlib
import io
import json
import os
import re
import subprocess
import sys
import tempfile
from pathlib import Path

QUANT = Path(__file__).resolve().parent.parent
PY = str(QUANT / ".venv" / "Scripts" / "python.exe")
YAML = QUANT / "accept" / "params.yaml"
TRACE_DIR = QUANT / "state" / "run_trace"

PATH_KEY = "chain.total_asset"
LEGAL_VALUE = "100000"
ILLEGAL_VALUE = "5000"


def sha(p: Path) -> str:
    return hashlib.sha256(p.read_bytes()).hexdigest()


def mutate_text(text: str, value: str) -> str:
    """只改 chain.total_asset 那个块的 value 行，其余字节不动。"""
    lines = text.splitlines(keepends=True)
    out, hit = [], 0
    in_block = False
    for ln in lines:
        if re.match(r"^- path:\s*%s\s*$" % re.escape(PATH_KEY), ln):
            in_block = True
        elif in_block and re.match(r"^- path:", ln):
            in_block = False
        if in_block and re.match(r"^\s+value:\s*\S+\s*$", ln):
            indent = re.match(r"^(\s+)", ln).group(1)
            out.append("%svalue: %s\n" % (indent, value))
            hit += 1
            continue
        out.append(ln)
    if hit != 1:
        raise RuntimeError("在 params.yaml 里找到 %d 处 %s 的 value 行（应为 1 处）"
                           % (hit, PATH_KEY))
    return "".join(out)


def run_trace(run_id: str) -> tuple[int, str]:
    p = subprocess.run(
        [PY, "scripts/trace_run.py", "--run-id", run_id],
        cwd=str(QUANT), capture_output=True, text=True, encoding="utf-8", errors="replace")
    return p.returncode, (p.stdout or "") + (p.stderr or "")


def load_trace(run_id: str) -> dict:
    f = TRACE_DIR / ("%s.json" % run_id)
    return json.loads(f.read_text(encoding="utf-8-sig"))


def pick(trace: dict, path: str) -> dict | None:
    for p in trace.get("effective_params") or []:
        if p.get("path") == path:
            return p
    return None


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--keep", action="store_true", help="保留临时 trace 文件")
    args = ap.parse_args()

    if not YAML.is_file():
        print("[FAIL] 找不到 %s" % YAML)
        return 2

    orig_bytes = YAML.read_bytes()
    orig_sha = hashlib.sha256(orig_bytes).hexdigest()
    orig_text = orig_bytes.decode("utf-8")
    made: list[Path] = []

    results: list[tuple[str, bool, str]] = []

    def check(name: str, ok: bool, detail: str = "") -> None:
        results.append((name, ok, detail))

    try:
        # ── C1 非法值必须标红，且记录的就是非法值 ────────────────────────
        bad_text = mutate_text(orig_text, ILLEGAL_VALUE)
        YAML.write_bytes(bad_text.encode("utf-8"))
        rid = "PT-R49-C1-illegal-asset"
        rc, out = run_trace(rid)
        made.append(TRACE_DIR / ("%s.json" % rid))
        t = load_trace(rid)
        ep = pick(t, PATH_KEY) or {}
        check("C1 非法值 run 的退出码非 0（红信号）", rc != 0, "exit=%d" % rc)
        check("C1 verdict=red", t.get("verdict") == "red", "verdict=%r" % t.get("verdict"))
        check("C1 invalid=true", t.get("invalid") is True, "invalid=%r" % t.get("invalid"))
        check("C1 记录的是注入的非法值，未静默回落到 %s" % LEGAL_VALUE,
              float(ep.get("value") or -1) == float(ILLEGAL_VALUE),
              "记录值=%r" % ep.get("value"))
        check("C1 该参数被判 in_range=false", ep.get("in_range") is False,
              "in_range=%r" % ep.get("in_range"))

        # ── C2 反恒红对照：只把值改合法，必须变绿 ────────────────────────
        ok_text = mutate_text(orig_text, LEGAL_VALUE)
        YAML.write_bytes(ok_text.encode("utf-8"))
        rid2 = "PT-R49-C2-legal-asset"
        rc2, out2 = run_trace(rid2)
        made.append(TRACE_DIR / ("%s.json" % rid2))
        t2 = load_trace(rid2)
        ep2 = pick(t2, PATH_KEY) or {}
        check("C2 合法值 run 的退出码为 0", rc2 == 0, "exit=%d" % rc2)
        check("C2 verdict=green（证明 C1 的红不是恒红）",
              t2.get("verdict") == "green", "verdict=%r" % t2.get("verdict"))
        check("C2 invalid=false", t2.get("invalid") is False, "invalid=%r" % t2.get("invalid"))
        check("C2 记录值 = %s 且 in_range=true" % LEGAL_VALUE,
              float(ep2.get("value") or -1) == float(LEGAL_VALUE) and ep2.get("in_range") is True,
              "值=%r in_range=%r" % (ep2.get("value"), ep2.get("in_range")))

        # ── C4a 缺参数（把整块删掉）→ 必须失败，不许回默认 ──────────────
        # 注：不能靠「截断文件」来造坏例 —— YAML 文档的前缀往往仍是合法 YAML，
        # 截断一半照样能解析（r49 实测：截断后 run 仍 exit=0 且 green，
        # 一度被我误判成「静默回默认」）。要造坏例必须把**具体那一块**拿掉。
        lines = orig_text.splitlines(keepends=True)
        start = next(i for i, l in enumerate(lines)
                     if re.match(r"^- path:\s*%s\s*$" % re.escape(PATH_KEY), l))
        end = next((i for i in range(start + 1, len(lines))
                    if re.match(r"^- path:", lines[i])), len(lines))
        missing = "".join(lines[:start] + lines[end:])
        YAML.write_bytes(missing.encode("utf-8"))
        rid3 = "PT-R49-C4-missing-asset"
        rc3, out3 = run_trace(rid3)
        f3 = TRACE_DIR / ("%s.json" % rid3)
        check("C4-a 缺 chain.total_asset 时 run 必须失败（禁止静默回默认值）",
              rc3 != 0, "exit=%d" % rc3)
        if f3.is_file():
            made.append(f3)
            t3 = json.loads(f3.read_text(encoding="utf-8-sig"))
            check("C4-a 缺参数时不得产出 green 的 trace",
                  t3.get("verdict") != "green", "verdict=%r" % t3.get("verdict"))
        else:
            check("C4-a 缺参数时不产出 trace（直接失败）", True, "无文件")

        # ── C4b 真语法错（未定义别名）→ 必须失败 ────────────────────────
        # 注意换行符：params.yaml 是 CRLF（1067 处 \r\n）。按 "\n" 字面做 replace 会静默
        # 不命中，反例就退化成「什么都没改、然后断言它必须失败」——必绿或必红的假测试。
        # 这里用正则、不依赖行尾。
        broken, n_sub = re.subn(r"(  source:\s*)d/config\.yaml",
                                r"\1*no_such_alias", orig_text, count=1)
        if n_sub != 1:
            check("C4-b 语法错反例可构造", False, "命中 %d 处，反例无效" % n_sub)
        else:
            YAML.write_bytes(broken.encode("utf-8"))
            rid4 = "PT-R49-C4-broken-yaml"
            rc4, out4 = run_trace(rid4)
            f4 = TRACE_DIR / ("%s.json" % rid4)
            check("C4-b yaml 语法错时 run 必须失败", rc4 != 0, "exit=%d" % rc4)
            if f4.is_file():
                made.append(f4)
                t4 = json.loads(f4.read_text(encoding="utf-8-sig"))
                check("C4-b 语法错时不得产出 green 的 trace",
                      t4.get("verdict") != "green", "verdict=%r" % t4.get("verdict"))
            else:
                check("C4-b 语法错时不产出 trace（直接失败）", True, "无文件")

    finally:
        YAML.write_bytes(orig_bytes)

    # ── C3 恢复校验（必须在 finally 之后）──────────────────────────────
    now_sha = sha(YAML)
    restored = now_sha == orig_sha
    check("C3 accept/params.yaml 已按字节恢复（sha256 一致）",
          restored, "%s vs %s" % (now_sha[:12], orig_sha[:12]))

    if not args.keep:
        for f in made:
            if f.is_file() and f.name.startswith("PT-R49-C4"):
                f.unlink()

    bad = 0
    for name, ok, detail in results:
        print("[%s] %s%s" % ("PASS" if ok else "FAIL", name,
                             "" if ok else "  " + (detail or "")))
        bad += 0 if ok else 1

    print("-" * 70)
    print("控制组 %d 个，失败 %d 个" % (len(results), bad))
    if not restored:
        print("[严重] params.yaml 未恢复！备份字节存在内存，请立刻手工核对：")
        print("       sha256 期望 = %s" % orig_sha)
        return 2
    return 0 if bad == 0 else 1


if __name__ == "__main__":
    sys.exit(main())
