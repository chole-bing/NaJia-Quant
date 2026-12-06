# -*- coding: utf-8 -*-
"""P-D 风控网关 · gate 包（九步传导链的统一入口）。

对外三件事：
  1. `load_config()`  —— 读 d/config.yaml，**结构 + 倒挂 + 与事件层一致性**三重校验；
                         任何一条不过就 raise ConfigError，调用方不得吞掉（拒绝启动）。
  2. `run_case(inp)`  —— 金标准 F2–F5 的对拍入口（P-D §二·B）。入参 = 金标准 input 原样。
  3. `run_day(as_of)` —— 端到端：真实数据 → scores / orders / alerts 三件套。

九步链（P-D §七，每一步都落字段）：
  1 S₀        上游信号置信分
  2 E_score   事件层
  3 WatchList 观察名单
  4 F_total   min(所有启用的 F_i)，dry 期强制 1.0 且保留 f_raw
  5 S_final   = S₀ × E_score × WatchList_coeff × F_total      ← **不含 H**
  6 w_target  = S_final ≥ t_low ? S_final : 0                  ← t_low 只在此判一次
  6b w_target *= H_strategy × H_regime                         ← 折减后不再判 t_low
  7 w_capped  = min(w_target, 0.20, 行业上限, 账户剩余)         ← 后面只用 w_capped
  8 qty       = floor(w_capped × 总资产 / price / 100) × 100
  9 门槛      = qty × price ≥ min_order_amount ? 发单 : 记 suppressed
"""
from __future__ import annotations

import datetime as dt
import json
import math
from pathlib import Path
from typing import Any

import pandas as pd
import yaml

from .limits import (cap_weight, cap_weight_proportional, check_intent, fee_for,
                     industry_of, load_limits, suppressed)
from .exposure import effective_limits, load_throttle
from .orders import order_layer
from . import plan_snapshot as psnap
from .active_rebalance import RebalancePlanError, plan_sell_down
from .broker import BrokerError, channel_snapshot, load_broker
from .score import (MAX_SYMBOL_POS, T_LOW, resume_from_s_final, score_chain)
from ..sources import s_tdx

ROOT = Path(__file__).resolve().parents[2]        # quant/
D_DIR = ROOT / "d"
CONFIG_PATH = D_DIR / "config.yaml"
OUT_DIR = D_DIR / "out"
DATA_DIR = ROOT / "data"
LEVELS = ("L0", "L1", "L2", "L3")

# 当日补行的落盘目录（**不写回 data/etf_daily*.parquet**：那 5 个文件 sha256 已冻结，
# 一改 manifest 全废，W1/W2 的回测结果全部不可复现）。
EXT_DIR = D_DIR / "data" / "daily_ext"

# ETF 日线数据源。
#
# 2026-11-18 起默认读 full_archive，不再默认读 etf_daily：
#   对拍验证（重叠 712,503 行 = 正式集 100%）close / amount / adj_factor
#   三字段逐值**完全相等（max_abs = 0）**，证明正式集是 archive 的严格前缀子集。
#
# 为什么必须收敛成一个读口：
#   原来默认读正式集（停在 2023-12-29），as_of 超界时在 trading_dates() 里静默切 archive。
#   结果是「查 2023 年读一台秤、查 2026 年读另一台秤」——同一策略在不同日期用了不同数据基座，
#   而这种切换在输出里看不出来。
#
# 正式集没有删：降级为「历史切片校验基准」，不再参与评分，只用于对拍自检。
# _DAILY_FILE 仍可被 config.data.etf_daily_path 覆盖（测试/复现旧结果用）。
_DAILY_FILE: Path | None = None


def _daily_file() -> Path:
    if _DAILY_FILE is not None:
        return _DAILY_FILE
    arch = DATA_DIR / "etf_daily_full_archive.parquet"
    return arch if arch.is_file() else (DATA_DIR / "etf_daily.parquet")


class ConfigError(ValueError):
    """配置不合规（结构缺失 / 参数越界 / W_Lx 倒挂 / 与事件层漂移）→ 拒绝启动。"""


class CrossBorderForbidden(ValueError):
    """池子里出现跨境 / QDII 标的。**本项目不做跨境**（老板 2026-11-25 HR-07 原话：
    「跨境股票、ETF 我们完全不必做，全部删除，从始至终没想去碰」）。

    为什么是异常而不是过滤：过滤会让人以为"没碰"，实际是"碰了又假装没碰"。
    真有人把 513xxx 塞进池子（改 parquet / 手工下发 / 上游换源），必须当场炸掉并
    报出代码清单，让错误可见。数据层已把这类行删掉，本异常是第二道门。
    """


#: 上交所跨境 ETF 的代码段（513000–513999 全部为跨境/QDII）
CROSS_BORDER_CODE_PREFIXES = ("513",)


def cross_border_codes(df: "pd.DataFrame") -> list[str]:
    """挑出 df 里的跨境/QDII 标的代码（不修改 df）。

    三条判据取并集：is_cross_border=True / 名称含 QDII / 代码 513 段。
    单靠 is_cross_border 不够——实测 etf_list 有 10 只 QDII 漏标；
    单靠名称也不够——部分港股通 ETF 名字里没有 QDII 字样。
    """
    if df is None or len(df) == 0:
        return []
    code = df["code"].astype(str)
    bare = code.str.replace(r"^(sh|sz|bj)", "", regex=True)
    hit = pd.Series(False, index=df.index)
    if "is_cross_border" in df.columns:
        hit |= df["is_cross_border"].fillna(False).astype(bool)
    if "name" in df.columns:
        hit |= df["name"].astype(str).str.upper().str.contains("QDII", na=False)
    hit |= bare.str.startswith(CROSS_BORDER_CODE_PREFIXES)
    return sorted(code[hit].tolist())


def assert_no_cross_border(df: "pd.DataFrame", *, where: str = "") -> None:
    """入口硬拒绝：发现跨境标的直接抛 `CrossBorderForbidden`，带上完整代码清单。"""
    bad = cross_border_codes(df)
    if bad:
        raise CrossBorderForbidden(
            f"{where or '池子构建'} 出现 {len(bad)} 只跨境/QDII 标的：{bad}。"
            "本项目不做跨境（P0 第 16 项 / 老板 HR-07），不接受过滤后继续。"
            "请把它们从数据快照里删掉，而不是在运行时筛掉。")


# ====================================================================== 配置
class _Param:
    __slots__ = ("name", "default", "range", "desc", "path")

    def __init__(self, name, default, rng, desc, path):
        self.name, self.default, self.range, self.desc, self.path = name, default, rng, desc, path


_CACHE: dict[str, dict] = {}
_VALUES_CACHE: dict[str, dict] = {}


def _is_param(node: Any) -> bool:
    return isinstance(node, dict) and "default" in node


def _check_param(path: str, node: dict) -> None:
    """每个参数必须有 default / range / desc 三字段，且 default 必须落在 range 内。"""
    for k in ("default", "range", "desc"):
        if k not in node:
            raise ConfigError(f"参数 {path} 缺字段「{k}」（必须 default / range / desc 三字段齐全）")
    dflt, rng, desc = node["default"], node["range"], node["desc"]
    if not isinstance(desc, str) or not desc.strip():
        raise ConfigError(f"参数 {path} 的 desc 必须是非空字符串")

    if isinstance(dflt, bool):
        if not isinstance(rng, (list, tuple)) or dflt not in [bool(x) for x in rng]:
            raise ConfigError(f"参数 {path} 是布尔型，range 必须是允许集合（如 [true, false]），实得 {rng!r}")
        return

    if isinstance(dflt, (int, float)):
        if not (isinstance(rng, (list, tuple)) and len(rng) == 2
                and all(isinstance(x, (int, float)) and not isinstance(x, bool) for x in rng)):
            raise ConfigError(f"参数 {path} 是数值型，range 必须是 [下界, 上界]，实得 {rng!r}")
        lo, hi = float(rng[0]), float(rng[1])
        if lo > hi:
            raise ConfigError(f"参数 {path} 的 range 下界 {lo} > 上界 {hi}")
        if not (lo - 1e-12 <= float(dflt) <= hi + 1e-12):
            raise ConfigError(f"参数 {path} 的 default={dflt} 不在 range {rng} 内")
        return

    # 字符串 / 枚举型：range 是允许取值的全集
    if not isinstance(rng, (list, tuple)) or dflt not in rng:
        raise ConfigError(f"参数 {path} 的 default={dflt!r} 不在允许集合 {rng!r} 内")


