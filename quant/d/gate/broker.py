# -*- coding: utf-8 -*-
"""交易通道适配层（HR-115 · 2026-12-03）。

## 前因（为什么现在才做）

这套系统从第一天起就只做「算」：九步链算出 w_capped → qty → amount，落到
`d/out/orders_YYYYMMDD.csv`，note 写死 `已发单（人工执行）`。**从来没有「把指令交给谁」
这个抽象**。于是每次讨论「接券商」都只能去改 run_day，而 run_day 属于分数链代码区，
改它就有把风控/打分一起改坏的风险。

老板 2026-12-03 原话：「这套系统我还没设计通往实盘的交易通道，现预留好通道即可。」
所以本次**不接任何真实券商**，只把「发单终点」抽成接口，让将来接通道变成换一个实现类，
不改分数链一行。

## 三种实现

| channel    | 现状 | submit 行为 | 会不会碰真钱 |
|------------|------|-------------|--------------|
| `local_csv`| 现行 | 回执 + 写 `exec_receipt_*.json`，execution=`manual` | 不会 |
| `live`     | 占位 | **直接抛 `BrokerNotConfigured`**，附接入清单 | 不会（因为根本发不出去） |
| 未来适配器 | 未实现 | 实现 `submit/cancel/query_cash/query_positions` 后把 `live.adapter` 指过去 | 会 |

## 三条硬纪律

1. **未配置就报错，绝不静默降级**。`channel=live` 但没配 adapter 时必须抛错；
   若在这里「贴心地」退回 local_csv，界面会显示「已发单」而实际上单子从未离开本机——
   这是本项目最贵的一类洞（账本自洽 ≠ 产品可用）。
2. **提交前逐笔校验**，qty/amount 非正、side 不在 buy/sell、缺 symbol → 抛 `BrokerError`，
   不跳过、不记 warning 继续。金融软件不许「尽量发」。
3. **回执落盘可回读**。每次 submit 写一份回执 JSON（通道、笔数、金额、执行方式、
   时间、配置指纹），看板读它，而不是读内存。

配置真源：`d/gate/broker_config.json`。缺文件/缺字段/枚举非法一律抛错。
"""
from __future__ import annotations

import hashlib
import json
from datetime import datetime
from pathlib import Path
from typing import Any, Iterable

QUANT = Path(__file__).resolve().parents[2]
CFG_PATH = Path(__file__).resolve().parent / "broker_config.json"
OUT_DIR = QUANT / "d" / "out"

CHANNELS = ("local_csv", "live")
SIDES = ("buy", "sell")

#: 接实盘时必须逐项落实的清单。它同时是报错文案与看板展示内容——
#: 两边共用一份，避免「错误的提示说还差 A，看板说还差 B」。
LIVE_CHECKLIST = (
    "选定券商并拿到其官方下单 API/SDK（不得用非官方接口）",
    "在 broker_config.json 的 live.adapter 填适配器模块路径",
    "填 live.endpoints（下单/撤单/查持仓/查资金四个地址）",
    "填 live.credentials_env（密钥只放环境变量，不写进仓库）",
    "实现 Broker 协议的 submit / cancel / query_cash / query_positions 四个方法",
    "过一遍 scripts/verify_trade_channel.py 的实盘反例（未配置必须抛错）",
    "老板书面裁定「允许真实下单」并把 live.enabled 置 true",
)


class BrokerError(RuntimeError):
    """通道层硬失败：配置错、票据非法。绝不降级。"""


class BrokerNotConfigured(BrokerError):
    """实盘通道尚未接入。带 missing 清单，供界面与报告直接引用。"""

    def __init__(self, message: str, missing: Iterable[str] = LIVE_CHECKLIST):
        super().__init__(message)
        self.missing = list(missing)


def _sha8(text: str) -> str:
    return hashlib.sha256(text.encode("utf-8")).hexdigest()[:8]


