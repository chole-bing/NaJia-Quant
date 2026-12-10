# -*- coding: utf-8 -*-
"""
参数台真源桥（config bridge）
==============================
位置：quant/ui/api/config_bridge.py

解决的问题
----------
`/api/d/config` 原来读 `api/stubs.py::D_CONFIG`——一份**手抄副本**。
而参数真源其实分散在三个文件里：

    d/config.yaml        50 项   传导链 / 事件衰减 / 健康度 / 突变检测 / 池 / 产物路径
    d/f/registry.yaml    18 组   F 因子阈值（vol_pct / breadth_ratio / limit_up_cnt …）+ enabled
    e/config.py          3 项    执行成本常量（COMMISSION_RATE / SLIPPAGE_TICKS / MIN_COMMISSION）

手抄副本的后果不是「不好看」，是**会漂移**：实测 `commission_rate` 台面写 0.00025，
`e/config.py` 真源是 0.0003 —— 差 20%，而人看着台面调参，调的是个不存在的数。

本模块只做两件事：
    1. 读：把三处真值聚合到 UI 的 22 项元数据上，并输出漂移台账
    2. 写：只写 `d/config.yaml` 的可编辑项（备份→改写→自校验→失败回滚）

纪律（与 provenance.py / admin.py 同一套）
    1. **value 一律取真源**，不信 UI 副本。真源缺失就标 `src_state="missing"`，不拿旧值冒充。
    2. **不擅自升级锁定**。真源 `locked: true` 才强制 `tier="fixed"`；
       真源只是 `suggest` 的，不会因为 UI 写了 fixed 就更严。
    3. **写不动就说写不动**。F 因子阈值在 registry.yaml、成本在代码常量里，
       参数台不越权直写，返回 rejected 并说明该走哪条路。
    4. 只依赖标准库。8877 跑在系统 Python 上（无 yaml / pandas）。
"""
from __future__ import annotations

import re
import shutil
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

try:
    from api import admin as _adm
except ImportError:                                  # 直接跑脚本时（sys.path 含 ui/）
    import admin as _adm                             # type: ignore

# 2026-12-03：内部编号 的 11 条可调参数（含 6 条 F 因子阈值，真源在 registry.yaml）
# 之前只做了模块没接线——`tunable_params.py` 全项目 0 处引用，等于死代码，
# 台上看得见改了却一律 rejected。这里显式接进保存路径。
try:
    from api import tunable_params as _tp
except ImportError:
    try:
        import tunable_params as _tp                 # type: ignore
    except ImportError:                              # pragma: no cover
        _tp = None                                   # type: ignore

QUANT = Path(__file__).resolve().parents[2]
CST = timezone(timedelta(hours=8))

# 内部编号 02/B（2026-11-29 裁定）：与钱最相关项 = 只读 locked，前端不可改。
# 这是对上面「不擅自升级锁定」约定的人工裁定例外：只覆盖这一组由裁定指定的键，
# 且只把可写项收紧为只读，绝不解锁任何真源已锁项（fixed 保持原样）。
# 覆盖：本金/现金预算/仓位/手数/发单门槛 + 佣金/滑点/最低佣金。
MONEY_LOCKED_KEYS = frozenset({
    "chain__total_asset", "chain__cash_budget", "chain__max_total_pos",
    "chain__max_industry_pos", "chain__top_n", "lot", "min_order_amount",
    "commission_rate", "slippage_ticks",
    "cost__COMMISSION_RATE", "cost__SLIPPAGE_TICKS", "cost__MIN_COMMISSION",
    "cost__INIT_CAPITAL", "cost__MIN_COMMISSION",
})
MONEY_LOCK_REASON = "内部编号 02/B：金额/资金/仓位/成本项——只读展示，前端不可改；需改走契约+会签"

CONFIG_YAML = QUANT / "d" / "config.yaml"
F_REGISTRY = QUANT / "d" / "f" / "registry.yaml"
E_CONFIG = QUANT / "e" / "config.py"

# UI 键名 → 真源路径。只收「同一样东西换了名字」的情形，不做语义猜测。
ALIAS: Dict[str, str] = {
    "decay_daily": "events.daily_base",
    "recurrence": "events.recur_base",
    "block_buy_blacklist": "watchlist.blacklist_block_buy",
}

# e/config.py 里对参数台有意义的常量（只收这三个，其余不是「参数」）
E_CONSTANTS = ("COMMISSION_RATE", "SLIPPAGE_TICKS", "MIN_COMMISSION")

