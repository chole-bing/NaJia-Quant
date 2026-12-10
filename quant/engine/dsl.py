"""P-A · DSL 表达式解析 → AST，白名单校验。

硬边界（P-A 卡 §三 P-A.4）：
  - 算子 22 个，窗口只许 8 档，depth <= 6，算子总数 <= 12，if_else 最多 1 层
  - 只有 10 个列名（adj_factor 复权后从可引用列表移除）
  - 禁止任何 Python 语句、shift(-n)、rolling 中心对齐、跨标的运算、外部数据

三个算子语义（不得自行解释）：
  ts_delta(x, n) = x - x.shift(n)            绝对差，不是收益率
  ts_mean(x, n)  = rolling(n).mean()          前 n-1 行 NaN，不得 fillna(0)
  rank(x)        = 横截面升序百分位 (order-1)/(N-1)，并列取平均序，N=1 → 0.5
"""
from __future__ import annotations

from dataclasses import dataclass, field
from typing import Iterator, Sequence

# ---------------------------------------------------------------- 白名单 ----

COLUMNS: frozenset[str] = frozenset(
    {"open", "high", "low", "close", "volume", "amount", "turn", "pct_chg", "preclose"}
)
# adj_factor 在 panel 加载后已被用于复权，不再允许直接引用
ADJ_COLUMN = "adj_factor"

WINDOWS: frozenset[int] = frozenset({2, 3, 5, 10, 20, 60, 120, 250})

# 时序算子：最后一个参数是窗口
TS_UNARY = ("ts_mean", "ts_std", "ts_sum", "ts_min", "ts_max", "ts_delta",
            "ts_pctchange", "ts_rank", "ts_skew", "ts_kurt", "ts_argmax",
            "ts_argmin", "decay_linear")
TS_BINARY = ("ts_corr", "ts_cov")
CROSS_OPS = ("rank", "zscore", "min_max")
UNARY_OPS = ("log", "abs", "sign")
TERNARY_OPS = ("if_else",)

ALL_OPS: frozenset[str] = frozenset(TS_UNARY + TS_BINARY + CROSS_OPS + UNARY_OPS + TERNARY_OPS)
assert len(ALL_OPS) == 22, f"算子必须 22 个，实际 {len(ALL_OPS)}"

# 未来函数：不在白名单里，但要给出可读的拒绝原因
FORBIDDEN_FUNCS: frozenset[str] = frozenset(
    {"shift", "ref", "delay", "future", "lead", "next", "forward", "roll", "rolling"}
)
FORBIDDEN_TOKENS: frozenset[str] = frozenset({"future", "fillna", "eval", "exec", "import", "__"})

MAX_DEPTH = 6
MAX_OPS = 12
MAX_IFELSE_NESTING = 1


# --------------------------------------------------------------- 异常 ----

class DSLError(Exception):
    """DSL 校验失败的基类。"""


class ParseError(DSLError):
    pass


class WhiteListError(DSLError):
    pass


class ComplexityError(DSLError):
    pass


class FutureFunctionError(DSLError):
    pass


class RankInputError(DSLError):
    """rank 收到非截面输入（单标的时序向量 / 常量）。"""


# --------------------------------------------------------------- AST ----

@dataclass(frozen=True)
class Node:
    pass


@dataclass(frozen=True)
class Const(Node):
    value: float

    def __str__(self) -> str:
        return f"{self.value:g}"


@dataclass(frozen=True)
class Column(Node):
    name: str

    def __str__(self) -> str:
        return self.name


@dataclass(frozen=True)
class Call(Node):
    func: str
    args: tuple[Node, ...]
    window: int | None = None  # 时序算子的窗口（已校验在 8 档内）

    def __str__(self) -> str:
        parts = [str(a) for a in self.args]
        if self.window is not None:
            parts.append(str(self.window))
        return f"{self.func}({', '.join(parts)})"


# --------------------------------------------------------- AST 工具 ----

def walk(node: Node) -> Iterator[Node]:
    yield node
    if isinstance(node, Call):
        for a in node.args:
            yield from walk(a)


def count_ops(node: Node) -> int:
    return sum(1 for n in walk(node) if isinstance(n, Call))


def depth_of(node: Node) -> int:
    """叶子 = 0；每次套一层函数 +1。rank(ts_delta(close,5)) → 2。"""
    if isinstance(node, Call):
        return 1 + max((depth_of(a) for a in node.args), default=0)
    return 0


def max_ifelse_nesting(node: Node, cur: int = 0) -> int:
    if not isinstance(node, Call):
        return cur
    nxt = cur + 1 if node.func == "if_else" else cur
    return max([nxt] + [max_ifelse_nesting(a, nxt) for a in node.args])


