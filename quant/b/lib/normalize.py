# -*- coding: utf-8 -*-
"""公式归一化与幂等身份（D47）。

用途：一份通达信源码在进入产线前必须先"抹平噪声"，否则同一个指标因为
空格 / 全角标点 / 换行差异会被当成新指标重复跑一遍。

三层身份，各管一件事，不许混用：

    raw_sha256      原始字节的 sha256       → 只用于证明"这是同一份文件"
    content_sha256  规范形文本的 sha256     → 入库幂等主键（item_id 取前 12 位）
    trimmed_sha256  剥离后逻辑主体的 sha256 → 检测"两个指标剥离后完全相同"（撞车）

**为什么不合并 raw 与 content**：raw 一变就新建，代价是重复跑一次（可接受）；
content 误合并，代价是静默丢掉一个指标（不可接受）。所以宁可重复，不许误合。

**为什么不把 trimmed 当主键**：剥离前就要定 item_id（锁、日志、状态机都挂在
item_id 上），剥离后才有 trimmed。trimmed 只用于事后查重。
"""
from __future__ import annotations

import hashlib
import re

# ---------------------------------------------------------------------------
# 全角 → 半角。只映射"标点与符号"，不碰中文汉字、不碰全角字母数字
# （全角字母数字由 NFKC 处理，见 _to_halfwidth）
# ---------------------------------------------------------------------------
_PUNCT_MAP = {
    "，": ",", "。": ".", "；": ";", "：": ":", "？": "?", "！": "!",
    "（": "(", "）": ")", "【": "[", "】": "]", "《": "<", "》": ">",
    "｛": "{", "｝": "}", "“": '"', "”": '"', "‘": "'", "’": "'",
    "／": "/", "＼": "\\", "＋": "+", "－": "-", "＊": "*", "＝": "=",
    "＜": "<", "＞": ">", "％": "%", "＃": "#", "＠": "@", "＆": "&",
    "｜": "|", "～": "~", "、": ",", "　": " ", "〔": "[", "〕": "]",
}

_BOM = "\ufeff"
_CTRL_WS = re.compile(r"[ \t\u00a0\u3000]+")
# 运算符 / 括号 / 分隔符两侧的空格一律删掉（`RSV := (` → `RSV:=(`）。
# 只删不插，所以 `> =` 会自然合回 `>=`，`A > B` → `A>B`。
# 字母与数字两侧的空格不动（`A AND B` 必须留住，删了就粘连成 AANDB）。
_SPACE_AROUND_PUNCT = re.compile(r"[ \t]*([()\[\],;:><=!+\-*/%|&])[ \t]*")


def decode_bytes(raw: bytes) -> tuple[str, str]:
    """字节 → (文本, 实际编码)。中文源码常见 GBK / UTF-8 / UTF-8-BOM。

    探测顺序有讲究：先试 utf-8-sig（能吃 BOM），再 gbk，最后 latin-1 兜底
    （兜底保证永远不抛，但会标成 ascii-fallback 让调用方知道要复核）。
    """
    for enc in ("utf-8-sig", "gb18030", "utf-16"):
        try:
            return raw.decode(enc), enc
        except (UnicodeDecodeError, UnicodeError):
            continue
    return raw.decode("latin-1"), "latin-1-fallback"


def _to_halfwidth(s: str) -> str:
    """全角字母数字与全角标点统一到半角。"""
    out = []
    for ch in s:
        code = ord(ch)
        if code == 0x3000:                      # 全角空格
            out.append(" ")
        elif 0xFF01 <= code <= 0xFF5E:          # 全角 ASCII 区
            out.append(chr(code - 0xFEE0))
        else:
            out.append(_PUNCT_MAP.get(ch, ch))
    return "".join(out)


def normalize(text: str) -> str:
    """规范形：去 BOM / 统一换行 / 全角转半角 / 去行尾空白 / 折叠空行。

    **不做大小写转换**（见 upper_for_parse）：hash 要保住用户原样的大小写，
    否则"变量名大小写不同"的两个指标会被误判为同一份。
    """
    if text.startswith(_BOM):
        text = text[len(_BOM):]
    text = text.replace("\r\n", "\n").replace("\r", "\n")
    text = _to_halfwidth(text)
    lines = []
    blank_streak = 0
    for line in text.split("\n"):
        line = line.rstrip()
        if not line:
            blank_streak += 1
            if blank_streak > 1:                # 连续空行压成一行
                continue
        else:
            blank_streak = 0
        lines.append(_SPACE_AROUND_PUNCT.sub(r"\1", line).lstrip() if line else line)
    out = "\n".join(lines).strip() + "\n"
    return _CTRL_WS.sub(" ", out)


