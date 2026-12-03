"""HR-03 · 参数血缘生成器（幂等、不跑批）。

只读源码/契约文件里已经存在的真值，不推演、不补数：
  - d/config.yaml            → 传导链 / dry / 层级 / 事件 / 信号 / 健康度 / F 路径 / 突变 / IO 全部参数
  - d/f/registry.yaml        → F 因子阈值（vol_pct / breadth_ratio / limit_up_cnt / zhaban_rate …）
  - data/_split.yaml         → 训练/测试切分点（切分点唯一真源）
  - engine/gates.py          → G1–G8 门阈值常量（T_MIN / DSR_MIN / PBO_MAX / CORR_MAX …）

每个参数一条记录：
  {name, current_value, source_file, source_locator, basis, last_modified_at, last_modified_by}

basis 只从参数自己的 desc/注释里抓契约编号（P0 第 N 项 / P-D §x / 0X §x.y），抓不到就写
"d/config.yaml 参数表定义（desc 未引契约编号）" —— 不编造条款号。

用法：
  python scripts/build_params_lineage.py            # 生成 quant/state/params_lineage.json
  python scripts/build_params_lineage.py --print t_low T_MIN cutover_date
"""
from __future__ import annotations

import argparse
import importlib.util
import json
import re
from datetime import datetime
from pathlib import Path

import yaml

ROOT = Path(__file__).resolve().parents[1]          # quant/
CONFIG = ROOT / "d" / "config.yaml"
REGISTRY = ROOT / "d" / "f" / "registry.yaml"
SPLIT = ROOT / "data" / "_split.yaml"
GATES = ROOT / "engine" / "gates.py"
OUT = ROOT / "state" / "params_lineage.json"

LOOP_START = datetime(2026, 11, 24, 16, 0, 0)       # 第 1 轮 Loop 启动（logs/loop 首条）
ZONE = "+08:00"

# 门阈值常量的契约出处。
# DR13-02（老板 2026-11-25 裁定 B）：不再存“P0 §2 决策N”这类**编号**——
# 编号是位置不是身份，契约表插一行就整体错位（本轮 6 条全部 +3 错位就是这么来的）。
# 改为存「契约文件 + 锚点原文」：竖线后是要在契约正文里逐字搜到的原文片段，
# 搜不到即失效（由 scripts/check_lineage_anchors.py 校验）。
GATE_BASIS = {
    "T_MIN": "P0 §2 | gate_t t 统计量 > 3.5",
    "DSR_MIN": "P0 §2 | gate_dsr > 0.95",
    "PBO_MAX": "P0 §2 | gate_pbo < 0.40",
    "CORR_MAX": "P0 §2 | gate_corr 与已有因子相关 < 0.75",
    "G4_N_MIN": "P0 §2 | 有效天数 ≥ 120",
    "SEGMENT_MIN_RATIO": "P0 §2 | gate_segment 分段一致性 ≥ 3/4 季度同号",
    "EULER_GAMMA": "数学常数（DSR 公式），非可调参数",
}


def _iso(ts: float) -> str:
    return datetime.fromtimestamp(ts).strftime("%Y-%m-%dT%H:%M:%S") + ZONE


def _who(mtime_ts: float) -> str:
    """按文件 mtime 与 Loop 启动时点比对，只做可核验的二分，不猜具体轮次。"""
    if datetime.fromtimestamp(mtime_ts) < LOOP_START:
        return "人（Loop 启动前，文件 mtime 早于 2026-11-24T16:00）"
    return "开发Agent（Loop 期间修改；逐轮记录见 quant/logs/loop/）"


BASIS_RE = [
    re.compile(r"P0\s*第\s*\d+\s*项"),
    re.compile(r"P0\s*§\s*[\d.]+"),
    re.compile(r"P-D\s*§\s*[一二三四五六七八九十\d.]+"),
    re.compile(r"\b0\d\s*§\s*[\d.]+"),
    re.compile(r"§\s*[一二三四五六七八九十]+\s*第\s*\d+\s*条"),
]


def _basis_from_text(text: str, fallback: str) -> str:
    for rx in BASIS_RE:
        m = rx.search(text or "")
        if m:
            return m.group(0).replace("  ", " ")
    t = text or ""
    if "P0" in t:
        return "P0（参数表 desc 提到 P0，未标具体项号）"
    if "P-D" in t:
        return "P-D（参数表 desc 提到 P-D，未标具体节号）"
    return fallback


