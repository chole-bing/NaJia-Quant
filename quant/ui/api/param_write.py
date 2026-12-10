"""dsh 参数改动 · 批准记录与安全写盘（65 项全开）。

背景（2026-11-19 用户裁定）：
    「65 项全开，硬锁带批准记录放行」

    此前的边界是 `editable=true` 的 36 项，锁定项一律拒绝。用户要求放开到全部
    65 项，包括 14 项带 `locked_value` 的硬锁（t_low / W_L0~L3 / max_symbol_pos …）
    和 15 项软锁（12 项在 d/f/registry.yaml、3 项在 e/config.py）。

    但硬锁不是随便开的。`config_bridge.save_d_config` 里的三态校验
    （`locked_value != value` → 抛错回滚）是 P0 闸门的最后一道防线，
    绕过它等于把 P0 废了。所以这里的做法是：**不改校验的严格性，改放行条件**。
    硬锁项只有在"携带批准记录"时才允许通过校验，且放行后自动向待办账本
    写一条 `P0-PENDING` —— 改了不重跑 P0，闸门不会自己放行。

三档风险（决定要不要批准记录）：
    editable=True              → 免批准，直接写（原来的 36 项）
    editable=False, 无 locked_value → 软锁，免批准但记录（15 项）
    editable=False, 有 locked_value → 硬锁，必须批准记录（14 项）

真源三处，改写器各不相同：
    d/config.yaml       → 缩进块 `default: v  # 注释`（复用 admin._rewrite_defaults）
    d/f/registry.yaml   → 行内流式 `{value: 0.20, range: [...], desc: "..."}`
    e/config.py         → Python 源码 `SLIPPAGE_TICKS = 1  # 注释`
"""
from __future__ import annotations

import json
import shutil
from datetime import datetime
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

ROOT = Path(__file__).resolve().parents[2]
D_DIR = ROOT / "d"
CFG_YAML = D_DIR / "config.yaml"
REG_YAML = D_DIR / "f" / "registry.yaml"
E_CONST = ROOT / "e" / "config.py"

# 批准记录落盘位置：与配置同目录，便于一起备份/审计
APPROVALS = D_DIR / "param_approvals.jsonl"
# P0 待办账本（改了硬锁不重跑 P0，闸门不认）
P0_PENDING = D_DIR / "p0_pending.jsonl"

# 风险档位
TIER_FREE = "free"        # editable=True，免批准
TIER_SOFT = "soft"        # editable=False 无 locked_value，免批准但记录
TIER_HARD = "hard"        # editable=False 且有 locked_value，必须批准记录

def now_iso() -> str:
    return datetime.now().astimezone().isoformat(timespec="seconds")


# 内部编号（内部编号 补齐）：影响面维度与权限维度是两个维度，都不能省。
# 「impact=global 的参数改动必须要求审批」——这条与 locked 无关：
# max_symbol_pos 的 locked 为空、旧判据给 free，但它改的是单标的仓位上限，
# 改了历史结论就不可比，必须走批准。所以这里再叠一层：impact 为 global 即判 hard。
IMPACT_GLOBAL = "global"
_IMPACT_CACHE: Dict[str, Any] = {"mtime": None, "map": {}}


def _impact_map() -> Dict[str, str]:
    """path → impact，真源是生成产物 d/param_docs.json（禁手改，--check 守着）。

    读不到就返回空表并保持原判据（不让 UI 因缺文件直接 500），
    但 check_param_impact_hr17.py 会把「impact 缺失」判成硬失败。
    """
    src = ROOT / "d" / "param_docs.json"
    try:
        mtime = src.stat().st_mtime
    except OSError:
        return {}
    if _IMPACT_CACHE["mtime"] == mtime and _IMPACT_CACHE["map"]:
        return _IMPACT_CACHE["map"]
    try:
        doc = json.loads(src.read_text(encoding="utf-8-sig"))
    except (OSError, json.JSONDecodeError):
        return {}
    m = {k: v.get("impact") for k, v in doc.items()
         if isinstance(v, dict) and not k.startswith("_")}
    _IMPACT_CACHE["mtime"] = mtime
    _IMPACT_CACHE["map"] = m
    return m


def impact_of(path: Optional[str]) -> Optional[str]:
    if not path:
        return None
    return _impact_map().get(path)