# 只在 UI 层存在的「流程约束」，不是可调参数。台面保留它是因为交互上必须显示，
# 但它没有真源文件承载——台账里要说清楚，不能记成「漂移」。
UI_ONLY_FLOW = {"force_liquidate_requires_confirm"}

# yaml section → 中文标题（与 admin.adapt_params 同一套叫法）
SECTION_TITLE = {
    "chain": "一、传导链（第 5–9 步）", "dry": "二、dry 期", "levels": "三、层级权重",
    "events": "四、事件衰减", "signal": "五、S₀ 与池", "watchlist": "六、观察名单",
    "health": "七、健康度", "f_factors": "八、F 因子落盘", "anomaly": "九、突变检测",
    "data": "十、数据源", "io": "十一、产物路径",
    "cost": "十二、执行成本（硬锁·只读）",
}

TIER_OF_KIND = {"formula_constant": "locked", "threshold": "tunable", "structural": "struct"}


def _guess_fmt(key: str, value: Any, rng: Any) -> str:
    """推断显示格式。只有落在这几个已知 fmt 上才返回，其余返回空串让前端走原值——
    推断格式只影响「怎么显示」，绝不参与任何计算。"""
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        return ""
    if "asset" in key or key.endswith("_amount") or key in ("total_asset", "min_order_amount", "min_commission"):
        return "money"
    hi = rng[1] if isinstance(rng, list) and len(rng) == 2 and isinstance(rng[1], (int, float)) else None
    if float(value).is_integer() and (hi is None or hi >= 5):
        return "int"
    return "num2"



def _now_iso() -> str:
    return datetime.now(CST).isoformat(timespec="seconds")


def _num(v: Any) -> Optional[float]:
    try:
        return float(v)
    except (TypeError, ValueError):
        return None


# ---------------------------------------------------------------------------
# 源 1：d/config.yaml
# ---------------------------------------------------------------------------
def read_config_yaml() -> Tuple[Dict[str, Dict[str, Any]], Optional[str]]:
    """→ ({path: view}, 错误)。view 来自 admin._param_view，已含 editable/locked/tier。"""
    params, _warns, err = _adm._load_params()
    if err:
        return {}, err
    return {v["path"]: v for v in (_adm._param_view(p) for p in params)}, None


# ---------------------------------------------------------------------------
# 源 2：d/f/registry.yaml（行内 flow 写法，用受限正则读，不引 yaml 依赖）
# ---------------------------------------------------------------------------
_FACTOR_ID = re.compile(r"^\s{2}-\s+id:\s*(\S+)\s*$")
_ENABLED = re.compile(r"^\s{4}enabled:\s*(true|false)\s*$")
_FLOW_PARAM = re.compile(
    r"^\s{6}([A-Za-z_][A-Za-z0-9_]*):\s*\{\s*value:\s*([^,]+),\s*range:\s*\[\s*([^,]+),\s*([^\]]+)\]"
    r"(?:,\s*desc:\s*\"([^\"]*)\")?")


def read_f_registry() -> Tuple[Dict[str, Dict[str, Any]], Optional[str]]:
    """→ ({'f.F_volume.vol_pct': {...}}, 错误)。"""
    try:
        if not F_REGISTRY.is_file():
            return {}, "d/f/registry.yaml 不存在"
        text = F_REGISTRY.read_text(encoding="utf-8", errors="ignore")
    except Exception as exc:
        return {}, "{0}: {1}".format(type(exc).__name__, exc)

    out: Dict[str, Dict[str, Any]] = {}
    cur: Optional[str] = None
    enabled_seen: Dict[str, bool] = {}
    for raw in text.splitlines():
        m = _FACTOR_ID.match(raw)
        if m:
            cur = m.group(1)
            continue
        m = _ENABLED.match(raw)
        if m and cur:
            enabled_seen[cur] = (m.group(1) == "true")
            continue
        m = _FLOW_PARAM.match(raw)
        if m and cur:
            name, val, lo, hi, desc = m.groups()
            out["f.{0}.{1}".format(cur, name)] = {
                "key": name, "value": _adm._scalar(val.strip()) if hasattr(_adm, "_scalar") else val.strip(),
                "range": [_num(lo), _num(hi)], "desc": desc or "", "factor": cur,
            }
    # F 因子启用开关也当参数暴露（原台面用字符串 "F_volume,F_breadth,F_limit"）
    on = sorted(k for k, v in enabled_seen.items() if v)
    if enabled_seen:
        out["f.__enabled__"] = {
            "key": "f_enabled", "value": ",".join(on) if on else "",
            "range": sorted(enabled_seen), "desc": "已启用的 F 因子（其余默认关，关闭的写 NULL 不写 0）",
            "factor": None,
        }
    return out, None


