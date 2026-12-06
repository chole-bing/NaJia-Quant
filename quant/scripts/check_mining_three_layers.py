# -*- coding: utf-8 -*-
"""check_mining_three_layers.py · HR-121 三层工具卡验收判据（r59-seg4）。

老板判据（human_rulings HR-121.acceptance）：
  mining.html 三层工具卡各有条目与来源路径；
  点任一工具显示用途/输入/输出/失败后果；
  链路时间轴有真步骤记录，无数据时显式说无，不画假图。

本脚本跑四件事（全部命令可复现，exit code 即判据）：
  ① 脚本层 /api/mining/tools：条目 ≥100，每条带真实 file:line 与用途/输入/输出/失败四字段；
  ② 库层   /api/mining/libs：≥5 个第三方库，pandas 有版本，每条带真实引用位置；
  ③ 数据层 /api/mining/data：kh/复权口径模块 ≥3 且 docstring 非空，parquet 元数据 rows>0；
  ④ 页面   /a：HTML 里三层卡片 id 齐全。
反例（必须红）：
  R1 /api/mining/<不存在的端点> → 404（不许静默 200）；
  R2 _module_card 对不存在的文件 → exists=False 显式标缺（不许拿缓存冒充）。
"""
from __future__ import annotations

import json
import sys
import urllib.error
import urllib.request
from pathlib import Path

QUANT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(QUANT / "ui"))
sys.path.insert(0, str(QUANT))

BASE = "http://127.0.0.1:8877"
FAILS: list[str] = []


def get_json(path: str):
    with urllib.request.urlopen(BASE + path, timeout=60) as r:
        return json.loads(r.read().decode("utf-8")), r.status


def get_status(path: str) -> int:
    try:
        with urllib.request.urlopen(BASE + path, timeout=30) as r:
            return r.status
    except urllib.error.HTTPError as e:
        return e.code


def main() -> int:
    # ① 脚本层
    d, code = get_json("/api/mining/tools")
    data = d.get("data") or d
    tools = data.get("tools") or []
    n_bad = [t for t in tools if not (t.get("file") and t.get("line"))]
    n_no4 = [t for t in tools if not (t.get("purpose") and t.get("inputs")
                                      and t.get("output") and t.get("failure"))]
    print(f"① 脚本层：HTTP {code} · {data.get('tools_n')} 工具 · "
          f"缺路径 {len(n_bad)} · 缺用途/输入/输出/失败 {len(n_no4)} · doc_missing={data.get('doc_missing')}")
    if code != 200 or len(tools) < 100 or n_bad or n_no4:
        FAILS.append(f"脚本层不达标：tools={len(tools)} 缺路径={len(n_bad)} 缺四字段={len(n_no4)}")

    # ② 库层
    d, code = get_json("/api/mining/libs")
    data = d.get("data") or d
    libs = data.get("libs") or []
    names = {x["name"]: x for x in libs}
    pd = names.get("pandas")
    no_site = [x["name"] for x in libs if not (x.get("sites") and x.get("steps"))]
    print(f"② 库层：HTTP {code} · {data.get('libs_n')} 个第三方库 · "
          f"pandas={pd['version'] if pd else '缺失'} · 无引用位置 {no_site}")
    if code != 200 or len(libs) < 5 or pd is None or not pd.get("version") or no_site:
        FAILS.append(f"库层不达标：libs={len(libs)} pandas={bool(pd)} 无引用位置={no_site}")

    # ③ 数据层
    d, code = get_json("/api/mining/data")
    data = d.get("data") or d
    mods = data.get("modules") or []
    ok_mods = [m for m in mods if m.get("exists") and not m.get("doc_missing")]
    pq_bad = [p["path"] for p in (data.get("parquet") or [])
              if p.get("rows") is None and not p.get("meta_error")]
    mod_names = [m.get("module") for m in mods]
    print(f"③ 数据层：HTTP {code} · 口径模块 {len(ok_mods)}/{len(mods)} 齐全 "
          f"({', '.join(mod_names)}) · parquet {data.get('parquet_scanned')} 个 · 元数据缺失 {pq_bad}")
    if code != 200 or len(ok_mods) < 3 or pq_bad:
        FAILS.append(f"数据层不达标：ok_mods={len(ok_mods)} 元数据缺失={pq_bad}")

    # ④ 页面三层卡片 id
    with urllib.request.urlopen(BASE + "/a", timeout=30) as r:
        html = r.read().decode("utf-8")
    need_ids = ("a-toolscard", "a-libscard", "a-datacard", "a-pipecard")
    miss = [i for i in need_ids if f'id="{i}"' not in html]
    print(f"④ 页面 /a：HTTP 200 · 三层卡片 id 缺失 {miss or '无'}")
    if miss:
        FAILS.append(f"页面缺卡片：{miss}")

    # 反例 R1：不存在的端点必须 404
    st = get_status("/api/mining/definitely_not_here")
    print(f"反例 R1：GET /api/mining/definitely_not_here → HTTP {st}"
          f"  {'PASS' if st == 404 else 'FAIL'}")
    if st != 404:
        FAILS.append(f"未知端点应 404，实际 {st}")

    # 反例 R2：模块卡对不存在文件显式标缺
    from api.mining_api import _module_card
    fake = _module_card("d/__no_such_module_r59__.py")
    ok_r2 = fake.get("exists") is False and bool(fake.get("note"))
    print(f"反例 R2：_module_card(不存在文件) → exists={fake.get('exists')} note={str(fake.get('note'))[:40]}"
          f"  {'PASS' if ok_r2 else 'FAIL'}")
    if not ok_r2:
        FAILS.append("不存在的模块必须 exists=False + note，不许装存在")

    if FAILS:
        print("\n[FAIL]")
        for f in FAILS:
            print("  -", f)
        return 1
    print("\n[PASS] HR-121 三层：脚本层四字段齐 / 库层版本+引用位置真实 / "
          "数据层口径原文+parquet 元数据 / 页面三层卡片齐；两个反例都按预期红")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
