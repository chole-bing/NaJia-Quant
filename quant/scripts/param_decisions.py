# -*- coding: utf-8 -*-
"""参数「为什么是这个值」的决策依据解析（R32-04）。

背景：审核方实测 params_lineage.json 69/69 有 source_file+locator，但 0/69 的
basis 指向裁定/决策记录（basis 全是「P-D §五」这类契约章节）→ 参数页答不出
「为什么是这个值」，看板六维「参数说明」只能给 2 分，硬规则「任一维 ≤2 分不得
推进 round」被这一格卡死。

本模块只做一件事：给每个参数算出 `decision_ref` + `basis_kind` + 可选
`decision_quote`，由 scripts/build_params_lineage.py 在生成血缘表时调用
（不另造第四份真源，也不手改生成物）。

三档口径（与 issues_33.json·R32-04 一致）：
  decision            该值能追到一次真实裁定：老板裁定 HR-xx（human_rulings.json）、
                      驱动裁定 DRxx-yy（state/loop/ruling_*.json 的 decision_id）、
                      或契约里的「定夺 W-n」条目（_AGENT-LOOP/contracts 内可逐字搜到）。
  contract_only       无裁定，但值被契约条款钉死（locked=true 且 basis 引契约/参数表）：
                      这类不是「随手默认值」，改它要重走契约，故单列。
  default_undeclared  既无裁定也非契约钉死 = 现行默认值，没有人声明过理由。
                      decision_ref 固定写「未裁定·默认值」——**不许编造 HR/DR id**，
                      编造的 id 比空着更坏（审核方无法复核，等于伪造证据）。

硬约束：CURATED 里每条 `quote` 必须能在对应裁定的原文里逐字搜到（verify_quotes），
搜不到直接抛错——这条保证「decision 类」不是人手写上去的字符串，而是可机检的引用。
"""
from __future__ import annotations

import glob
import json
import re
from pathlib import Path
from typing import Any, Dict, List, Tuple

QUANT = Path(__file__).resolve().parents[1]
ROOT = QUANT.parent
HR_PATH = QUANT / "state" / "loop" / "human_rulings.json"
RULING_GLOB = str(QUANT / "state" / "loop" / "ruling_*.json")
CONTRACTS = ROOT / "_AGENT-LOOP" / "contracts"

REF_UNDECLARED = "未裁定·默认值"

