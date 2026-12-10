# -*- coding: utf-8 -*-
"""P-B.1 画图剥离（7 步，顺序不可变）。

真源：`05-提示词/P-B-通达信转换.md` §四。**这里不许有任何 LLM 判断**——七步
全是确定性规则，跑一万份结果必须一模一样。

为什么必须是代码而不是"让模型剥一遍"：
  1. 模型会"顺手改"几个变量名（它觉得更规范），改完之后没人能证明翻译对的是原公式
  2. 模型对"这个变量只用于画图"的判断不可复现，今天判删明天判留
  3. 剥离日志要能对上原始行号，模型给不出可信行号

**行号保真**：`{...}` 块注释可能跨行，直接删会让后面所有行号错位。
所以块注释一律替换成等长空白、保留换行符 —— 日志里的行号才能跟原文件对上。
"""
from __future__ import annotations

import re
from dataclasses import dataclass, field

# ---------------------------------------------------------------------------
# 画图/展示类函数名（step2 / step3 共用）
# ---------------------------------------------------------------------------
DRAW_FUNCS = (
    "STICKLINE", "DRAWICON", "DRAWBAND", "DRAWTEXT_FIX", "DRAWTEXT",
    "DRAWNUMBER", "DRAWKLINE", "DRAWLINE", "DRAWPOLY", "PLOYLINE",
    "DRAWCHANELINE", "DRAWKLINE",
)
_TEXT_FUNCS = ("CON2STR", "STRCAT", "RGB", "VAR2STR", "TOSTRING")

# step5：行尾修饰（只删修饰，保留表达式）
_MODIFIER = re.compile(
    r"(?:[ \t]*,[ \t]*(?:NODRAW|COLOR[A-Z0-9]*|LINETHICK[0-9]*|DOTLINE|"
    r"CIRCLEDOT|POINTDOT|VOLSTICK|STICK|COLORSTICK|CROSSDOT|NOTEXT|"
    r"LINESTICK|NOFRAME))+",
    re.IGNORECASE,
)

# 残留检查：照抄 P-B §四，必须为空
RESIDUAL = re.compile(
    r"STICKLINE|DRAWTEXT|DRAWBAND|DRAWICON|DRAWNUMBER|DRAWKLINE|DRAWLINE|"
    r"PLOYLINE|COLOR[0-9A-F]{6}|LINETHICK|DOTLINE|NODRAW|CON2STR|STRCAT|RGB\(",
    re.IGNORECASE,
)

# 基础列：不能被 step7 当"未引用变量"删掉
BASE_COLUMNS = {
    "C", "CLOSE", "O", "OPEN", "H", "HIGH", "L", "LOW", "V", "VOL", "VOLUME",
    "AMOUNT", "AMO", "VOLINSTK", "PRECLOSE", "DYNAINFO", "INDEXC", "INDEXO",
    "INDEXH", "INDEXL", "INDEXV", "INDEXA", "SETCODE", "MONEY", "TOTALCAPITAL",
    "CAPITAL", "DATE", "TIME", "PERIOD", "BARPOS", "ISLASTBAR", "TURNOVER",
}

_IDENT = r"[A-Za-z_\u4e00-\u9fff][A-Za-z0-9_\u4e00-\u9fff]*"


@dataclass
class LogRow:
    line_no: int
    original: str
    action: str
    reason: str

    def as_dict(self) -> dict:
        return {"line_no": self.line_no, "original": self.original,
                "action": self.action, "reason": self.reason}