def _walk(node: Any, path: str = "") -> None:
    if _is_param(node):
        _check_param(path, node)
        return
    if not isinstance(node, dict) or not node:
        raise ConfigError(f"节点 {path or '<root>'} 既不是参数（缺 default）也不是非空 section")
    for k, v in node.items():
        _walk(v, f"{path}.{k}" if path else str(k))


def _check_levels(cfg: dict) -> None:
    """W_L0 ≥ W_L1 ≥ W_L2 ≥ W_L3，倒挂即报错拒绝启动（P0 第 8 项 / P-D §九 最后一条）。"""
    try:
        seq = [float(cfg["levels"][f"W_L{lv[1]}"]["default"]) for lv in LEVELS]
    except KeyError as e:
        raise ConfigError(f"levels 段缺 {e}（必须 W_L0…W_L3 四层齐全）") from None
    # HR-15 must_do 第 3 条：enforce_monotone 改为「True 才校验」，默认 True 不放松保护。
    # 原实现是写死校验、参数台上那个开关改了毫无作用（全项目 0 处读取）。
    enforce = bool(_v(cfg, "levels.enforce_monotone"))
    for (a_name, a), (b_name, b) in zip(zip(LEVELS, seq), zip(LEVELS[1:], seq[1:])):
        if enforce and a < b:
            raise ConfigError(
                f"W_Lx 倒挂：{a_name}={a} < {b_name}={b}，必须 W_L0 ≥ W_L1 ≥ W_L2 ≥ W_L3，拒绝启动")
    for lv, w in zip(LEVELS, seq):
        if not (0.0 <= w <= 1.0):
            raise ConfigError(f"W_L{lv[1]}={w} 越界（必须 [0,1]）")


def _check_events_consistency(cfg: dict) -> None:
    """config 的 W_Lx / 衰减常数必须与已审计的 events/resolve.py 常量逐值相等。

    事件层（resolve.py）是已完成、不许改的模块，它把 W_L 硬编码在模块级。
    这里做**镜像校验**：config 改了口径但 resolve 没改 → 加载即报错，
    避免「scores 里的 E_score 用的是 0.80，config 说 0.70」这种静默分叉。
    """
    try:
        from ..events import resolve as ev
    except Exception as e:                       # pragma: no cover - 依赖缺失即拒绝启动
        raise ConfigError(f"无法导入 d.events.resolve 做一致性校验：{type(e).__name__}: {e}") from None

    for lv in LEVELS:
        want = float(cfg["levels"][f"W_L{lv[1]}"]["default"])
        got = float(ev.W_L[lv])
        if abs(want - got) > 1e-12:
            raise ConfigError(f"levels.W_L{lv[1]}={want} 与 d/events/resolve.py 的 W_L[{lv}]={got} 不一致")

    mirror = (("events.cap_ratio", "CAP_RATIO"), ("events.recur_base", "RECUR"),
              ("events.daily_base", "DAILY"))
    for key, attr in mirror:
        want = float(cfg["events"][key.split(".")[1]]["default"])
        got = float(getattr(ev, attr))
        if abs(want - got) > 1e-12:
            raise ConfigError(f"{key}={want} 与 d/events/resolve.py 的 {attr}={got} 不一致")


def _iter_params(node: Any, path: str = ""):
    """遍历所有参数节点 → (dotted_path, node)。"""
    if _is_param(node):
        yield path, node
        return
    if isinstance(node, dict):
        for k, v in node.items():
            yield from _iter_params(v, f"{path}.{k}" if path else str(k))


# 公式常数（等式右侧的数值）：改它 = 换公式，历史结果全部不可比 → 启动禁止修改。
# 与「触发阈值」（不等式右侧）严格区分：阈值改的是敏感度，公式不变，dry 期可校准。
FORMULA_CONSTANTS = {
    "events.cap_ratio": 1.2,      # 单主题封顶 = W_Lx × 1.2
    "events.recur_base": 0.8,     # 0.8^(n−1)
    "events.daily_base": 0.9,     # 0.9^days
    "anomaly.z_window": 60,       # μ60 / σ60
    "anomaly.cusum_k": 0.5,       # CUSUM 参考值 k
    "anomaly.drift_n": 20,        # N 日累积的 N
}


def _check_locked(cfg: dict) -> None:
    """locked: true 的参数必须等于 locked_value；改了 → 拒绝启动（需重走 P0）。

    三态：== locked_value 正常；∈ range 但 ≠ → 拒绝；∉ range → _check_param 已拦。
    """
    for path, node in _iter_params(cfg):
        if not node.get("locked"):
            continue
        if "locked_value" not in node:
            raise ConfigError(f"参数 {path} 标了 locked 但缺 locked_value")
        want, got = node["locked_value"], node["default"]
        if isinstance(want, bool) or isinstance(got, bool):
            same = bool(want) is bool(got)
        elif isinstance(want, (int, float)) and isinstance(got, (int, float)):
            same = abs(float(want) - float(got)) <= 1e-12
        else:
            same = want == got
        if not same:
            raise ConfigError(
                f"参数 {path}={got!r} ≠ 锁定值 {want!r}。它是 P0 锁定值，改它需重走 P0；"
                f"range 只是宪法允许区间，不代表可随手调")


def _check_formula_constants(cfg: dict) -> None:
    """公式常数必须显式标 kind: formula_constant 且等于锁定值。"""
    for path, locked in FORMULA_CONSTANTS.items():
        node: Any = cfg
        for part in path.split("."):
            if not isinstance(node, dict) or part not in node:
                raise ConfigError(f"缺公式常数参数 {path}")
            node = node[part]
        if not _is_param(node):
            raise ConfigError(f"{path} 不是参数节点")
        if node.get("kind") != "formula_constant":
            raise ConfigError(f"{path} 必须标 kind: formula_constant（它出现在公式右侧）")
        if abs(float(node["default"]) - float(locked)) > 1e-12:
            raise ConfigError(
                f"{path}={node['default']} 是公式常数（锁定 {locked}）。"
                f"改它等于换公式、历史结果全部不可比；需改任务卡公式，不允许在 config 里调")


def _check_f_dry_consistency(cfg: dict) -> None:
    """config.dry.f_dry_run 必须与 d/f/registry.yaml 的 f_dry_run 一致。

    两个文件各有一份 dry 开关：gate 读 config，compute 读 f/registry。
    改一个不改另一个 → scores 里 f_total=1.0 但 f_daily 写真实值，静默分叉。
    """
    try:
        from ..f.compute import load_cfg as load_f_cfg
    except Exception as e:  # pragma: no cover
        raise ConfigError(f"无法导入 d.f.compute 做 dry 一致性校验：{type(e).__name__}: {e}") from None
    want = bool(cfg["dry"]["f_dry_run"]["default"])
    got = bool(load_f_cfg().get("f_dry_run", True))
    if want != got:
        raise ConfigError(
            f"config.dry.f_dry_run={want} 与 d/f/registry.yaml 的 f_dry_run={got} 不一致；"
            f"两个文件必须同步（gate 读 config，compute 读 f/registry）")


def load_config(path: str | Path | None = None, force: bool = False) -> dict:
    """读并校验 d/config.yaml。任何不合规 → ConfigError（调用方不得捕获后继续跑）。"""
    p = Path(path) if path is not None else CONFIG_PATH
    key = str(p.resolve())
    if not force and key in _CACHE:
        return _CACHE[key]
    if not p.exists():
        raise ConfigError(f"配置文件不存在：{p}")
    try:
        text = p.read_text(encoding="utf-8")
        raw = yaml.safe_load(text)
    except Exception as e:
        raise ConfigError(f"配置文件无法解析（{p}）：{type(e).__name__}: {e}") from None
    if not isinstance(raw, dict) or not raw:
        raise ConfigError(f"配置文件为空或不是映射表：{p}")

    _walk(raw)
    _check_levels(raw)
    _check_formula_constants(raw)    # 先判公式常数：消息要准确到「改它=换公式」
    _check_locked(raw)
    if p.resolve() == CONFIG_PATH.resolve():
        _check_events_consistency(raw)
        _check_f_dry_consistency(raw)

    _CACHE[key] = raw
    if p.resolve() == CONFIG_PATH.resolve():
        _write_snapshot(p, raw, text)      # 配置快照外置到 d/out，不写回 config.yaml
    return raw


# ---------------------------------------------------------------- 配置快照（外置）
_SNAPSHOT_CACHE: dict[str, str] = {}


