# -*- coding: utf-8 -*-
"""把 03 协议升到 v2.8.31：判据同轮变更必须同轮升版（M5 / HR-49 / 元规则 39）。

做法：在第一条 `> 版本` 之上插入新版行，把原行降级为 `> 上一版`。
这样 `grep -m1 "^> 版本"` 仍取到最新一行，历史也留着不被覆盖。
"""
import io
import os
import sys

ROOT = r"E:\Deepseek Harness Project\纳佳量化工作台"
P = os.path.join(ROOT, "_AGENT-LOOP", "03-自动化任务提示词.md")

NEW = (
    "> 版本：**v2.8.31**（2026-12-03 09:12 · r49 循环中三处判据变更，同轮升版登记，"
    "详见 protocol_changelog.md）："
    "**① G24 校验 underload 声明**——result 必须声明 `underload`(bool) 与 "
    "`underload_proof`{backlog_unfrozen, hr_unapplied, probes_red}，闸门自己从真源数一遍再与声明比对，"
    "不一致即判红（治「同一事实两套判据」：r48 曾填 26/47/1，其中 47 与任何口径都对不上）。"
    "**② G26 认别名映射**——卡上 blocker 用任务名、交付按动作拆成多个 id，"
    "新增 `result.card_closure_map`；但只有当它声明的每条证物 id 都真的在 `closed` 里才生效"
    "（映射是对账，不是免死金牌）。"
    "**③ G28 红条可读**——post_gate_writes 记录用 `what` 而非 `file`，原报错会打印四个 `None`，"
    "红条等于不可诊断。\n"
)


def main():
    text = io.open(P, encoding="utf-8-sig").read() if os.path.exists(P) else None
    if text is None:
        print("[FAIL] 找不到 %s" % P)
        return 1
    lines = text.splitlines(keepends=True)
    try:
        i = next(k for k, l in enumerate(lines) if l.startswith("> 版本"))
    except StopIteration:
        print("[FAIL] 找不到 `> 版本` 行")
        return 1

    if "v2.8.31" in lines[i]:
        print("[SKIP] 已是 v2.8.31，无需重复升版")
        return 0

    lines[i] = "> 上一版：" + lines[i][len("> 版本："):]
    lines.insert(i, NEW)
    io.open(P, "w", encoding="utf-8", newline="\n").write("".join(lines))
    print("[OK] 已插入 v2.8.31，原行降级为「上一版」")
    print("     当前首行：%s…" % lines[i][:90])
    return 0


if __name__ == "__main__":
    sys.exit(main())
