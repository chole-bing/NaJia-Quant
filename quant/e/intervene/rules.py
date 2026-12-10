# -*- coding: utf-8 -*-
"""触发规则（P-E §三 intervene/rules.py）：连亏 / IR 下滑 / 回撤突破 / 恢复回升。

只做「建议」：本模块产出 proposal，**必须**经 queue.enqueue 的护栏才能进队列，
因此 OCR 通道在这里根本走不出去（enqueue 会抛 PermissionError）。

规则表（阈值全部来自 config.py，不在这里另设）：
  R1 冷启动不干预   verdict=warmup        → 不提任何建议（样本不足，降权无依据）
  R2 降权           verdict=watch/degraded→ 目标权重 = 该 verdict 的系数
  R3 失效冻结       verdict=broken        → 目标权重 0（需人工恢复后才回升；置 0 必须写
                                          excluded_reason，内部编号 06=A / 内部编号③「明确排除」）
  R4 恢复回升       verdict=healthy 且当前权重 < 1 → 按 WEIGHT_STEP 回升
  R5 通道门槛       当日驱动数据只有 OCR    → 整批不出建议
"""
from __future__ import annotations

from e import store
from e.config import CFG


def _dominant_channel(today_channels: dict) -> str | None:
    """当日用于判断的数据通道：优先 paper，其次 csv；只有 OCR 则返回 None。"""
    for ch in CFG.DRIVING_CHANNELS:
        if today_channels.get(ch):
            return ch
    return None


def scan(conn, account: str, report_date: str, entries: list[dict],
         today_channels: dict) -> dict:
    """返回 {'proposals': [...], 'skipped': [...]}。"""
    ch = _dominant_channel(today_channels)
    proposals, skipped = [], []
    if ch is None:
        return {"proposals": [], "skipped": [{
            "scope": "all", "reason":
            f"当日（{report_date}）驱动通道数据为 0（OCR/审计层不可驱动，P-E §2.2）"}]}

    for e in entries:
        sid, verdict = e["strategy_id"], e["verdict"]
        st = store.get_strategy(conn, account, sid) or {}
        cur_w = float(st.get("weight_coeff", 1.0))
        target = float(CFG.WEIGHT_COEFF[verdict])
        reason_txt = "；".join(e["reasons"]) or "（无原因，不干预）"

        if verdict == "warmup":
            skipped.append({"strategy_id": sid, "reason": "冷启动 warmup：样本不足，不降权"})
            continue

        if verdict in ("watch", "degraded", "broken"):
            if abs(cur_w - target) < 1e-9:
                skipped.append({"strategy_id": sid,
                                "reason": f"当前权重已是 {target}，无需重复下发"})
                continue
            # 内部编号 06=A（内部编号③）：置 0 =「明确排除」，params 必须带 excluded_reason
            # （apply._write_params 对 0 权重有机器闸，缺了会拒）。
            extra = ({"excluded_reason": f"R3 失效冻结（verdict=broken）：{reason_txt}"}
                     if target <= 0.0 else {})
            proposals.append({
                "account": account, "strategy_id": sid, "action": "adjust_weight",
                "params": {"weight_coeff": target, "from": cur_w, "verdict": verdict,
                           **extra},
                "source_channel": ch,
                "reason": f"verdict={verdict}，{reason_txt}",
                "trigger": f"R2/{verdict}",
            })
            continue

        # healthy
        if cur_w < 1.0 - 1e-9:
            step = min(CFG.WEIGHT_STEP, 1.0 - cur_w)
            proposals.append({
                "account": account, "strategy_id": sid, "action": "adjust_weight",
                "params": {"weight_coeff": round(cur_w + step, 4), "from": cur_w,
                           "verdict": verdict},
                "source_channel": ch,
                "reason": f"verdict=healthy（{reason_txt}），按步长 {step} 回升权重",
                "trigger": "R4/recover",
            })
        else:
            skipped.append({"strategy_id": sid, "reason": "healthy 且权重已满 1.0"})
    return {"proposals": proposals, "skipped": skipped}


def enqueue_all(conn, scanned: dict) -> list[dict]:
    """把 proposal 逐条送进队列（所有护栏都在 queue.enqueue 内）。"""
    from e.intervene import queue as Q

    out = []
    for p in scanned["proposals"]:
        res = Q.enqueue(conn, account=p["account"], strategy_id=p["strategy_id"],
                        action=p["action"], params=p["params"],
                        source_channel=p["source_channel"], reason=p["reason"],
                        trigger=p["trigger"])
        out.append({**p, **res})
    return out