def _write_snapshot(p: Path, cfg: dict, text: str) -> str:
    """把「本次生效的配置」快照到 d/out/config_snapshot.<ts>.json + sha256。

    不写回 config.yaml：程序改写自己的配置会让 git diff 全是噪音、并发会冲突，
    而且以后分不清「这行是人工设的还是程序盖的」。
    内容与最近一份快照相同则复用，避免每次启动都多一个文件。
    """
    import hashlib

    sha = hashlib.sha256(text.encode("utf-8")).hexdigest()
    if sha in _SNAPSHOT_CACHE:
        return _SNAPSHOT_CACHE[sha]
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    existing = sorted(OUT_DIR.glob("config_snapshot.*.json"))
    if existing:
        try:
            last = json.loads(existing[-1].read_text(encoding="utf-8"))
            if last.get("sha256") == sha:
                _SNAPSHOT_CACHE[sha] = str(existing[-1])
                return str(existing[-1])
        except Exception:  # noqa: BLE001 —— 旧快照坏了就新写一份
            pass
    ts = dt.datetime.now().strftime("%Y%m%d_%H%M%S")
    out = OUT_DIR / f"config_snapshot.{ts}.json"
    payload = {
        "source": str(p),
        "sha256": sha,
        "loaded_at": dt.datetime.now().isoformat(timespec="seconds"),
        "values": values(cfg),
    }
    out.write_text(json.dumps(payload, ensure_ascii=False, indent=2), encoding="utf-8")
    _SNAPSHOT_CACHE[sha] = str(out)
    return str(out)


def values(cfg: dict | None = None) -> dict:
    """扁平化：dotted key → default（生效值）。"""
    cfg = cfg or load_config()
    key = str(id(cfg))
    if key in _VALUES_CACHE:
        return _VALUES_CACHE[key]
    out: dict[str, Any] = {}

    def _rec(node: Any, path: str) -> None:
        if _is_param(node):
            out[path] = node["default"]
            return
        for k, v in node.items():
            _rec(v, f"{path}.{k}" if path else str(k))

    _rec(cfg, "")
    _VALUES_CACHE[key] = out
    return out


def reset_config_cache() -> None:
    _CACHE.clear()
    _VALUES_CACHE.clear()


def _v(cfg: dict, key: str) -> Any:
    return values(cfg)[key]


# ====================================================================== 对拍入口
def run_case(inp: dict) -> dict:
    """金标准 F2–F5 的统一入口（P-D §二·B）。

    入参 = 金标准 input 原样：
      有 S0        → 走 score_chain（第 5–7 步）
      有 S_final   → 从第 6 步接着跑（resume_from_s_final）
      只有 w_capped → 只走第 8–9 步（F3）
    出参 = 期望字段的超集，至少含 S_final / w_target / w_capped / qty / amount / emitted。
    """
    cfg = load_config()
    t_low_cfg = float(_v(cfg, "chain.t_low"))
    max_pos = float(_v(cfg, "chain.max_symbol_pos"))
    lot_cfg = int(_v(cfg, "chain.lot"))
    min_amt_cfg = float(_v(cfg, "chain.min_order_amount"))

    inp = dict(inp or {})
    out: dict[str, Any] = {"S_final": None, "w_target": None, "w_capped": None}
    # v2.8.29：金标准夹具可显式指定 max_symbol_pos，成为自包含契约。
    # 旧版无条件读 config，导致宪法一改（0.20→派生）F2 夹具就漂移——
    # 夹具本意是锁死第 6/6b/7 步算式，不是跟着配置跑。
    case_max_pos = float(inp["max_symbol_pos"]) if "max_symbol_pos" in inp else max_pos

    if "S0" in inp:
        out.update(score_chain(
            S0=inp["S0"], E_score=inp["E_score"], WatchList_coeff=inp["WatchList_coeff"],
            F_total=inp["F_total"], H_strategy=inp["H_strategy"], H_regime=inp["H_regime"],
            t_low=inp.get("t_low", t_low_cfg), max_symbol_pos=case_max_pos))
    elif "S_final" in inp:
        out.update(resume_from_s_final(
            S_final=inp["S_final"], H_strategy=inp["H_strategy"], H_regime=inp["H_regime"],
            t_low=inp.get("t_low", t_low_cfg), max_symbol_pos=case_max_pos))
    else:
        # F3：只给 w_capped，直接进第 8 步
        out["w_capped"] = inp.get("w_capped")

    # 只有给齐下单参数才走第 8–9 步（F2 是 score_chain 层，止于 w_capped）
    if "total_asset" in inp and "price" in inp:
        out.update(order_layer(
            w_capped=out["w_capped"], total_asset=inp["total_asset"], price=inp["price"],
            lot=int(inp.get("lot", lot_cfg)),
            min_order_amount=float(inp.get("min_order_amount", min_amt_cfg))))

    if out["S_final"] is None:
        # F3 只有 w_capped：S_final / w_target 不参与该 case 的比对，显式置 None 而不是编一个数
        out.setdefault("t_low_pass", None)
        out.setdefault("h_in_s_final", None)
    return out


# ====================================================================== 端到端
_LAST_DATE_CACHE: dict[str, pd.Timestamp] = {}

_TC_CACHE: dict[str, object] = {}


def trade_calendar():
    """权威交易日历（`d/trade_cal.py`：baostock + archive + tdx 包存在性三源校验）。

    取不到返回 None，调用方降级回「行情反推」。降级不隐藏 —— `calendar_source()`
    把当前走哪条口径明确报出去，不让调用方误以为是真日历。
    """
    if "v" in _TC_CACHE:
        return _TC_CACHE["v"]
    cal = None
    try:
        from .. import trade_cal as _tc
        cal = _tc.load()
    except Exception:  # noqa: BLE001 —— 日历坏掉不能拖死取数主链，但要如实降级
        cal = None
    _TC_CACHE["v"] = cal
    return cal


def calendar_source() -> str:
    """当前日历口径：`trade_cal`（权威）/ `quote_derived`（行情反推，降级）。"""
    return "trade_cal" if trade_calendar() is not None else "quote_derived"


def _dataset_last_date(p: Path) -> pd.Timestamp:
    """某个日线文件的最大日期（缓存，避免每次全读）。"""
    key = str(p)
    if key not in _LAST_DATE_CACHE:
        d = pd.read_parquet(p, columns=["date"])["date"]
        _LAST_DATE_CACHE[key] = pd.to_datetime(d).max().normalize()
    return _LAST_DATE_CACHE[key]


def trading_dates(as_of: str | None = None) -> tuple[list[pd.Timestamp], pd.Timestamp]:
    """行情源里的交易日 + daily_ext 已补的日期（截断到 as_of），返回 (dates, 目标日)。

    **目标日 t_last 由独立交易日历决定，不由行情反推**（2026-11-20 解耦 #31）：
    原来 t 直接取 as_of，再用「t 在不在行情里」决定要不要补数 —— 行情一停更，
    日历跟着停，调度就把「数据只到 11-13」误判成「今天就是 11-13」；as_of 落在
    周末/节假日时还会去向 tdx 打一次必然 404 的请求。现在先用 `trade_cal` 校正 t：
    非交易日回退到上一个交易日，再决定补不补。日历取不到才降级回原口径。

    `dates` 仍只来自行情 + daily_ext：面板要按有数据的日期对齐，不能塞进空行。
    默认源已是 full_archive（见 _daily_file 注释），所以上面那段「超界切 archive」
    只在使用方把 config.data.etf_daily_path 指回正式集时才生效，属兜底路径。
    """
    global _DAILY_FILE
    p = _daily_file()
    if as_of is not None:
        t0 = pd.Timestamp(as_of).normalize()
        if t0 > _dataset_last_date(p):
            # 兜底：被显式指回短数据集时，切 archive 作基础，
            # 即便 as_of 还比它晚一天（当日再由 fetch_day 补，保证 momentum 窗口连续）。
            full = DATA_DIR / "etf_daily_full_archive.parquet"
            if full.exists() and full != p:
                _DAILY_FILE = full
                p = full

    daily = pd.read_parquet(p, columns=["date"])
    dates = {pd.Timestamp(d).normalize() for d in pd.to_datetime(daily["date"])}
    if EXT_DIR.exists():
        dates |= {pd.Timestamp(f.stem) for f in EXT_DIR.glob("*.parquet")}
    dates = sorted(dates)
    if not dates:
        raise RuntimeError("行情源没有交易日：{}".format(p))
    if as_of is None:
        return dates, pd.Timestamp(dates[-1])
    t = pd.Timestamp(as_of).normalize()

    # 权威日历校正：非交易日（周末/节假日）回退到上一个交易日，且不去补当日。
    # 这一步就是解耦点 —— t 的合法性来自日历，不来自「行情里有没有这一天」。
    cal = trade_calendar()
    if cal is not None:
        # 只在日历覆盖区间内校正：若 as_of 已超出日历最后一天（日历还没更新到最新
        # 交易日），无从判断它是不是交易日，宁可保持 as_of 原样，也不能把真实
        # 交易日误退成前一日 —— 那等于静默漏掉当天数据。
        cover_end = max(cal.days) if cal.days else None
        if (cover_end is None or t.date() <= cover_end) and not cal.is_trade_day(t.date()):
            fallback = cal.latest_trade_day(before=t.date())
            if fallback is not None:
                t = pd.Timestamp(fallback)

    if t not in set(dates):
        # 该交易日缺：从 tdx 补一次并落盘（下次直接读；404 直接抛，绝不回退到最近一日）
        df = s_tdx.fetch_day(f"{t:%Y%m%d}")
        EXT_DIR.mkdir(parents=True, exist_ok=True)
        df.to_parquet(EXT_DIR / f"{t:%Y-%m-%d}.parquet", index=False)
        dates = sorted(set(dates) | {t})
    return [d for d in dates if d <= t], t