def _lines(path: Path) -> list[str]:
    return path.read_text(encoding="utf-8", errors="ignore").splitlines()


def _find_line(path: Path, needle: str) -> int | None:
    for i, line in enumerate(_lines(path), 1):
        if needle in line:
            return i
    return None


def collect_config() -> list[dict]:
    data = yaml.safe_load(CONFIG.read_text(encoding="utf-8")) or {}
    mtime = CONFIG.stat().st_mtime
    lines = _lines(CONFIG)
    locator_cache: dict[str, int | None] = {}
    comment_cache: dict[str, str] = {}

    def section_comment(section: str) -> str:
        """段落头注释（缩进 0 的 `# --- …（P0 第 N 项）`）——desc 没写条款时用它兜。"""
        if section in comment_cache:
            return comment_cache[section]
        text = ""
        try:
            idx = next(i for i, l in enumerate(lines) if l.rstrip() == f"{section}:")
            pool = list(range(idx + 1, min(len(lines), idx + 7))) + \
                   list(range(idx - 1, max(-1, idx - 6), -1))
            for j in pool:
                s = lines[j].strip()
                if s.startswith("#") and any(k in s for k in ("P0", "P-D", "§")):
                    text = s.lstrip("#").lstrip("- ").strip()
                    break
        except StopIteration:
            text = ""
        comment_cache[section] = text
        return text

    out = []
    for section, block in data.items():
        if not isinstance(block, dict):
            continue
        sect_basis = _basis_from_text(section_comment(section), "")
        for name, spec in block.items():
            if not isinstance(spec, dict) or "default" not in spec:
                continue
            key = f"{section}.{name}"
            if key not in locator_cache:
                locator_cache[key] = _find_line(CONFIG, f"  {name}:")
            line = locator_cache[key]
            desc = str(spec.get("desc", ""))
            fallback = sect_basis or "d/config.yaml 参数表定义（desc 未引契约编号）"
            basis = _basis_from_text(desc, fallback)
            out.append({
                "name": key,
                "current_value": spec.get("default"),
                "source_file": "quant/d/config.yaml",
                "source_locator": f"quant/d/config.yaml:{line}（键 {key}.default）" if line
                                  else f"quant/d/config.yaml（键 {key}.default）",
                "basis": basis,
                "last_modified_at": _iso(mtime),
                "last_modified_by": _who(mtime),
                "kind": spec.get("kind"),
                "locked": bool(spec.get("locked", False)),
                "range": spec.get("range"),
                "desc": desc,
            })
    return out


def collect_registry() -> list[dict]:
    data = yaml.safe_load(REGISTRY.read_text(encoding="utf-8")) or {}
    mtime = REGISTRY.stat().st_mtime
    out = []
    for fac in data.get("factors", []):
        fid = fac.get("id")
        for pname, spec in (fac.get("params") or {}).items():
            needle = f"{pname}:"
            line = _find_line(REGISTRY, needle)
            desc = str((spec or {}).get("desc", ""))
            out.append({
                "name": f"f_factors.{fid}.{pname}",
                "current_value": (spec or {}).get("value"),
                "source_file": "quant/d/f/registry.yaml",
                "source_locator": f"quant/d/f/registry.yaml:{line}（factors[{fid}].params.{pname}.value）"
                                  if line else f"quant/d/f/registry.yaml（factors[{fid}].params.{pname}）",
                "basis": _basis_from_text(desc, f"P-D §四（F 因子定义表）+ 因子 {fid} 子规则"),
                "last_modified_at": _iso(mtime),
                "last_modified_by": _who(mtime),
                "kind": "threshold",
                "locked": False,
                "range": (spec or {}).get("range"),
                "desc": desc,
            })
    return out


