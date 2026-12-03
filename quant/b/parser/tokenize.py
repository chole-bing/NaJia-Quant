# -*- coding: utf-8 -*-
"""词法 + 语法分析 → AST（P-B 的 tokenize 环节）。

为什么要 AST 而不是"直接字符串替换成 pandas 代码"：
  字符串替换做不了三件事，而这三件事恰好是 Q7/Q8 的判据：
    1. 未来函数检查（`REF(X,-1)` 藏在第 4 层括号里，正则找不全）
    2. 信号候选抽取（"哪个变量是布尔量"必须看表达式的根节点类型）
    3. 可解释性追溯（Q8 要求每个买卖条件能对回原公式变量名，只有 AST 留得住）

语法是 TDX 的子集，优先级从低到高：
    OR  <  AND  <  NOT  <  比较  <  + -  <  * /  <  一元 +-  <  原子
"""
from __future__ import annotations

import hashlib
import re
from dataclasses import dataclass, field

# ---------------------------------------------------------------------------
# 词法
# ---------------------------------------------------------------------------
KEYWORDS = {"AND": "AND", "OR": "OR", "NOT": "NOT"}

_OPERATORS = [
    ":=", ">=", "<=", "<>", "!=", "&&", "||",
    ":", ">", "<", "=", "+", "-", "*", "/", "(", ")", ",", ";",
]

_NUM = re.compile(r"\d+(?:\.\d+)?")
_IDENT = re.compile(r"[A-Za-z_\u4e00-\u9fff][A-Za-z0-9_\u4e00-\u9fff]*")


@dataclass
class Token:
    kind: str          # NUM / IDENT / OP / KW / STR / EOF
    value: str
    pos: int
    line: int

    def __repr__(self) -> str:
        return f"{self.kind}({self.value})@{self.line}"


class LexError(Exception):
    pass


def tokenize(text: str) -> list[Token]:
    toks: list[Token] = []
    i, line = 0, 1
    n = len(text)
    while i < n:
        ch = text[i]
        if ch == "\n":
            line += 1
            i += 1
            continue
        if ch in " \t\r":
            i += 1
            continue
        if ch in "'\"":
            quote, j = ch, i + 1
            while j < n and text[j] != quote:
                j += 1
            if j >= n:
                raise LexError(f"第 {line} 行：字符串未闭合")
            toks.append(Token("STR", text[i + 1:j], i, line))
            i = j + 1
            continue
        m = _NUM.match(text, i)
        if m:
            toks.append(Token("NUM", m.group(0), i, line))
            i = m.end()
            continue
        m = _IDENT.match(text, i)
        if m:
            word = m.group(0)
            up = word.upper()
            if up == "NAN":
                # D3 修复（2026-11-17）：step4 把 DRAWNULL 改写成文本 `NaN`，
                # 但它到这里一直被当成**变量名**，于是 undefined_refs 把每一条
                # 带 DRAWNULL 的输出都报成"未定义引用"。它其实是数值常量。
                toks.append(Token("NUM", "nan", i, line))
                i = m.end()
                continue
            if up in KEYWORDS:
                toks.append(Token("KW", up, i, line))
            else:
                toks.append(Token("IDENT", word, i, line))
            i = m.end()
            continue
        for op in _OPERATORS:
            if text.startswith(op, i):
                # D1 修复（2026-11-17）：`=` 是**比较**运算符，不许改写成 `:=`。
                # 旧实现把每个裸等号改写成 `:=`，导致 cmp_expr 认不出等值比较，
                # 语句提前结束、下一个 `:=` 抛 ParseError —— 任何含 `A=B` 的公式都进不了库。
                toks.append(Token("OP", op, i, line))
                i += len(op)
                break
        else:
            raise LexError(f"第 {line} 行：无法识别的字符 {ch!r}（位置 {i}）")
    toks.append(Token("EOF", "", n, line))
    return toks


# ---------------------------------------------------------------------------
# AST
# ---------------------------------------------------------------------------
@dataclass
class Node:
    def to_dict(self) -> dict:                     # pragma: no cover
        raise NotImplementedError

    def fingerprint(self) -> str:                  # pragma: no cover
        raise NotImplementedError


@dataclass
class Num(Node):
    value: float

    def to_dict(self) -> dict:
        return {"t": "num", "v": self.value}

    def fingerprint(self) -> str:
        v = self.value
        return str(int(v)) if float(v).is_integer() else repr(v)


@dataclass
class Var(Node):
    name: str

    def to_dict(self) -> dict:
        return {"t": "var", "n": self.name}

    def fingerprint(self) -> str:
        return self.name