@dataclass
class StripResult:
    clean_text: str
    log: list[LogRow] = field(default_factory=list)
    orig_lines: int = 0
    clean_lines: int = 0
    residual_hits: list[dict] = field(default_factory=list)
    removed_vars: list[str] = field(default_factory=list)
    orphan_assign_dropped: list[str] = field(default_factory=list)
    empty_assign_dropped: list[str] = field(default_factory=list)

    @property
    def ratio(self) -> float:
        if not self.orig_lines:
            return 0.0
        return round(self.clean_lines / self.orig_lines, 4)

    @property
    def passed(self) -> bool:
        """唯一判定依据是残留命中为 0，**不是**行数比例。"""
        return len(self.residual_hits) == 0

    def as_dict(self) -> dict:
        return {
            "clean_text": self.clean_text,
            "orig_lines": self.orig_lines,
            "clean_lines": self.clean_lines,
            "ratio": self.ratio,
            "residual_draw_hits": len(self.residual_hits),
            "residual_hits": self.residual_hits,
            "removed_vars": self.removed_vars,
            "orphan_assign_dropped": self.orphan_assign_dropped,
            "empty_assign_dropped": self.empty_assign_dropped,
            "passed": self.passed,
            "log": [r.as_dict() for r in self.log],
        }

    def log_markdown(self) -> str:
        out = ["# P-B.1 剥离日志", "",
               f"- 原始行数：{self.orig_lines}",
               f"- 剥离后行数：{self.clean_lines}",
               f"- 比例：{self.ratio}（**仅记录，不作判定**）",
               f"- 残留命中：{len(self.residual_hits)}（判据是这一项 == 0）",
               "", "| 行号 | 原内容 | 动作 | 原因 |", "|---|---|---|---|"]
        for r in self.log:
            esc = r.original.replace("|", "\\|")[:160]
            out.append(f"| {r.line_no} | `{esc}` | {r.action} | {r.reason} |")
        return "\n".join(out) + "\n"


# ---------------------------------------------------------------------------
# 工具：括号配平的函数调用删除
# ---------------------------------------------------------------------------
def _remove_calls(text: str, names: tuple[str, ...]) -> tuple[str, int]:
    """删掉 `NAME(...)` 整体（含嵌套括号）。返回 (新文本, 删除次数)。"""
    count = 0
    for name in sorted(names, key=len, reverse=True):
        pat = re.compile(rf"\b{re.escape(name)}\s*\(", re.IGNORECASE)
        while True:
            m = pat.search(text)
            if not m:
                break
            depth, i = 0, m.end() - 1
            while i < len(text):
                if text[i] == "(":
                    depth += 1
                elif text[i] == ")":
                    depth -= 1
                    if depth == 0:
                        break
                i += 1
            if depth != 0:                      # 括号不配平，不硬删，留给后续报错
                break
            text = text[:m.start()] + text[i + 1:]
            count += 1
    return text, count


def _blank_block_comments(text: str) -> tuple[str, list[int]]:
    """`{...}` → 等长空白（保留 \\n），保住行号。返回 (新文本, 起始行号列表)。"""
    starts: list[int] = []
    buf: list[str] = []
    i, in_comment, start_line, line = 0, False, 0, 1
    while i < len(text):
        ch = text[i]
        if ch == "\n":
            line += 1
        if not in_comment and ch == "{":
            in_comment, start_line = True, line
            starts.append(start_line)
            buf.append(" ")
            i += 1
            continue
        if in_comment:
            if ch == "}":
                in_comment = False
                buf.append(" ")
            else:
                buf.append("\n" if ch == "\n" else " ")
            i += 1
            continue
        buf.append(ch)
        i += 1
    return "".join(buf), starts


def _strip_line_comments(text: str) -> str:
    """`//` 到行尾。注意排除 `//` 出现在 `:=` 之后正常表达式里的情况——TDX 里没有
    整除运算符，所以 `//` 一律当注释。"""
    out = []
    for line in text.split("\n"):
        idx = line.find("//")
        out.append(line if idx < 0 else line[:idx])
    return "\n".join(out)


def _split_statements(text: str) -> list[str]:
    """按 `;` 和换行切语句（括号内的分隔符不算）。"""
    stmts, cur, depth = [], [], 0
    for ch in text:
        if ch == "(":
            depth += 1
        elif ch == ")":
            depth = max(0, depth - 1)
        if ch in ";\n" and depth == 0:
            s = "".join(cur).strip()
            if s:
                stmts.append(s)
            cur = []
            continue
        cur.append(ch)
    s = "".join(cur).strip()
    if s:
        stmts.append(s)
    return stmts


def _idents(expr: str) -> set[str]:
    """表达式里出现的标识符集合（排除函数名本身）。"""
    found = set()
    for m in re.finditer(rf"{_IDENT}\s*(\()?", expr):
        name = m.group(0).rstrip("( ").strip()
        if m.group(1):
            continue                            # 函数名，不算引用
        found.add(name.upper())
    return found


