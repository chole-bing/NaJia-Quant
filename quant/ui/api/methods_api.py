"""C 屏 · 方法论库与自由文本兜底（内部编号 / 内部编号）。

两条链路，各自都有「反例必须失败」的口子：

1. ``GET /api/c/methods``
   真源只有 ``c/methods/*.yaml`` 一个目录。加一个 yaml = 多一种方法论，
   不改代码、不改页面。``adapt_c._methods()`` 已经实现了读取与校验，
   这里只做**同一份数据的第二个出口**（内部编号 验收命令写的是 /api/c/methods），
   绝不复写一套解析——两份解析迟早会给出两个数。

2. ``POST /api/c/freeform`` → ``/confirm`` → ``/materialize``
   老板原话：盘感不属于任何已有方法论时，要能用大白话描述，且系统必须
   **明确标为未校验**。三步闸门写死在这里：

        draft(未校验) --confirm(人工确认)--> confirmed --materialize--> config.json

   * 未 confirmed 就 materialize → 409 ``CONFIRM_REQUIRED``（反例，必须真的拒）；
   * 骨架里缺必需槽位 → 422 ``SKELETON_INCOMPLETE`` 并点名缺哪几个；
   * 每一步都落盘到 ``c/drafts/<draft_id>.json``，回读一致才算数。

为什么不把自由文本直接喂给回测：识别规则是关键词匹配，不是理解。
把「我觉得要涨」翻译成「满仓买入 510300」再直接下单，是这套系统里最贵的错误。
"""
from __future__ import annotations

import json
import os
import re
import time
import uuid
from datetime import datetime
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

ROOT = Path(__file__).resolve().parents[2]          # quant/
DRAFTS_DIR = ROOT / "c" / "drafts"
METHODS_DIR = ROOT / "c" / "methods"

# 骨架里必须有值的槽位。缺一个就不许 materialize。
REQUIRED_SLOTS = ("pool", "entry", "exit", "sizing")


# ---------------------------------------------------------------------------
# 一、方法论库
# ---------------------------------------------------------------------------
def get_methods(_params: Optional[Dict[str, Any]] = None,
                _payload: Optional[Dict[str, Any]] = None) -> Dict[str, Any]:
    """读 c/methods/*.yaml。数量与内容全部来自磁盘，页面不许硬编码。"""
    from api import adapt_c            # 同目录；延迟导入避免循环

    methods = adapt_c._methods()
    files = sorted(p.name for p in METHODS_DIR.glob("*.yaml")) if METHODS_DIR.is_dir() else []
    bad = [m["id"] for m in methods if m.get("errors")]
    if not methods:
        return {
            "_source": "empty",
            "_unavailable": True,
            "reason": "c/methods/ 下没有可解析的 yaml",
            "count": 0,
            "methods": [],
            "files": files,
        }
    return {
        "_source": "real",
        "count": len(methods),
        "methods": methods,
        "files": files,
        "files_n": len(files),
        "invalid": bad,
        "dir": "c/methods",
        "note": "加一种方法论 = 加一个 yaml；invalid 非空表示该 yaml 字段不全（页面会显式标红）",
        "as_of": datetime.fromtimestamp(
            max((p.stat().st_mtime for p in METHODS_DIR.glob("*.yaml")), default=time.time())
        ).strftime("%Y-%m-%d %H:%M:%S") if METHODS_DIR.is_dir() else None,
    }


