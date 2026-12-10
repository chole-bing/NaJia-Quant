# -*- coding: utf-8 -*-
"""E 模块可调参数（唯一参数入口）。

所有阈值都在这里，禁止散落在业务代码里。可选 e/config.yaml 覆盖（键名同下）。
纯 stdlib + yaml，无副作用。
"""
from __future__ import annotations

from pathlib import Path

# ---------------------------------------------------------------- 路径（全部锚定工作根内）
E_DIR = Path(__file__).resolve().parent
QUANT = E_DIR.parent
DB_PATH = E_DIR / "e.db"
OUT_DIR = E_DIR / "out"
SNAPSHOT_DIR = E_DIR / "snapshots"
FIXTURE_DIR = E_DIR / "ingest" / "_fixtures"

# 上游只读路径（只读，绝不写）
D_OUT = QUANT / "d" / "out"
DATA_DIR = QUANT / "data"
ETF_DAILY = DATA_DIR / "etf_daily.parquet"
# 通达信本地盘后包（只读外部路径；P0 §4 只禁写入，不禁读取）
TDX_VIPDOC = Path(r"E:\tongdaxinglianghuaban\vipdoc")

# ---------------------------------------------------------------- 账户（绝不混算）
ACCOUNTS = ("sim", "live")
DEFAULT_ACCOUNT = "sim"

# ---------------------------------------------------------------- 纸面记账
INIT_CAPITAL = 100_000.0
TICK = 0.001              # ETF 最小价位
SLIPPAGE_TICKS = 1        # 1 tick 滑点（买入上滑 / 卖出下滑）
COMMISSION_RATE = 0.0003  # 双边佣金
MIN_COMMISSION = 5.0      # 券商最低佣金
LIMIT_PCT_WIDE = 0.095    # 开盘涨幅 ≥ 此值视为涨停买不进（宽基 ETF，10% 限制）

# ---------------------------------------------------------------- 执行成本（内部编号 03 · 硬锁）
# 唯一权威源是 `d/config.yaml` 的 `cost:` 段（参数台那一份，locked: true）。
# 这里的值只是「读不到 d 真源时的兜底」，正常路径一定被下面覆盖。
# e/config.yaml 可以写同名键，但**必须与 d 同值**——不同值启动即 ValueError，
# 不允许"执行侧自己一套成本"和历史回测各算各的。
COST_KEYS = ("COMMISSION_RATE", "SLIPPAGE_TICKS", "MIN_COMMISSION", "INIT_CAPITAL")
D_CONFIG_YAML = QUANT / "d" / "config.yaml"


def _cost_from_d() -> dict:
    """从 d/config.yaml 读 cost 四项（唯一权威源）。读不到 → 返回空 dict，由兜底值接手。"""
    if not D_CONFIG_YAML.is_file():
        return {}
    try:
        import yaml
        doc = yaml.safe_load(D_CONFIG_YAML.read_text(encoding="utf-8")) or {}
    except Exception:                                  # noqa: BLE001  真源损坏时由 validate 兜底
        return {}
    sec = doc.get("cost") or {}
    return {k: (sec.get(k) or {}).get("default") for k in COST_KEYS
            if isinstance(sec.get(k), dict) and (sec.get(k) or {}).get("default") is not None}


_COST_D = _cost_from_d()
if _COST_D:
    INIT_CAPITAL = float(_COST_D.get("INIT_CAPITAL", INIT_CAPITAL))
    SLIPPAGE_TICKS = int(_COST_D.get("SLIPPAGE_TICKS", SLIPPAGE_TICKS))
    COMMISSION_RATE = float(_COST_D.get("COMMISSION_RATE", COMMISSION_RATE))
    MIN_COMMISSION = float(_COST_D.get("MIN_COMMISSION", MIN_COMMISSION))
COST_SOURCE = ("d/config.yaml::cost（权威源）" if _COST_D else "e/config.py 兜底常量（d 真源缺失）")

# ---------------------------------------------------------------- verdict 四档权重（P-E §3.1）
WEIGHT_COEFF = {
    "healthy": 1.0,
    "warmup": 1.0,
    "watch": 0.7,
    "degraded": 0.4,
    "broken": 0.0,
}
VERDICT_ORDER = ("broken", "degraded", "watch", "warmup", "healthy")  # 判定优先级

# ---------------------------------------------------------------- 健康度阈值
WARMUP_MIN_TRADING_DAYS = 20     # 冷启动：上线 < 20 个交易日强制 warmup
IR_WINDOW_NEAR = 20
IR_WINDOW_FAR = 60
CONSEC_WATCH = 2                 # 连亏 2–3 → watch
CONSEC_DEGRADED = 4              # 连亏 ≥4 → degraded
CONSEC_BROKEN = 7                # 连亏 ≥7 → broken
MDD_WATCH = 0.06                 # 60 日 MDD 超过 → watch
MDD_DEGRADED = 0.10              # → degraded
MDD_BROKEN = 0.20                # 硬线（与 B/C 的 Q4「MDD<20%」对齐）→ broken
IR_SLIP = 0.30                   # 60 日 IR 相对前 60 日下滑 ≥ 此值 → watch
IR_NEGATIVE = 0.0                # 20 日 IR ≤ 0 → degraded 条件之一
MDD_FLAT_EPS = 0.005             # 回撤差异小于此值视为「没恶化」，不写 reason

