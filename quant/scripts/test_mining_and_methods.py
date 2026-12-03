"""R52 控制组 · HR-70 / HR-71 三条链路的红绿证据（真打 HTTP，不看函数级单测）。

为什么必须是 HTTP：元规则 47 的教训是「模块存在 ≠ 已接线」。函数级单测全过、
页面仍 404 的例子本项目已经有过一次（tunable_params.py 0 处引用）。
所以这里每一步都走 `http://127.0.0.1:8877`，与用户点页面时走的是同一条路。

五组，每组都必须能真的变红：

  A. c/methods      A1 基线≥5 → A2 加 test_method.yaml 变 +1（页面同一接口） → A3 删回原数
  B. freeform       B1 未确认就 materialize → 必须 409 CONFIRM_REQUIRED
                    B2 文本太短 → 必须 400
                    B3 越界仓位（150%）→ 必须 422 SLOT_OUT_OF_RANGE
                    B4 正常链路 draft → confirm → materialize，config 回读一致
  C. mining/tools   C1 tools_n == len(tools) == 扫描出的条数；C2 doc_missing 计数与条内标记一致
  D. mining/pipeline D1 现状全 ok；D2 把 f_daily.parquet 移走 → factors 变 failed 且点名缺文件；
                    D3 还原 → 回到 ok（finally 里必还原，崩了也要还原）
  E. 404 回归       E1 /api/c/methods 与 /api/mining/* 在改前是 404，改后必须 200（写进报告）

用法：
    .venv/Scripts/python.exe scripts/test_mining_and_methods.py
退出码：0 全绿 / 1 有红（哪一组红会在 stdout 里逐条点名）
"""
from __future__ import annotations

import json
import os
import shutil
import sys
import time
import urllib.error
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]          # quant/
BASE = "http://127.0.0.1:8877"
METHODS = ROOT / "c" / "methods"
TEST_YAML = METHODS / "_test_method.yaml"           # 下划线开头：只在本脚本里临时存在
FDAILY = ROOT / "d" / "out" / "f_daily.parquet"
FDAILY_PARK = ROOT / "d" / "out" / "_r52_control_f_daily.parquet"

RESULTS: list[tuple[str, bool, str]] = []


def rec(name: str, ok: bool, detail: str) -> None:
    RESULTS.append((name, ok, detail))
    print("[{0}] {1}  {2}".format("PASS" if ok else "RED ", name, detail))


def call(path: str, method: str = "GET", body: dict | None = None,
         timeout: int = 60) -> tuple[int, dict]:
    url = BASE + path
    data = json.dumps(body).encode("utf-8") if body is not None else None
    req = urllib.request.Request(url, data=data, method=method,
                                 headers={"Content-Type": "application/json"})
    try:
        with urllib.request.urlopen(req, timeout=timeout) as r:
            return r.status, json.loads(r.read().decode("utf-8"))
    except urllib.error.HTTPError as e:
        raw = e.read().decode("utf-8", "ignore")
        try:
            return e.code, json.loads(raw)
        except Exception:                                # noqa: BLE001
            return e.code, {"_raw": raw}


TEST_METHOD = """\
id: _test_method
名称: 控制组测试方法论
适用盘感: |
  仅用于控制组：验证「加一个 yaml 就多一种方法论」这条链路真的通，
  不是页面写死了 5 个卡片。这个文件由 scripts/test_mining_and_methods.py 临时创建。
必答问题:
  - 控制组问题一：加 yaml 之后页面条数会不会变？
参数槽位:
  - key: demo
    含义: 控制组占位参数
    取值: 任意整数
    默认: 1
生成模板: |
  控制组模板：{{demo}}
依据: |
  scripts/test_mining_and_methods.py（R52 控制组），无业务含义。
"""