# ---------------------------------------------------------------------------
# 二、自由文本 → 策略骨架
# ---------------------------------------------------------------------------
# 每条规则都带 id，产出物里回填 rule_id，这样「哪个词被认成了入场」可回溯。
# 认不出来就留空并进 unresolved —— 不猜。
_ENTRY_RULES: List[Tuple[str, str, str]] = [
    ("E-BREAKOUT", r"突破|新高|创新高", "post_close > rolling_max(high, lookback)"),
    ("E-CROSS", r"金叉|上穿|穿越均线", "CROSS(MA(close, fast), MA(close, slow))"),
    ("E-PULLBACK", r"回调|回踩|缩量回撤", "close 回踩 MA(close, fast) 且不破 MA(close, slow)"),
    ("E-VOLUME", r"放量|量能放大|成交量放大", "volume > MA(volume, 5) * 1.5"),
]
_EXIT_RULES: List[Tuple[str, str, str]] = [
    # r77（内部编号 增强）：补「跌破 N 日低点」——此前 X-MA 只认「跌破 N 日线」，
    # 「跌破 10 日低点卖出」这类大白话整句漏识别进 unresolved。
    ("X-LOW", r"跌破\s*(\d+)\s*日?\s*低点", "close < rolling_min(low, exit_lookback)"),
    ("X-MA", r"跌破\s*(\d+)?\s*日?线|跌破均线", "close < MA(close, exit_ma)"),
    ("X-STOP", r"止损", "close <= entry_price * (1 - stop_loss_pct)"),
    ("X-TAKE", r"止盈|目标价", "close >= entry_price * (1 + take_profit_pct)"),
]
_POOL_WORDS = {
    "沪深300": "HS300", "中证500": "ZZ500", "创业板": "CYB", "科创": "KC50",
    "红利": "DIV", "ETF": "ETF", "上证50": "SZ50",
}
_CODE_RE = re.compile(r"\b(\d{6})\.(SH|SZ|BJ)\b", re.I)
_PCT_RE = re.compile(r"(\d+(?:\.\d+)?)\s*%")
_CHENG_RE = re.compile(r"([一二三四五六七八九1-9])\s*成")


def _sizing(text: str) -> Tuple[Optional[float], List[Dict[str, Any]]]:
    if re.search(r"满仓|全仓", text):
        return 1.0, [{"rule_id": "S-FULL", "matched": "满仓"}]
    if re.search(r"半仓", text):
        return 0.5, [{"rule_id": "S-HALF", "matched": "半仓"}]
    m = _CHENG_RE.search(text)
    if m:
        cn = "一二三四五六七八九"
        v = m.group(1)
        n = cn.index(v) + 1 if v in cn else int(v)
        return round(n / 10.0, 2), [{"rule_id": "S-CHENG", "matched": m.group(0)}]
    m = re.search(r"仓位\s*(?:不超过|至多|最多)?\s*(\d+(?:\.\d+)?)\s*%", text)
    if m:
        return round(float(m.group(1)) / 100.0, 4), [{"rule_id": "S-PCT", "matched": m.group(0)}]
    # r77（内部编号 增强）：「不超过 20%」「≤30%」这类不带「仓位」前缀的说法
    m = re.search(r"(?:不超过|至多|最多)\s*(\d+(?:\.\d+)?)\s*%", text)
    if m:
        return round(float(m.group(1)) / 100.0, 4), [{"rule_id": "S-PCT-CAP", "matched": m.group(0)}]
    return None, []


def _stop(text: str) -> Tuple[Optional[float], List[Dict[str, Any]]]:
    m = re.search(r"止损\s*(\d+(?:\.\d+)?)\s*%", text)
    if m:
        return round(float(m.group(1)) / 100.0, 4), [{"rule_id": "R-STOP", "matched": m.group(0)}]
    return None, []


def _pool(text: str) -> Tuple[Optional[List[str]], List[Dict[str, Any]], List[str]]:
    codes = [c[0] + "." + c[1].upper() for c in _CODE_RE.findall(text)]
    words = [v for k, v in _POOL_WORDS.items() if k in text]
    unresolved = []
    if words and not codes:
        # 说得出板块名、说不出代码：不许替老板挑标的，标出来让人补。
        unresolved.append("标的池只说了板块（{0}），没有具体代码：请补 6 位代码或到标的池页选".format(
            "、".join(sorted(set(words)))))
    if not codes:
        return None, [], unresolved
    return codes, [{"rule_id": "P-CODE", "matched": "、".join(codes)}], unresolved