def classify(view: Dict[str, Any], path: Optional[str] = None) -> str:
    """给单个参数判风险档位。判据与 save_d_config 的三态校验对齐，并叠加影响面。

    优先级：impact=global → hard（不管 locked，内部编号 强制审批）＞ 原三态判据。
    path 缺省时退回旧口径（不臆造 impact），但带 path 的调用点一律应传。
    """
    p = path or view.get("path")
    if impact_of(p) == IMPACT_GLOBAL:
        return TIER_HARD
    if view.get("editable"):
        return TIER_FREE
    if view.get("locked") and view.get("locked_value") is not None:
        return TIER_HARD
    return TIER_SOFT


def src_of(path: str) -> str:
    """参数路径 → 真源文件（相对项目根）。与 config_bridge._src_file 同判据。"""
    if path.startswith("f."):
        return "d/f/registry.yaml"
    if path.startswith("e.config."):
        return "e/config.py"
    return "d/config.yaml"


# ---------------------------------------------------------------------------
# 批准记录
# ---------------------------------------------------------------------------
def load_approvals(limit: int = 500) -> List[Dict[str, Any]]:
    if not APPROVALS.exists():
        return []
    out: List[Dict[str, Any]] = []
    for line in APPROVALS.read_text(encoding="utf-8").splitlines():
        line = line.strip()
        if not line:
            continue
        try:
            out.append(json.loads(line))
        except json.JSONDecodeError:
            continue  # 单行坏了不影响整表
    return out[-limit:]


def find_approval(path: str, to: Any) -> Optional[Dict[str, Any]]:
    """找一条对得上「这个路径、这个目标值」的批准。对不上就不算批准。

    为什么要求目标值也匹配：只批「允许改 t_low」而不锁定改成多少，
    等于把审批变成一次性通行证，此后任何人改 t_low 都不用再问。
    """
    for rec in reversed(load_approvals()):
        if rec.get("path") != path:
            continue
        if rec.get("approved") is False:
            continue
        if rec.get("to") != to:
            continue
        if rec.get("consumed"):
            continue  # 一条批准只用一次
        return rec
    return None


def add_approval(rec: Dict[str, Any]) -> Dict[str, Any]:
    APPROVALS.parent.mkdir(parents=True, exist_ok=True)
    item = {
        "id": rec.get("id") or "APR-{0}".format(datetime.now().strftime("%Y%m%d_%H%M%S_%f")[:-3]),
        "at": now_iso(),
        "path": rec.get("path"),
        "from": rec.get("from"),
        "to": rec.get("to"),
        "reason": rec.get("reason") or "",
        "by": rec.get("by") or "human",
        "source": rec.get("source") or "param_console",
        "approved": rec.get("approved", True),
        "consumed": False,
    }
    with APPROVALS.open("a", encoding="utf-8") as fh:
        fh.write(json.dumps(item, ensure_ascii=False) + "\n")
    return item


def consume_approval(approval_id: str) -> None:
    """标记批准已用。重写整个文件而不是追加，因为要改已有行。"""
    items = load_approvals(limit=100000)
    changed = False
    for it in items:
        if it.get("id") == approval_id:
            it["consumed"] = True
            it["consumed_at"] = now_iso()
            changed = True
    if not changed:
        return
    tmp = APPROVALS.with_suffix(".jsonl.tmp")
    with tmp.open("w", encoding="utf-8") as fh:
        for it in items:
            fh.write(json.dumps(it, ensure_ascii=False) + "\n")
    tmp.replace(APPROVALS)


def log_p0_pending(items: List[Dict[str, Any]]) -> int:
    """硬锁被改 → 记 P0 待办。返回写入条数。"""
    if not items:
        return 0
    P0_PENDING.parent.mkdir(parents=True, exist_ok=True)
    n = 0
    with P0_PENDING.open("a", encoding="utf-8") as fh:
        for it in items:
            fh.write(json.dumps({
                "at": now_iso(),
                "kind": "P0-PENDING",
                "path": it.get("path"),
                "from": it.get("from"),
                "to": it.get("to"),
                "reason": it.get("reason") or "",
                "approval_id": it.get("approval_id"),
                "note": "硬锁参数已改，P0 未重跑前闸门不应放行当日发单",
            }, ensure_ascii=False) + "\n")
            n += 1
    return n