@dataclass
class Call(Node):
    name: str
    args: list[Node] = field(default_factory=list)

    def to_dict(self) -> dict:
        return {"t": "call", "n": self.name, "a": [a.to_dict() for a in self.args]}

    def fingerprint(self) -> str:
        return f"{self.name}({','.join(a.fingerprint() for a in self.args)})"


@dataclass
class Un(Node):
    op: str
    operand: Node

    def to_dict(self) -> dict:
        return {"t": "un", "op": self.op, "x": self.operand.to_dict()}

    def fingerprint(self) -> str:
        return f"({self.op}{self.operand.fingerprint()})"


@dataclass
class Bin(Node):
    op: str
    left: Node
    right: Node

    def to_dict(self) -> dict:
        return {"t": "bin", "op": self.op,
                "l": self.left.to_dict(), "r": self.right.to_dict()}

    def fingerprint(self) -> str:
        return f"({self.left.fingerprint()}{self.op}{self.right.fingerprint()})"


@dataclass
class Bool(Node):
    op: str                                        # AND / OR
    items: list[Node] = field(default_factory=list)

    def to_dict(self) -> dict:
        return {"t": "bool", "op": self.op, "i": [x.to_dict() for x in self.items]}

    def fingerprint(self) -> str:
        return "(" + f"{self.op}".join(x.fingerprint() for x in self.items) + ")"


@dataclass
class Assign:
    name: str
    expr: Node
    is_output: bool                                # `:` 是输出，`:=` 是中间量

    def to_dict(self) -> dict:
        return {"name": self.name, "is_output": self.is_output,
                "expr": self.expr.to_dict()}


@dataclass
class Program:
    stmts: list[Assign] = field(default_factory=list)

    def to_dict(self) -> dict:
        return {"stmts": [s.to_dict() for s in self.stmts]}

    def fingerprint(self) -> str:
        return "|".join(f"{s.name}{':' if s.is_output else ':='}{s.expr.fingerprint()}"
                        for s in self.stmts)

    def sha16(self) -> str:
        return hashlib.sha256(self.fingerprint().encode()).hexdigest()[:16]


class ParseError(Exception):
    pass


# ---------------------------------------------------------------------------
# 语法（递归下降）
# ---------------------------------------------------------------------------
class Parser:
    def __init__(self, toks: list[Token]):
        self.toks = toks
        self.i = 0

    # --- 基础 ---
    @property
    def cur(self) -> Token:
        return self.toks[self.i]

    def eat(self, value: str | None = None) -> Token:
        t = self.cur
        if value is not None and t.value != value:
            raise ParseError(f"第 {t.line} 行：期望 {value!r}，实际 {t.value!r}")
        self.i += 1
        return t

    def accept(self, value: str) -> bool:
        if self.cur.value == value:
            self.i += 1
            return True
        return False

    # --- 语句 ---
    def parse(self) -> Program:
        prog = Program()
        while self.cur.kind != "EOF":
            if self.accept(";"):
                continue
            prog.stmts.append(self.statement())
            self.accept(";")
        return prog

    def statement(self) -> Assign:
        t = self.cur
        if t.kind == "IDENT" and self.toks[self.i + 1].value in (":=", ":"):
            name = t.value.upper()
            op = self.toks[self.i + 1].value
            self.i += 2
            expr = self.expr()
            return Assign(name, expr, is_output=(op == ":"))
        # 无名输出（极少见）：整句当匿名赋值，用占位名，避免丢逻辑
        expr = self.expr()
        return Assign(f"_ANON_{t.line}", expr, is_output=True)

    # --- 表达式 ---
    def expr(self) -> Node:
        return self.or_expr()

    def or_expr(self) -> Node:
        items = [self.and_expr()]
        while self.accept("OR") or self.accept("||"):
            items.append(self.and_expr())
        return items[0] if len(items) == 1 else Bool("OR", items)

    def and_expr(self) -> Node:
        items = [self.not_expr()]
        while self.accept("AND") or self.accept("&&"):
            items.append(self.not_expr())
        return items[0] if len(items) == 1 else Bool("AND", items)

    def not_expr(self) -> Node:
        if self.accept("NOT"):
            return Un("NOT", self.not_expr())
        return self.cmp_expr()

    def cmp_expr(self) -> Node:
        left = self.add_expr()
        if self.cur.kind == "OP" and self.cur.value in (">", "<", ">=", "<=", "=", "<>", "!="):
            op = self.eat().value
            right = self.add_expr()
            return Bin("<>" if op == "!=" else op, left, right)
        return left

    def add_expr(self) -> Node:
        node = self.mul_expr()
        while self.cur.kind == "OP" and self.cur.value in ("+", "-"):
            op = self.eat().value
            node = Bin(op, node, self.mul_expr())
        return node

    def mul_expr(self) -> Node:
        node = self.unary()
        while self.cur.kind == "OP" and self.cur.value in ("*", "/"):
            op = self.eat().value
            node = Bin(op, node, self.unary())
        return node

    def unary(self) -> Node:
        if self.cur.kind == "OP" and self.cur.value in ("+", "-"):
            op = self.eat().value
            inner = self.unary()
            if op == "-" and isinstance(inner, Num):
                return Num(-inner.value)
            if op == "+":
                return inner
            return Un("-", inner)
        return self.atom()

    def atom(self) -> Node:
        t = self.cur
        if t.kind == "NUM":
            self.i += 1
            return Num(float(t.value))
        if t.kind == "STR":
            self.i += 1
            return Var(f"'{t.value}'")             # 字符串常量（剥离后一般不该出现）
        if t.kind == "IDENT":
            self.i += 1
            name = t.value.upper()
            if self.accept("("):
                args = []
                if not self.accept(")"):
                    args.append(self.expr())
                    while self.accept(","):
                        args.append(self.expr())
                    self.eat(")")
                return Call(name, args)
            return Var(name)
        if t.value == "(":
            self.eat("(")
            node = self.expr()
            self.eat(")")
            return node
        raise ParseError(f"第 {t.line} 行：意外的 {t.kind} {t.value!r}")