def parse_freeform(text: str) -> Dict[str, Any]:
    """把大白话翻译成骨架。规则是关键词匹配，产出必须带 unverified。"""
    text = (text or "").strip()
    if len(text) < 6:
        raise ValueError("盘感描述太短（<6 字）：至少写清「买什么、什么时候买、什么时候卖」")

    mapped: List[Dict[str, Any]] = []
    unresolved: List[str] = []

    pool, pm, pu = _pool(text)
    mapped += [{"field": "pool", **m} for m in pm]
    unresolved += pu

    entry = None
    for rid, pat, expr in _ENTRY_RULES:
        m = re.search(pat, text)
        if m:
            entry = expr
            mapped.append({"field": "entry", "rule_id": rid, "matched": m.group(0)})
            break
    if not entry:
        unresolved.append("入场条件没认出来：用「突破/金叉/回调/放量」这类词描述一次")

    exit_ = None
    for rid, pat, expr in _EXIT_RULES:
        m = re.search(pat, text)
        if m:
            exit_ = expr
            mapped.append({"field": "exit", "rule_id": rid, "matched": m.group(0)})
            break
    if not exit_:
        unresolved.append("出场条件没认出来：写「跌破 N 日线」或「止损 N%」")

    sizing, sm = _sizing(text)
    mapped += [{"field": "sizing", **m} for m in sm]
    if sizing is None:
        unresolved.append("仓位没认出来：写「满仓/半仓/三成/仓位 20%」")

    stop, stm = _stop(text)
    mapped += [{"field": "stop_loss_pct", **m} for m in stm]

    skeleton = {
        "pool": pool,
        "entry": entry,
        "exit": exit_,
        "sizing": sizing,
        "stop_loss_pct": stop,
        "timeframe": "1d" if re.search(r"日线|每天|每日", text) else None,
    }
    missing = [k for k in REQUIRED_SLOTS if skeleton.get(k) in (None, "")]
    return {
        "skeleton": skeleton,
        "mapped": mapped,
        "unresolved": unresolved,
        "missing_required": missing,
        # 两个字段是这一整套的重点，页面必须把它渲染成红标
        "source": "自由文本",
        "unverified": True,
        "recognizer": "keyword-rules/v1（不是语义理解，认错是常态，务必人工核）",
    }


def _draft_path(draft_id: str) -> Path:
    return DRAFTS_DIR / "{0}.json".format(draft_id)


def _read_draft(draft_id: str) -> Dict[str, Any]:
    p = _draft_path(draft_id)
    if not p.is_file():
        raise ValueError("草稿不存在：{0}".format(draft_id))
    return json.loads(p.read_text(encoding="utf-8-sig"))


def _write_draft(doc: Dict[str, Any]) -> Path:
    DRAFTS_DIR.mkdir(parents=True, exist_ok=True)
    p = _draft_path(doc["draft_id"])
    tmp = p.with_suffix(".json.tmp")
    tmp.write_text(json.dumps(doc, ensure_ascii=False, indent=1), encoding="utf-8")
    os.replace(tmp, p)
    return p


def post_freeform(_params: Optional[Dict[str, Any]] = None,
                  payload: Optional[Dict[str, Any]] = None) -> Dict[str, Any]:
    """POST /api/c/freeform  {text}  → 落 c/drafts/<id>.json，status=draft。"""
    body = payload or {}
    text = str(body.get("text") or "").strip()
    parsed = parse_freeform(text)                 # 太短 → ValueError → 400

    draft_id = "FF-{0}-{1}".format(datetime.now().strftime("%Y%m%d-%H%M%S"),
                                   uuid.uuid4().hex[:4])
    doc = {
        "schema": "njquant.freeform_draft/v1",
        "draft_id": draft_id,
        "created_at": datetime.now().isoformat(timespec="seconds"),
        "status": "draft",                         # draft → confirmed → materialized
        "input_text": text,
        **parsed,
        "gate": {
            "can_backtest": False,
            "blocked_reason": "未校验的自由文本产物，必须先人工确认再落 config",
            "next": ["confirm", "materialize"],
        },
    }
    path = _write_draft(doc)
    back = _read_draft(draft_id)                   # 回读一致才算写入成功
    if back.get("skeleton") != doc["skeleton"]:
        raise RuntimeError("草稿回读与写入不一致：{0}".format(draft_id))
    return {
        "_source": "real",
        "draft_id": draft_id,
        "path": str(path.relative_to(ROOT)).replace("\\", "/"),
        "status": "draft",
        "unverified": True,
        "skeleton": doc["skeleton"],
        "mapped": doc["mapped"],
        "unresolved": doc["unresolved"],
        "missing_required": doc["missing_required"],
        "gate": doc["gate"],
        "note": "产物标 unverified，不许直接进回测；下一步 POST /api/c/freeform/confirm",
    }