def referenced_columns(node: Node) -> set[str]:
    return {n.name for n in walk(node) if isinstance(n, Column)}


# --------------------------------------------------------------- 词法 ----

@dataclass
class Token:
    kind: str  # IDENT / NUMBER / LPAREN / RPAREN / COMMA
    text: str
    pos: int


def tokenize(expr: str) -> list[Token]:
    toks: list[Token] = []
    i, n = 0, len(expr)
    while i < n:
        ch = expr[i]
        if ch.isspace():
            i += 1
            continue
        if ch == "(":
            toks.append(Token("LPAREN", ch, i)); i += 1; continue
        if ch == ")":
            toks.append(Token("RPAREN", ch, i)); i += 1; continue
        if ch == ",":
            toks.append(Token("COMMA", ch, i)); i += 1; continue
        if ch.isdigit() or (ch in "+-" and i + 1 < n and (expr[i + 1].isdigit() or expr[i + 1] == ".")):
            j = i + 1
            while j < n and (expr[j].isdigit() or expr[j] == "."):
                j += 1
            toks.append(Token("NUMBER", expr[i:j], i))
            i = j
            continue
        if ch.isalpha() or ch == "_":
            j = i + 1
            while j < n and (expr[j].isalnum() or expr[j] == "_"):
                j += 1
            toks.append(Token("IDENT", expr[i:j], i))
            i = j
            continue
        raise ParseError(f"非法字符 {ch!r} @ {i}，表达式只允许函数调用、列名、数字：{expr!r}")
    return toks


# --------------------------------------------------------------- 解析 ----

class _Parser:
    def __init__(self, expr: str):
        self.expr = expr
        self.toks = tokenize(expr)
        self.i = 0

    def peek(self) -> Token | None:
        return self.toks[self.i] if self.i < len(self.toks) else None

    def take(self) -> Token:
        t = self.peek()
        if t is None:
            raise ParseError(f"表达式意外结束：{self.expr!r}")
        self.i += 1
        return t

    def parse(self) -> Node:
        if not self.toks:
            raise ParseError("表达式为空")
        node = self.parse_term()
        if self.peek() is not None:
            raise ParseError(f"多余内容 @ {self.peek().pos}: {self.peek().text!r}（表达式：{self.expr!r}）")
        return node

    def parse_term(self) -> Node:
        t = self.take()
        if t.kind == "NUMBER":
            return Const(float(t.text))
        if t.kind != "IDENT":
            raise ParseError(f"期望函数名或列名 @ {t.pos}，得到 {t.text!r}")

        name = t.text
        nxt = self.peek()
        if nxt is not None and nxt.kind == "LPAREN":
            self.take()  # '('
            args: list[Node] = []
            if self.peek() is not None and self.peek().kind != "RPAREN":
                args.append(self.parse_term())
                while self.peek() is not None and self.peek().kind == "COMMA":
                    self.take()
                    args.append(self.parse_term())
            if self.peek() is None or self.peek().kind != "RPAREN":
                raise ParseError(f"{name}( 缺少右括号")
            self.take()  # ')'
            return Call(name, tuple(args))
        # 裸标识符 = 列名
        return Column(name)


def parse_raw(expr: str) -> Node:
    """只做语法解析，不做白名单/复杂度校验（自检与调试用）。"""
    return _Parser(expr).parse()


def parse(expr: str) -> Node:
    """解析 + 静态校验，返回 AST。"""
    ast = _Parser(expr).parse()
    validate(ast, expr)
    return ast


# --------------------------------------------------------------- 校验 ----

def validate(ast: Node, expr: str) -> None:
    # 1. 未来函数 / 危险 token
    for tok in tokenize(expr):
        if tok.kind == "IDENT" and tok.text in FORBIDDEN_TOKENS:
            raise FutureFunctionError(f"表达式含禁用标识符 {tok.text!r}：{expr!r}")
    for n in walk(ast):
        if isinstance(n, Call):
            if n.func in FORBIDDEN_FUNCS:
                raise FutureFunctionError(
                    f"表达式含未来函数 {n.func!r}（shift(-n) 类负向位移一律禁止）：{expr!r}"
                )

    # 2. 白名单 + 参数个数 + 窗口档位
    for n in walk(ast):
        if isinstance(n, Column):
            if n.name == ADJ_COLUMN:
                raise WhiteListError(f"adj_factor 用于复权后不可在表达式中直接引用：{expr!r}")
            if n.name not in COLUMNS:
                raise WhiteListError(f"列名 {n.name!r} 不在白名单：{sorted(COLUMNS)}")
        elif isinstance(n, Call):
            if n.func in FORBIDDEN_FUNCS:
                continue
            if n.func not in ALL_OPS:
                raise WhiteListError(
                    f"算子 {n.func!r} 不在 22 个白名单算子内（禁止 Python 语句/外部数据）：{expr!r}"
                )
            # arity 在 bind_windows 里检查（此时窗口参数尚未抽离）

    # 3. 复杂度
    ops = count_ops(ast)
    dep = depth_of(ast)
    if ops > MAX_OPS:
        raise ComplexityError(f"算子数 {ops} > 上限 {MAX_OPS}：{expr!r}")
    if dep > MAX_DEPTH:
        raise ComplexityError(f"depth {dep} > 上限 {MAX_DEPTH}：{expr!r}")
    if max_ifelse_nesting(ast) > MAX_IFELSE_NESTING:
        raise ComplexityError(f"if_else 嵌套超过 {MAX_IFELSE_NESTING} 层：{expr!r}")


