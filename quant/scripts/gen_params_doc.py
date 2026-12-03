# -*- coding: utf-8 -*-
"""从唯一真源 accept/params.yaml 生成 d/param_docs.json（禁止手改产物）。

R18-06 / R16-04 / R15-12 的堵口器：
  · 产物每一行都由 params.yaml 生成，生成时写入 source_sha256；
  · --check 重算一遍再比对产物字节 sha —— 手改过就 exit=1，真源变过也 exit=1；
  · 幽灵参数（signal.exclude_cross_border / signal.exclude_qdii_name）不再产出；
  · 分母只有一个：真参数 + 幽灵丢弃条数在运行时动态计算（当前 65 + 0 = 65），
    写进 _meta 与 state/gate_report.json。

用法：
    python scripts/gen_params_doc.py            # 生成（覆盖 d/param_docs.json + gate_report.json）
    python scripts/gen_params_doc.py --check    # 只校验，不写文件

退出码：0 一致 / 1 不一致（列出差异）/ 2 前置文件缺失
"""
from __future__ import annotations

import hashlib
import json
import sys
from pathlib import Path

import yaml

QUANT = Path(__file__).resolve().parents[1]
TRUE_SOURCE = QUANT / "accept" / "params.yaml"
OUT = QUANT / "d" / "param_docs.json"
GATE = QUANT / "state" / "gate_report.json"

#: 人写的四段说明只保留这三处来源；参数值一律来自 params.yaml。
EXPLAIN_FIELDS = ("meaning", "pairs_with", "final_effect", "chain")


def _sha256_bytes(b: bytes) -> str:
    return hashlib.sha256(b).hexdigest()


def render() -> tuple[bytes, dict]:
    """按真源重算产物字节。纯函数：同样的输入永远得到同样的字节。"""
    if not TRUE_SOURCE.exists():
        raise FileNotFoundError(f"真源不存在：{TRUE_SOURCE}")
    raw = TRUE_SOURCE.read_bytes()
    src_sha = _sha256_bytes(raw)
    doc = yaml.safe_load(raw.decode("utf-8")) or {}
    rows = doc.get("params") or []
    ghosts = list(doc.get("ghosts") or [])

    # 说明文本的存量来源：旧 param_docs（只借人话四字段，不借值）
    old: dict = {}
    if OUT.exists():
        try:
            old = json.loads(OUT.read_text(encoding="utf-8-sig"))
        except json.JSONDecodeError:
            old = {}

    out: dict = {
        "_meta": {
            "version": "2.0",
            "generated_by": "scripts/gen_params_doc.py",
            "generated_from": str(TRUE_SOURCE.relative_to(QUANT)).replace("\\", "/"),
            "source_sha256": src_sha,
            "purpose": "参数悬停说明。值与单位来自 accept/params.yaml，说明文字来自人工维护段落。",
            "count": len(rows),
            "ghost_dropped": ghosts,
            "coverage": {
                "resolved": len(rows),
                "ghost_dropped": len(ghosts),
                "expected_total": len(rows) + len(ghosts),
                "covered": len(rows) + len(ghosts),
                "note": (f"{len(rows)} 条真参数 + {len(ghosts)} 条三真源均不存在的幽灵"
                         f" = {len(rows) + len(ghosts)} 条账面覆盖；幽灵不产出条目。"),
            },
            "hand_edit_forbidden": "本文件由脚本生成，手改会被 gen_params_doc.py --check 判红",
        }
    }

    for row in rows:
        path = row.get("path")
        if not path:
            continue
        prev = old.get(path) or {}
        item = {
            "value": row.get("value"),
            "unit": row.get("unit"),
            "range": row.get("range"),
            "default": row.get("default"),
            "tier": row.get("tier"),
            "kind": row.get("kind"),
            "locked": row.get("locked"),
            "source": row.get("source"),
            "locator": row.get("locator"),
            "impact": row.get("impact"),
        }
        for f in EXPLAIN_FIELDS:
            # r48 修：说明文字原来**只从产物自身**回读（prev=旧 param_docs.json），
            # 于是「生成」是循环的——产物里的空说明永远补不上，覆盖率自检永远 FAIL 而
            # 没人知道该改哪。现在优先认真源 accept/params.yaml 里同名字段，读不到才回退
            # 到旧产物。这样说明有了真源，`--check` 也仍然能判「手改产物」。
            _from_src = row.get(f)
            if isinstance(_from_src, (str, list)) and (
                    (_from_src.strip() if isinstance(_from_src, str) else _from_src)):
                item[f] = _from_src
            else:
                item[f] = prev.get(f, "") if isinstance(prev.get(f), (str, list)) else ""
        item["source_sha256"] = src_sha
        out[path] = item

    text = json.dumps(out, ensure_ascii=False, indent=2, sort_keys=False) + "\n"
    return text.encode("utf-8"), out


