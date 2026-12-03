# -*- coding: utf-8 -*-
"""从三个真源机械抽取参数，生成 accept/params.yaml（唯一真源）。

设计原则（对应老板 2026-11-25 裁定 HR-40 / 主干攻坚清单 M1）：
1. **绝不手写数值**：每个 value 都由 locator 从源文件现场解析出来，解析不到就报错退出，不许兜底。
2. **每行带出处**：source（文件）+ locator（精确到键路径）+ sha256（文件指纹），改一行就能追到源。
3. **六字段补齐**：unit / impact / tier / basis 来自 39-参数主表与宪法，由 state/params_six_fields.json 提供；
   value / range / default / kind / locked 一律以源文件为准，不采信二手。
4. 幂等：重复跑输出一致（除 generated_at）。

用法：
    python scripts/build_params_yaml.py            # 生成（已存在则覆盖，先写 .bak）
    python scripts/build_params_yaml.py --check    # 只比对，不写；有差异 exit=1
"""
from __future__ import annotations

import ast
import hashlib
import json
import sys
from datetime import datetime
from pathlib import Path

import yaml

QUANT = Path(__file__).resolve().parent.parent

SRC_CFG = "d/config.yaml"
SRC_REG = "d/f/registry.yaml"
SRC_PY = "e/config.py"
OUT = QUANT / "accept" / "params.yaml"
SIX = QUANT / "state" / "params_six_fields.json"

# 已确认的幽灵条目：三真源里都不存在，只是 param_docs.json 里残留
KNOWN_GHOSTS = {"signal.exclude_cross_border", "signal.exclude_qdii_name"}


def superseded_paths() -> set:
    """DR29-3 / HR-17：成本四项的唯一源头是 d/config.yaml 的 cost.*（locked: true）。

    e/config.py 里同名常量只是启动期镜像（值必须一致，不一致加载即 ValueError），
    若也进 params.yaml，参数台上同一根旋钮会出现两份——一份 tier=free/可改、一份
    hard/锁定，谁都能挑可改的那份改，等于锁了个寂寞。故凡 cost.* 已 locked 的同名
    e.config.* 条目一律标 superseded 丢弃，且计数单列，不混进 ghost。
    """
    cost = (_load_cfg() or {}).get("cost") or {}
    return {"e.config." + k for k, v in cost.items()
            if isinstance(v, dict) and v.get("locked")}


def _sha16(rel: str) -> str:
    return hashlib.sha256((QUANT / rel).read_bytes()).hexdigest()[:16]


def _load_cfg():
    return yaml.safe_load((QUANT / SRC_CFG).read_text(encoding="utf-8"))


def _load_reg():
    return yaml.safe_load((QUANT / SRC_REG).read_text(encoding="utf-8"))


def _load_py_consts() -> dict:
    """抽 e/config.py 的模块级字面量常量（不算函数内、不执行 import）。"""
    tree = ast.parse((QUANT / SRC_PY).read_text(encoding="utf-8"))
    out = {}
    for node in tree.body:
        if isinstance(node, ast.Assign) and len(node.targets) == 1:
            tgt = node.targets[0]
            if isinstance(tgt, ast.Name):
                try:
                    out[tgt.id] = ast.literal_eval(node.value)
                except (ValueError, SyntaxError):
                    pass
    return out


_CFG = _load_cfg()
_REG = _load_reg()
_PYV = _load_py_consts()
_REG_FACTORS = {f["id"]: f for f in _REG.get("factors", [])}


class ResolveError(Exception):
    pass


