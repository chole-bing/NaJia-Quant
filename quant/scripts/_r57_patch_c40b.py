# -*- coding: utf-8 -*-
"""把 C40 从 CASES 移出，改为 UNCOVERABLE 登记（附手工复现命令）。"""
import ast
import io
from pathlib import Path

p = Path(__file__).resolve().parent / "gate_selftest.py"
s = io.open(p, encoding="utf-8").read()

case = '    ("C40", "G30", "FAIL",  "backlog_sync.check_exit=1 → G30 必须报看板两账没对上", m_g30_sync_bad, 1, 52),\n'
assert case in s, "找不到 C40 行"
s = s.replace(case, "")

old_unc = '''UNCOVERABLE = {}'''
new_unc = '''UNCOVERABLE = {
    # r57：G30 的证伪在 selftest 的 fixture 机制里做不到 —— 它需要 >=51 轮的完整账
    # （result_NN + backlog_claim_NN + backlog_receipt_NN 三端齐全），而 selftest 的
    # 基线轮次固定 33，造 52 轮时 G30 干脆不输出（实测 BLOCKED「该轮次下 G30 根本没输出」）。
    # 但「结构上测不了」不等于「没验过」：r57 用真账本副本手工证伪过一次，命令如下，
    # 结果 G30 => FAIL「backlog_sync.check_exit != 0（实际 1）」。
    #   cp -r state/loop state/_g30test  → 改 result_57.backlog_sync.check_exit=1
    #   python accept/_loop_gate.py --round 57 --state-dir state/_g30test --json out.json
    # 这是登记事实，不是豁免：下一轮若能把 fixture 扩到 52 轮，应把 C40 加回来。
    "G30": "需 ≥51 轮完整账（三端齐全），selftest 基线 33 造不出；r57 已用真账本副本手工证伪",
}'''
assert old_unc in s
s = s.replace(old_unc, new_unc)
io.open(p, "w", encoding="utf-8").write(s)
ast.parse(s)
print("patched OK")