# 参数 → (裁定 id, 原文引用片段, 一句话理由)
# 只收能逐字回搜的条目；grep 出来但只是「顺带提到参数名」的裁定一律不收
# （例如 HR-17 只是把 t_low/max_symbol_pos 归进 impact=global 分组，不是定值依据；
#   HR-13 里的 `source=stub` 是统计口径，不是 signal.source 的取值裁定）。
CURATED: Dict[str, Tuple[str, str, str]] = {
    "chain.t_low": (
        "W-1",
        "定夺（W-1）：t_low 是准入门槛",
        "P-D §五 定夺 W-1 明确 t_low 与 H 折减职责不同、折减后不再判第二次；0.26 取自该定夺",
    ),
    "gates.T_MIN": (
        "HR-03",
        "复核方抽查 T_MIN/PBO_MAX/CORR_MAX/DSR_MIN/G4_N_MIN 五条在 P0 §2 决策表逐字可搜",
        "阈值原文出自 P0 §2 决策表，HR-03 要求 basis 直指该表并已逐字核对",
    ),
    "gates.PBO_MAX": (
        "HR-03",
        "复核方抽查 T_MIN/PBO_MAX/CORR_MAX/DSR_MIN/G4_N_MIN 五条在 P0 §2 决策表逐字可搜",
        "阈值原文出自 P0 §2 决策表，HR-03 要求 basis 直指该表并已逐字核对",
    ),
    "gates.CORR_MAX": (
        "HR-03",
        "复核方抽查 T_MIN/PBO_MAX/CORR_MAX/DSR_MIN/G4_N_MIN 五条在 P0 §2 决策表逐字可搜",
        "阈值原文出自 P0 §2 决策表，HR-03 要求 basis 直指该表并已逐字核对",
    ),
    "gates.DSR_MIN": (
        "HR-03",
        "复核方抽查 T_MIN/PBO_MAX/CORR_MAX/DSR_MIN/G4_N_MIN 五条在 P0 §2 决策表逐字可搜",
        "阈值原文出自 P0 §2 决策表，HR-03 要求 basis 直指该表并已逐字核对",
    ),
    "gates.G4_N_MIN": (
        "HR-03",
        "复核方抽查 T_MIN/PBO_MAX/CORR_MAX/DSR_MIN/G4_N_MIN 五条在 P0 §2 决策表逐字可搜",
        "阈值原文出自 P0 §2 决策表，HR-03 要求 basis 直指该表并已逐字核对",
    ),
    "events.w_min": (
        "HR-15",
        "events.w_min 在事件权重计算后加下限钳制",
        "HR-15 裁定 w_min 的语义是「计算后钳制 max(w,w_min)」，值随该语义落地",
    ),
    "levels.enforce_monotone": (
        "HR-15",
        "enforce_monotone 改为 True 才校验",
        "HR-15 裁定开关语义改为「True 才校验」，默认 False 由此而来",
    ),
    "watchlist.blacklist_block_buy": (
        "HR-15",
        "改为读 cfg['watchlist']['blacklist_block_buy'|'blacklist_force_liquidate']['default']",
        "HR-15 裁定该开关不再写死、改读 config 默认值",
    ),
    "watchlist.blacklist_force_liquidate": (
        "HR-15",
        "改为读 cfg['watchlist']['blacklist_block_buy'|'blacklist_force_liquidate']['default']",
        "HR-15 裁定该开关不再写死、改读 config 默认值（HR-30 只推迟了它的验证，不改取值）",
    ),
    "anomaly.sources_registry": (
        "HR-15",
        "anomaly.sources_registry 改读 config（默认 34 源 vs 指到探测文件 1 源）",
        "HR-15 裁定改读 config，34 源是裁定里写明的默认值",
    ),
    "signal.exclude_cross_border": (
        "HR-29",
        "两条幽灵 signal.exclude_cross_border / exclude_qdii_name 在三个真源里都不存在",
        "HR-29 裁定「跨境标的彻底删除」，这两个幽灵参数保留值仅为兼容旧键，取值不再生效",
    ),
    "signal.exclude_qdii_name": (
        "HR-29",
        "两条幽灵 signal.exclude_cross_border / exclude_qdii_name 在三个真源里都不存在",
        "HR-29 裁定「跨境标的彻底删除」，这两个幽灵参数保留值仅为兼容旧键，取值不再生效",
    ),
}

_CONTRACT_BASIS = re.compile(r"(P0|P-[A-Z]|契约|参数表|唯一真源|主表)")


def _norm(s: str) -> str:
    return re.sub(r"\s+", "", s or "")