# ---------------------------------------------------------------------------
# 源 3：e/config.py 常量
# ---------------------------------------------------------------------------
_CONST_LINE = re.compile(r"^([A-Z][A-Z0-9_]*)\s*=\s*([-\d.eE+]+)\s*(?:#\s*(.*))?$")


def read_e_constants() -> Tuple[Dict[str, Dict[str, Any]], Optional[str]]:
    try:
        if not E_CONFIG.is_file():
            return {}, "e/config.py 不存在"
        text = E_CONFIG.read_text(encoding="utf-8", errors="ignore")
    except Exception as exc:
        return {}, "{0}: {1}".format(type(exc).__name__, exc)
    out: Dict[str, Dict[str, Any]] = {}
    for raw in text.splitlines():
        m = _CONST_LINE.match(raw.strip())
        if not m or m.group(1) not in E_CONSTANTS:
            continue
        out["e.config." + m.group(1)] = {
            "key": m.group(1), "value": _num(m.group(2)),
            "range": None, "desc": (m.group(3) or "").strip(), "factor": None,
        }
    return out, None


# ---------------------------------------------------------------------------
# UI 元数据 → 真源路径
# ---------------------------------------------------------------------------
def _ui_to_src(ui_key: str, sources: Dict[str, Dict[str, Any]]) -> str:
    """把一个 UI 参数键解析到真源路径。找不到就返回空串（不猜）。"""
    if ui_key == "f_enabled":                        # 台面把 18 个开关压成一行 CSV
        return "f.__enabled__" if "f.__enabled__" in sources else ""
    if "__" in ui_key:                               # 新增组用 section__key 保证 key 唯一
        head, _, tail = ui_key.partition("__")
        cand = "{0}.{1}".format(head, tail)
        if cand in sources:
            return cand
        cand = "f.{0}".format(tail) if head in ("f",) else cand
        if cand in sources:
            return cand
        # registry 的 key 本身不带 section（L1_pct 属于 F_liquid），前缀无法还原路径。
        # 只能按尾名匹配，**且必须唯一**；命中多个人为歧义 → 返回空串（不猜）。
        hits = [p for p in sources
                if p.rsplit(".", 1)[-1] == tail
                and (head != "f" or p.startswith("f."))]
        if len(hits) == 1:
            return hits[0]
    if ui_key in ALIAS:
        return ALIAS[ui_key]
    lower = ui_key.lower()
    for path in sources:
        tail = path.rsplit(".", 1)[-1]
        if tail == ui_key or tail.lower() == lower:
            return path
    return ""


def _src_file(path: str) -> str:
    if not path:
        return ""
    if path.startswith("f."):
        return "d/f/registry.yaml"
    if path.startswith("e.config."):
        return "e/config.py"
    return "d/config.yaml"


def _src_label(path: str) -> str:
    f = _src_file(path)
    return "缺真源" if not f else "{0} · {1}".format(f, path)