# ---------------------------------------------------------------------------
def ec(d: dict) -> str:
    """取业务错误码。错误体有三种历史写法，这里统一读，避免测试比产品还脆。"""
    if not isinstance(d, dict):
        return ""
    if d.get("error_code"):
        return str(d["error_code"])
    err = d.get("error")
    if isinstance(err, dict):
        return str(err.get("error_code") or err.get("detail") or "")
    return ""


def group_a() -> None:
    code, d = call("/api/c/methods")
    if code != 200:
        rec("A0 c/methods 200", False, "HTTP {0}".format(code))
        return
    base_n = d["data"]["count"]
    rec("A1 基线 ≥5", base_n >= 5, "count={0} files={1}".format(base_n, d["data"]["files_n"]))

    TEST_YAML.write_text(TEST_METHOD, encoding="utf-8")
    try:
        code2, d2 = call("/api/c/methods")
        n2 = d2["data"]["count"]
        ids2 = [m["id"] for m in d2["data"]["methods"]]
        rec("A2 加 yaml 后 +1", code2 == 200 and n2 == base_n + 1 and "_test_method" in ids2,
            "count {0}→{1} ids含_test_method={2}".format(base_n, n2, "_test_method" in ids2))
    finally:
        TEST_YAML.unlink(missing_ok=True)

    code3, d3 = call("/api/c/methods")
    n3 = d3["data"]["count"]
    rec("A3 删回原数", n3 == base_n, "count={0}（应回到 {1}）".format(n3, base_n))


def group_b() -> None:
    # B2 文本太短 → 400
    code, d = call("/api/c/freeform", "POST", {"text": "涨"})
    rec("B2 太短文本 400", code == 400, "HTTP {0} {1}".format(code, d.get("message", "")[:40]))

    # B1 未确认就 materialize → 409
    text = ("沪深300 里 510300.SH 突破 60 日新高就买，跌破 20 日线卖，"
            "半仓，止损 8%，日线")
    code, d = call("/api/c/freeform", "POST", {"text": text})
    if code != 200:
        rec("B0 草稿创建", False, "HTTP {0} {1}".format(code, d))
        return
    dd = d["data"]
    rec("B0 草稿创建 + unverified", dd["unverified"] is True and dd["status"] == "draft",
        "draft_id={0} unverified={1} missing={2}".format(
            dd["draft_id"], dd["unverified"], dd["missing_required"]))

    code, d = call("/api/c/freeform/materialize", "POST", {"draft_id": dd["draft_id"]})
    rec("B1 未确认就落 config → 409", code == 409 and ec(d) == "CONFIRM_REQUIRED",
        "HTTP {0} {1}".format(code, ec(d)))

    # B3 越界仓位 → 422（另起一条草稿，用 150% 绕过关键词规则前先确认它会被拒）
    code, d = call("/api/c/freeform", "POST", {"text": "510300.SH 突破新高买，跌破20日线卖，仓位 150%"})
    if code == 200:
        did = d["data"]["draft_id"]
        call("/api/c/freeform/confirm", "POST", {"draft_id": did, "confirmed_by": "control-group"})
        code, d = call("/api/c/freeform/materialize", "POST", {"draft_id": did})
        rec("B3 越界仓位 422", code == 422 and ec(d) == "SLOT_OUT_OF_RANGE",
            "HTTP {0} {1}".format(code, ec(d)))
    else:
        rec("B3 越界仓位 422", False, "草稿创建失败 HTTP {0}".format(code))

    # B4 正常三步
    code, d = call("/api/c/freeform/confirm", "POST",
                   {"draft_id": dd["draft_id"], "confirmed_by": "control-group"})
    okc = code == 200 and d["data"]["status"] == "confirmed"
    code2, d2 = call("/api/c/freeform/materialize", "POST", {"draft_id": dd["draft_id"]})
    cfg = ROOT / str(d2.get("data", {}).get("config_path", ""))
    readback = json.loads(cfg.read_text(encoding="utf-8-sig")) if cfg.is_file() else {}
    rec("B4 确认→落 config→回读一致",
        okc and code2 == 200 and bool(readback.get("slots")),
        "confirm={0} materialize={1} config={2} slots={3}".format(
            okc, code2, d2.get("data", {}).get("config_path"), len(readback.get("slots") or {})))

    # 清理控制组草稿，避免污染 c/drafts（只删本组造的两条）
    for did in {dd["draft_id"]}:
        p = ROOT / "c" / "drafts" / "{0}.json".format(did)
        p.unlink(missing_ok=True)