def resolve(path: str):
    """把一个参数 path 解析成 (value, source_file, locator, kind, locked, desc)。

    解析不到就抛 ResolveError —— 绝不返回 None 冒充"没值"。
    """
    # ---- e/config.py ----
    if path.startswith("e.config."):
        key = path[len("e.config."):]
        if key not in _PYV:
            raise ResolveError(f"{path}: e/config.py 里没有模块级常量 {key}")
        return _PYV[key], SRC_PY, key, "constant", False, ""

    # ---- registry 的启用因子集合（特殊聚合项，不是普通参数）----
    if path == "f.__enabled__":
        enabled = [fid for fid, f in _REG_FACTORS.items() if f.get("enabled")]
        return ",".join(enabled), SRC_REG, "factors[].enabled==true", "aggregate", False, ""

    # ---- registry 因子参数 ----
    if path.startswith("f."):
        parts = path.split(".")
        if len(parts) != 3:
            raise ResolveError(f"{path}: 形式应为 f.<FactorId>.<param>")
        _, fid, pname = parts
        fac = _REG_FACTORS.get(fid)
        if fac is None:
            raise ResolveError(f"{path}: registry 里没有因子 {fid}")
        prm = (fac.get("params") or {}).get(pname)
        if prm is None:
            raise ResolveError(f"{path}: 因子 {fid} 没有参数 {pname}")
        if "value" not in prm:
            raise ResolveError(f"{path}: 参数 {pname} 没有 value 字段")
        return (prm["value"], SRC_REG, f"factors[{fid}].params.{pname}.value",
                "factor_param", False, prm.get("desc", ""))

    # ---- d/config.yaml ----
    node = _CFG
    walked = []
    for part in path.split("."):
        walked.append(part)
        if not isinstance(node, dict) or part not in node:
            raise ResolveError(f"{path}: {SRC_CFG} 里没有键 {'/'.join(walked)}")
        node = node[part]
    if not isinstance(node, dict) or "default" not in node:
        raise ResolveError(f"{path}: 该节点不是参数结构（缺 default）")
    return (node["default"], SRC_CFG, f"{path}.default",
            node.get("kind", ""), bool(node.get("locked", False)), node.get("desc", ""))


def build() -> dict:
    six = json.loads(SIX.read_text(encoding="utf-8-sig"))
    rows = six["rows"]

    params, errors, ghosts, superseded, default_drift = [], [], [], [], []
    seen = {}
    _sup = superseded_paths()

    for row in rows:
        path = row["path"]
        if path in KNOWN_GHOSTS:
            ghosts.append(path)
            continue
        if path in _sup:
            superseded.append(path)
            continue
        if path in seen:
            errors.append(f"{path}: 重复出现（第二次）")
            continue
        seen[path] = True

        try:
            value, source, locator, kind, locked, src_desc = resolve(path)
        except ResolveError as e:
            errors.append(str(e))
            continue

        s = row.get("six") or {}
        # r50 修（R49-08 L5）：`default` 原来直接抄手工六字段文件 state/params_six_fields.json，
        # 而 `value` 是现场解析自 locator —— 同一件事两套数据，必然漂移。实测 3 行已漂：
        #   chain.max_symbol_pos 台账 0.2 / 真源 0.5
        #   dry.f_dry_run        台账 True / 真源 False（HR-111 解除 dry 之后没跟上）
        #   dry.f_apply_mode     台账 score / 真源 post_cap
        # 后果不是风格问题：`default` 是页面「出厂值」与「越界回退目标」的展示来源，
        # 显示 True 会让人以为 dry 还开着。现在一律**以源为准**：locator 落在 .default 上时
        # default 就取同一个解析值；手工值与源不同的，记进 default_drift 而不是静默采信。
        _six_default = s.get("default")
        if str(locator).endswith(".default"):
            _default = value
            if _six_default is not None and _six_default != _default:
                default_drift.append(
                    f"{path}: six_fields.default={_six_default!r} != 源 default={_default!r}（已采信源）")
        else:
            _default = _six_default
        params.append({
            "path": path,
            "source": source,
            "locator": locator,
            "value": value,
            "default": _default,
            "range": s.get("range"),
            "unit": s.get("unit"),
            "impact": s.get("impact"),
            "tier": s.get("tier"),
            "kind": kind,
            "locked": locked,
            "basis": s.get("basis"),
            "desc": s.get("desc") or src_desc,
        })

    _by_source = {}
    for _p in params:
        _by_source[_p["source"]] = _by_source.get(_p["source"], 0) + 1

    doc = {
        "schema": "njquant.params/v1",
        "generated_at": datetime.now().astimezone().isoformat(timespec="seconds"),
        "generator": "scripts/build_params_yaml.py",
        # R15-12：这段说明里的三个分源条数不许手写（旧版写 48+12+3=63，实际 65），
        # 一律现数，由 resolved 分源统计派生。
        "why": ("三真源（{0}）的机械汇总。value 一律现场解析自 locator，不手写；"
                "改动请改源文件后重跑本脚本。").format(
                    " + ".join("{0} {1}".format(k, v) for k, v in sorted(_by_source.items()))),
        "sources": {p: _sha16(p) for p in (SRC_CFG, SRC_REG, SRC_PY)},
        # r50：手工六字段里的 default 与真源不一致时的留痕（采信源，但把差异写出来）。
        # 空列表 = 没有漂移；非空 = 有人手工填过与源不同的出厂值，必须有人看一眼。
        "default_drift": default_drift,
        "counts": {
            "resolved": len(params),
            "ghost_dropped": len(ghosts),
            "superseded_dropped": len(superseded),
            "source_sum": len(params) + len(ghosts) + len(superseded),
            "expected": six.get("total"),
            "by_source": dict(sorted(_by_source.items())),
        },
        "ghosts": ghosts,
        "superseded": superseded,
        "params": params,
    }
    if errors:
        doc["unresolved"] = errors
    return doc


