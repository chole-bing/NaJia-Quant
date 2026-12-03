#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""裁定证据的**唯一抽取口径**（single source of truth）。

为什么要有这个库（R50-01 / 本轮根因）
------------------------------------
`state/loop/human_rulings.json` 跨了 50 轮，证据字段的**存放形态至少 4 种**：

  1. `evidence: [{cmd, out, exit}]`            —— 早期形态（HR-01 起）
  2. `evidence_r38: {evidence_cmd, evidence_exit, note}` —— r38 期形态（18 条）
  3. `partial_evidence: {cmd, out, exit}`      —— 部分完成形态（4 条）
  4. `evidence: {at, by, gate_ctl: "...exit=0", g26_ctl: {cmd, exit, result}, ...}`
     —— 自由结构，命令塞在任意子键里（16 条）

而 `check_applied_evidence.py` 只读 `r["evidence"]` 且只做正则，于是把
`evidence_r38` / `partial_evidence` 里的真证据全判成「无任何可重跑命令」，
又反过来漏掉自由结构里以「叙述 + exit=0」形式存在的证据。
**这是假红，不是真缺口**——和本轮 P04（判据没扣非交付）、
HR-69（命令名不一致）、check_actions（英文子串猜参数）同一类病：
检查器自己只认一种形态，就把另一种形态的对账判成错。

本库只做三件事，其余一概不管：
  · `iter_evidence()`  —— 递归扫出所有 (cmd, exit, out) 候选，不挑字段名；
  · `classify()`       —— 把候选分成 runtime / narrative / empty 三档；
  · `summarize()`      —— 给出台账级计数，供检查器与报告共用同一套数。