# ---------------------------------------------------------------------------
# 主流程：7 步
# ---------------------------------------------------------------------------
def strip(text: str) -> StripResult:
    """执行 7 步剥离。**顺序不可变**，改顺序会改变结果。"""
    text = text.replace("\r\n", "\n").replace("\r", "\n")
    orig_lines = len([l for l in text.split("\n") if l.strip()])
    log: list[LogRow] = []
    work = text

    # 先记一份原始行，供日志取"原内容"
    orig_by_line = text.split("\n")

    def note(line_no: int, action: str, reason: str) -> None:
        src = orig_by_line[line_no - 1].strip() if 0 < line_no <= len(orig_by_line) else ""
        log.append(LogRow(line_no, src, action, reason))

    # ---- step 1：删注释（块注释先空白化保行号，再删行注释） ----
    work, block_starts = _blank_block_comments(work)
    for ln in block_starts:
        note(ln, "删注释", "step1：{...} 块注释")
    work = _strip_line_comments(work)
    for i, line in enumerate(work.split("\n"), 1):
        if orig_by_line[i - 1].strip() and "//" in orig_by_line[i - 1] and not line.strip():
            note(i, "删注释", "step1：// 行注释（整行）")

    # ---- step 2：整行画图（**行首直接**是画图函数，不带赋值） ----
    # 注意：`X:=STICKLINE(...)` 不属于 step2，属于 step3。两条规则的边界就是
    # "有没有赋值"，混淆会让 step3 的下游引用检查永远不触发。
    draw_pat = re.compile(rf"^\s*({'|'.join(DRAW_FUNCS)})\s*\(", re.IGNORECASE)
    lines = work.split("\n")
    for i, line in enumerate(lines, 1):
        if draw_pat.match(line):
            note(i, "整行删", f"step2：行首画图函数 {draw_pat.match(line).group(1).upper()}")
            lines[i - 1] = ""
    work = "\n".join(lines)

    # ---- step 3：赋值但右值含画图函数 ----
    assign_draw = re.compile(
        rf"^\s*({_IDENT})\s*:?=\s*.*?\b({'|'.join(DRAW_FUNCS)})\s*\(",
        re.IGNORECASE)
    lines = work.split("\n")
    for i, line in enumerate(lines, 1):
        m = assign_draw.match(line)
        if m and line.strip():
            name = m.group(1)
            note(i, "整行删", f"step3：{name} 仅用于画图（{m.group(2).upper()}）")
            lines[i - 1] = ""
            # 检查下游引用（只记日志，不连带删——连带删会误伤真逻辑）
            rest = "\n".join(lines)
            if re.search(rf"\b{re.escape(name)}\b", rest, re.IGNORECASE):
                note(i, "警告", f"step3：{name} 在别处仍被引用，下游可能报未定义变量")
    work = "\n".join(lines)

    # ---- step 4：DRAWNULL → NaN（保留逻辑） ----
    n_drawnull = len(re.findall(r"DRAWNULL", work, re.IGNORECASE))
    if n_drawnull:
        work = re.sub(r"DRAWNULL", "NaN", work, flags=re.IGNORECASE)
        for i, line in enumerate(work.split("\n"), 1):
            if "NAN" in line.upper() and "NAN" not in orig_by_line[i - 1].upper():
                note(i, "改写", "step4：DRAWNULL → NaN（逻辑保留）")

    # ---- step 5：删行尾 NODRAW / 颜色 / 线型修饰 ----
    lines = work.split("\n")
    for i, line in enumerate(lines, 1):
        if not line.strip():
            continue
        new = _MODIFIER.sub("", line)
        if new != line:
            note(i, "删修饰", "step5：去掉 NODRAW / 颜色 / 线型（表达式保留）")
            lines[i - 1] = new
    work = "\n".join(lines)

    # ---- step 6：删文字拼接链 ----
    lines = work.split("\n")
    for i, line in enumerate(lines, 1):
        if not line.strip():
            continue
        new, cnt = _remove_calls(line, _TEXT_FUNCS)
        # RGB(...) 与 CON2STR 之外，残留的 COLORxxxx 修饰已在 step5 处理
        if cnt:
            note(i, "删段", f"step6：删除文字拼接调用 ×{cnt}")
            lines[i - 1] = new
    work = "\n".join(lines)

    # ---- step 7：删无名输出 / 从未被引用的变量 ----
    stmts = _split_statements(work)
    _pre_lines = work.split("\n")
    out_assign: dict[str, str] = {}
    mid_assign: dict[str, str] = {}
    others: list[str] = []
    empty_dropped: list[str] = []
    for s in stmts:
        # D2 修复（2026-11-17）：step6 抹掉 STRCAT/CON2STR 之后会留下 `X:=`（右值为空）。
        # 这类残句既不是赋值也不是输出，留着必让词法器抛 ParseError，整份公式作废。
        # 必须在下面两条正则之前拦掉：否则 `(`IDENT)\s*:\s*(.+)` 会把 `X:=` 里的 `=`
        # 当成右值，把一条废句"认成"一个输出变量。
        m_empty = re.match(rf"^\s*({_IDENT})\s*:?=\s*$", s.strip(), re.IGNORECASE)
        if m_empty:
            empty_dropped.append(m_empty.group(1).upper())
            continue
        m = re.match(rf"^\s*({_IDENT})\s*:=\s*(.+)$", s, re.IGNORECASE)
        if m:
            mid_assign[m.group(1).upper()] = m.group(2)
            continue
        m = re.match(rf"^\s*({_IDENT})\s*:\s*(.+)$", s, re.IGNORECASE)
        if m:
            out_assign[m.group(1).upper()] = m.group(2)
            continue
        others.append(s)

    referenced: set[str] = set()
    for expr in list(mid_assign.values()) + list(out_assign.values()) + others:
        referenced |= _idents(expr)

    drop: set[str] = set()
    for name in mid_assign:
        if name not in referenced and name not in BASE_COLUMNS:
            drop.add(name)
    for name in out_assign:
        if name.startswith("NOTEXT"):
            drop.add(name)

    orphan_dropped: list[str] = []
    if drop or empty_dropped:
        # 行号必须真实：日志是给人核对用的，记错行号等于审计失效
        # （旧实现硬编码 note(1, ...)，把第 4 行的删除报成第 1 行）
        src_lines = work.split("\n")
        kept: list[str] = []
        for s in stmts:
            if re.match(rf"^\s*({_IDENT})\s*:?=\s*$", s.strip(), re.IGNORECASE):
                # D2：step6 抹空后的残句，重建 work 时一并剔除
                continue
            m = re.match(rf"^\s*({_IDENT})\s*:?=", s, re.IGNORECASE)
            if m and m.group(1).upper() in drop:
                nm = m.group(1).upper()
                head = s.strip().split("\n")[0].strip().rstrip(";").strip()

                def _same(L: str) -> bool:
                    # 语句已去掉 `;`，原文行还带着；也可能跨行，故用前缀比
                    t = L.strip().rstrip(";").strip()
                    return bool(t) and (t == head or t.startswith(head)
                                        or head.startswith(t))

                ln = next((i for i, L in enumerate(src_lines, 1) if _same(L)), 0)
                if nm.startswith("NOTEXT"):
                    note(ln, "整行删", f"step7：{nm} 是 NOTEXT 无名输出")
                else:
                    note(ln, "整行删", f"step7：{nm} 从未被引用")
                    orphan_dropped.append(nm)
                continue
            kept.append(s)
        work = ";\n".join(kept) + (";\n" if kept else "")

    for nm in sorted(empty_dropped):
        ln = next((i for i, L in enumerate(_pre_lines, 1)
                   if re.match(rf"^\s*{re.escape(nm)}\s*:?=\s*$", L.strip(), re.IGNORECASE)), 0)
        note(ln, "整行删", f"step7：{nm} 的右值被 step6 抹空，残句剔除（D2）")

    # ---- 残留检查（唯一判据） ----
    hits = []
    for i, line in enumerate(work.split("\n"), 1):
        for m in RESIDUAL.finditer(line):
            hits.append({"line": i, "pattern": m.group(0), "text": line.strip()[:120]})

    return StripResult(
        clean_text=work,
        log=log,
        orig_lines=orig_lines,
        clean_lines=len([l for l in work.split("\n") if l.strip()]),
        residual_hits=hits,
        removed_vars=sorted(drop),
        orphan_assign_dropped=sorted(orphan_dropped),
        empty_assign_dropped=sorted(empty_dropped),
    )