def write_gate(meta: dict) -> None:
    """把覆盖率落到 state/gate_report.json（M1 通过凭证）。其它字段保留。"""
    GATE.parent.mkdir(parents=True, exist_ok=True)
    doc = {}
    if GATE.exists():
        try:
            doc = json.loads(GATE.read_text(encoding="utf-8-sig"))
        except json.JSONDecodeError:
            doc = {}
    doc["milestone"] = "M1"
    doc["param_coverage"] = meta["coverage"]
    doc["param_source_sha256"] = meta["source_sha256"]
    doc["param_docs_count"] = meta["count"]
    GATE.write_text(json.dumps(doc, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")


def _diff_params(on_disk: dict, expected: dict, cap: int = 12) -> tuple[list[str], int]:
    """逐参数逐字段比对，返回 (差异明细前 cap 条, 差异总数)。

    为什么要有（r50 / HR-69 反例实测）：原 `--check` 只比 sha256，红条只会说
    「产物与真源不一致」，**不说是哪个参数**。人拿到这条红只能整份重跑，
    无法判断是「手改了一个值」还是「真源动了一批」——红条等于不可诊断。
    这与 v2.8.31 ③ 修 G28 是同一类病（少报/不报比报错更贵）。
    """
    diffs: list[str] = []
    for path, exp in expected.items():
        if path.startswith("_"):
            continue
        got = on_disk.get(path)
        if not isinstance(got, dict):
            diffs.append(f"{path}: 产物里整条缺失")
            continue
        for f, ev in exp.items():
            if f == "source_sha256":
                continue
            gv = got.get(f, "<缺字段>")
            if gv != ev:
                gs = str(gv)[:40].replace("\n", " ")
                es = str(ev)[:40].replace("\n", " ")
                diffs.append(f"{path}.{f}: 产物 {gs!r} → 真源应为 {es!r}")
    # 产物里多出来的参数（真源已删、产物未重生成）
    for path in on_disk:
        if path.startswith("_"):
            continue
        if path not in expected:
            diffs.append(f"{path}: 真源里已无此参数，产物仍保留")
    return diffs[:cap], len(diffs)


def main() -> int:
    check_only = "--check" in sys.argv
    try:
        payload, out = render()
    except FileNotFoundError as e:
        print(f"[FAIL] {e}")
        return 2

    if check_only:
        if not OUT.exists():
            print(f"[FAIL] 产物不存在：{OUT}，请先跑 python scripts/gen_params_doc.py")
            return 2
        actual = OUT.read_bytes()
        if actual == payload:
            print(f"[OK] 产物与真源一致：{OUT.name} sha256={_sha256_bytes(actual)[:16]} 条数={out['_meta']['count']}")
            print(f"     source_sha256={out['_meta']['source_sha256']} 覆盖={out['_meta']['coverage']['covered']}/{out['_meta']['coverage']['expected_total']}")
            return 0
        try:
            on_disk = json.loads(actual.decode("utf-8-sig"))
            disk_sha = (on_disk.get("_meta") or {}).get("source_sha256")
        except Exception:
            on_disk = None
            disk_sha = None
        print("[FAIL] 产物与真源不一致（被手改过，或生成后真源变过）")
        print(f"  产物 sha256={_sha256_bytes(actual)[:16]}  期望={_sha256_bytes(payload)[:16]}")
        print(f"  产物内 source_sha256={disk_sha}  期望={out['_meta']['source_sha256']}")
        if isinstance(on_disk, dict):
            _d, _n = _diff_params(on_disk, out)
            if _n:
                print(f"  点名差异 {_n} 处" + (f"（此处列前 {len(_d)} 条）" if _n > len(_d) else "："))
                for _line in _d:
                    print(f"    - {_line}")
            else:
                print("  逐参数比对无差异 → 差异只在 _meta（生成器版本/覆盖数字段）；"
                      "重跑一次即可对齐")
        else:
            print("  产物不是合法 JSON，无法逐参数比对 → 已损毁，请直接重跑生成")
        print("  修法：不要手改产物，重跑 python scripts/gen_params_doc.py")
        return 1

    OUT.parent.mkdir(parents=True, exist_ok=True)
    OUT.write_bytes(payload)
    write_gate(out["_meta"])
    print(f"[OK] 已生成 {OUT}（{len(payload)} 字节，{out['_meta']['count']} 条，source_sha256={out['_meta']['source_sha256'][:16]}）")
    print(f"     gate_report 覆盖 {out['_meta']['coverage']['covered']}/{out['_meta']['coverage']['expected_total']}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
