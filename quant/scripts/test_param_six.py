"""R52 控制组 · HR-119 参数六段说明书（真打 HTTP，红绿都要有）。

四组：
  S1 索引：≥60 条（实测 69），每条带 path/name
  S2 满段样例：chain.max_symbol_pos 六段齐全（6/6），且 input 段必须出现「读取点 N 处」
  S3 缺段样例：任取一条没有 outputs 的参数（实测 51/69 条没有）→ ④ 段 missing=True、
     coverage <6/6。**这一组是关键**：它证明「缺」是真的标出来，而不是拿空字符串糊过去。
  S4 反例：不存在的 path → 400，且错误里带「参数不存在」

为什么坚持真打 HTTP：元规则 47 —— 模块存在 ≠ 已接线。上一轮 tunable_params.py
函数级全过、页面上 0 处引用就是教训。

用法：.venv/Scripts/python.exe scripts/test_param_six.py     退出码 0 全绿 / 1 有红
"""
from __future__ import annotations

import json
import sys
import urllib.error
import urllib.request
from pathlib import Path

BASE = "http://127.0.0.1:8877"
ROOT = Path(__file__).resolve().parents[1]
RESULTS: list[tuple[str, bool, str]] = []


def rec(name: str, ok: bool, detail: str) -> None:
    RESULTS.append((name, ok, detail))
    print("[{0}] {1}  {2}".format("PASS" if ok else "RED ", name, detail))


def call(path: str) -> tuple[int, dict]:
    try:
        with urllib.request.urlopen(BASE + path, timeout=30) as r:
            return r.status, json.loads(r.read().decode("utf-8"))
    except urllib.error.HTTPError as e:
        raw = e.read().decode("utf-8", "ignore")
        try:
            return e.code, json.loads(raw)
        except Exception:                                    # noqa: BLE001
            return e.code, {"_raw": raw}


def main() -> int:
    print("=" * 70)
    print("R52 控制组 · HR-119 六段说明书（{0}）".format(BASE))
    print("=" * 70)

    code, d = call("/api/params/six")
    rows = (d.get("data") or {}).get("params") or []
    rec("S1 索引 ≥60 条", code == 200 and len(rows) >= 60,
        "HTTP {0} count={1}".format(code, len(rows)))

    # S2 满段
    code, d = call("/api/params/six?path=chain.max_symbol_pos")
    x = d.get("data") or {}
    segs = {s["key"]: s for s in (x.get("segments") or [])}
    inp = (segs.get("input") or {}).get("text", "")
    rec("S2 六段齐全 + 读取点可追溯",
        code == 200 and len(segs) == 6 and x.get("missing_n") == 0 and "读取点" in inp,
        "coverage={0} input={1}".format(x.get("coverage"), inp[:60]))

    # S3 缺段（找一条没有 outputs 的）
    docs = json.loads((ROOT / "d" / "param_docs.json").read_text(encoding="utf-8-sig"))
    no_out = [k for k, v in docs.items() if not str(k).startswith("_") and not (v or {}).get("outputs")]
    if not no_out:
        rec("S3 缺段必须标缺", False, "d/param_docs.json 里没有缺 outputs 的参数，无法验证「缺」路径")
    else:
        target = no_out[0]
        code, d = call("/api/params/six?path=" + target)
        y = d.get("data") or {}
        seg_o = next((s for s in (y.get("segments") or []) if s["key"] == "output"), {})
        rec("S3 缺段必须标缺（不许空字符串糊）",
            code == 200 and seg_o.get("missing") is True and (y.get("missing_n") or 0) >= 1,
            "{0}：output.missing={1} coverage={2}（全库缺 outputs 的参数 {3} 条）".format(
                target, seg_o.get("missing"), y.get("coverage"), len(no_out)))

    # S4 反例
    code, d = call("/api/params/six?path=nope.xx")
    msg = json.dumps(d, ensure_ascii=False)
    rec("S4 不存在参数 → 400 且点名", code == 400 and "参数不存在" in msg,
        "HTTP {0} {1}".format(code, msg[:80]))

    bad = [r for r in RESULTS if not r[1]]
    print("=" * 70)
    print("合计 {0} 组：PASS {1} / RED {2}".format(len(RESULTS), len(RESULTS) - len(bad), len(bad)))
    return 0 if not bad else 1


if __name__ == "__main__":
    sys.exit(main())