def load_registry() -> Dict[str, Dict[str, str]]:
    """裁定/决策登记簿：id → {kind, text}。只收真实存在的，找不到就是找不到。"""
    reg: Dict[str, Dict[str, str]] = {}

    try:
        # r43 修复（C43 FUNC-08 发现）：human_rulings.json 带 BOM，`utf-8` 解码 json.loads
        # 抛 ValueError 后被 except 静默吞掉 → 登记簿缺全部 HR-* 条目 → decision 类参数
        # 被假报「疑似编造」（10 条假红）。改 utf-8-sig 并保留异常上抛语义：读不到文件
        # 照旧 pass（文件可选），但解码失败不再是静默兜底。
        hr = json.loads(HR_PATH.read_text(encoding="utf-8-sig"))
        for r in hr.get("rulings") or []:
            rid = str(r.get("id") or "")
            if rid:
                reg[rid] = {"kind": "human_ruling", "text": json.dumps(r, ensure_ascii=False)}
    except OSError:
        pass

    for f in sorted(glob.glob(RULING_GLOB)):
        try:
            d = json.loads(Path(f).read_text(encoding="utf-8-sig"))
        except (OSError, ValueError):
            continue
        for r in d.get("rulings") or []:
            rid = str(r.get("decision_id") or "")
            if rid:
                reg[rid] = {"kind": "driver_ruling", "text": json.dumps(r, ensure_ascii=False)}
        # 没有 decision_id 的老裁定：用 DR<round>-<issue_id> 兜底，仍可回搜
        for r in d.get("rulings") or []:
            if not r.get("decision_id") and r.get("issue_id"):
                rid = f"DR{d.get('round')}-{r['issue_id']}"
                reg[rid] = {"kind": "driver_ruling", "text": json.dumps(r, ensure_ascii=False)}

    for f in sorted(glob.glob(str(CONTRACTS / "**" / "*.md"), recursive=True)):
        try:
            text = Path(f).read_text(encoding="utf-8", errors="replace")
        except OSError:
            continue
        for m in re.finditer(r"定夺[（(](W-\d+)[）)]", text):
            wid = m.group(1)
            # 取该行整行原文（足够回搜，且不把整份契约塞进登记簿）
            line = text[text.rfind("\n", 0, m.start()) + 1: text.find("\n", m.end())]
            reg.setdefault(wid, {"kind": "contract_deciding", "text": line + "\n" + m.group(0)})
    return reg


def verify_quotes(reg: Dict[str, Dict[str, str]],
                  curated: Dict[str, Tuple[str, str, str]] = None) -> List[str]:
    """控制组用：CURATED 里每个 (id, quote) 必须 id 存在且 quote 逐字可搜。"""
    bad = []
    for param, (rid, quote, _why) in (curated or CURATED).items():
        rec = reg.get(rid)
        if not rec:
            bad.append(f"{param}: 裁定 id {rid} 在登记簿里找不到")
        elif _norm(quote) not in _norm(rec["text"]):
            bad.append(f"{param}: 引用片段在 {rid} 原文里搜不到 → {quote[:40]}")
    return bad


def resolve(param: dict, reg: Dict[str, Dict[str, str]]) -> Dict[str, Any]:
    """给一条参数算出 decision_ref / basis_kind / decision_quote / lock_reason_ref。"""
    name = str(param.get("name") or "")
    basis = str(param.get("basis") or "")
    locked = bool(param.get("locked"))

    hit = CURATED.get(name)
    if hit:
        rid, quote, why = hit
        return {
            "decision_ref": rid,
            "basis_kind": "decision",
            "decision_quote": quote,
            "decision_why": why,
            "lock_reason_ref": (f"{rid}（{reg.get(rid, {}).get('kind', '裁定')}）" if locked else None),
        }

    if locked and basis and _CONTRACT_BASIS.search(basis):
        return {
            "decision_ref": f"契约·{basis}",
            "basis_kind": "contract_only",
            "decision_quote": None,
            "decision_why": "无裁定，但 locked=true 且 basis 指契约条款：值由契约钉死，改它须重走契约",
            "lock_reason_ref": f"契约条款 {basis} + d/config.yaml locked=true",
        }

    return {
        "decision_ref": REF_UNDECLARED,
        "basis_kind": "default_undeclared",
        "decision_quote": None,
        "decision_why": "无 HR/DR/W 裁定，也非契约钉死：这是现行默认值，从未有人声明过理由",
        "lock_reason_ref": ("d/config.yaml locked=true（无裁定来源）" if locked else None),
    }


def annotate(params: List[dict]) -> Tuple[List[dict], Dict[str, int]]:
    reg = load_registry()
    bad = verify_quotes(reg)
    if bad:
        raise SystemExit("引文校验失败（不许手写未经核对的裁定引用）：\n  " + "\n  ".join(bad))
    stat: Dict[str, int] = {"decision": 0, "contract_only": 0, "default_undeclared": 0}
    for p in params:
        info = resolve(p, reg)
        p.update(info)
        stat[info["basis_kind"]] += 1
    return params, stat