def _ext_verify(t_last: pd.Timestamp, add: pd.DataFrame) -> dict:
    """对当日补行做双源交叉校验，结果与补行文件同目录落盘缓存（同一天只对一次）。

    为什么要缓存：qt 快照是「当前时刻」的，反复跑会得到不同结果；落盘后同一天重跑
    直接复用，既省请求又保证同一天的结果可复现。换一天自然生成新文件。
    """
    vpath = EXT_DIR / f"{t_last:%Y-%m-%d}.verify.json"
    if vpath.exists():
        try:
            return json.loads(vpath.read_text(encoding="utf-8"))
        except (OSError, ValueError):
            pass
    try:
        from ..verify import verify_day
        res = verify_day(f"{t_last:%Y-%m-%d}", add)
    except Exception as e:  # noqa: BLE001 —— 校验本身失败不能拖死主链，但要如实记录
        return {"status": "error", "note": f"校验异常 {type(e).__name__}: {e}",
                "suspects": [], "suspect_codes": [], "checked": 0}

    # 只缓存「真的对上了」的结果。skipped 往往是「盘中取数 / 快照过期」这类时序原因，
    # 缓存它会让当天收盘后的重跑永远读到 skipped —— 宁可多跑几次请求，也不能把
    # 「没校验」固化成一整天的定论。
    if res.get("status") in ("ok", "partial"):
        try:
            vpath.write_text(json.dumps(res, ensure_ascii=False, indent=2, default=str),
                             encoding="utf-8")
        except OSError:
            pass
    return res


def _ensure_day(daily: pd.DataFrame, t_last: pd.Timestamp,
                codes: set | None = None) -> tuple[pd.DataFrame, str, dict]:
    """当日缺行时从 tdx 盘后包补，**先落盘再返回**——第二次跑不再下载。

    落盘到 d/data/daily_ext/<交易日>.parquet（用 t_last 不是 as_of：as_of 可能是周末）。
    **绝不写回 data/etf_daily*.parquet**：那 5 个文件 sha256 已冻结，一改 manifest 全废。

    补行后立刻做双源交叉校验（决策 1·A）：超差的 code **整行丢弃**并记入
    alerts.suspect —— 两个源不一致时无法判断谁对，取平均等于自己造第三个错数。
    """
    if (daily["date"] == t_last).any():
        return daily, "archive", {"status": "skipped",
                                  "note": "archive 已有该日，无需补行/无需对拍"}
    ext = EXT_DIR / f"{t_last:%Y-%m-%d}.parquet"
    if not ext.exists():
        df = s_tdx.fetch_day(f"{t_last:%Y%m%d}")   # 404 直接抛，不静默回退
        EXT_DIR.mkdir(parents=True, exist_ok=True)
        df.to_parquet(ext, index=False)            # 先落盘，保证可复现
    add = pd.read_parquet(ext)
    add["code"] = add["code"].astype(str)
    add["date"] = pd.to_datetime(add["date"]).dt.normalize()

    # 只对**池内标**对拍：盘后包是全市场 5 万+ 行，全拿去对拍等于 800+ 次请求 → 必然限流。
    # 池内 437 只约 8 次批量请求，这才是「增量请求天然可控」成立的前提。
    if codes is not None:
        add = add[add["code"].isin(codes)]

    ver = _ext_verify(t_last, add)
    bad = {str(c).zfill(6) for c in (ver.get("suspect_codes") or [])}
    n_drop = 0
    if bad:
        # 代码带市场前缀（'sh510300'），对拍结果里是裸 6 位（'510300'）——
        # 必须先剥前缀再比。直接 zfill(6) 对 8 位代码是空操作，会让整行丢弃静默失效
        # （实测：越界 20 条却 0 行被丢）。
        code6 = add["code"].astype(str).str.replace(r"^(sh|sz|bj)", "", regex=True)
        keep = ~code6.isin(bad)
        n_drop = int((~keep).sum())
        add = add[keep]
        ver = {**ver, "dropped_rows": n_drop}

    return pd.concat([daily, add], ignore_index=True), "archive+tdx_today", ver


def build_pool(as_of: str | None, cfg: dict) -> tuple[pd.DataFrame, pd.Timestamp, str, dict]:
    """ETF 池 + 第 1 步 S₀（动量横截面分位占位，见 config.signal.source）。

    第 5 步之前必须做的事（P-D §七）：池内每只都要有 S₀ 落值——没有信号就是 0.0，
    不是跳过。本函数返回全池，S₀ 由 rank(pct) 给出 ∈ (0,1]。
    第三返回值 data_source：archive / archive+tdx_today（当日是否补过行）。
    第四返回值 meta：当日横截面的数据处置留痕（停牌剔除数 / 双源校验结果）。
    """
    v = values(cfg)
    pct = _v(cfg, "signal.pool_category")
    min_hist = int(_v(cfg, "signal.min_history"))
    win = int(_v(cfg, "signal.momentum_window"))

    lst = pd.read_parquet(DATA_DIR / "etf_list.parquet")
    # 跨境标的在**数据层**已删行（HR-07：不是过滤，是不碰）。这里只做硬拒绝：
    # 谁把它们塞回来（改 parquet / 上游换源 / 手工下发），当场抛错并列出代码。
    assert_no_cross_border(lst, where="build_pool/etf_list")
    pool = lst.copy()
    if pct == "股票":
        pool = pool[pool["category"] == "股票"]
    pool["list_date"] = pd.to_datetime(pool["list_date"], errors="coerce")

    dates, t_last = trading_dates(as_of)
    pool = pool[pool["list_date"].isna() | (pool["list_date"] <= t_last)]
    codes = set(pool["code"])

    if len(dates) < max(min_hist, win + 1):
        raise RuntimeError(f"历史不足：需要 {max(min_hist, win + 1)} 天，实有 {len(dates)} 天")

    daily = pd.read_parquet(_daily_file(),
                            columns=["date", "code", "close", "preclose", "amount",
                                     "pct_chg", "adj_factor"])
    daily["date"] = pd.to_datetime(daily["date"]).dt.normalize()
    daily = daily[daily["code"].isin(codes)]
    daily, data_source, ver = _ensure_day(daily, t_last, codes)

    # _ensure_day 会把 tdx 盘后包**整包**并进来（全市场 5 万+ 行，含 sh999999 类指数伪码
    # 与大量无成交的债券/回购行），必须立刻收回池内。否则停牌统计会把全市场算进去
    # ——实测未收回时误报「剔除 42129 只」，而池子只有 437 只。
    daily = daily[daily["code"].isin(codes)]

    cur = daily[daily["date"] == t_last].copy()

    # ---- 停牌剔除（2026-11-18 决策 3·A）--------------------------------
    # 实测：archive 里 volume==0 与 amount==0 的 7337 行**完全重合**，故用 amount>0
    # 单一判据即可；`daily_ext` 批次没有 volume 列，更不能靠 volume 判。
    # 不剔的后果：停牌标的带前一日价参与横截面，价格不动、波动为 0 →
    # 低波动/低换手类因子会把它排到最前，等于系统性偏爱停牌股。
    # 不可用 pct_chg==0 判停牌：那里面混了大量「真平盘」（65731 行）。
    n_pre = len(cur)
    if "amount" in cur.columns:
        amt = pd.to_numeric(cur["amount"], errors="coerce")
        cur = cur[amt > 0].copy()
    suspended_n = n_pre - len(cur)

    base_t = dates[-(win + 1)]
    base = daily[daily["date"] == base_t][["code", "close", "adj_factor"]].rename(
        columns={"close": "close_base", "adj_factor": "adj_base"})

    m = cur.merge(base, on="code", how="inner")
    for c in ("close", "preclose", "amount", "pct_chg", "adj_factor", "close_base", "adj_base"):
        m[c] = pd.to_numeric(m[c], errors="coerce")
    m = m[(m["close"] > 0) & (m["close_base"] > 0) & (m["adj_factor"] > 0) & (m["adj_base"] > 0)]
    if m.empty:
        raise RuntimeError(f"{t_last.date()} 池内无可用标的（价格/复权因子全缺）")

    m["adj_close"] = m["close"] * m["adj_factor"]
    m["adj_close_base"] = m["close_base"] * m["adj_base"]
    m["ret_win"] = m["adj_close"] / m["adj_close_base"] - 1.0
    m["s0"] = m["ret_win"].rank(pct=True)          # 横截面分位，确定性、无随机
    m["s0_source"] = v["signal.source"]
    m = m.merge(lst[["code", "name"]], on="code", how="left")
    m = m.sort_values("code").reset_index(drop=True)
    meta = {
        "data_source": data_source,
        "suspended_removed": int(suspended_n),
        "suspended_note": "停牌剔除：amount<=0 的当日无成交标的，不参与横截面排名",
        "cross_check": ver,
        "pool_size": int(len(m)),
    }
    return m, t_last, data_source, meta


