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
#: HR-69 六段（2026-12-03 补齐）：basis/name_cn/runtime/outputs 来自真源 params.yaml；
#: inputs 由本脚本对 d/ 代码做调用点 grep 自动派生（文件:行），不手写。
SIX_SEG_FIELDS = ("name_cn", "runtime", "outputs", "basis")
#: HR-69 must_do 3 的首批参数（含 F_volume 的 M2 缩量、t_low、W_L0~W_L3、
#: max_symbol_pos、行业上限、单票上限等）。六段齐全性按首批先验收。
FIRST_BATCH = (
    "chain.t_low", "chain.max_symbol_pos", "chain.industry_cap", "chain.max_total_pos",
    "chain.max_industry_pos", "dry.f_apply_mode", "levels.W_L0", "levels.W_L1",
    "levels.W_L2", "levels.W_L3", "levels.enforce_monotone", "signal.pool_category",
    "f.F_volume.vol_pct", "f.F_volume.vol_drop", "f.F_volume.vol_diverge",
    "f.F_volume.vol_panic_pct", "f.F_volume.vol_panic_drop", "chain.holdings_n",
)
NO_BASIS = "未裁定（真源无出处）"


def _sha256_bytes(b: bytes) -> str:
    return hashlib.sha256(b).hexdigest()


def _call_sites(leaf: str, cap: int = 8, full_path: str = "") -> list[str]:
    """在生产代码里 grep 该参数的调用点（文件:行），自动派生 inputs。

    为什么 grep 叶子名而不是全路径：config 读法是 _v(cfg, "chain.t_low")，
    也有模块直接读 leaf 常量；两者都算调用点。命中 _meta/_scratch/测试不算。

    r59 修（HR-119 打样）：四类**真实调用形态**此前被漏掉，页面 28 条假「缺」：
      ① 全路径出现（如 v['io.scores_prefix']）——不要求同行还有 config/cfg；
      ② 字典键读取 p["vol_pct"] / limits["max_total_pos"]——因子引擎与限额表
         的标准读法，同行没有 config 字样；
      ③ 动态键族 W_L0…W_L3 —— 代码写 f"W_L{lv}"，字面量 W_L0 永远搜不到；
      ④ 目录只扫了 d/，cost.* 的真源引用在 c/kh_plan.py（c/param_ref.py 消费）。
    扫描目录扩为 d/ + c/ + a/；_bak/test/_meta/_scratch 照旧排除。
    """
    if not leaf:
        return []
    # 动态键族：叶子名以数字结尾（W_L0）时，同时搜 f"{stem}{" / "{stem}%d" 形态
    stem = leaf.rstrip("0123456789")
    family_dynamic = stem != leaf and len(stem) >= 2
    hits: list[str] = []
    roots = [QUANT / "d", QUANT / "c", QUANT / "a", QUANT / "e"]
    for root in roots:
        if not root.is_dir():
            continue
        for py in root.rglob("*.py"):
            rel = py.relative_to(QUANT).as_posix()
            if any(seg in rel for seg in ("_meta", "_scratch", "test", "_bak")):
                continue
            try:
                text = py.read_text(encoding="utf-8", errors="ignore")
            except OSError:
                continue
            for i, line in enumerate(text.splitlines(), 1):
                full_hit = full_path and full_path in line
                dict_hit = ('"%s"' % leaf in line or "'%s'" % leaf in line)
                ctx_hit = (leaf in line and ("config" in line or "cfg" in line
                                             or "_v(" in line or "yaml" in line))
                fam_hit = (family_dynamic and stem in line
                           and ('f"%s{' % stem in line or "'%s{" % stem in line
                                or '"%s%%d"' % stem in line))
                if full_hit or dict_hit or ctx_hit or fam_hit:
                    hits.append(f"{rel}:{i}")
                    if len(hits) >= cap:
                        return hits
        if hits:
            break
    return hits



def _enclosing_func(tree, lineno: int):
    """找到 lineno 所在的最内层函数定义（嵌套时取行号更大的那个）。"""
    import ast
    best = None
    for node in ast.walk(tree):
        if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)):
            end = getattr(node, "end_lineno", node.lineno)
            if node.lineno <= lineno <= end:
                if best is None or node.lineno > best.lineno:
                    best = node
    return best


def _returns_snippet(fn, limit: int = 2) -> list[str]:
    import ast
    out: list[str] = []
    for node in ast.walk(fn):
        if isinstance(node, ast.Return) and node.value is not None:
            try:
                text = " ".join(ast.unparse(node.value).split())
            except Exception:                                    # noqa: BLE001
                continue
            if len(text) > 90:
                text = text[:87] + "..."
            out.append(text)
            if len(out) >= limit:
                break
    return out


def _derive_outputs(call_sites: list[str]) -> str:
    """从调用点所在函数的 return 语句派生「输出去向」（HR-69 ④ 段的可回溯替代）。

    为什么只能这么派生：accept/params.yaml 里 69 条参数一条都没有 outputs 字段，
    也没有任何需求文档逐条写「输出给谁」。手写 51 条说明就是编——比空着更坏。
    能自动给出的**事实**只有一件：这个参数被哪个函数读了，该函数返回什么表达式。
    于是只写这一件，并显式标「自动派生」；函数没有 return 就照实说没有。
    """
    import ast
    parts: list[str] = []
    for cs in call_sites[:2]:
        try:
            rel, ln_s = cs.rsplit(":", 1)
            ln = int(ln_s)
            src = (QUANT / rel).read_text(encoding="utf-8", errors="ignore")
            tree = ast.parse(src)
        except Exception:                                        # noqa: BLE001
            continue
        fn = _enclosing_func(tree, ln)
        if fn is None:
            continue
        rets = _returns_snippet(fn)
        if rets:
            parts.append("{0}（{1}:{2}）返回 {3}".format(
                fn.name, rel, ln, "；".join(rets)))
        else:
            parts.append("{0}（{1}:{2}）无 return（副作用型）".format(fn.name, rel, ln))
    return ("自动派生（读代码得出，非人工撰写）：" + "；".join(parts)) if parts else ""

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
            "six_segments": {
                "rule": "HR-69：name_cn/inputs/runtime/outputs/chain/basis；inputs=代码调用点自动派生，basis 真源缺出处写「未裁定（真源无出处）」",
                "first_batch": list(FIRST_BATCH),
                "name_cn": sum(1 for r in rows if str(r.get("name_cn") or "").strip()),
                "runtime": sum(1 for r in rows if str(r.get("runtime") or "").strip()),
                "outputs": sum(1 for r in rows if str(r.get("outputs") or "").strip()),
                "basis": sum(1 for r in rows if str(r.get("basis") or "").strip()),
                "note": "首批 18 条按 HR-69 must_do 3 验收；其余 51 条 inputs/basis 已自动就位，name_cn/runtime/outputs 待人工撰写（如实计数，不虚报）",
            },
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
        # HR-69 六段：basis/name_cn/runtime/outputs 来自真源；inputs=代码调用点自动派生。
        item["name_cn"] = row.get("name_cn") or ""
        item["runtime"] = row.get("runtime") or ""
        # 真源没有就自动派生（只认 return 语句这件事实），派生不出就保持空 → 页面标「缺」
        _cs = _call_sites(path.split(".")[-1], full_path=path)
        item["outputs"] = row.get("outputs") or _derive_outputs(_cs)
        item["basis"] = str(row.get("basis") or "").strip() or NO_BASIS
        item["inputs"] = {"call_sites": _cs,
                          "unit": row.get("unit"), "range": row.get("range")}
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