# ---------------------------------------------------------------------------
# 三套改写器
# ---------------------------------------------------------------------------
def rewrite_config_yaml(text: str, changes: Dict[str, Any]) -> Tuple[str, List[str]]:
    """d/config.yaml：缩进块 `default: v  # 注释`。直接复用 admin 的实现。"""
    from api import admin as _adm
    return _adm._rewrite_defaults(text, changes)


def rewrite_registry_yaml(text: str, changes: Dict[str, Any]) -> Tuple[str, List[str]]:
    """d/f/registry.yaml：行内流式 `name: {value: 0.20, range: [...], desc: "..."}`。

    changes 的 key 形如 `f.F_volume.vol_pct`，落盘时按 `vol_pct:` 找那一行。
    只换 `value:` 后面的第一个标量，range/desc 原样保留——注释尤其不能丢。
    """
    lines = text.splitlines()
    done: List[str] = []
    out: List[str] = []

    # 先建「短名 → 完整路径」映射：registry 里 param 名在全局唯一才安全。
    # 若不唯一，宁可拒绝也不猜（猜错就是改错参数）。
    short: Dict[str, List[str]] = {}
    for p in changes:
        if p.startswith("f.") and p.count(".") >= 2:
            short.setdefault(p.split(".")[-1], []).append(p)

    for raw in lines:
        m = raw.strip()
        matched = None
        if "{" in m and "value:" in m and ":" in m:
            name = m.split(":", 1)[0].strip()
            if name in short and len(short[name]) == 1:
                matched = short[name][0]
        if matched is not None:
            new = changes[matched]
            if isinstance(new, bool):
                val = "true" if new else "false"
            elif isinstance(new, float):
                val = repr(new)
            else:
                val = str(new)
            # 只替换 `value:` 之后到逗号/右花括号之前那一段
            head, sep, tail = raw.partition("value:")
            if sep:
                rest = tail
                cut = len(rest)
                depth = 0
                for i, ch in enumerate(rest):
                    if ch in "[{":
                        depth += 1
                    elif ch in "]}":
                        depth -= 1
                    elif ch == "," and depth == 0:
                        cut = i
                        break
                # 去掉原值前后的空格，保留逗号之后的一切
                after = rest[cut:]
                out.append(head + "value: " + val + after)
                done.append(matched)
                continue
        out.append(raw)
    return "\n".join(out) + "\n", done


def rewrite_e_config(text: str, changes: Dict[str, Any]) -> Tuple[str, List[str]]:
    """e/config.py：Python 源码常量 `SLIPPAGE_TICKS = 1  # 注释`。

    只改顶层全大写常量的赋值行，注释原样保留。等号后按原行的列宽补齐，
    否则 `SLIPPAGE_TICKS = 1        #` 改完变成 `= 2.0        #`，
    注释列会整体右移，逐行 diff 出现大量假改动。
    """
    import re
    done: List[str] = []
    out: List[str] = []
    mapping = {}
    for p in changes:
        if p.startswith("e.config."):
            mapping[p.split(".", 2)[-1]] = p
    pat = re.compile(r"^([A-Z][A-Z0-9_]*)(\s*=\s*)([^#\n]+?)(\s*)(#.*)?$")
    for raw in text.splitlines():
        m = pat.match(raw)
        if m and m.group(1) in mapping:
            path = mapping[m.group(1)]
            new = changes[path]
            if isinstance(new, bool):
                val = "True" if new else "False"
            elif isinstance(new, float):
                val = repr(new)
            else:
                val = str(new)
            # 注释起始列 = 等号结束 + 原值宽 + 原间距；新值宽不同就重算间距补齐
            name_and_eq = m.group(1) + m.group(2)
            old_val = m.group(3).rstrip()
            gap = m.group(4) or ""
            comment = m.group(5)
            if comment:
                target_col = len(name_and_eq) + len(old_val) + len(gap)
                pad = max(1, target_col - len(name_and_eq) - len(val))
                out.append(name_and_eq + val + " " * pad + comment)
            else:
                out.append(name_and_eq + val)
            done.append(path)
            continue
        out.append(raw)
    return "\n".join(out) + "\n", done


REWRITERS = {
    "d/config.yaml": (CFG_YAML, rewrite_config_yaml),
    "d/f/registry.yaml": (REG_YAML, rewrite_registry_yaml),
    "e/config.py": (E_CONST, rewrite_e_config),
}