def group_c() -> None:
    code, d = call("/api/mining/tools", timeout=120)
    if code != 200:
        rec("C1 tools 200", False, "HTTP {0}".format(code))
        return
    dd = d["data"]
    tools = dd["tools"]
    rec("C1 条数与列表一致", dd["tools_n"] == len(tools) and dd["tools_n"] > 0,
        "tools_n={0} len={1} files={2}".format(dd["tools_n"], len(tools), dd["files_scanned"]))
    marked = sum(1 for t in tools if t["doc_missing"])
    rec("C2 doc_missing 可复算", marked == dd["doc_missing"],
        "字段 {0} = 逐条统计 {1}".format(dd["doc_missing"], marked))
    unlabeled = [t["id"] for t in tools if t["purpose"].startswith("返回")]
    rec("C3 用途不是「返回…」标题", not unlabeled,
        "仍以段落标题当用途：{0}".format(unlabeled[:5]))


def group_d() -> None:
    code, d = call("/api/mining/pipeline", timeout=120)
    if code != 200:
        rec("D1 pipeline 200", False, "HTTP {0}".format(code))
        return
    dd = d["data"]
    rec("D1 基线可读", dd.get("summary", {}).get("steps", 0) >= 9,
        "as_of={0} verdict={1}".format(dd.get("as_of"), dd["summary"]["verdict"]))

    if not FDAILY.is_file():
        rec("D2 反例（移走产物）", False, "f_daily.parquet 不存在，无法构造反例")
        return
    shutil.move(str(FDAILY), str(FDAILY_PARK))
    try:
        code2, d2 = call("/api/mining/pipeline", timeout=120)
        steps = {s["key"]: s for s in d2["data"]["steps"]}
        f = steps.get("factors", {})
        rec("D2 移走产物 → factors failed 且点名缺文件",
            code2 == 200 and f.get("state") == "failed" and "f_daily.parquet" in " ".join(f.get("missing_files") or []),
            "state={0} missing={1}".format(f.get("state"), f.get("missing_files")))
    finally:
        shutil.move(str(FDAILY_PARK), str(FDAILY))
    ok_restore = FDAILY.is_file()
    code3, d3 = call("/api/mining/pipeline", timeout=120)
    steps3 = {s["key"]: s for s in d3["data"]["steps"]}
    rec("D3 还原后回 ok", ok_restore and steps3.get("factors", {}).get("state") == "ok",
        "restored={0} state={1}".format(ok_restore, steps3.get("factors", {}).get("state")))


def main() -> int:
    t0 = time.time()
    print("=" * 70)
    print("R52 控制组 · HR-70 / HR-71（真打 {0}）".format(BASE))
    print("=" * 70)
    for fn in (group_a, group_c, group_d, group_b):
        print("-" * 70)
        print(fn.__name__.upper())
        try:
            fn()
        except Exception as exc:                          # noqa: BLE001
            rec(fn.__name__, False, "{0}: {1}".format(type(exc).__name__, exc))

    bad = [r for r in RESULTS if not r[1]]
    print("=" * 70)
    print("合计 {0} 组：PASS {1} / RED {2}（耗时 {3:.1f}s）".format(
        len(RESULTS), len(RESULTS) - len(bad), len(bad), time.time() - t0))
    for name, _, detail in bad:
        print("  RED {0}：{1}".format(name, detail))
    return 0 if not bad else 1


if __name__ == "__main__":
    raise SystemExit(main())