# ---------------------------------------------------------------------------
# 读：聚合三个源，覆盖 UI 22 项
# ---------------------------------------------------------------------------
def adapt_d_config(params: Optional[Dict[str, Any]] = None) -> Dict[str, Any]:
    """返回与 stubs.D_CONFIG 同构的结构，但 value/tier/range 全部来自真源。

    额外字段（前端可忽略，台账消费）：
        drift      漂移台账 {mismatch, ui_only, src_only}
        sources    三个源的读取状态与项数
        _src       每个参数的真源路径
    """
    from api import stubs                              # 延迟导入，避免循环

    cfg, cfg_err = read_config_yaml()
    reg, reg_err = read_f_registry()
    econst, e_err = read_e_constants()
    sources: Dict[str, Dict[str, Any]] = {}
    sources.update(cfg)
    sources.update(reg)
    sources.update(econst)

    base = stubs.D_CONFIG
    groups: List[Dict[str, Any]] = []
    mismatch: List[Dict[str, Any]] = []
    ui_only: List[Dict[str, Any]] = []
    covered: set = set()

    for g in base["groups"]:
        ng = {"key": g["key"], "title": g.get("title", ""),
              "desc": g.get("desc", ""), "params": []}
        for p in g["params"]:
            p = dict(p)
            path = _ui_to_src(p["key"], sources)
            src = sources.get(path) if path else None
            p["_src"] = path
            p["src_file"] = _src_file(path)
            p["src_state"] = "ok" if src else "missing"

            if src is None:
                # 真源里没有这一项：保留 UI 值（不删行），但标记，并进台账
                p["drift"] = True
                why = ("UI 交互约束，不是可调参数（params.html::IRREVERSIBLE 声明，无真源文件承载）"
                       if p["key"] in UI_ONLY_FLOW
                       else "真源中无同名参数（既非 config.yaml，也不在 F 注册表 / e 常量里）")
                ui_only.append({"group": g["key"], "key": p["key"],
                                "ui_value": p.get("value"), "reason": why})
                ng["params"].append(p)
                continue

            covered.add(path)
            old = p.get("value")
            new = src.get("value")
            same = (old == new) or (
                isinstance(old, (int, float)) and isinstance(new, (int, float))
                and not isinstance(old, bool) and not isinstance(new, bool)
                and abs(float(old) - float(new)) < 1e-12)
            if not same and isinstance(old, str) and isinstance(new, str) and "," in new:
                # f_enabled 这类 CSV 清单：比集合不比顺序，否则「同一批因子换个排序」会被误报成漂移
                same = (set(x.strip() for x in old.split(",") if x.strip())
                        == set(x.strip() for x in new.split(",") if x.strip()))

            p["value"] = new
            p["desc_src"] = src.get("desc") or ""
            rng = src.get("range")
            if isinstance(rng, list) and len(rng) == 2 and isinstance(rng[0], (int, float)):
                p["min"], p["max"] = rng[0], rng[1]
                if p["max"] > p["min"]:
                    steps = 100.0
                    p["step"] = round((p["max"] - p["min"]) / steps, 6) or p.get("step", 0.01)
            # 真源锁定 → 强制 fixed（台面原来写成 suggest 的，按真源收紧）
            if src.get("locked") or src.get("tier") in ("locked", "formula"):
                p["tier"] = "fixed"
                p["irrev"] = src.get("tier") == "formula"
                p["lock_reason"] = ("公式常数，改了历史结果不可比" if src.get("tier") == "formula"
                                    else "锁定值，改需重走 P0")
            # 内部编号 02/B：裁定指定的钱相关项只读；原本 fixed 的保持 fixed（不解锁）
            if str(p.get("key")) in MONEY_LOCKED_KEYS:
                p["tier"] = "locked"
                p["irrev"] = True
                p["lock_reason"] = MONEY_LOCK_REASON
            p["editable"] = bool(src.get("editable")) and p.get("tier") != "locked"
            p["drift"] = not same
            if not same:
                mismatch.append({"group": g["key"], "key": p["key"], "src": path,
                                 "ui_value": old, "src_value": new,
                                 "note": "台面手抄副本与真源不一致，已按真源显示"})
            ng["params"].append(p)
        groups.append(ng)

    src_only = [{"src": path, "value": v.get("value"), "desc": (v.get("desc") or "")[:60]}
                for path, v in sorted(sources.items()) if path not in covered]

    # ---- 原 4 组未覆盖的真源参数：按 section 追加成组 ----
    # 为什么不在原 4 组里硬塞：那 4 组是人工整理的「常用视图」，混进去会把
    # 22 项的可读性打散；但只显示 22/50 又让人以为参数就这么点——所以单独成组，
    # 标题直接给 section 名，值/范围/描述全部来自真源。
    extra: Dict[str, Dict[str, Any]] = {}
    for path, v in sorted(sources.items()):
        if path in covered:
            continue
        if path.startswith("f."):
            gkey, gtitle = "src_f", "F 因子注册表（d/f/registry.yaml）"
        elif path.startswith("e.config."):
            gkey, gtitle = "src_cost", "执行成本常量（e/config.py）"
        else:
            sec = path.split(".", 1)[0]
            gkey, gtitle = "src_" + sec, SECTION_TITLE.get(sec, sec)
        g = extra.setdefault(gkey, {
            "key": gkey, "title": gtitle,
            "desc": "台面原先未覆盖的真源参数（值 / 范围 / 描述全部取自真源）",
            "params": [], "_source": _src_file(path),
        })
        rng = v.get("range")
        kind = str(v.get("kind") or "")
        tier = str(v.get("tier") or TIER_OF_KIND.get(kind, "struct"))
        # key 必须全局唯一：signal.source 与 watchlist.source 同名，
        # 前端 defs/original/dirty 都按 key 索引，不加前缀会互相覆盖。
        ukey = "{0}__{1}".format(gkey.replace("src_", ""), v.get("key"))
        p = {
            "key": ukey, "_src": path, "src_file": _src_file(path),
            "src_state": "ok", "label": "{0}.{1}".format(path.split(".", 1)[0], v.get("key")),
            "value": v.get("value"),
            "fmt": _guess_fmt(str(v.get("key") or ""), v.get("value"), rng),
            "tier": "fixed" if tier in ("locked", "formula") else "suggest",
            "irrev": tier == "formula",
            "editable": bool(v.get("editable")),
            # 内部编号 02/B：extra 组里也有钱相关项（如 cost__SLIPPAGE_TICKS），同样只读
            **({"tier": "locked", "irrev": True, "editable": False,
                "lock_reason": MONEY_LOCK_REASON}
               if ukey in MONEY_LOCKED_KEYS else {}),
            "help": (v.get("desc") or "")[:260],
            "desc_src": v.get("desc") or "",
            "drift": False,
        }
        if isinstance(rng, list) and len(rng) == 2 and isinstance(rng[0], (int, float)):
            p["min"], p["max"] = rng[0], rng[1]
            if p["max"] > p["min"]:
                p["step"] = round((p["max"] - p["min"]) / 100.0, 6) or 0.01
        # 内部编号：显式清单内的 registry 可调参数（TUNABLE_REG，内部编号 扩到 14 条）必须可编辑。
        # 原来这里 `editable=bool(v.get("editable"))`，而 registry.yaml 的节点没有
        # editable 字段 → 一律 False。后果是「后端能写、页面点不动」：
        # tunable_params.apply_tunable 对这 6 条 F 因子阈值是完整支持的
        # （行级改写 + 备份 + 越界拒绝，见 scripts/selftest_tunable_e2e.py 11/11 PASS），
        # 保存路径 config_bridge 也已有白名单分支把请求转给 apply_tunable，
        # 唯独展示层把它标成只读——人看不到入口，等于没有。这是元规则 47 的原型案例。
        if _tp is not None and any(path == q for q, _s, _r in _tp.TUNABLE_REG):
            p["editable"] = True
            if p.get("tier") == "locked":
                p["tier"] = "suggest"
                p.pop("lock_reason", None)
                p["irrev"] = False
        g["params"].append(p)
    groups.extend(extra.values())

    # t_low / f_dry_run 也从真源取，别让页头显示副本
    def _pick(path: str, fallback: Any) -> Any:
        v = sources.get(path)
        return v.get("value") if v else fallback

    return {
        "t_low": _pick("chain.t_low", base.get("t_low")),
        "thresholds": {"t_low": _pick("chain.t_low", (base.get("thresholds") or {}).get("t_low"))},
        "f_dry_run": bool(_pick("dry.f_dry_run", base.get("f_dry_run"))),
        "updated_at": _now_iso(),
        "groups": groups,
        "saved": False,
        "trial_id": None,
        "drift": {
            "mismatch": mismatch,
            "ui_only": ui_only,
            "src_only_count": len(src_only),
            # 这里原来是 src_only[:40] —— 静默截断。实测 src_only_count=49 而列表只给 40，
            # 于是页面上「未上台面 40 项」这个数**本身是假的**（少报 9 项），
            # 而消费方（参数台横幅、体检脚本）都拿这个列表当分母，谁也没读 src_only_count。
            # 缺口数是被老板用来决定「开不开放」的，不许截断。
            "src_only": src_only,
            "mismatch_count": len(mismatch),
            "ui_only_count": len(ui_only),
        },
        "sources": [
            {"file": "d/config.yaml", "params": len(cfg), "error": cfg_err},
            {"file": "d/f/registry.yaml", "params": len(reg), "error": reg_err},
            {"file": "e/config.py", "params": len(econst), "error": e_err},
        ],
        "_adapter": "config_bridge: d/config.yaml + d/f/registry.yaml + e/config.py",
    }