不改台账、不跑命令、不判业务对错（跑命令的在 verify_applied_runtime.py）。
"""
from __future__ import annotations

import json
import re
from dataclasses import dataclass, field
from typing import Any, Iterator

# 所有可能承载证据的顶层字段（跨轮新增就加到这里，别在各检查器里各抄一份）
EVIDENCE_KEYS: tuple[str, ...] = (
    "evidence",
    "evidence_r38",
    "evidence_r39",
    "evidence_r40",
    "evidence_49",
    "evidence_50",
    "partial_evidence",
)

# 子键别名：任一层 dict 命中即认
_CMD_KEYS = ("cmd", "evidence_cmd", "command", "run", "命令")
_EXIT_KEYS = ("exit", "evidence_exit", "exit_code", "rc", "退出码")
_OUT_KEYS = ("out", "evidence_out", "result", "output", "stdout", "输出",
             "note", "evidence_note", "verdict_note")

# 一条字符串要算「可重跑命令」的最低特征
_CMD_HINT = re.compile(
    r"(\.venv[\\/]Scripts[\\/]python|python\s+-c|python\s+-m|python\s+scripts|python\s+ui"
    r"|python\s+accept|python\s+d[\\/]|curl\s|node\s|npx\s|grep\s|pytest|npm\s"
    r"|\.ps1|\.sh\b|accept/[A-Za-z_]+\.py|scripts/[A-Za-z0-9_]+\.py)",
    re.I,
)
# 「有实际结果」的特征
_RESULT_HINT = re.compile(
    r"(exit|退出码|EXIT=|PASS|FAIL|GREEN|RED|=\s*-?\d|\d+\s*/\s*\d+|ok=|条|处|行|bytes)",
    re.I,
)


@dataclass
class Candidate:
    """一条从任意形态里捞出来的证据候选。"""

    field: str          # 顶层字段名，如 evidence_r38
    path: str           # 字段内路径，如 "g26_ctl" / "[0]"
    cmd: str | None
    exit: Any
    out: str | None
    raw: Any = field(default=None, repr=False)

    @property
    def has_cmd(self) -> bool:
        return bool(self.cmd and _CMD_HINT.search(self.cmd) and not _looks_like_prose(self.cmd))

    @property
    def has_exit(self) -> bool:
        if self.exit is None or self.exit == "":
            return False
        return True

    @property
    def has_out(self) -> bool:
        return bool(self.out and _RESULT_HINT.search(str(self.out)))

    @property
    def tier(self) -> str:
        """runtime=命令+实际退出码且带结果；narrative=有命令但无退出码；weak=只有叙述。"""
        if self.has_cmd and self.has_exit and self.has_out:
            return "runtime"
        if self.has_cmd and self.has_out:
            return "narrative"
        if self.has_cmd or self.has_out:
            return "weak"
        return "empty"


def _looks_like_prose(s: str) -> bool:
    """含箭头/中文说明长句的，通常是人写的解释而不是可执行命令。"""
    s = s.strip()
    if "->" in s or "→" in s:
        return True
    return len(s) > 300


def _first(d: dict, keys: tuple[str, ...]) -> Any:
    for k in keys:
        if k in d and d[k] not in (None, "", [], {}):
            return d[k]
    return None


def _walk(node: Any, fld: str, path: str, acc: list[Candidate]) -> None:
    if isinstance(node, dict):
        cmd = _first(node, _CMD_KEYS)
        exit_v = _first(node, _EXIT_KEYS)
        out_v = _first(node, _OUT_KEYS)
        if cmd is not None or exit_v is not None or out_v is not None:
            acc.append(Candidate(
                field=fld, path=path or "<root>",
                cmd=str(cmd) if cmd is not None else None,
                exit=exit_v,
                out=str(out_v) if out_v is not None else None,
                raw=node,
            ))
            # 同一层既给了 cmd 又给了 result，视为完整；但子键里可能还有别的证据，继续走
        for k, v in node.items():
            _walk(v, fld, f"{path}.{k}" if path else str(k), acc)
    elif isinstance(node, list):
        for i, v in enumerate(node):
            _walk(v, fld, f"{path}[{i}]", acc)
    elif isinstance(node, str):
        # 裸字符串也认：只要求出现命令特征
        if _CMD_HINT.search(node):
            acc.append(Candidate(field=fld, path=path or "<root>",
                                 cmd=node, exit=None, out=node, raw=node))
        elif _RESULT_HINT.search(node):
            acc.append(Candidate(field=fld, path=path or "<root>",
                                 cmd=None, exit=None, out=node, raw=node))


def iter_evidence(ruling: dict) -> Iterator[Candidate]:
    """递归扫出一条裁定的全部证据候选（跨所有已知字段，不挑形态）。"""
    acc: list[Candidate] = []
    for fld in EVIDENCE_KEYS:
        if fld in ruling:
            _walk(ruling[fld], fld, "", acc)
    return iter(acc)


def best_tier(ruling: dict) -> tuple[str, Candidate | None]:
    """取该裁定证据的最高档；同档取 exit 为数字的那条（优先可复算）。"""
    cands = [c for c in iter_evidence(ruling)]
    if not cands:
        return "empty", None
    order = {"runtime": 3, "narrative": 2, "weak": 1, "empty": 0}
    cands.sort(key=lambda c: (order[c.tier], 1 if isinstance(c.exit, int) else 0), reverse=True)
    top = cands[0]
    return top.tier, top


def classify(ruling: dict) -> str:
    return best_tier(ruling)[0]


def summarize(rulings: list[dict]) -> dict:
    """台账级计数。所有检查器/报告都必须用这一份，避免各算一套。"""
    applied = [r for r in rulings if r.get("applied") is True]
    buckets: dict[str, list[str]] = {"runtime": [], "narrative": [], "weak": [], "empty": []}
    for r in applied:
        rid = str(r.get("id") or "?")
        buckets[classify(r)].append(rid)
    return {
        "applied_total": len(applied),
        "runtime": buckets["runtime"],
        "narrative": buckets["narrative"],
        "weak": buckets["weak"],
        "empty": buckets["empty"],
        "counts": {k: len(v) for k, v in buckets.items()},
    }


def load_rulings(path) -> list[dict]:
    doc = json.loads(open(path, encoding="utf-8-sig").read())
    if isinstance(doc, dict):
        return list(doc.get("rulings") or [])
    return list(doc)
