# -*- coding: utf-8 -*-
"""把 backlog/tasks/*.md 的卡片正文按真源补全成「前因 / 结论 / 要求 / 验收 / 状态」。

为什么：CLI 的 --desc/--notes 都在第一个换行处截断（实测两次），
所以卡片正文只能直接写文件，再用 backlog task list 回读验证 CLI 仍能解析。
真源：quant/state/loop/human_rulings.json（HR）与 quant/state/loop/issues_*.json（ISSUE）。
"""
import glob
import io
import json
import os
import re
import sys

ROOT = r"E:\Deepseek Harness Project\纳佳量化工作台"
LOOP = os.path.join(ROOT, "quant", "state", "loop")
TASKS = os.path.join(ROOT, "backlog", "tasks")

SEV = {"blocker": "阻断", "major": "重要", "minor": "次要", "": "未分级"}


def load_json(path):
    try:
        return json.load(io.open(path, encoding="utf-8-sig"))
    except Exception:
        return None


def hr_ruling(rid):
    d = load_json(os.path.join(LOOP, "human_rulings.json"))
    for r in d["rulings"]:
        if str(r.get("id")) == rid:
            return r
    return None


def issue_row(code):
    """在 issues_*.json 里找 id==code 的条目，取轮次最大的那份。"""
    best = None
    for p in sorted(glob.glob(os.path.join(LOOP, "issues_*.json")),
                    key=lambda x: int(re.search(r"(\d+)", os.path.basename(x)).group(1))):
        d = load_json(p)
        for it in (d or {}).get("issues") or []:
            if str(it.get("id")) == code:
                best = (os.path.basename(p), it)
    return best


def fmt_hr(r):
    q = str(r.get("question") or "").strip()
    ans = str(r.get("boss_answer") or r.get("decision") or "").strip()
    dec = str(r.get("decision") or "").strip()
    acc = str(r.get("acceptance") or "").strip()
    ev = r.get("evidence") or {}
    applied = bool(r.get("applied"))
    lines = [
        "## Description",
        "**前因**：" + (q[:400] if q else "（裁定册未记原始问题）"),
        "",
        "**老板结论**：" + ans[:400],
        "",
        "**要求与现状**：" + dec[:1200],
        "",
        "**验收标准**：" + (acc[:600] if acc else "见裁定册 acceptance 字段（缺）"),
        "",
        "**当前状态**：" + ("已执行（有证据留档）" if applied else "未执行——按元规则 48 每轮优先轮到"),
    ]
    if ev:
        lines += ["", "**证据**：" + str(ev.get("measured") or ev)[:300]]
    return "\n".join(lines)


def fmt_issue(round_name, it):
    lines = [
        "## Description",
        "**这是什么**：第 {0} 轮自动化检查登记的问题单，当前状态「{1}」。".format(
            round_name, str(it.get("status") or "open")),
        "",
        "**问题**（{0} / {1} 级，板块：{2}）：{3}".format(
            SEV.get(str(it.get("severity") or ""), "未分级"),
            str(it.get("severity") or "?"),
            str(it.get("area") or "?"),
            str(it.get("claim") or "")[:400]),
        "",
        "**实测证据**：" + str(it.get("evidence") or "")[:300],
        "",
        "**预期 vs 实际**：预期「{0}」；实际「{1}」。".format(
            str(it.get("expected") or "")[:200], str(it.get("observed") or "")[:200]),
        "",
        "**验收判据**：" + str(it.get("criterion") or "")[:300],
        "",
        "**复现命令**：`{0}`".format(str(it.get("repro") or "")[:200]),
    ]
    if it.get("fix_hint"):
        lines += ["", "**修复提示**：" + str(it.get("fix_hint"))[:300]]
    return "\n".join(lines)


def main():
    n_hr = n_iss = n_skip = 0
    for p in sorted(glob.glob(os.path.join(TASKS, "*.md"))):
        txt = io.open(p, encoding="utf-8-sig").read()
        m = re.search(r"(?m)^title:[ \t]*'?(.+?)'?$", txt)
        if not m:
            n_skip += 1
            continue
        title = m.group(1).strip()
        mh = re.search(r"\[HR-(\d+)\]", title)
        mi = re.search(r"\[ISSUE (r\d+)\] (.+)$", title)
        if mh:
            body = fmt_hr(hr_ruling("HR-" + mh.group(1)))
            n_hr += 1
        elif mi:
            found = issue_row(mi.group(2).strip())
            if not found:
                n_skip += 1
                continue
            body = fmt_issue(mi.group(1), found[1])
            n_iss += 1
        else:
            n_skip += 1
            continue
        # 只重写正文：保留 frontmatter（--- 到第一个 --- 结束）
        mm = re.match(r"(?s)(---\n.*?\n---\n)(.*)$", txt)
        if not mm:
            print("FATAL frontmatter 不完整：", os.path.basename(p))
            return 2
        new = mm.group(1) + body.rstrip() + "\n"
        io.open(p, "w", encoding="utf-8", newline="\n").write(new)
    print("HR enriched", n_hr, "| ISSUE enriched", n_iss, "| skipped", n_skip)
    return 0


if __name__ == "__main__":
    sys.exit(main())