# ---------------------------------------------------------------------------
# 自检
# ---------------------------------------------------------------------------
_KDJ = """{KDJ 变体 通达信源码}
RSV:=(CLOSE-LLV(LOW,9))/(HHV(HIGH,9)-LLV(LOW,9))*100;
K:SMA(RSV,3,1),COLORWHITE;
D:SMA(K,3,1),COLORYELLOW;
J:3*K-2*D,COLORMAGENTA,LINETHICK2;
STICKLINE(J>100,J,100,3,0),COLORRED;
STICKLINE(J<0,0,J,3,0),COLORGREEN;
DRAWTEXT(CROSS(K,D),K,'金叉'),COLORRED;
BC:=CROSS(K,D) AND D<20;
SC:=CROSS(D,K) AND D>80;
BSIG:FILTER(BC,4),NODRAW;
SSIG:FILTER(SC,4),NODRAW;
DRAWICON(BSIG,L,1);
TXT:CON2STR(K,2)+'__'+CON2STR(D,2);
"""

_BOLL = """{布林多轨}
MID:=MA(C,20);
UP:MID+2*STD(C,20),COLORRED;
DN:MID-2*STD(C,20),COLORGREEN;
DRAWBAND(UP,RGB(255,0,0),DN,RGB(0,0,0));
宽:UP-DN,NODRAW;
方向码:IF(UP>REF(UP,1),1,IF(UP<REF(UP,1),-1,0)),NODRAW;
未用变量:=MA(C,5)*2;
"""