def _now() -> str:
    return datetime.now().strftime("%Y-%m-%dT%H:%M:%S")


def load_config(path: str | Path | None = None) -> dict:
    """读通道配置。缺文件/缺字段 → 抛错（与 limits.load_limits 同纪律）。"""
    p = Path(path) if path else CFG_PATH
    if not p.is_file():
        raise BrokerError(f"通道配置不存在：{p}（缺它就不知道单子该交给谁）")
    try:
        doc = json.loads(p.read_text(encoding="utf-8"))
    except json.JSONDecodeError as e:
        raise BrokerError(f"{p} 不是合法 JSON：{e}") from e
    if "channel" not in doc:
        raise BrokerError(f"{p} 缺少 channel 字段")
    if doc["channel"] not in CHANNELS:
        raise BrokerError(f"channel 只允许 {CHANNELS}，读到 {doc['channel']!r}")
    if doc["channel"] == "live" and "live" not in doc:
        raise BrokerError(f"{p} channel=live 但没有 live 段")
    return doc


def validate_tickets(tickets: list[dict]) -> list[dict]:
    """逐笔校验。任何一笔不合法 → 整批抛错（不许「发一半」）。"""
    out = []
    for i, t in enumerate(tickets):
        sym = str(t.get("symbol") or "").strip()
        side = str(t.get("side") or "").strip().lower()
        try:
            qty = int(t.get("qty"))
        except (TypeError, ValueError):
            raise BrokerError(f"第 {i + 1} 笔 qty 非整数：{t.get('qty')!r}（symbol={sym or '?'}）")
        try:
            amount = float(t.get("amount"))
        except (TypeError, ValueError):
            raise BrokerError(f"第 {i + 1} 笔 amount 非数值：{t.get('amount')!r}（symbol={sym or '?'}）")
        if not sym:
            raise BrokerError(f"第 {i + 1} 笔缺 symbol")
        if side not in SIDES:
            raise BrokerError(f"第 {i + 1} 笔 side 非法：{side!r}（只允许 buy/sell）")
        if qty <= 0:
            raise BrokerError(f"第 {i + 1} 笔 qty 非正：{qty}（symbol={sym}）")
        if amount <= 0:
            raise BrokerError(f"第 {i + 1} 笔 amount 非正：{amount}（symbol={sym}）")
        out.append({"symbol": sym, "side": side, "qty": qty,
                    "price": float(t.get("price") or 0.0), "amount": amount,
                    "order_id": t.get("order_id")})
    return out


class LocalCsvBroker:
    """现行通道：本机 CSV + 人工下单。submit 只出回执，不下单。"""

    channel = "local_csv"
    live = False
    execution = "manual"

    def __init__(self, cfg: dict, out_dir: Path | None = None):
        self.cfg = cfg
        self.out_dir = Path(out_dir) if out_dir else OUT_DIR

    def status(self) -> dict:
        return {
            "channel": self.channel,
            "live": False,
            "configured": True,
            "execution": self.execution,
            "adapter": None,
            "label": "本机 CSV（人工下单）",
            "note": ("指令落 d/out/orders_*.csv，由人拿到券商 App/柜台下单。"
                     "系统不会自动发出任何委托。"),
            "missing": [],
            "config_sha8": _sha8(json.dumps(self.cfg, sort_keys=True, ensure_ascii=False)),
        }

    def submit(self, tickets: list[dict], *, as_of: str, ticket_file: str | None = None) -> dict:
        rows = validate_tickets(tickets)
        receipt = {
            "at": _now(),
            "as_of": as_of,
            "channel": self.channel,
            "live": False,
            "execution": self.execution,
            "accepted": len(rows),
            "rejected": 0,
            "amount": round(sum(r["amount"] for r in rows), 2),
            "ticket_file": ticket_file,
            "instruction": ("打开 orders_%s.csv 逐笔人工下单；成交后到看板「成交导入」登记，"
                            "否则持仓口径不会更新（容差带与主动调仓会按旧持仓算）。"
                            % as_of.replace("-", "")),
            **self.status(),
        }
        self.out_dir.mkdir(parents=True, exist_ok=True)
        p = self.out_dir / f"exec_receipt_{as_of.replace('-', '')}.json"
        p.write_text(json.dumps(receipt, ensure_ascii=False, indent=2), encoding="utf-8")
        receipt["receipt_file"] = str(p)
        return receipt

    def cancel(self, order_id: str) -> dict:
        raise BrokerError("local_csv 通道没有委托可撤：单子在券商侧，需人工撤单")

    def query_cash(self) -> float | None:
        return None

    def query_positions(self) -> dict[str, int] | None:
        return None