def main() -> int:
    check = "--check" in sys.argv
    doc = build()

    if doc.get("unresolved"):
        print("[FAIL] 有参数解析不到，拒绝写文件（不许兜底）：")
        for e in doc["unresolved"]:
            print("  -", e)
        return 2

    _c = doc["counts"]
    if _c["resolved"] + _c["ghost_dropped"] + _c["superseded_dropped"] != _c["expected"]:
        print(f"[FAIL] 条数对不上：resolved {_c['resolved']} + ghost {_c['ghost_dropped']}"
              f" + superseded {_c['superseded_dropped']} != expected {_c['expected']}")
        return 2

    OUT.parent.mkdir(parents=True, exist_ok=True)

    if check:
        if not OUT.exists():
            print(f"[FAIL] {OUT} 不存在")
            return 1
        old = yaml.safe_load(OUT.read_text(encoding="utf-8"))
        a, b = old.get("params"), doc["params"]
        if a == b:
            print(f"[OK] params.yaml 与三真源一致（{len(b)} 条）")
            return 0
        amap = {x["path"]: x for x in (a or [])}
        bmap = {x["path"]: x for x in b}
        for p in sorted(set(amap) | set(bmap)):
            if amap.get(p) != bmap.get(p):
                print(f"[DIFF] {p}: 文件={amap.get(p)}\n        源={bmap.get(p)}")
        return 1

    if OUT.exists():
        bak = OUT.with_suffix(".yaml.bak")
        bak.write_bytes(OUT.read_bytes())

    header = ("# 唯一真源 · 自动生成，禁止手改\n"
              "# 生成器：scripts/build_params_yaml.py（改源文件后重跑）\n"
              "# 校验器：scripts/audit_consistency.py（不一致即 exit=1）\n")
    OUT.write_text(header + yaml.dump(doc, allow_unicode=True, sort_keys=False,
                                      default_flow_style=False, width=200),
                   encoding="utf-8")
    print(f"[OK] 写入 {OUT}")
    print(f"     解析 {doc['counts']['resolved']} 条 / 丢弃幽灵 {doc['counts']['ghost_dropped']} 条 "
          f"/ 丢弃二手镜像 {doc['counts']['superseded_dropped']} 条 "
          f"/ 合计 {doc['counts']['source_sum']}（期望 {doc['counts']['expected']}）")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