def post_confirm(_params: Optional[Dict[str, Any]] = None,
                 payload: Optional[Dict[str, Any]] = None) -> Dict[str, Any]:
    """POST /api/c/freeform/confirm  {draft_id, confirmed_by} —— 人工确认第一步。"""
    body = payload or {}
    draft_id = str(body.get("draft_id") or "")
    by = str(body.get("confirmed_by") or "").strip()
    if not draft_id:
        raise ValueError("缺少 draft_id")
    if not by:
        raise ValueError("缺少 confirmed_by：谁确认的必须落名字，匿名确认等于没人确认")

    doc = _read_draft(draft_id)
    if doc.get("missing_required"):
        raise ValueError("骨架缺必需槽位 {0}，补齐后才能确认".format(doc["missing_required"]))
    doc["status"] = "confirmed"
    doc["confirmed_by"] = by
    doc["confirmed_at"] = datetime.now().isoformat(timespec="seconds")
    doc["gate"] = {"can_backtest": False,
                   "blocked_reason": "已确认但尚未落 config，下一步 materialize",
                   "next": ["materialize"]}
    _write_draft(doc)
    return {"_source": "real", "draft_id": draft_id, "status": "confirmed",
            "confirmed_by": by, "next": "POST /api/c/freeform/materialize"}


def post_materialize(_params: Optional[Dict[str, Any]] = None,
                     payload: Optional[Dict[str, Any]] = None) -> Dict[str, Any]:
    """POST /api/c/freeform/materialize  {draft_id} —— 第三步：落 config 并校验。

    未 confirmed 一律拒（409），这是「自由文本不许直接进回测」的机械保证。
    """
    body = payload or {}
    draft_id = str(body.get("draft_id") or "")
    if not draft_id:
        raise ValueError("缺少 draft_id")
    doc = _read_draft(draft_id)

    if doc.get("status") != "confirmed":
        return {
            "ok": False,
            "http": 409,
            "error_code": "CONFIRM_REQUIRED",
            "message": "草稿 {0} 当前 status={1}，必须先人工确认（/confirm）才能落 config".format(
                draft_id, doc.get("status")),
            "current_status": doc.get("status"),
        }

    sk = doc.get("skeleton") or {}
    missing = [k for k in REQUIRED_SLOTS if sk.get(k) in (None, "")]
    if missing:
        return {
            "ok": False, "http": 422, "error_code": "SKELETON_INCOMPLETE",
            "message": "骨架缺 {0}，拒绝落 config".format(missing), "missing": missing,
        }

    # 校验：数值槽位必须在业务区间内（越界不许静默截断）
    sizing = float(sk["sizing"])
    if not 0 < sizing <= 1.0:
        return {"ok": False, "http": 422, "error_code": "SLOT_OUT_OF_RANGE",
                "message": "sizing={0} 不在 (0, 1] 内".format(sizing)}
    stop = sk.get("stop_loss_pct")
    if stop is not None and not 0 < float(stop) <= 0.5:
        return {"ok": False, "http": 422, "error_code": "SLOT_OUT_OF_RANGE",
                "message": "stop_loss_pct={0} 不在 (0, 0.5] 内".format(stop)}

    # 落盘位置刻意放在 c/drafts/<id>/ 而不是 c/work/<id>/：
    # C 屏「③ 预览」默认取 c/work/*/config.json 里 mtime 最新的那份，
    # 自由文本产物若写进 c/work，会把用户当前问答的预览顶掉（实测 内部编号 发生）。
    # 未校验的东西不该抢正式预览的位置。
    out_dir = DRAFTS_DIR / draft_id
    out_dir.mkdir(parents=True, exist_ok=True)
    cfg = {
        "schema": "njquant.config/v1",
        "package": draft_id,
        "rank": "draft",
        "source": "自由文本",
        "unverified": False,
        "confirmed_by": doc.get("confirmed_by"),
        "slots": {k: {"value": v, "source": "freeform:{0}".format(doc["draft_id"])}
                  for k, v in sk.items() if v is not None},
        "mapped": doc.get("mapped"),
    }
    cfg_path = out_dir / "config.json"
    cfg_path.write_text(json.dumps(cfg, ensure_ascii=False, indent=1), encoding="utf-8")
    back = json.loads(cfg_path.read_text(encoding="utf-8-sig"))
    if back["slots"] != cfg["slots"]:
        raise RuntimeError("config 回读不一致：{0}".format(cfg_path))

    doc["status"] = "materialized"
    doc["config_path"] = str(cfg_path.relative_to(ROOT)).replace("\\", "/")
    doc["gate"] = {"can_backtest": True,
                   "blocked_reason": None,
                   "next": ["回测（仍是 draft 包，出包前需过五闸门）"]}
    _write_draft(doc)
    return {
        "_source": "real",
        "draft_id": draft_id,
        "status": "materialized",
        "config_path": doc["config_path"],
        "slots_n": len(cfg["slots"]),
        "note": "已落 config 且回读一致；rank=draft，真实下单仍需人工执行",
    }