# ---------------------------------------------------------------------------
# 写：只写 d/config.yaml 的可编辑项
# ---------------------------------------------------------------------------
def save_d_config(_params: Optional[Dict[str, Any]] = None,
                  payload: Optional[Dict[str, Any]] = None) -> Dict[str, Any]:
    """把平铺 payload {ui_key: value} 真写回 d/config.yaml。

    只处理真源为 d/config.yaml 且 editable 的项。其余一律 rejected 并说明原因——
    台面能改的范围 = 真源允许改的范围，不是"看起来能点"的范围。
    """
    payload = payload or {}
    cfg, cfg_err = read_config_yaml()
    reg, _ = read_f_registry()
    econst, _ = read_e_constants()
    sources: Dict[str, Dict[str, Any]] = {}
    sources.update(cfg)
    sources.update(reg)
    sources.update(econst)
    if cfg_err:
        return {"ok": False, "error_code": "CONFIG_READ_FAIL", "saved": False,
                "errors": [{"field": "-", "message": "参数真源读取失败：{0}".format(cfg_err)}],
                "message": "参数未保存：真源读不出来", "rejected": [], "changes": []}

    changes: List[Dict[str, Any]] = []
    rejected: List[Dict[str, Any]] = []
    errors: List[Dict[str, Any]] = []
    tunable_req: Dict[str, Any] = {}

    for ui_key, raw in payload.items():
        path = _ui_to_src(str(ui_key), sources)
        src = sources.get(path) if path else None
        if src is None:
            rejected.append({"field": ui_key, "reason": "真源中找不到该参数，拒绝写入（不写不存在的键）"})
            continue
        src_file = _src_file(path)
        if src_file != "d/config.yaml":
            # 显式清单内的 registry 参数（内部编号 的 11 条）允许写：走 tunable_params
            # 的行级改写 + 备份，越界/定位不到一律拒绝，不猜位置。
            if (_tp is not None and src_file == "d/f/registry.yaml"
                    and any(path == p for p, _s, _r in _tp.TUNABLE_REG)):
                tunable_req[path] = raw
                continue
            rejected.append({"field": ui_key, "src": path,
                             "reason": "该参数真源在 {0}，参数台不越权直写；请在对应模块改（{1}）".format(
                                 src_file, "F 因子阈值走 d/f/registry.yaml，成本常量改代码需重跑自检")})
            continue
        if not src.get("editable"):
            rejected.append({"field": ui_key, "src": path,
                             "reason": "锁定 / 公式常数（{0}），需重走 P0".format(src.get("tier_label") or src.get("tier"))})
            continue

        # 类型与区间校验（真源 range 是真约束）
        old = src.get("value")
        rng = src.get("range")
        try:
            if isinstance(old, bool):
                if not isinstance(raw, bool):
                    val = str(raw).strip().lower() in ("1", "true", "on", "开", "yes")
                else:
                    val = raw
            elif isinstance(old, (int, float)):
                val = float(raw)
                if isinstance(rng, list) and len(rng) == 2 and all(isinstance(x, (int, float)) for x in rng):
                    if not (float(rng[0]) <= val <= float(rng[1])):
                        rejected.append({"field": ui_key, "src": path,
                                         "reason": "越界：{0} 不在 [{1}, {2}]".format(val, rng[0], rng[1])})
                        continue
            else:
                val = raw
                if isinstance(rng, list) and val not in rng:
                    rejected.append({"field": ui_key, "src": path,
                                     "reason": "允许集合外：{0} ∉ {1}".format(val, rng)})
                    continue
        except (TypeError, ValueError):
            errors.append({"field": ui_key, "message": "必须是数字"})
            continue

        if old == val:
            continue
        changes.append({"path": path, "field": ui_key, "from": old, "to": val})

    reg_result: Dict[str, Any] = {}
    if tunable_req:
        # 先写 registry（有独立备份与回读）；失败就不再动 config.yaml，避免半保存。
        reg_result = _tp.apply_tunable(tunable_req, verified=True)
        for r in reg_result.get("rejected") or []:
            rejected.append({"field": r.get("field"), "src": r.get("field"),
                             "reason": r.get("reason")})
        if not reg_result.get("saved") and not reg_result.get("rejected"):
            pass  # 无变更（提交值与真源一致），不算失败

    result: Dict[str, Any] = {
        "ok": True, "saved": False, "errors": errors, "rejected": rejected,
        "changes": [{"field": c["field"], "path": c["path"], "from": c["from"], "to": c["to"]}
                    for c in changes],
        "trial_id": None, "applied_at": _now_iso(), "backup": None, "validated": None,
    }
    if tunable_req:
        # registry 侧的改动单独列出，别混进「d/config.yaml 改了 N 项」这句话里。
        result["changes"] += [{"field": c["field"], "path": c["field"], "from": c["from"],
                               "to": c["to"], "source": c.get("source")}
                              for c in (reg_result.get("changes") or [])
                              if reg_result.get("saved")]
        result["registry"] = {k: reg_result.get(k) for k in
                              ("ok", "saved", "message", "error_code", "backups")}
        if reg_result.get("error_code") == "PATCH_FAIL":
            result.update({"ok": False, "error_code": "REGISTRY_PATCH_FAIL",
                           "message": reg_result.get("message")})
            return result

    if errors:
        result.update({"ok": False, "error_code": "CONFIG_INVALID",
                       "message": "参数未保存：{0} 项类型不合法".format(len(errors))})
        return result
    if not changes:
        result["saved"] = bool(reg_result.get("saved"))
        result["message"] = ("没有可写入的变更" +
                             ("（{0} 项被拒绝，原因见 rejected）".format(len(rejected)) if rejected
                              else "（提交值与真源一致）"))
        if result["saved"]:
            result["message"] = "已写入 d/f/registry.yaml {0} 项".format(len(reg_result.get("changes") or []))
        return result

    # ---- 落盘：备份 → 改写 → 自校验 → 失败回滚（与 admin.apply_preset 同一套纪律）----
    ts = datetime.now(CST).strftime("%Y%m%d_%H%M%S")
    backup = CONFIG_YAML.with_name("config.yaml.bak-params-{0}".format(ts))
    try:
        shutil.copy2(str(CONFIG_YAML), str(backup))
    except Exception as exc:
        result.update({"ok": False, "error_code": "BACKUP_FAIL",
                       "message": "备份失败，已中止：{0}".format(exc)})
        return result

    try:
        # 行尾必须原样保持。d/config.yaml 是 LF，而 Path.write_text 在 Windows 上
        # 默认把 \n 转成 \r\n —— 一次保存就会把整个 350 行文件全变成 CRLF，
        # git diff 里 350 行全红，真正的改动淹没在里面。所以读写都走 bytes。
        raw = CONFIG_YAML.read_bytes()
        uses_crlf = b"\r\n" in raw
        text = raw.decode("utf-8").replace("\r\n", "\n")
        new_text, done = _adm._rewrite_defaults(text, {c["path"]: c["to"] for c in changes})
        if len(done) != len(changes):
            raise ValueError("只改到 {0}/{1} 项".format(len(done), len(changes)))
        if uses_crlf:
            new_text = new_text.replace("\n", "\r\n")
        CONFIG_YAML.write_bytes(new_text.encode("utf-8"))

        re_cfg, re_err = read_config_yaml()
        if re_err:
            raise ValueError("回读失败：{0}".format(re_err))
        # 三态校验（与 d/gate/__init__.py::load_config 同判据）
        for path, view in re_cfg.items():
            if view.get("locked") and view.get("locked_value") is not None \
                    and view.get("value") != view.get("locked_value"):
                raise ValueError("锁定参数被改动：{0}".format(path))
        seq = [re_cfg.get("levels." + k, {}).get("value") for k in ("W_L0", "W_L1", "W_L2", "W_L3")]
        if all(isinstance(x, (int, float)) for x in seq):
            for i in range(3):
                if seq[i] < seq[i + 1]:
                    raise ValueError("层级权重倒挂（W_L{0} < W_L{1}）".format(i, i + 1))
        result["validated"] = True
    except Exception as exc:
        try:
            shutil.copy2(str(backup), str(CONFIG_YAML))
        except Exception:
            pass
        result.update({"ok": False, "error_code": "WRITE_FAIL",
                       "message": "{0}（已自动回滚到 {1}）".format(exc, backup.name)})
        return result

    result.update({
        "saved": True, "backup": backup.name, "trial_id": "CFG-" + ts,
        "message": "已写入 d/config.yaml {0} 项（备份 {1}）".format(len(changes), backup.name)
                   + ("；另写 d/f/registry.yaml {0} 项".format(len(reg_result.get("changes") or []))
                      if reg_result.get("saved") else ""),
        "impacts": [
            {"step": 3, "text": "t_low / W_Lx 变化会改变 S_final 与 E_score 的合成结果"},
            {"step": 5, "text": "事件衰减参数改变会让 WatchList 与事件折减重算"},
            {"step": 8, "text": "max_symbol_pos 变化会改变 qty 与 amount"},
        ],
    })
    return result