def _f_state(cfg: dict, as_of: pd.Timestamp) -> dict:
    """第 4 步 F_total。dry 期强制 1.0，但 f_raw 必须保留真实值（P-D §二 4.3）。

    R31-01=A（严格 NULL）：f_raw 缺失（无当日行 / 行在但 f_raw 为空）时一律置 NULL，
    绝不拿占位值冒充真实因子值。三种情形严格区分：
      - 无当日行         → f_source=dry_forced_no_f_daily，f_raw=None
      - 行在但 f_raw 空   → f_source=dry_forced_no_f_raw，f_raw=None（旧实现错标 present）
      - 行在且 f_raw 有值 → 真值；dry 期仅 f_total 强制 1.0，f_raw 保真
    f_missing 透传给下游（scores / orders 带该列），便于按「缺因子」走保守分支。
    """
    dry = bool(_v(cfg, "dry.f_dry_run"))
    path = ROOT / _v(cfg, "f_factors.f_daily_path")
    out = {"f_total": 1.0, "f_raw": None, "f_dry_run": dry,
           "f_source": "dry_forced_no_f_daily", "f_missing": True}
    if not path.exists():
        return out
    fd = pd.read_parquet(path)
    if "date" not in fd.columns:
        return out
    fd["date"] = pd.to_datetime(fd["date"]).dt.normalize()
    row = fd[fd["date"] == as_of]
    if row.empty:
        return out
    r = row.iloc[0]
    f_raw = None if pd.isna(r.get("f_raw")) else float(r["f_raw"])
    out["f_raw"] = f_raw
    out["f_missing"] = f_raw is None
    if f_raw is None:
        # 行存在但 f_raw 为空：视同无覆盖，严格 NULL；不许标 present 冒充「有数据」
        out["f_total"] = 1.0
        out["f_source"] = "dry_forced_no_f_raw"
    elif dry:
        out["f_total"] = 1.0
        out["f_source"] = "dry_forced_f_daily_present"
    else:
        out["f_total"] = 1.0 if pd.isna(r.get("f_total")) else float(r["f_total"])
        out["f_source"] = "f_daily"
    return out


def _e_state(as_of: pd.Timestamp) -> dict:
    """第 2 步 E_score（事件层已审计，只调用不改）。"""
    from ..events.resolve import load_events, resolve
    ev = load_events()
    res = resolve(ev, as_of.strftime("%Y-%m-%d"))
    return {"e_score": float(res["e_score"]),
            "levels": res.get("levels", {}),
            "warnings": res.get("warnings", []),
            "n_events": len(ev)}


def _watch_state(cfg: dict) -> dict:
    """第 3 步 WatchList。

    HR-15：block_buy / force_liquidate 必须读 cfg，不许写死。写死 False 的后果是
    参数台上「强制清仓」看起来可改、改了永远不发生——风控开关坏了还长得像好的。
    source=none 时没有可拦标的，但开关取值仍如实回传，便于上层判断配置态。
    """
    src = _v(cfg, "watchlist.source")
    coeff = float(_v(cfg, "watchlist.watch_coeff"))
    block_buy = bool(_v(cfg, "watchlist.blacklist_block_buy"))
    force_liquidate = bool(_v(cfg, "watchlist.blacklist_force_liquidate"))
    if src == "none":
        return {"watch": 1.0, "block_buy": block_buy, "force_liquidate": force_liquidate,
                "watch_source": "none", "watch_coeff_cfg": coeff,
                "watch_note": "无观察名单产物：开关取值来自 config，当日无可拦标的"}
    raise NotImplementedError(f"watchlist.source={src} 尚未接入（一期无观察名单产物）")


def _portfolio_exposure(asset: float) -> float | None:
    """当前组合敞口 = 持仓市值 ÷ 总资产（v2.8.29 / HR-109 容差带与主动调仓的基数）。

    唯一真源：e/ingest/account_state.load_state('sim') —— 从 e.db 的 trades 表只读推导，
    只算 dedup_status='kept' 且 status='filled' 的真成交（R34-01：废单不算持仓）。
    账本异常（缺 status 列、穿仓）由该模块抛错，这里不吞。
    asset<=0 或账本读不到 → 返回 None，调用方如实登记「容差带未参与」，**不猜 0**。
    """
    if not isinstance(asset, (int, float)) or asset <= 0:
        return None
    try:
        from e.ingest.account_state import load_state
        st = load_state("sim")
    except Exception:
        return None
    prices = st.get("last_prices") or {}
    pos = st.get("positions") or {}
    if not pos:
        return 0.0
    mv = 0.0
    for sym, qty in pos.items():
        px = prices.get(sym)
        if px is None:
            return None                 # 缺价不猜，让容差带不参与
        mv += float(qty) * float(px)
    return round(mv / float(asset), 10)


def _portfolio_positions() -> dict:
    """持仓/现金快照（只读账本）。读不到 → 返回 ok=False 并带原因，不猜 0。"""
    try:
        from e.ingest.account_state import load_state
        st = load_state("sim")
        return {"ok": True, "positions": dict(st.get("positions") or {}),
                "cash": st.get("cash"), "source": st.get("source")}
    except Exception as e:                       # 账本坏了不吞，但要能继续算买单
        return {"ok": False, "positions": {}, "cash": None,
                "reason": f"{type(e).__name__}: {e}"}


def _latest_prices(as_of: str, symbols) -> dict:
    """给持仓取 as_of 当日（或之前最近一日）收盘价。缺价的票不返回，由调用方拒算。"""
    syms = [s for s in symbols if s]
    if not syms:
        return {}
    df = pd.read_parquet(_daily_file(), columns=["date", "code", "close"])
    df["date"] = pd.to_datetime(df["date"]).dt.normalize()
    df = df[(df["date"] <= pd.Timestamp(as_of)) & (df["code"].isin(syms))]
    if df.empty:
        return {}
    last = df.sort_values("date").groupby("code").tail(1)
    return {r.code: float(r.close) for r in last.itertuples(index=False)}


