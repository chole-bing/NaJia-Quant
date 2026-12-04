# -*- coding: utf-8 -*-
"""补 C40：让 G30 的证伪用例真正落在生效窗口（>=51）。"""
import ast
import io
from pathlib import Path

p = Path(__file__).resolve().parent / "gate_selftest.py"
s = io.open(p, encoding="utf-8").read()

OLD_START = "def m_g30_sync_bad(loop, rnd):"
OLD_END = 'G30_SINCE = 52  # placeholder'
idx = s.index(OLD_START)
end = s.index("\n\n\ndef m_g28_stale_pass", idx)
new_fn = '''def m_g30_sync_bad(loop, rnd):
    """result.backlog_sync.check_exit=1 → G30 必须报看板两账没对上。

    G30 有祖父条款（NN < 51 → WARN 不追溯），而 selftest 基线轮次是 33，
    直接跑只会拿到 WARN —— 那是**判据正确**，但没有证明「坏账上它会红」。
    所以这里同时写 result_33 与 result_52，C40 用 need_round=52 去跑，
    才真正落在 G30 生效窗口内。
    """
    for n in (rnd, 52):
        rp = loop / f"result_{n}.json"
        d = (json.loads(rp.read_text(encoding="utf-8-sig")) if rp.is_file()
             else {"round": n, "status": "partial"})
        d["backlog_sync"] = {"check_exit": 1, "check_out": "selftest 注入：两账不一致"}
        rp.write_text(json.dumps(d, ensure_ascii=False, indent=2), encoding="utf-8")'''
s = s[:idx] + new_fn + s[end:]

old_case = '("C40", "G30", "FAIL",  "backlog_sync.check_exit=1 → G30 必须报看板两账没对上", m_g30_sync_bad, 1, None),'
new_case = '("C40", "G30", "FAIL",  "backlog_sync.check_exit=1 → G30 必须报看板两账没对上", m_g30_sync_bad, 1, 52),'
assert old_case in s
s = s.replace(old_case, new_case)

io.open(p, "w", encoding="utf-8").write(s)
ast.parse(s)
print("patched OK")