def _check_arity_after(node: Call, expr: str) -> None:
    """bind_windows 之后：窗口参数已被抽走，只剩数据参数。"""
    if node.func in TS_UNARY:
        want = 1
    elif node.func in TS_BINARY:
        want = 2
    elif node.func in TERNARY_OPS:
        want = 3
    else:  # CROSS_OPS / UNARY_OPS
        want = 1
    if len(node.args) != want:
        raise ParseError(f"{node.func} 需要 {want} 个数据参数，得到 {len(node.args)} 个：{expr!r}")


def bind_windows(ast: Node, expr: str = "") -> Node:
    """把 ts_* 的最后一个参数（数字）抽成 window 字段，并校验 8 档。

    返回新的 AST（Call 节点被替换为带 window 的版本）。
    """
    if not isinstance(ast, Call):
        return ast
    args = tuple(bind_windows(a, expr) for a in ast.args)
    node = Call(ast.func, args)
    if ast.func in TS_UNARY:
        if len(args) != 2:
            raise ParseError(f"{ast.func} 需要 (x, window)，得到 {len(args)} 个参数：{expr!r}")
        win = _as_window(args[1], ast.func, expr)
        return Call(ast.func, (args[0],), win)
    if ast.func in TS_BINARY:
        if len(args) != 3:
            raise ParseError(f"{ast.func} 需要 (x, y, window)，得到 {len(args)} 个参数：{expr!r}")
        win = _as_window(args[2], ast.func, expr)
        return Call(ast.func, (args[0], args[1]), win)
    _check_arity_after(node, expr)
    return node


def _as_window(node: Node, func: str, expr: str) -> int:
    if not isinstance(node, Const) or node.value != int(node.value):
        raise ParseError(f"{func} 的窗口必须是整数常量，得到 {node!r}：{expr!r}")
    win = int(node.value)
    if win not in WINDOWS:
        raise WhiteListError(f"{func} 窗口 {win} 不在 8 档 {sorted(WINDOWS)} 内：{expr!r}")
    return win


def check_rank_inputs(ast: Node, n_codes: int | None = None, expr: str = "") -> None:
    """rank 的输入边界。

    rank 只接受「同一交易日、跨标的」的截面向量。两类非法输入：
      (a) 常量标量          —— 不是截面
      (b) 单标的时序向量     —— n_codes == 1 时，某日截面只有一个值，
                                (order-1)/(N-1) 的分母为 0，语义全错，
                                此类排名必须用 ts_rank
    """
    for n in walk(ast):
        if not isinstance(n, Call) or n.func != "rank":
            continue
        arg = n.args[0]
        if isinstance(arg, Const):
            raise RankInputError(f"rank 的入参是常量，不是截面：{expr!r}")
        if n_codes is not None and n_codes < 2:
            raise RankInputError(
                f"rank 收到单标的时序向量（截面标的数={n_codes} < 2），"
                f"时序排名请用 ts_rank：{expr!r}"
            )


def compile_expr(expr: str, n_codes: int | None = None) -> Node:
    """解析 → 绑窗口 → rank 输入边界检查，返回可执行的 AST。"""
    ast = parse(expr)
    ast = bind_windows(ast, expr)
    check_rank_inputs(ast, n_codes=n_codes, expr=expr)
    return ast


def expr_hash(expr: str) -> str:
    """表达式规范化后的 sha256（去空白、小写），用于去重与可复现。"""
    import hashlib
    import re

    norm = re.sub(r"\s+", "", expr).lower()
    return hashlib.sha256(norm.encode("utf-8")).hexdigest()


def canonical(expr: str) -> str:
    """规范化字符串：去空白 + 小写。"""
    import re

    return re.sub(r"\s+", "", expr).lower()