def parse(text: str) -> Program:
    return Parser(tokenize(text)).parse()


# ---------------------------------------------------------------------------
# AST 上的确定性查询（这些是"替代 LLM 判断"的核心）
# ---------------------------------------------------------------------------
class FutureFunctionError(Exception):
    pass


def check_future(prog: Program) -> list[dict]:
    """Q7 的代码部分：REF 负参 / 引用未来 K 线。返回违规清单（空 = 通过）。"""
    bad: list[dict] = []

    def walk(n: Node, stmt: str) -> None:
        if isinstance(n, Call):
            if n.name == "REF" and len(n.args) >= 2:
                arg = n.args[1]
                if isinstance(arg, Num) and arg.value < 0:
                    bad.append({"var": stmt, "func": "REF", "arg": arg.value,
                                "reason": "REF 负参 = 引用未来数据（Q7 一票否决）"})
            if n.name in ("REFX", "REFXV", "BACKSET"):
                bad.append({"var": stmt, "func": n.name, "arg": None,
                            "reason": f"{n.name} 是未来函数"})
            for a in n.args:
                walk(a, stmt)
        elif isinstance(n, Un):
            walk(n.operand, stmt)
        elif isinstance(n, Bin):
            walk(n.left, stmt)
            walk(n.right, stmt)
        elif isinstance(n, Bool):
            for x in n.items:
                walk(x, stmt)

    for s in prog.stmts:
        walk(s.expr, s.name)
    return bad


def bool_candidates(prog: Program) -> list[dict]:
    """P-B §六 第 1 步：抽出"可成为信号"的布尔量。

    判定**看根节点类型**，不做语义猜测：
      CROSS(...) / 比较运算 / AND / OR / NOT  → 布尔
      IF(...) 的返回值若两支都是布尔 → 也算（冒泡一层）
    这就是"指标 ≠ 策略"那一步的机器部分，它只负责列候选，**勾选是人的事**。
    """
    out: list[dict] = []
    for s in prog.stmts:
        kind = _bool_kind(s.expr)
        if kind:
            out.append({
                "name": s.name,
                "is_output": s.is_output,
                "kind": kind,
                "expr_fingerprint": s.expr.fingerprint(),
                "semantics": _semantics(s.expr),
            })
    return out


def _bool_kind(n: Node) -> str | None:
    if isinstance(n, Bool):
        return n.op
    if isinstance(n, Bin) and n.op in (">", "<", ">=", "<=", "=", "<>"):
        return "COMPARE"
    if isinstance(n, Call):
        if n.name == "CROSS":
            return "CROSS"
        if n.name == "FILTER":
            return "FILTER"
        if n.name in ("BARSLASTCOUNT",):
            return "COUNTER"
        if n.name == "IF" and len(n.args) == 3:
            a, b = _bool_kind(n.args[1]), _bool_kind(n.args[2])
            if a and b:
                return "IF"
        return None
    if isinstance(n, Un) and n.op == "NOT":
        return "NOT"
    return None