# ---------------------------------------------------------------- 干预队列（P-E §六）
COOLDOWN_HOURS = 4               # 同策略同类干预 4 小时内最多 1 次
DEDUP_WINDOW_HOURS = 24          # 同参数组合 24 小时内只允许 1 次
EXPIRE_HOURS = 24                # pending 超过 24 小时 → expired
MAX_AUTO_PER_DAY = 3             # 每账户每日自动干预额度
AUTO_ACTIONS = ("adjust_weight", "enable", "disable", "set_threshold", "block_buy")
FORBIDDEN_ACTIONS = ("force_liquidate", "modify_logic", "modify_factor_expr")
OCR_CHANNELS = ("ocr_screenshot", "manual_external")  # 永久不可驱动干预
DRIVING_CHANNELS = ("paper", "csv_export")
ALL_CHANNELS = DRIVING_CHANNELS + OCR_CHANNELS

# 每周强制对账（P-E §五 T-17）：paper 与 csv 持仓差异率 > 该阈值 → 暂停自动干预
RECONCILE_TOL = 0.01       # 1%
RECONCILE_ENABLED = False  # 默认关：当前没有稳定的完整交割单来源（RAISE-01 未解），
                           # 打开会天天触发「对账不通过」；接入真实交割单后置 True 或 --reconcile

# 权重调整步长（每次降权/回升幅度）
WEIGHT_STEP = 0.1
WEIGHT_FLOOR = 0.0
WEIGHT_CEIL = 1.0

# ---------------------------------------------------------------- 复盘
BASELINE_SYMBOL = "sh510300"     # 基准：沪深 300 ETF
REVIEW_SECTIONS = ("今日盈亏", "D 的判断依据", "数据变化", "策略健康度", "今日待决")


def load_overrides(path: Path | None = None) -> dict:
    """可选 e/config.yaml 覆盖（只覆盖已存在的键，不新增未知键）。"""
    p = path or (E_DIR / "config.yaml")
    if not p.exists():
        return {}
    import yaml  # 已在 venv 内（PyYAML 6.0.3）

    raw = yaml.safe_load(p.read_text(encoding="utf-8")) or {}
    known = set(globals())
    out = {}
    for k, v in raw.items():
        if k in known and k.isupper():
            out[k] = v
    return out


class Cfg:
    """运行时参数视图：默认值 + yaml 覆盖，且提供校验。"""

    def __init__(self, overrides: dict | None = None):
        self._ov = load_overrides() if overrides is None else overrides
        self.validate()

    def __getattr__(self, name: str):
        if name.startswith("_"):
            raise AttributeError(name)
        g = globals()
        if name in g:
            return self._ov.get(name, g[name])
        raise AttributeError(f"未知配置项 {name}")

    def validate(self) -> None:
        # 执行侧（e/config.yaml）与权威源（d/config.yaml::cost）必须逐项同值（内部编号 03）
        for k in COST_KEYS:
            ov = self._ov.get(k)
            if ov is None:
                continue
            try:
                same = abs(float(ov) - float(globals()[k])) < 1e-12
            except (TypeError, ValueError):
                same = False
            if not same:
                raise ValueError(
                    f"e/config.yaml 的 {k}={ov} 与权威源 d/config.yaml cost.{k}="
                    f"{globals()[k]} 不一致：成本参数只许在 d/config.yaml 改（locked），"
                    f"执行侧写同名键只能写同值")
        coeff = self.WEIGHT_COEFF
        if set(coeff) != set(WEIGHT_COEFF):
            raise ValueError(f"WEIGHT_COEFF 档位被改动：{sorted(coeff)}")
        if coeff["broken"] != 0.0:
            raise ValueError("broken 权重必须为 0（需人工恢复）")
        if coeff["warmup"] != 1.0:
            raise ValueError("warmup 权重必须为 1.0（冷启动只记录不降权）")
        if not (self.MDD_WATCH <= self.MDD_DEGRADED <= self.MDD_BROKEN):
            raise ValueError("MDD 阈值必须单调：watch ≤ degraded ≤ broken")
        if not (self.CONSEC_WATCH <= self.CONSEC_DEGRADED <= self.CONSEC_BROKEN):
            raise ValueError("连亏阈值必须单调：watch ≤ degraded ≤ broken")
        if self.WARMUP_MIN_TRADING_DAYS < 1:
            raise ValueError("WARMUP_MIN_TRADING_DAYS 必须 ≥1")


CFG = Cfg()