def adapt_d_config_save(_params: Optional[Dict[str, Any]] = None,
                        payload: Optional[Dict[str, Any]] = None) -> Dict[str, Any]:
    return save_d_config(_params, payload)


# ---------------------------------------------------------------------------
# e/interventions：干预队列真数（e/out/interventions.json）
# ---------------------------------------------------------------------------
E_OUT = QUANT / "e" / "out"


def adapt_e_interventions(_params: Optional[Dict[str, Any]] = None) -> Optional[Dict[str, Any]]:
    """读 e/out/interventions.json → E 屏干预队列。

    真实产物只有 pending / suppressed / counts / lock，**没有**冷却与配额的逐条判定
    （COOLDOWN_HOURS=4 是策略参数，产物没落每条已冷却多久）。所以：
        · 冷却：用 created_at 算已过小时数（真实可算），need 取 e/config.py 的
          COOLDOWN_HOURS（真实常量，是小时，不是天）
        · 配额：产物无字段 → 显式 None，不编造 used/limit
        · checks：产物无三闸门明细 → 只回填能从产物验证的那一条（来源通道可驱动）
    缺的那几条宁可在页面显示「—」，也不给一个看起来像真的数。
    """
    import json
    from datetime import datetime as _dt

    path = E_OUT / "interventions.json"
    if not path.is_file():
        return None
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except Exception:
        return None

    cool_hours = 4.0
    try:
        m = re.search(r"^COOLDOWN_HOURS\s*=\s*([\d.]+)", E_CONFIG.read_text(encoding="utf-8"), re.M)
        if m:
            cool_hours = float(m.group(1))
    except Exception:
        pass

    now = datetime.now(CST)

    def _age_hours(iso: Any) -> Optional[float]:
        if not iso:
            return None
        try:
            t = _dt.fromisoformat(str(iso).replace("Z", "+00:00"))
            if t.tzinfo is None:
                t = t.replace(tzinfo=CST)
            return round((now - t).total_seconds() / 3600.0, 1)
        except Exception:
            return None

    queue: List[Dict[str, Any]] = []
    for it in (data.get("pending") or []):
        it = dict(it) if isinstance(it, dict) else {}
        elapsed = _age_hours(it.get("created_at"))
        p = it.get("params") or {}
        queue.append({
            "id": it.get("id"),
            "strategy_id": it.get("strategy_id"),
            "source_channel": it.get("source_channel"),
            "action": it.get("action"),
            "status": it.get("state") or "pending",
            "reason": it.get("reason"),
            "trigger": it.get("trigger"),
            "created_at": it.get("created_at"),
            "expire_at": it.get("expire_at"),
            "params": p,
            # 冷却：已过小时数真实可算；阈值来自 e/config.py COOLDOWN_HOURS
            "cooling": {"elapsed": elapsed, "need": cool_hours,
                        "ok": (elapsed is None or elapsed >= cool_hours),
                        "unit": "hour",
                        "note": "阈值 e/config.py::COOLDOWN_HOURS={0}h".format(cool_hours)},
            # 配额：产物无该字段，显式 None
            "quota": {"used": None, "limit": None, "ok": None,
                      "note": "interventions.json 未落盘配额字段"},
            # 闸门：只回填能从产物验证的一条
            "checks": [
                {"key": "channel", "label": "来源可驱动干预",
                 "ok": bool(it.get("source_channel")), "note": "source_channel 非空即通过"},
                {"key": "cooling", "label": "冷却期已满",
                 "ok": (elapsed is None or elapsed >= cool_hours), "note": "按 created_at 实时计算"},
                {"key": "quota", "label": "配额未超限", "ok": None,
                 "note": "产物无配额记录，无法判定"},
            ],
        })

    suppressed = []
    for s in (data.get("suppressed") or []):
        s = dict(s) if isinstance(s, dict) else {}
        suppressed.append({"strategy_id": s.get("strategy_id"), "reason": s.get("reason")})

    counts = data.get("counts") or {}
    return {
        "queue": queue,
        "suppressed": suppressed,
        "counts": counts,
        "locked": bool((data.get("lock") or {}).get("locked")),
        "as_of": data.get("date"),
        "account": data.get("account"),
        "generated_at": data.get("generated_at"),
        "note": ("队列来自 e/out/interventions.json（generated_at={0}）。"
                 "冷却阈值取 e/config.py::COOLDOWN_HOURS；配额与三闸门明细产物未落盘，"
                 "对应位置显式留空，不填样例数。").format(data.get("generated_at")),
        "_adapter": "e/out/interventions.json",
    }