class LiveBroker:
    """实盘通道占位。没配 adapter 时 submit 必抛错，不降级。"""

    channel = "live"
    live = True
    execution = "auto"

    def __init__(self, cfg: dict):
        self.cfg = cfg
        live = cfg.get("live") or {}
        self.enabled = bool(live.get("enabled"))
        self.adapter = live.get("adapter")
        self.endpoints = live.get("endpoints") or {}
        self.credentials_env = live.get("credentials_env") or []
        self._missing = self._compute_missing(live)

    def _compute_missing(self, live: dict) -> list[str]:
        miss = []
        if not self.enabled:
            miss.append("live.enabled=false（老板尚未书面裁定允许真实下单）")
        if not self.adapter:
            miss.append("live.adapter 为空（没有具体券商适配器）")
        for k in ("order", "cancel", "positions", "cash"):
            if not self.endpoints.get(k):
                miss.append(f"live.endpoints.{k} 未配置")
        if not self.credentials_env:
            miss.append("live.credentials_env 为空（密钥来源未声明）")
        return miss

    def status(self) -> dict:
        return {
            "channel": self.channel,
            "live": True,
            "configured": not self._missing,
            "execution": self.execution,
            "adapter": self.adapter,
            "label": "券商实盘通道（未接入）" if self._missing else "券商实盘通道",
            "note": ("通道已声明为 live，但尚未接入；任何发单尝试都会硬失败。"
                     if self._missing else "实盘适配器已配置。"),
            "missing": list(self._missing),
            "checklist": list(LIVE_CHECKLIST),
            "config_sha8": _sha8(json.dumps(self.cfg, sort_keys=True, ensure_ascii=False)),
        }

    def submit(self, tickets: list[dict], *, as_of: str, ticket_file: str | None = None) -> dict:
        validate_tickets(tickets)
        raise BrokerNotConfigured(
            "实盘通道未接入，拒绝发单。缺：" + "；".join(self._missing),
            missing=self._missing,
        )

    def cancel(self, order_id: str) -> dict:
        raise BrokerNotConfigured("实盘通道未接入，无单可撤", missing=self._missing)

    def query_cash(self) -> float | None:
        raise BrokerNotConfigured("实盘通道未接入，无法查询资金", missing=self._missing)

    def query_positions(self) -> dict[str, int] | None:
        raise BrokerNotConfigured("实盘通道未接入，无法查询持仓", missing=self._missing)


def load_broker(cfg_path: str | Path | None = None,
                out_dir: Path | None = None) -> Any:
    """按配置建通道对象。只建对象、不发单。"""
    cfg = load_config(cfg_path)
    if cfg["channel"] == "local_csv":
        return LocalCsvBroker(cfg, out_dir=out_dir)
    return LiveBroker(cfg)


def channel_snapshot(cfg_path: str | Path | None = None) -> dict:
    """给看板/产物用的只读快照。配置坏了也返回可展示的 error，不炸整个页面。"""
    try:
        b = load_broker(cfg_path)
        return b.status()
    except BrokerError as e:
        return {"channel": None, "live": None, "configured": False,
                "label": "通道配置错误", "note": str(e), "missing": [str(e)],
                "error": str(e)}