# ---------------------------------------------------------------------------
# 落盘主流程
# ---------------------------------------------------------------------------
def write_params(changes: List[Dict[str, Any]], *, dry_run: bool = False) -> Dict[str, Any]:
    """按真源分组写盘。

    changes: [{path, to, from?, reason?, approval_id?, ui_key?}]
    返回：{ok, written, skipped, backups, errors, p0_pending}

    纪律与 config_bridge.save_d_config 一致，一个都不少：
      备份 → 改写 → 回读自校验 → 失败回滚；行尾风格（LF/CRLF）原样保持。
    """
    from api import config_bridge as cb

    by_file: Dict[str, List[Dict[str, Any]]] = {}
    for c in changes:
        f = src_of(c["path"])
        by_file.setdefault(f, []).append(c)

    result: Dict[str, Any] = {
        "ok": True, "dry_run": dry_run, "written": [], "skipped": [],
        "backups": [], "errors": [], "p0_pending": 0,
    }

    for fname, items in by_file.items():
        target, rewriter = REWRITERS[fname]
        if not target.exists():
            result["errors"].append({"file": fname, "message": "真源文件不存在"})
            result["ok"] = False
            continue

        raw = target.read_bytes()
        uses_crlf = b"\r\n" in raw
        text = raw.decode("utf-8").replace("\r\n", "\n")
        mapping = {i["path"]: i["to"] for i in items}

        new_text, done = rewriter(text, mapping)
        missed = [p for p in mapping if p not in done]
        if missed:
            result["errors"].append({
                "file": fname, "message": "改写器没找到这些参数：{0}".format(missed),
                "hint": "不猜、不硬写：宁可整批放弃也不写错位置",
            })
            result["ok"] = False
            continue

        if dry_run:
            result["written"].append({"file": fname, "count": len(done), "paths": done,
                                      "note": "dry_run，未落盘"})
            continue

        # 备份
        ts = datetime.now().strftime("%Y%m%d_%H%M%S")
        backup = target.with_name("{0}.bak-dsh-{1}".format(target.name, ts))
        try:
            shutil.copy2(str(target), str(backup))
            result["backups"].append(str(backup.relative_to(ROOT)))
        except Exception as exc:
            result["errors"].append({"file": fname, "message": "备份失败，已中止：{0}".format(exc)})
            result["ok"] = False
            continue

        try:
            if uses_crlf:
                new_text = new_text.replace("\n", "\r\n")
            target.write_bytes(new_text.encode("utf-8"))

            # 回读自校验：三项
            if fname == "d/config.yaml":
                re_cfg, re_err = cb.read_config_yaml()
                if re_err:
                    raise ValueError("回读失败：{0}".format(re_err))
                for p, want in mapping.items():
                    got = (re_cfg.get(p) or {}).get("value")
                    if got != want:
                        raise ValueError("{0} 写入后回读为 {1}，期望 {2}".format(p, got, want))
            elif fname == "d/f/registry.yaml":
                re_reg, re_err = cb.read_f_registry()
                if re_err:
                    raise ValueError("回读失败：{0}".format(re_err))
                for p, want in mapping.items():
                    got = (re_reg.get(p) or {}).get("value")
                    if got != want:
                        raise ValueError("{0} 写入后回读为 {1}，期望 {2}".format(p, got, want))
            else:  # e/config.py
                re_ec, re_err = cb.read_e_constants()
                if re_err:
                    raise ValueError("回读失败：{0}".format(re_err))
                for p, want in mapping.items():
                    got = (re_ec.get(p) or {}).get("value")
                    if got != want:
                        raise ValueError("{0} 写入后回读为 {1}，期望 {2}".format(p, got, want))

            result["written"].append({"file": fname, "count": len(done), "paths": done})
        except Exception as exc:
            try:
                shutil.copy2(str(backup), str(target))
            except Exception:
                pass
            result["errors"].append({
                "file": fname, "message": "{0}（已回滚到 {1}）".format(exc, backup.name),
            })
            result["ok"] = False

    if not dry_run and result["ok"]:
        hard = [c for c in changes
                if classify_view(c.get("from_view") or {}, c.get("path")) == TIER_HARD
                or c.get("tier") == TIER_HARD]
        result["p0_pending"] = log_p0_pending(hard)

    return result


def classify_view(view: Dict[str, Any], path: Optional[str] = None) -> str:
    """兼容别名——外部只关心档位，不关心实现。"""
    return classify(view, path)