def _semantics(n: Node) -> str:
    """生成一句人话（模板拼接，**不调 LLM**）。

    P-B §六 第 2 步要求"变量名 + 一句话语义"，这句话用语法结构就能拼出来。
    拼不出来时给结构描述而不是编语义——编语义正是 Q8 追溯失效的开始。

    递归走 `_bool_desc`：布尔节点逐层翻译成"上穿 / 且 / 或 / 非"，
    非布尔节点降级到 `_sem` 给结构式。**绝不猜业务含义**。
    """
    return _bool_desc(n)


def _bool_desc(n: Node) -> str:
    kind = _bool_kind(n)
    if kind is None:
        return _sem(n)
    if isinstance(n, Call) and n.name == "CROSS" and len(n.args) == 2:
        return f"{_sem(n.args[0])} 上穿 {_sem(n.args[1])}"
    if isinstance(n, Call) and n.name == "FILTER" and len(n.args) == 2:
        return f"{_bool_desc(n.args[0])}，且信号后 {_sem(n.args[1])} 周期内不重复触发"
    if isinstance(n, Bin) and n.op in (">", "<", ">=", "<=", "=", "<>"):
        word = {">": "大于", "<": "小于", ">=": "不低于", "<=": "不高于",
                "=": "等于", "<>": "不等于"}[n.op]
        return f"{_sem(n.left)} {word} {_sem(n.right)}"
    if isinstance(n, Bool):
        joiner = " 且 " if n.op == "AND" else " 或 "
        return joiner.join(_bool_desc(x) for x in n.items)
    if isinstance(n, Un) and n.op == "NOT":
        return f"非({_bool_desc(n.operand)})"
    if isinstance(n, Call) and n.name == "IF" and len(n.args) == 3:
        return f"当 {_bool_desc(n.args[0])} 时取 [{_bool_desc(n.args[1])}]，否则取 [{_bool_desc(n.args[2])}]"
    return _sem(n)


def _sem(n: Node, depth: int = 0) -> str:
    if depth > 3:
        return n.fingerprint()
    if isinstance(n, Var):
        return n.name
    if isinstance(n, Num):
        return n.fingerprint()
    if isinstance(n, Call):
        args = ",".join(_sem(a, depth + 1) for a in n.args)
        alias = {"MA": "MA", "EMA": "EMA", "SMA": "SMA", "HHV": "HHV", "LLV": "LLV",
                 "REF": "REF", "STD": "STD", "SUM": "SUM"}.get(n.name, n.name)
        return f"{alias}({args})"
    if isinstance(n, Bin):
        return f"({_sem(n.left, depth + 1)}{n.op}{_sem(n.right, depth + 1)})"
    if isinstance(n, Un):
        return f"{n.op}{_sem(n.operand, depth + 1)}"
    if isinstance(n, Bool):
        return "(" + (" 且 " if n.op == "AND" else " 或 ").join(
            _sem(x, depth + 1) for x in n.items) + ")"
    return n.fingerprint()


def var_refs(prog: Program) -> dict[str, set[str]]:
    """每个变量定义所依赖的上游变量（用于建依赖图、查未定义引用）。"""
    deps: dict[str, set[str]] = {}
    defined = {s.name for s in prog.stmts}
    for s in prog.stmts:
        used: set[str] = set()

        def walk(n: Node) -> None:
            if isinstance(n, Var):
                used.add(n.name)
            elif isinstance(n, Call):
                for a in n.args:
                    walk(a)
            elif isinstance(n, Un):
                walk(n.operand)
            elif isinstance(n, Bin):
                walk(n.left)
                walk(n.right)
            elif isinstance(n, Bool):
                for x in n.items:
                    walk(x)

        walk(s.expr)
        deps[s.name] = {u for u in used if u in defined}
    return deps


def undefined_refs(prog: Program, allow: set[str]) -> list[str]:
    """引用了既不是前序定义、也不在白名单列/函数里的名字 → 拼错或漏剥。"""
    defined: set[str] = set()
    bad: list[str] = []
    for s in prog.stmts:
        used: set[str] = set()

        def walk(n: Node) -> None:
            if isinstance(n, Var):
                used.add(n.name)
            elif isinstance(n, Call):
                for a in n.args:
                    walk(a)
            elif isinstance(n, Un):
                walk(n.operand)
            elif isinstance(n, Bin):
                walk(n.left)
                walk(n.right)
            elif isinstance(n, Bool):
                for x in n.items:
                    walk(x)

        walk(s.expr)
        for u in sorted(used):
            if u.startswith("'") or u in defined or u in allow:
                continue
            bad.append(f"{s.name} 引用了未定义变量 {u}")
        defined.add(s.name)
    return bad