def collect_gates() -> list[dict]:
    text = GATES.read_text(encoding="utf-8")
    mtime = GATES.stat().st_mtime
    out = []
    seen = set()
    for i, line in enumerate(text.splitlines(), 1):
        m = re.match(r"^([A-Z][A-Z0-9_]{2,})\s*=\s*([0-9.]+)\s*(#.*)?$", line.strip())
        if not m:
            continue
        name, val = m.group(1), m.group(2)
        if name in seen or name.startswith("G2_"):
            continue
        seen.add(name)
        out.append({
            "name": f"gates.{name}",
            "current_value": float(val),
            "source_file": "quant/engine/gates.py",
            "source_locator": f"quant/engine/gates.py:{i}（{name} = {val}）",
            "basis": GATE_BASIS.get(name, "engine/gates.py 门阈值常量"),
            "last_modified_at": _iso(mtime),
            "last_modified_by": _who(mtime),
            "kind": "threshold" if name != "EULER_GAMMA" else "formula_constant",
            "locked": True,
            "range": None,
            "desc": (m.group(3) or "").lstrip("# ").strip(),
        })
    return out


def collect_split() -> list[dict]:
    cfg = yaml.safe_load(SPLIT.read_text(encoding="utf-8")) or {}
    mtime = SPLIT.stat().st_mtime
    line = _find_line(SPLIT, "cutover_date:")
    return [{
        "name": "data.cutover_date",
        "current_value": cfg.get("cutover_date"),
        "source_file": "quant/data/_split.yaml",
        "source_locator": f"quant/data/_split.yaml:{line}（键 cutover_date）" if line
                          else "quant/data/_split.yaml（键 cutover_date）",
        "basis": "P-A 切分点（唯一真源 data/_split.yaml；改动须走 d.data_root.set_cutover 并留痕）",
        "last_modified_at": _iso(mtime),
        "last_modified_by": f"{cfg.get('updated_by', '未知')}（yaml 自带 updated_by/updated_at={cfg.get('updated_at')}）",
        "kind": "structural",
        "locked": True,
        "range": None,
        "desc": "训练段结束日；C3 泄漏判定与 d/data_root 读取上限都读它",
    }]


def build() -> dict:
    params = collect_config() + collect_registry() + collect_gates() + collect_split()
    params.sort(key=lambda r: r["name"])
    # R32-04：逐条回填「为什么是这个值」——decision_ref / basis_kind / decision_quote。
    # 解析器见 scripts/param_decisions.py：无裁定的写「未裁定·默认值」，绝不编造 HR/DR id。
    import param_decisions
    params, decision_stat = param_decisions.annotate(params)
    return {
        "schema": "params_lineage/v1",
        "generated_at": datetime.now().astimezone().strftime("%Y-%m-%dT%H:%M:%S%z")[:-2]
                        + ":" + datetime.now().astimezone().strftime("%z")[-2:],
        "generator": "quant/scripts/build_params_lineage.py",
        "ruling": "HR-03（Q07 第4项 A）· 老板裁定：先做参数血缘，首屏九字段往后排",
        "sources": [
            "quant/d/config.yaml",
            "quant/d/f/registry.yaml",
            "quant/engine/gates.py",
            "quant/data/_split.yaml",
        ],
        "count": len(params),
        "note": "current_value 均为源码/契约文件真值；last_modified_at 取该源文件 mtime；"
                "last_modified_by 按 mtime 与 Loop 启动时点二分，不猜轮次。"
                "decision_ref/basis_kind 由 scripts/param_decisions.py 解析（decision=HR/DR/W 裁定、"
                "contract_only=契约钉死的 locked 值、default_undeclared=未裁定默认值），"
                "decision 类的 decision_quote 必须能在裁定原文逐字搜到。",
        "decision_basis_stat": decision_stat,
        "params": params,
    }


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--print", nargs="*", dest="show", help="打印指定参数 参数名→值→依据")
    args = ap.parse_args()

    payload = build()
    if args.show:
        idx = {r["name"]: r for r in payload["params"]}
        for key in args.show:
            r = idx.get(key)
            if not r:
                print(f"NOT FOUND: {key}")
                continue
            print(f"{r['name']} → {r['current_value']} → {r['basis']}")
            print(f"    源: {r['source_locator']}  改动: {r['last_modified_at']} / {r['last_modified_by']}")
        return 0

    OUT.parent.mkdir(parents=True, exist_ok=True)
    OUT.write_text(json.dumps(payload, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(f"WROTE {OUT.relative_to(ROOT.parent)}  count={payload['count']}")
    for name in ("chain.t_low", "gates.T_MIN", "gates.PBO_MAX", "data.cutover_date"):
        r = next((x for x in payload["params"] if x["name"] == name), None)
        if r:
            print(f"  {r['name']} = {r['current_value']}  | {r['basis']}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