def run_day(as_of: str | None = None, total_asset: float | None = None,
            write: bool = True, daily_path: str | None = None,
            current_exposure: float | None = None) -> dict:
    """端到端跑一个交易日：真实数据 → 九步链 → scores / orders / alerts。

    daily_path：覆盖 ETF 日线数据源（默认读 config.data.etf_daily_path）。
    etf_daily.parquet 只到 2023-12-29，跑 2025+ 的日期必须传 data/etf_daily_full_archive.parquet。
    """
    global _DAILY_FILE
    cfg = load_config()
    _DAILY_FILE = ROOT / str(daily_path or _v(cfg, "data.etf_daily_path"))
    v = values(cfg)
    asset = float(total_asset if total_asset is not None else _v(cfg, "chain.total_asset"))
    t_low = float(_v(cfg, "chain.t_low"))
    max_pos = float(_v(cfg, "chain.max_symbol_pos"))
    lot = int(_v(cfg, "chain.lot"))
    min_amt = float(_v(cfg, "chain.min_order_amount"))
    cash_budget = float(_v(cfg, "chain.cash_budget"))
    industry_cap = float(_v(cfg, "chain.industry_cap"))
    limits = load_limits()          # M2：三道组合限额（禁杠杆/总敞口/单票硬顶·HR-117），唯一来源 accept/params.yaml
    top_n = int(_v(cfg, "chain.top_n"))
    h_s = float(_v(cfg, "health.h_strategy"))
    h_r = float(_v(cfg, "health.h_regime"))

    pool, t_last, data_source, pool_meta = build_pool(as_of, cfg)
    as_of_s = t_last.strftime("%Y-%m-%d")
    fst = _f_state(cfg, t_last)
    est = _e_state(t_last)
    wst = _watch_state(cfg)

    rows = []
    f_raw = fst["f_raw"]
    # F 折减乘在哪一层（2026-12-02 新增，默认 score = 零行为变化）。
    # score：F 乘进 S_final，会连带改变 t_low 准入（旧口径）；
    # post_cap：S_final 只含 alpha，F 在单票/总敞口截断之后乘到 w_capped 上。
    # 为什么要有后者：实测 score 口径下 F 1.0→0.70 对发单零影响（乘数被 min(w,0.20) 吃掉），
    # 详见 d/config.yaml 的 dry.f_apply_mode 说明与 scripts/shadow_f_compare.py。
    f_apply = str(_v(cfg, "dry.f_apply_mode"))
    f_into_score = fst["f_total"] if f_apply == "score" else 1.0
    # HR-103：总敞口档位（风险调节挂「暴露」不挂「选择」）。
    # 配置默认 enabled=false → `effective_limits` 原样返回、`use_trim=False`，
    # 本函数的行为与接线前逐字节相同（有 48 组平价单测 + run_day 指纹对照）。
    # 打开后：档位压的是 max_industry_pos（组合总敞口），且削减走比例路径，
    # 不再整笔拒单——否则「减 10%」会变成「减 50%」（实测见 docs/exposure_levels_bench.json）。
    th = load_throttle()
    # HR-103 第一层（波动率目标）：默认 enabled=false → vol_exp 保持 None，
    # `effective_limits` 只走阶梯，行为与只有第二层时逐字节相同。
    # 打开后两层相乘：敞口 = 阶梯档位 × (目标波动/实现波动)，连续可调不是阶梯跳变。
    vol_exp, vol_proof = None, None
    if (th.get("vol_layer") or {}).get("enabled"):
        from .vol_target import vol_exp_at
        vol_exp, vol_proof = vol_exp_at(t_last.strftime("%Y-%m-%d"))
    # v2.8.29 修三处接线缺陷（HR-103 / HR-107 / HR-110）：
    #   ① 原传 fst["f_total"]（dry 期恒 1.0）导致选档永远落 L4 → 改传 fst["f_raw"]（真实温度）；
    #   ② 原 current_exposure=None 导致容差带从不生效 → 传入持仓口径；
    #   ③ 原不传 base/holdings_n，无法算派生单票上限 → 从 config 读后传入。
    # 持仓口径来源：q模拟账户 state/sim.json 的持仓市值/资产；没有 sim 时如实记 None，
    # **不猜数**——猜出来的容差带会在错误基数上工作，比不接更危险（原注释的警告仍成立）。
    cur_exp = current_exposure
    if cur_exp is None:
        cur_exp = _portfolio_exposure(asset)
    _base = float(_v(cfg, "chain.full_exposure_base"))
    _n = int(_v(cfg, "chain.holdings_n"))
    lim_eff, th_decision = effective_limits(limits, th,
                                            f_raw=fst["f_raw"] if fst else None,
                                            vol_exp=vol_exp,
                                            current_exposure=cur_exp,
                                            base=_base, holdings_n=_n)
    if th_decision is not None and vol_proof is not None:
        th_decision["vol_proof"] = vol_proof
    if th_decision is not None:
        th_decision["exposure_input"] = {
            "current_exposure": cur_exp,
            "available": cur_exp is not None,
            "tolerance_engaged": bool(th_decision.get("held_by_tolerance")),
            "note": ("持仓口径取自模拟账户 state/sim.json；无模拟账户时为 None，"
                     "2pp 容差带不参与判定并如实登记，target 仍按 档位×波动率 计算。"),
        }
        # 派生单票上限覆盖旧的固定 max_pos（HR-110）。
        if "max_symbol_pos_derived" in lim_eff:
            max_pos = float(lim_eff["max_symbol_pos_derived"])
    # 档位关闭时的兜底同样要守 HR-110 的公式：单票 ≤ base ÷ N。
    # 2026-12-03 实测：config 的 max_symbol_pos 兜底是 0.50，而 holdings_n=4 时
    # 老板给的约束是 25%——档位一关，上限就从 25% 跳到 50%，等于没人管。
    # 这里取 min(兜底, base ÷ N)：只收紧、不放大，且 λ 缺省按满仓 1.0 处理。
    if "max_symbol_pos_derived" not in lim_eff and _n > 0 and _base > 0:
        max_pos = min(max_pos, _base / _n)
    # 把最终生效值写回，供快照/看板显示——否则档位关闭时页面显示「未派生」，
    # 而实际下单用的就是这个数，等于把最该被看见的限制藏起来。
    lim_eff = {**lim_eff, "max_symbol_pos_effective": max_pos}
    use_trim = bool(th.get("enabled")) and th.get("mode") == "trim"
    for r in pool.itertuples(index=False):
        sc = score_chain(S0=float(r.s0), E_score=est["e_score"],
                         WatchList_coeff=wst["watch"], F_total=f_into_score,
                         H_strategy=h_s, H_regime=h_r, t_low=t_low, max_symbol_pos=max_pos)
        # s_final_if_live = s0 × e_score × watch × f_raw（用真实 F，不用 dry 强制的 1.0）。
        # dry 期 S_final 恒等于 S₀×E×W，四步乘积测不出非平凡值；这一列把「本应是多少」
        # 落盘，既守住 dry 铁律，又让 f_raw 这条路第一次有可复现的产物（§4.4 界面数据源）。
        s_if_live = (None if f_raw is None
                     else float(r.s0) * est["e_score"] * wst["watch"] * float(f_raw))
        rows.append({
            "date": t_last, "code": r.code, "name": getattr(r, "name", None),
            "price": float(r.close),
            "s0": float(r.s0), "e_score": est["e_score"], "watch": wst["watch"],
            "f_total": fst["f_total"], "f_raw": f_raw, "f_source": fst["f_source"],
            "f_missing": bool(fst["f_missing"]), "f_apply_mode": f_apply,
            "s_final": sc["S_final"], "s_final_if_live": s_if_live,
            "w_target": sc["w_target"], "w_capped_pre": sc["w_capped"],
            "t_low": t_low, "t_low_pass": sc["t_low_pass"],
            "h_strategy": h_s, "h_regime": h_r, "health_coeff": sc["health_coeff"],
            "s0_source": getattr(r, "s0_source", v["signal.source"]),
            "ret_win": float(r.ret_win),
            "block_buy": wst["block_buy"], "force_liquidate": wst["force_liquidate"],
            "data_source": data_source,
        })
    scores = pd.DataFrame(rows)

    # ---- 第 7 步后半：账户剩余 / 行业上限（按 w_target 降序依次分配，可追溯）
    scores = scores.sort_values(["w_target", "s0"], ascending=[False, False]).reset_index(drop=True)
    cash_left = asset * cash_budget
    capped, reasons, qtys, amts, emits, reasons_sup = [], [], [], [], [], []
    details: list[str] = []
    total_used = 0.0
    n_emitted = 0
    for r in scores.itertuples(index=False):
        w_target = float(r.w_target)
        # 账户剩余：已经连最小发单额都凑不出来时，剩余额度视为 0。
        # 否则 344 元残值会「均摊」给剩下 300 多只，每只算出一个发不出的碎单，
        # 把「没钱了」误记成「碎单」（第 9 步门槛是金额判断，这里先按金额判断）。
        cash_usable = cash_left if cash_left >= min_amt else 0.0
        cash_ratio = (cash_usable / asset) if asset > 0 else 0.0
        cands = {"max_symbol_pos": max_pos, "industry_cap": industry_cap,
                 "cash_remaining": max(cash_ratio, 0.0)}
        w_final = min([w_target, *cands.values()])
        if w_target <= 0:
            reason = "zero_weight"
        elif abs(w_final - w_target) <= 1e-15:
            reason = ""
        else:
            reason = min(cands, key=lambda k: cands[k])

        # M2：组合限额门在进 order_layer 之前拦（超总仓 / 超行业 / 行业未知）。
        # DR23-01=B（2026-11-26）：max_industry_pos 是**总敞口门**，所有桶合计，
        # 故这里传 total_used（全部已用权重），不再传同桶的 ind_used。
        ind = industry_of(r.code)
        if use_trim:
            w_gated, gate = cap_weight_proportional(
                w_final, industry=ind, total_used=total_used, industry_used=total_used,
                limits=lim_eff, target_exposure=float(lim_eff["max_industry_pos"]))
            if gate is not None and gate.get("kind") == "trim":
                # 部分放行：不是拒单，权重按剩余额度削减，产物里留下削减凭证。
                w_final = w_gated
                reason = "exposure_trim"
                detail = json.dumps(gate, ensure_ascii=False)
                gate = None
        else:
            # 注意用 lim_eff 而不是 limits：档位打开但削减方式仍是 reject 时，
            # 目标敞口也必须生效（否则「开了开关照样 40%」——首版就是这么错的，
            # verify_throttle_wiring.py 的 reject 反例抓到了）。关闭时两者相等。
            w_gated, gate = cap_weight(w_final, industry=ind, total_used=total_used,
                                       industry_used=total_used, limits=lim_eff)
        detail = ""
        if gate is not None:
            gate.update({"symbol": r.code, "side": "buy", "qty": 0})
            w_final = 0.0
            reason = gate["gate"]
            detail = json.dumps(gate, ensure_ascii=False)
        else:
            w_final = w_gated

        # post_cap：在单票上限 / 总敞口门都截断完之后再乘 F。
        # 必须放在这里而不是 S_final 或 w_target 上：入选票的 s_final 中位数 0.50，
        # 乘 0.9 之后仍 > 单票上限 0.20，前置乘法会被 min() 全部吃掉（实测零影响）。
        # 也不放在 cap_weight 之前：那样整笔权重变小，总敞口门更宽松，宽松处正是风险所在。
        # R59-F4（2026-12-06）：总敞口门的记账必须用**乘 F 前**的权重（w_pre_f）。
        #   旧实现把乘 F 后的权重累计进 total_used → 门看到敞口被折减腾空，
        #   就放进下一只票把总敞口重新填满（实测 F=0.9 聚合比 0.9885，传导失效）。
        #   修正后：门与 F=1.0 用同一包络（不被折减放松），实际敞口只会更紧
        #   （0.9×target），逐票 0.9、聚合 0.9，传导连续——符合元规则 45
        #   「风险调节挂暴露层、只收紧不放大」。
        w_pre_f = w_final
        if f_apply == "post_cap":
            w_final = w_final * float(fst["f_total"])

        o = order_layer(w_capped=w_final, total_asset=asset, price=float(r.price),
                        lot=lot, min_order_amount=min_amt)
        sup = o["suppressed_reason"]
        emitted = o["emitted"]
        if gate is not None:
            sup = gate["gate"]                 # 拒单原因可查（M2 做什么 4）
            emitted = False
        elif reason == "cash_remaining" and w_final <= 0:
            sup = "cash_exhausted"          # 账户剩余 < min_order_amount，不是碎单
            emitted = False
        elif emitted and cash_left - o["amount"] - fee_for(o["amount"]) < 0:
            # M2 做什么 2：cash_after = cash - qty*price - fee，< 0 直接拒单
            g = suppressed("cash_negative", 0.0,
                           round(cash_left - o["amount"] - fee_for(o["amount"]), 2),
                           r.code, "buy", o["qty"])
            sup = "cash_negative"
            detail = json.dumps(g, ensure_ascii=False)
            emitted = False
        elif emitted and n_emitted >= top_n:
            # 第 9 步 Top-N 截断：与人工调仓的 Top-5 粒度对齐。
            # 权重已算出但本轮不发，金额不占用 cash_left（下一轮按新资产重算）。
            sup = "out_of_top_n"
            emitted = False
        if emitted:
            cash_left -= o["amount"]
            # R59-F4：post_cap 口径下敞口门记账用乘 F 前的权重（见上方 w_pre_f 注释）。
            total_used += w_pre_f if f_apply == "post_cap" else w_final
            n_emitted += 1
        capped.append(w_final)
        reasons.append(reason)
        qtys.append(o["qty"])
        amts.append(o["amount"])
        emits.append(emitted)
        reasons_sup.append(sup)
        details.append(detail)

    scores["w_capped"] = capped
    scores["cap_reason"] = reasons
    scores["qty"] = qtys
    scores["amount"] = amts
    scores["emitted"] = emits
    scores["suppressed_reason"] = reasons_sup
    scores["suppressed_detail"] = details
    scores["order_count"] = [1 if e else 0 for e in emits]
    scores["amount_target"] = scores["w_capped"] * asset

    scores = scores.sort_values(["emitted", "w_capped"], ascending=[False, False]).reset_index(drop=True)

    # 十列硬要求（P-D §七 自证 / §九）：s0, e_score, watch, f_total, s_final,
    # w_target, w_capped, qty, amount, suppressed_reason —— 字段名一字不差
    TEN = ["date", "code", "s0", "e_score", "watch", "f_total", "s_final",
           "w_target", "w_capped", "qty", "amount", "suppressed_reason"]
    extra = [c for c in scores.columns if c not in TEN]
    scores = scores[TEN + extra]

    orders = scores[["date", "code", "name", "price", "w_target", "w_capped", "amount_target",
                     "qty", "amount", "emitted", "suppressed_reason", "suppressed_detail",
                     "block_buy", "force_liquidate", "cap_reason", "f_missing"]].copy()
    orders["note"] = [
        {
            "zero_weight": "t_low 未通过或权重为 0，不建仓（不是被 2000 元门槛拦住）",
            "qty_below_lot": "不足一手（100 份），无法下单",
            "below_min_order_amount": ("账户剩余不足（第 7 步 cash_remaining 后的尾数，非碎单）"
                                       if r.cap_reason == "cash_remaining" else
                                       "碎单：成交金额 < min_order_amount"),
            "cash_exhausted": "账户剩余 < min_order_amount，本轮不再下单",
            "out_of_top_n": "权重已算出，但排在 Top-N 之外，本轮不发（与人工调仓粒度对齐）",
            "max_total_pos": "M2 组合限额：持仓总权重将超过 max_total_pos，拒单",
            "max_industry_pos": "M2 组合限额：该行业权重将超过 max_industry_pos，拒单",
            "industry_unknown": "M2 组合限额：标的行业查不到，按保守口径拒单",
            "cash_negative": "M2 现金检查：cash_after < 0，拒单",
            "": "已发单（人工执行）",
        }.get(r.suppressed_reason, "")
        for r in orders.itertuples(index=False)
    ]

    alerts = build_alerts(as_of_s, cfg)

    # ---- 数据处置留痕（2026-11-18）--------------------------------------
    # suspect 此前是 build_alerts 里的硬编码 []，accept D2 只能报「规则空过」WARN。
    # 现在由 d/verify/cross.py 真实产出；停牌剔除数也一并落盘，池宽波动可追溯。
    cc = pool_meta.get("cross_check") or {}
    alerts["suspect"] = list(cc.get("suspects") or [])
    alerts["cross_section"] = {
        "data_source": data_source,
        "pool_size": pool_meta.get("pool_size"),
        "suspended_removed": pool_meta.get("suspended_removed"),
        "suspended_note": pool_meta.get("suspended_note"),
        "cross_check_status": cc.get("status"),
        "cross_check_route": cc.get("route"),
        "cross_check_checked": cc.get("checked"),
        "cross_check_fields": cc.get("fields"),
        "cross_check_note": cc.get("note"),
        "cross_check_dropped_rows": cc.get("dropped_rows", 0),
    }

    # ---- 主动调仓（HR-109 真正接线，2026-12-03）--------------------------
    # 此前 plan_sell_down 写完后**从未被调用**（grep 只有定义），卖单一条都不产生：
    # 档位降下来只拦新钱，已买进去的仓位不动 —— 那不是风控，是自欺。
    # 这里把它接进 run_day：目标敞口低于当前敞口且超出 2pp 容差带时才产卖单。
    sell_plan = None
    if th_decision is not None:
        _pst = _portfolio_positions()
        _pos = {k: float(v) for k, v in (_pst.get("positions") or {}).items() if float(v) > 0}
        _target_exp = float(lim_eff["max_industry_pos"])
        if not _pst.get("ok"):
            sell_plan = {"act": False, "direction": "无法判定",
                         "plan": {"reason": f"持仓账本不可读，未生成卖单：{_pst.get('reason')}"}}
        elif not _pos:
            sell_plan = {"act": False, "direction": "无持仓",
                         "plan": {"reason": "账户无持仓，无需减仓"}}
        elif float(cur_exp or 0.0) > _target_exp + 1e-9:
            _px = _latest_prices(as_of_s, _pos.keys())
            _miss = [s for s in _pos if s not in _px]
            try:
                if _miss:
                    raise RebalancePlanError(f"持仓缺最新收盘价，拒绝猜价：{_miss}")
                sell_plan = plan_sell_down(
                    positions=_pos, last_prices=_px,
                    target_exposure=_target_exp, total_asset=asset,
                    current_exposure=cur_exp, lot=lot, min_order_amount=min_amt,
                    cash=_pst.get("cash"), limits=lim_eff)
            except RebalancePlanError as e:
                sell_plan = {"act": False, "direction": "无法判定",
                             "plan": {"reason": str(e)}}
        else:
            sell_plan = {"act": False, "direction": "无需减仓",
                         "plan": {"reason": (f"当前敞口 {float(cur_exp):.1%} 未高于目标 "
                                             f"{_target_exp:.1%}")}}
    sells = list((sell_plan or {}).get("orders") or [])

    # ---- 交易通道回执（HR-115）----------------------------------------
    # 只把「已发单」的买单 + 主动调仓卖单交给通道。校验不过整批抛错，不发一半。
    emitted_buys = [r for r in orders.itertuples(index=False) if bool(r.emitted)]
    tickets = [{"symbol": r.code, "side": "buy", "qty": int(r.qty),
                "price": float(r.price), "amount": float(r.amount)} for r in emitted_buys]
    tickets += [{"symbol": o["symbol"], "side": o["side"], "qty": int(o["qty"]),
                 "price": float(o["price"]), "amount": float(o["amount"])} for o in sells]

    sup_counts: dict[str, int] = {}
    for r in orders.itertuples(index=False):
        if not bool(r.emitted):
            k = (r.suppressed_reason or "unknown")
            sup_counts[k] = sup_counts.get(k, 0) + 1
    plan_stats = {
        "buy_count": len(emitted_buys),
        "buy_amount": round(sum(float(r.amount) for r in emitted_buys), 2),
        "sell_count": len(sells),
        "sell_amount": round(sum(float(o["amount"]) for o in sells), 2),
        "ticket_count": len(tickets),
        "top_n": top_n,
        "suppressed_by_reason": sup_counts,
        "note": ("买单来自九步链、卖单来自主动调仓；通道当前为 local_csv，"
                 "两份 CSV 都需人工下单，系统不会自动发出委托。"),
    }
    account = {
        "total_asset": round(float(asset), 2),
        "cash_left": round(float(cash_left), 2),
        "current_exposure": cur_exp,
        "current_exposure_disp": (f"{float(cur_exp):.1%}" if cur_exp is not None
                                  else "未知（账本无持仓或缺价，容差带未参与）"),
    }

    stamp = t_last.strftime("%Y%m%d")
    broker_snap = channel_snapshot()
    receipt = None
    if write:
        OUT_DIR.mkdir(parents=True, exist_ok=True)
        scores_path = OUT_DIR / f"{v['io.scores_prefix']}{stamp}.parquet"
        orders_path = OUT_DIR / f"{v['io.orders_prefix']}{stamp}.csv"
        alerts_path = OUT_DIR / f"{v['io.alerts_prefix']}{stamp}.json"
        sells_path = OUT_DIR / f"sells_{stamp}.csv"
        scores.to_parquet(scores_path, index=False)
        orders.to_csv(orders_path, index=False, encoding="utf-8-sig")  # BOM 让 Excel 直开不乱码；pandas 读会剥掉
        pd.DataFrame(sells, columns=["symbol", "side", "qty", "price", "amount", "note"]) \
            .to_csv(sells_path, index=False, encoding="utf-8-sig")
        alerts_path.write_text(json.dumps(alerts, ensure_ascii=False, indent=2, default=str),
                               encoding="utf-8")
        # 通道：配置坏 / live 未接入 → 这里直接抛（BrokerError），不静默降级成 CSV。
        _b = load_broker()
        receipt = _b.submit(tickets, as_of=as_of_s, ticket_file=str(orders_path))
        broker_snap = {**_b.status(), "receipt": receipt}
    else:
        scores_path = orders_path = alerts_path = sells_path = None

    snap = psnap.build_snapshot(
        as_of=as_of_s, limits=limits, limits_eff=lim_eff, throttle=th_decision,
        account=account, plan=plan_stats, broker=broker_snap,
        base=_base, holdings_n=_n, sell_plan=sell_plan, price_source=data_source)
    limits_path = psnap.write_snapshot(snap) if write else None

    return {"as_of": as_of_s, "scores": scores, "orders": orders, "alerts": alerts,
            "paths": {"scores": scores_path, "orders": orders_path, "alerts": alerts_path,
                      "sells": sells_path, "limits": limits_path},
            "e_score": est["e_score"], "f": fst, "watch": wst, "total_asset": asset,
            "cash_left": cash_left, "data_source": data_source, "pool_meta": pool_meta,
            # R48-11：档位决策以前算完就丢，界面上看不到「今天几档、目标多少、为什么」。
            # 关闭时是 None（与接线前完全一致），打开时带 level/exposure/mode/依据链。
            "throttle": th_decision,
            # 2026-12-03：主动调仓卖单、通道回执、限制/计划/分析三联快照
            "sell_plan": sell_plan, "broker": broker_snap, "receipt": receipt,
            "limits_snapshot": snap}


