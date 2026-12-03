"""把因子挖掘工具目录落成 JSON（HR-70 验收要求「工具说明从代码扫描得出」）。

页面读的是 `/api/mining/tools`（同一个 `mining_api.scan_tools()`），
本脚本只是把同一份结果写到磁盘，供 **不启服务** 的场景复核：

    .venv/Scripts/python.exe scripts/gen_mining_tools.py --check
    .venv/Scripts/python.exe scripts/gen_mining_tools.py --write

为什么要两份出口：老板问「工具有哪些」时，审的人不该需要先把看板跑起来才能核实。
但两份出口必须同源——所以这里 import 的是 API 模块，不是复制一份解析逻辑。

--check 的判据：磁盘上的 json 与现场重扫结果一致（条数 + id 集合 + 用途首行）。
不一致 exit=1 —— 有人手改了 json，或代码改了没重生成。
"""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

QUANT = Path(__file__).resolve().parents[1]        # quant/
sys.path.insert(0, str(QUANT / "ui"))             # 让 `from api import mining_api` 可用

OUT = QUANT / "state" / "mining_tools.json"


def snapshot() -> dict:
    from api import mining_api
    d = mining_api.scan_tools()
    return {
        "schema": "njquant.mining_tools/v1",
        "generator": "scripts/gen_mining_tools.py（与 /api/mining/tools 同一实现）",
        "scanned_roots": d["scanned_roots"],
        "files_scanned": d["files_scanned"],
        "tools_n": d["tools_n"],
        "doc_missing": d["doc_missing"],
        "tools": d["tools"],
    }


def _sig(doc: dict) -> tuple:
    """比对用的指纹：条数 + id 集合 + 每条用途首行。"""
    tools = doc.get("tools") or []
    return (doc.get("tools_n"), sorted(t["id"] for t in tools),
            sorted((t["id"], t.get("purpose", "")) for t in tools))


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--write", action="store_true")
    ap.add_argument("--check", action="store_true")
    args = ap.parse_args()

    now = snapshot()
    print("扫描 {0} 个文件（{1}）→ {2} 个工具，其中无说明 {3} 个".format(
        now["files_scanned"], "、".join(now["scanned_roots"]),
        now["tools_n"], now["doc_missing"]))

    if args.write:
        OUT.parent.mkdir(parents=True, exist_ok=True)
        OUT.write_text(json.dumps(now, ensure_ascii=False, indent=1), encoding="utf-8")
        print("已写 {0}".format(OUT))
        return 0

    if args.check:
        if not OUT.is_file():
            print("RED：{0} 不存在，先跑 --write".format(OUT))
            return 1
        old = json.loads(OUT.read_text(encoding="utf-8-sig"))
        if _sig(old) != _sig(now):
            print("RED：磁盘 json 与现场重扫不一致（手改过，或代码改了没重生成）")
            print("  磁盘 tools_n={0} / 现场 {1}".format(old.get("tools_n"), now["tools_n"]))
            only_old = set(_sig(old)[1]) - set(_sig(now)[1])
            only_new = set(_sig(now)[1]) - set(_sig(old)[1])
            if only_old:
                print("  磁盘多出：{0}".format(sorted(only_old)[:5]))
            if only_new:
                print("  磁盘缺：{0}".format(sorted(only_new)[:5]))
            return 1
        print("GREEN：磁盘 json 与现场重扫一致（{0} 个工具）".format(now["tools_n"]))
        return 0

    print("未指定 --write / --check，只打印不落盘")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