def _selftest() -> list[tuple[str, bool, str]]:
    res: list[tuple[str, bool, str]] = []

    def check(name: str, cond: bool, detail: str = "") -> None:
        res.append((name, bool(cond), detail))

    r = strip(_KDJ)
    check("S1 KDJ 残留命中为 0", r.passed, f"hits={r.residual_hits[:2]}")
    check("S1b KDJ 剥离后仍保留 BSIG/SSIG（真信号不许删）",
          "BSIG" in r.clean_text and "SSIG" in r.clean_text)
    check("S1c KDJ 剥离后保留 RSV/K/D/J 计算",
          all(t in r.clean_text for t in ("RSV", "K:SMA", "D:SMA", "J:3*K-2*D")))
    check("S1d KDJ 删掉了 STICKLINE/DRAWTEXT/DRAWICON/CON2STR",
          not any(t in r.clean_text.upper() for t in ("STICKLINE", "DRAWTEXT", "DRAWICON", "CON2STR")))
    check("S1e KDJ 的 NODRAW 修饰被去掉但 BSIG 行还在", "NODRAW" not in r.clean_text.upper())

    r2 = strip(_BOLL)
    check("S2 布林残留命中为 0", r2.passed, f"hits={r2.residual_hits[:2]}")
    check("S2b 布林 DRAWNULL/未用变量被处理：未用变量 不在结果里",
          "未用变量" not in r2.clean_text)
    check("S2c 布林 方向码 保留（它是真状态量，不许删）", "方向码" in r2.clean_text)
    check("S2d 布林 宽 保留", "宽:" in r2.clean_text or "宽 :" in r2.clean_text)

    t3 = "X:IF(C>O,C,DRAWNULL);"
    r3 = strip(t3)
    # D4 修复（2026-11-17）：原来只断言 clean_text 里出现 "NAN" 三个字母。
    # 那等于"改了字就算过"——真实公式上 NaN 一直被当变量名，undefined_refs 报一片未定义，
    # 而这一项照样绿。现在同一项里再加两条行为断言：能解析 + NaN 不算未定义引用。
    _d4_note = "解析失败"
    _d4_ok = False
    try:
        from . import tokenize as _T
        _p3 = _T.parse(r3.clean_text)
        _undef3 = [u for u in _T.undefined_refs(_p3, allow=set(BASE_COLUMNS))
                   if "NAN" in str(u).upper()]
        _d4_ok = not _undef3
        _d4_note = f"NaN 未被当变量；其余输出 {r3.clean_text.strip()}"
    except Exception as e:                      # noqa: BLE001
        _d4_ok = False
        _d4_note = f"净文本无法解析：{e}｜{r3.clean_text.strip()}"
    check("S3 DRAWNULL → NaN 且逻辑保留（且可解析、NaN 非未定义引用）",
          ("NAN" in r3.clean_text.upper()) and _d4_ok, _d4_note)

    t4 = "A:=MA(C,5);\nB:=A*2;\nUNUSED:=MA(C,30);"
    r4 = strip(t4)
    check("S4 从未引用变量被删，且被引用链不被误删",
          "UNUSED" not in r4.clean_text and "A:=MA(C,5)" in r4.clean_text.replace(" ", ""))

    t5 = "X:=STICKLINE(C>O,C,O,3,0);\nY:MA(X,5);"
    r5 = strip(t5)
    check("S5 step3 删了 X 的赋值，并对下游引用报警",
          any("警告" in row.action for row in r5.log), str([r.action for r in r5.log]))

    t6 = "{多行注释\n第二行\n第三行}\nA:MA(C,5);"
    r6 = strip(t6)
    check("S6 多行块注释不破坏后续行号", r6.log and r6.log[0].line_no == 1
          and "A:MA" in r6.clean_text)

    t7 = "A:MA(C,5),COLORRED;\nB:MA(C,10),COLOR00FF00,LINETHICK3;"
    r7 = strip(t7)
    check("S7 颜色/线型修饰全清（含 6 位十六进制与非十六进制）",
          "COLOR" not in r7.clean_text.upper() and "LINETHICK" not in r7.clean_text.upper())

    t8 = "// 整行注释\nA:MA(C,5);"
    r8 = strip(t8)
    check("S8 行注释删除且 A 保留", "//" not in r8.clean_text and "A:MA" in r8.clean_text)

    t9 = "A:(((C-L)/(H-L))*100);"
    r9 = strip(t9)
    check("S9 深层括号不被误伤", "(((" in r9.clean_text.replace(" ", ""), r9.clean_text)

    # 幂等：剥离两次结果相同
    check("S10 剥离幂等（strip(strip(x)) == strip(x)）",
          strip(r.clean_text).clean_text == r.clean_text)

    # S11 step7 的日志行号必须真实（旧实现硬编码第 1 行 = 审计失效）
    s11 = ("A1:=MA(CLOSE,5);\n"
           "UNUSED:=CROSS(A1,CLOSE);\n"
           "OUT1:A1;\n")
    r11 = strip(s11)
    rows11 = [x for x in r11.log if "step7" in x.reason]
    check("S11 step7 日志行号指向真实的第 2 行", len(rows11) == 1 and rows11[0].line_no == 2,
          str([(x.line_no, x.original) for x in rows11]))
    check("S11b step7 日志的 original 就是被删的那一行",
          bool(rows11) and "UNUSED" in rows11[0].original,
          str(rows11[0].original if rows11 else None))

    # S12 孤儿清单必须落盘（否则人工闸看不到"有变量被丢了"）
    check("S12 orphan_assign_dropped 记录 UNUSED", r11.orphan_assign_dropped == ["UNUSED"],
          str(r11.orphan_assign_dropped))
    check("S12b NOTEXT 无名输出不算孤儿（另归一类）",
          strip("NOTEXT1:IF(CLOSE>OPEN,1,0);\nOUT1:CLOSE;\n").orphan_assign_dropped == [],
          str(strip("NOTEXT1:IF(CLOSE>OPEN,1,0);\nOUT1:CLOSE;\n").orphan_assign_dropped))
    return res


if __name__ == "__main__":
    rows = _selftest()
    bad = [r for r in rows if not r[1]]
    for name, ok, detail in rows:
        print(("PASS " if ok else "FAIL ") + name + (("  | " + detail) if detail and not ok else ""))
    print(f"\n{len(rows) - len(bad)}/{len(rows)} PASS")
    raise SystemExit(1 if bad else 0)