def build_alerts(as_of: str, cfg: dict) -> dict:
    """突变告警 + tracking 状态（P-D §五）。序列来自 etf_daily 的真实派生量。"""
    from ..f.anomaly import detect_series, load_source_tiers

    daily = pd.read_parquet(_daily_file(),
                            columns=["date", "code", "amount", "pct_chg"])
    daily["date"] = pd.to_datetime(daily["date"]).dt.normalize()
    t_end = pd.Timestamp(as_of)
    daily = daily[daily["date"] <= t_end]

    g = daily.groupby("date", sort=True)
    agg = pd.DataFrame({
        "amount_sum": g["amount"].sum(min_count=1),
        "median_pct": g["pct_chg"].median(),
        "up_cnt": g["pct_chg"].apply(lambda s: int((s > 0).sum())),
        "down_cnt": g["pct_chg"].apply(lambda s: int((s < 0).sum())),
    })
    agg["up_down_ratio"] = agg["up_cnt"] / agg["down_cnt"].replace(0, math.nan)

    tiers = load_source_tiers(cfg=cfg)
    plan = [
        ("etf_amount_sum", agg["amount_sum"], "tencent", "全市场成交额（ETF 池汇总占位）"),
        ("etf_up_down_ratio", agg["up_down_ratio"], "tencent", "涨跌家数比"),
        ("etf_median_pct", agg["median_pct"], "tdx", "ETF 池中位涨跌幅"),
    ]

    series = []
    flat = []
    for name, s, sid, desc in plan:
        tier_days = int(tiers.get(sid, _v(cfg, "anomaly.tracking_fast")))
        res = detect_series(name, s.dropna(), cfg, tier_days=tier_days, desc=desc)
        res["source_sid"] = sid
        series.append(res)
        for h in res["hits"]:
            flat.append({**h, "series": name, "source_sid": sid, "tier_days": tier_days})

    track_max = max([s["tracking"]["active_days"] for s in series], default=0)
    return {
        "as_of": as_of,
        "generated_at": dt.datetime.now().isoformat(timespec="seconds"),
        "note": "三层突变：single(|z|≥阈值) / cusum(累积≥阈值) / drift(N 日累积≥阈值)。"
                "tracking 天数取该源 registry.yaml 的档位；同 theme 快慢共存取最长。",
        "thresholds": {k.split(".", 1)[1]: _v(cfg, k) for k in (
            "anomaly.z_window", "anomaly.z_threshold", "anomaly.cusum_k", "anomaly.cusum_h",
            "anomaly.drift_n", "anomaly.drift_threshold")},
        "series": series,
        "alerts": flat,
        "tracking": {"active_days_max": track_max,
                     "per_series": {s["name"]: s["tracking"] for s in series}},
        "suspect": [],   # 占位：由 run_day 用 d/verify/cross.py 的真实结果覆盖
        "coverage_note": "as_of 当日 breadth_daily / f_daily 无覆盖时，只用 etf_daily 的派生序列"
                         "（真实数据，不编造）",
    }


def main(argv: list[str] | None = None) -> int:
    import argparse
    ap = argparse.ArgumentParser(description="P-D 风控网关：九步传导链端到端")
    ap.add_argument("--as-of", default=None, help="YYYY-MM-DD（默认 etf_daily 最后交易日）")
    ap.add_argument("--total-asset", type=float, default=None)
    ap.add_argument("--no-write", action="store_true")
    a = ap.parse_args(argv)

    res = run_day(a.as_of, a.total_asset, write=not a.no_write)
    print(f"as_of={res['as_of']}  E_score={res['e_score']}  "
          f"F_total={res['f']['f_total']} ({res['f']['f_source']})")
    print(f"池内 {len(res['scores'])} 只 | 发单 {int(res['scores']['emitted'].sum())} 只 | "
          f"占用资金 {res['total_asset'] - res['cash_left']:.2f} / {res['total_asset']:.0f}")
    print(res["orders"]["suppressed_reason"].value_counts(dropna=False).to_string())
    for k, p in res["paths"].items():
        print(f"  {k}: {p}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