# ---------------------------------------------------------------------------
# 自检
# ---------------------------------------------------------------------------
def _selftest() -> list[tuple[str, bool, str]]:
    res: list[tuple[str, bool, str]] = []

    def check(name: str, cond: bool, detail: str = "") -> None:
        res.append((name, bool(cond), detail))

    p = parse("RSV:=(CLOSE-LLV(LOW,9))/(HHV(HIGH,9)-LLV(LOW,9))*100;")
    check("T1 单条赋值可解析，根节点是乘法",
          isinstance(p.stmts[0].expr, Bin) and p.stmts[0].expr.op == "*")

    p2 = parse("BC:=CROSS(K,D) AND D<20;\nBSIG:FILTER(BC,4);")
    check("T2 布尔组合解析为 Bool(AND)", isinstance(p2.stmts[0].expr, Bool))
    check("T3 `:=` 与 `:` 正确区分",
          p2.stmts[0].is_output is False and p2.stmts[1].is_output is True)

    cands = bool_candidates(p2)
    names = {c["name"] for c in cands}
    check("T4 信号候选抽出 BC 与 BSIG", {"BC", "BSIG"} <= names, str(names))
    sem = {c["name"]: c["semantics"] for c in cands}
    check("T5 BC 的语义是模板拼出的人话（含 上穿 与 且）",
          "上穿" in sem.get("BC", "") and "且" in sem.get("BC", ""), sem.get("BC", ""))
    check("T5b BSIG 语义含 FILTER 解释", "FILTER" in sem.get("BSIG", "")
          or "不重复触发" in sem.get("BSIG", ""), sem.get("BSIG", ""))

    p3 = parse("X:=REF(C,-1);")
    check("T6 REF 负参被未来函数检查抓到",
          len(check_future(p3)) == 1 and check_future(p3)[0]["arg"] == -1.0)

    p4 = parse("X:=REF(C,0);\nY:=REF(C,1);")
    check("T7 REF 0 与正参都合法", check_future(p4) == [])

    p5 = parse("A:=IF(C>O,1,0);")
    check("T8 IF 数值分支不算布尔候选", bool_candidates(p5) == [])

    p6 = parse("A:=IF(C>O,1,0);\nB:=IF(C>O,CROSS(C,MA(C,5)),CROSS(MA(C,5),C));")
    check("T9 IF 双布尔分支才算候选",
          [c["name"] for c in bool_candidates(p6)] == ["B"])

    p7 = parse("K:SMA(RSV,3,1);")
    check("T10 函数调用三参数解析正确",
          isinstance(p7.stmts[0].expr, Call) and len(p7.stmts[0].expr.args) == 3)

    a = parse("RSV:=(CLOSE-LLV(LOW,9))/(HHV(HIGH,9)-LLV(LOW,9))*100;")
    b = parse("RSV := ( CLOSE - LLV( LOW , 9 ) ) / ( HHV( HIGH , 9 ) - LLV( LOW , 9 ) ) * 100 ;")
    check("T11 空格差异→同一指纹", a.sha16() == b.sha16(),
          f"{a.sha16()} vs {b.sha16()}")

    c = parse("RSV:=(CLOSE-LLV(LOW,8))/(HHV(HIGH,9)-LLV(LOW,9))*100;")
    check("T12 参数不同→不同指纹", a.sha16() != c.sha16())

    p8 = parse("A:=MA(C,5);\nB:A*2;")
    refs = var_refs(p8)
    check("T13 依赖图正确", refs["B"] == {"A"} and refs["A"] == set(), str(refs))

    p9 = parse("A:=MA(B,5);")
    bad = undefined_refs(p9, allow={"C", "O", "H", "L", "V"})
    check("T14 未定义引用被抓出", len(bad) == 1 and "B" in bad[0], str(bad))

    try:
        parse("A:=MA(C,5")
        check("T15 括号不配平应报错", False)
    except ParseError:
        check("T15 括号不配平应报错", True)

    p10 = parse("X:=-MA(C,5);")
    check("T16 一元负号可解析", isinstance(p10.stmts[0].expr, Un))

    p11 = parse("X:=NOT(C>O);")
    check("T17 NOT 可解析", isinstance(p11.stmts[0].expr, Un) and p11.stmts[0].expr.op == "NOT")
    return res


if __name__ == "__main__":
    rows = _selftest()
    bad = [r for r in rows if not r[1]]
    for name, ok, detail in rows:
        print(("PASS " if ok else "FAIL ") + name + (("  | " + detail) if detail and not ok else ""))
    print(f"\n{len(rows) - len(bad)}/{len(rows)} PASS")
    raise SystemExit(1 if bad else 0)
