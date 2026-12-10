# -*- coding: utf-8 -*-
"""截图 OCR 通道（审计层）：**只入账，永久不可驱动干预**。

三级定位（P-E §2.1）里 OCR 是审计层：
  * 只用于「人看」的对账，发现 paper 与真实不一致时给人看一眼；
  * **任何 OCR 记录进 enqueue 必须抛 PermissionError**（代码级拦截，不是界面置灰）。

本文件的 `to_intervention()` / `assert_not_driving()` 是纵深防御的第一道：
即便调用方绕过队列，也拿不到一条「可驱动」的 OCR 记录。

后端探测（本机实测：venv 未装 pytesseract / Pillow）：
  * 有 pytesseract → 真 OCR；
  * 没有 → 读同名 `.ocr.txt` 旁路文本（离线 OCR 结果），并在 meta 里标 `backend='sidecar_text'`；
  * 两者都没有 → 明确 RuntimeError，**不静默返回空**（静默丢数据比报错更危险）。
"""
from __future__ import annotations

import json
import re
from pathlib import Path

from e.config import OCR_CHANNELS
from e.ingest.dedup import normalize_symbol

CHANNEL = "ocr_screenshot"

_LINE = re.compile(
    r"^(?P<side>买入|卖出|证券买入|证券卖出|买|卖)\s+"
    r"(?P<symbol>[a-zA-Z]{0,2}\d{5,6})\s+"
    r"(?P<name>\S+)\s+"
    r"(?P<qty>[\d,.]+)\s+"
    r"(?P<price>[\d.]+)"
    r"(?:\s+(?P<fee>[\d.]+))?"
    r"(?:\s+(?P<date>\d{4}[-/.]\d{1,2}[-/.]\d{1,2}))?\s*$"
)


class OcrNotDrivingError(PermissionError):
    """OCR 记录试图参与干预时抛的异常（继承 PermissionError，便于统一捕获）。"""


def backend_status() -> dict:
    st = {"pytesseract": False, "pillow": False, "tesseract_bin": False}
    try:
        import pytesseract  # noqa: F401
        st["pytesseract"] = True
        try:
            import shutil

            st["tesseract_bin"] = bool(shutil.which("tesseract"))
        except Exception:  # pragma: no cover
            pass
    except Exception:
        pass
    try:
        from PIL import Image  # noqa: F401
        st["pillow"] = True
    except Exception:
        pass
    st["backend"] = ("pytesseract" if st["pytesseract"] and st["tesseract_bin"]
                     else "sidecar_text")
    return st


def ocr_image(path: str | Path) -> str:
    """对图片做 OCR。没有后端就明确报错，绝不返回空串。"""
    st = backend_status()
    if st["backend"] != "pytesseract":
        raise RuntimeError(
            f"OCR 后端不可用（pytesseract={st['pytesseract']}, "
            f"tesseract_bin={st['tesseract_bin']}）。请安装后端，"
            f"或提供同名 .ocr.txt 旁路文本（本机当前：{st}）")
    import pytesseract
    from PIL import Image

    return pytesseract.image_to_string(Image.open(str(path)), lang="chi_sim+eng")


def _clean_num(s: str) -> float:
    return float(re.sub(r"[,\s，]", "", s))


def parse_text(text: str, account: str, default_strategy: str = "UNASSIGNED",
               trade_date: str | None = None, confidence: float | None = None
               ) -> tuple[list[dict], list[dict]]:
    """解析 OCR 文本行 → 记录。返回 (records, skipped)。"""
    records, skipped = [], []
    for ln, line in enumerate(text.splitlines(), start=1):
        s = line.strip().replace("\t", " ")
        if not s:
            continue
        m = _LINE.match(s)
        if not m:
            skipped.append({"line": ln, "text": s, "reason": "无法识别（未匹配成交行模板）"})
            continue
        d = m.groupdict()
        side = "buy" if d["side"] in ("买入", "证券买入", "买") else "sell"
        date_raw = (d.get("date") or trade_date or "").replace("/", "-").replace(".", "-")
        if re.fullmatch(r"\d{8}", date_raw):
            date_raw = f"{date_raw[:4]}-{date_raw[4:6]}-{date_raw[6:]}"
        if not date_raw:
            skipped.append({"line": ln, "text": s, "reason": "缺成交日期"})
            continue
        records.append({
            "account": account,
            "source_channel": CHANNEL,
            "trade_date": date_raw,
            "symbol": normalize_symbol(d["symbol"]),
            "symbol_name": d["name"],
            "side": side,
            "qty": _clean_num(d["qty"]),
            "price": _clean_num(d["price"]),
            "fee": _clean_num(d["fee"]) if d.get("fee") else 0.0,
            "strategy_id": default_strategy,
            "deal_no": None,
            "ocr_confidence": confidence,
            "can_drive_intervention": False,
            "ocr_line": s,
        })
    return records, skipped


def read(path: str | Path, account: str, default_strategy: str = "UNASSIGNED",
         trade_date: str | None = None) -> tuple[list[dict], dict]:
    """读一张截图 / 一份 OCR 旁路文本。返回 (records, meta)。"""
    p = Path(path)
    if not p.exists():
        raise FileNotFoundError(f"OCR 输入不存在：{p}")
    meta = {"path": str(p), "channel": CHANNEL, "can_drive_intervention": False,
            **backend_status()}
    suf = p.suffix.lower()
    if trade_date is None:
        m = re.search(r"(20\d{2})(\d{2})(\d{2})", p.stem)
        if m:
            trade_date = f"{m.group(1)}-{m.group(2)}-{m.group(3)}"
    if trade_date is None:
        raise ValueError(f"E_OCR_DATE_REQUIRED: 无法确定成交日期（文件名无 YYYYMMDD，"
                         f"且未显式传入）：{p.name}")
    if suf == ".json":
        payload = json.loads(p.read_text(encoding="utf-8"))
        text = payload.get("text", "")
        meta["confidence"] = payload.get("confidence")
        meta["backend"] = payload.get("backend", "structured_json")
    elif suf in (".txt", ".ocr", ".md"):
        text = p.read_text(encoding="utf-8", errors="replace")
        meta["confidence"] = None
        meta["backend"] = "sidecar_text"
    else:
        text = ocr_image(p)
        meta["confidence"] = None
    records, skipped = parse_text(text, account, default_strategy, trade_date,
                                  meta.get("confidence"))
    meta.update({"parsed": len(records), "skipped": skipped})
    return records, meta


# ---------------------------------------------------------------- 硬拦截（纵深防御）
def assert_not_driving(record: dict) -> None:
    if record.get("source_channel") in OCR_CHANNELS:
        raise OcrNotDrivingError(
            "E_OCR_CANNOT_TRIGGER: 该通道永久不可生成干预指令（P-E §2.2）")


def to_intervention(record: dict) -> dict:
    """OCR 记录想变成干预指令时的唯一入口：**必然抛 PermissionError**。"""
    raise OcrNotDrivingError(
        "E_OCR_CANNOT_TRIGGER: OCR/人工外部记录只能进审计表，不可进干预队列")