def upper_for_parse(text: str) -> str:
    """解析用形态：函数名与标识符大小写不敏感，统一大写。

    只用于"喂给词法分析器"，**不用于 hash**。
    """
    return text.upper()


def _sha(s: str) -> str:
    return hashlib.sha256(s.encode("utf-8")).hexdigest()


def raw_sha256(raw: bytes) -> str:
    return hashlib.sha256(raw).hexdigest()


def content_sha256(text: str) -> str:
    return _sha(normalize(text))


def trimmed_sha256(clean_text: str) -> str:
    return _sha(normalize(clean_text))


def item_id(raw_or_text: bytes | str) -> str:
    """主键：规范形 sha256 前 12 位。bytes 入参也先规范化再算。"""
    if isinstance(raw_or_text, bytes):
        text, _ = decode_bytes(raw_or_text)
    else:
        text = raw_or_text
    return content_sha256(text)[:12]


def formula_hash(text: str) -> str:
    """`package.json.formula_hash` 用这个（check_pkg C10 会重算比对）。"""
    return content_sha256(text)


# ---------------------------------------------------------------------------
# 自检
# ---------------------------------------------------------------------------
def _selftest() -> list[tuple[str, bool, str]]:
    res: list[tuple[str, bool, str]] = []

    def check(name: str, cond: bool, detail: str = "") -> None:
        res.append((name, bool(cond), detail))

    a = "RSV:=(CLOSE-LLV(LOW,9))/(HHV(HIGH,9)-LLV(LOW,9))*100;"
    b = "RSV := ( CLOSE - LLV( LOW , 9 ) ) / ( HHV( HIGH , 9 ) - LLV( LOW , 9 ) ) * 100 ;"
    check("N1 空格/换行差异 → 同一 item_id", item_id(a) == item_id(b),
          f"{item_id(a)} vs {item_id(b)}")

    c = "RSV:=(CLOSE-LLV(LOW,9))／(HHV(HIGH,9)-LLV(LOW,9))*100；"
    check("N2 全角标点 → 同一 item_id", item_id(a) == item_id(c))

    d = "RSV:=(CLOSE-LLV(LOW,9))/(HHV(HIGH,9)-LLV(LOW,9))*100;\r\nK:=SMA(RSV,3,1);"
    e = "RSV:=(CLOSE-LLV(LOW,9))/(HHV(HIGH,9)-LLV(LOW,9))*100;\nK:=SMA(RSV,3,1);"
    check("N3 CRLF → 同一 item_id", item_id(d) == item_id(e))

    f = "RSV:=(CLOSE-LLV(LOW,8))/(HHV(HIGH,9)-LLV(LOW,9))*100;"
    check("N4 参数不同 → 不同 item_id（不许误合并）", item_id(a) != item_id(f))

    g = "rsv:=(close-llv(low,9))/(hhv(high,9)-llv(low,9))*100;"
    check("N5 大小写不同 → 不同 item_id（hash 保留原样）", item_id(a) != item_id(g))

    check("N6 upper_for_parse 让 N5 两者解析形相同",
          upper_for_parse(a) == upper_for_parse(g))

    raw1 = a.encode("utf-8")
    raw2 = a.encode("utf-8") + b"\n"
    check("N7 raw_sha256 对多一个换行敏感（证明它是字节级）",
          raw_sha256(raw1) != raw_sha256(raw2))

    txt_gbk = "收盘:=C;"
    dec, enc = decode_bytes(txt_gbk.encode("gb18030"))
    check("N8 GBK 源码可解且编码被记录", dec.strip() == txt_gbk and enc in ("gb18030",),
          f"enc={enc}")

    dec2, enc2 = decode_bytes("\ufeffA:=1;".encode("utf-8"))
    check("N9 UTF-8 BOM 被吃掉", dec2.startswith("A:=1;"), f"enc={enc2} repr={dec2!r}")

    check("N10 normalize 幂等", normalize(normalize(a)) == normalize(a))
    check("N11 content_sha256 == formula_hash", content_sha256(a) == formula_hash(a))
    check("N12 中文变量名不被破坏", normalize("涨停:=C>=REF(C,1)*1.095;").startswith("涨停:="))
    return res


if __name__ == "__main__":
    rows = _selftest()
    bad = [r for r in rows if not r[1]]
    for name, ok, detail in rows:
        print(("PASS " if ok else "FAIL ") + name + (("  | " + detail) if detail and not ok else ""))
    print(f"\n{len(rows) - len(bad)}/{len(rows)} PASS")
    raise SystemExit(1 if bad else 0)
