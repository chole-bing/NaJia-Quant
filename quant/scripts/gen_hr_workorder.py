# -*- coding: utf-8 -*-
"""从 human_rulings.json 生成可读工单（幂等）

为什么需要它：human_rulings.json 是 194 KB 的单一 JSON，自动化每轮要读某条裁定的
must_do + acceptance 时，肉眼 grep 极易漏条（HR-89 单条 4028 字，含 7 条 must_do + 7 项验收）。
task_card 里的「要求」字段又只截前 400 字。

本脚本把指定裁定渲染成 markdown 工单，放在 _AGENT-LOOP/工单/ 下。
**真源永远是 human_rulings.json**——工单只是渲染产物，改了工单不改真源等于没改。
所以每次运行都从真源重写，不许手工编辑工单文件。

用法：
  .venv/Scripts/python.exe scripts/gen_hr_workorder.py HR-87 HR-89
  .venv/Scripts/python.exe scripts/gen_hr_workorder.py --all-pending-notch0
"""
import json
import sys
from datetime import datetime, timezone, timedelta
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SRC = ROOT / "state" / "loop" / "human_rulings.json"
OUT_DIR = ROOT.parent / "_AGENT-LOOP" / "工单"


def load():
    raw = SRC.read_bytes()
    return json.loads(raw.decode("utf-8-sig"))


def render(r, now):
    rid = r.get("id")
    lines = []
    lines.append(f"# 工单 {rid}")
    lines.append("")
    lines.append("> ⚠ **本文件是渲染产物，不是真源。** 真源 = "
                 f"`quant/state/loop/human_rulings.json` 里 `id={rid}` 那一条。")
    lines.append("> 改了本文件而不改真源 = 没改。要改请改真源后重跑 "
                 "`scripts/gen_hr_workorder.py`。")
    lines.append(f"> 生成时间：{now}")
    lines.append("")

    lines.append("## 一、这条要解决什么")
    lines.append("")
    lines.append(str(r.get("question") or "（无 question 字段）"))
    lines.append("")

    lines.append("## 二、老板/编排方的结论")
    lines.append("")
    lines.append(str(r.get("boss_answer") or "（无）"))
    lines.append("")
    if r.get("decision"):
        lines.append("**执行口径：**")
        lines.append("")
        lines.append(str(r["decision"]))
        lines.append("")

    md = r.get("must_do") or []
    lines.append(f"## 三、必须做什么（{len(md)} 条，一条都不能跳）")
    lines.append("")
    if not md:
        lines.append("（无 must_do）")
    for i, x in enumerate(md, 1):
        lines.append(f"**{i}.** {x}")
        lines.append("")

    lines.append("## 四、验收标准")
    lines.append("")
    lines.append(str(r.get("acceptance") or "（无 acceptance）"))
    lines.append("")

    lines.append("## 五、状态")
    lines.append("")
    lines.append(f"- `applied` = {r.get('applied')}")
    lines.append(f"- `applied_by` = {r.get('applied_by') or '（空）'}")
    lines.append(f"- `updated_at` = {r.get('updated_at') or '（空）'}")
    lines.append(f"- `batch` = {r.get('batch')} / `feeds_card` = {r.get('feeds_card')}")
    lines.append("")

    if r.get("note"):
        lines.append("## 六、附注（含防跳步锁等约束，必须读）")
        lines.append("")
        lines.append(str(r["note"]))
        lines.append("")

    # must_do 里出现的命令类字样，抽出来做速查，减少漏跑
    cmds = []
    for x in md:
        for tok in ("grep ", ".venv/Scripts/python.exe ", "curl ", "ls -l "):
            if tok in str(x):
                cmds.append(str(x))
                break
    if cmds:
        lines.append("## 七、本条里出现的命令速查")
        lines.append("")
        for c in cmds:
            lines.append(f"- {c[:200]}")
        lines.append("")

    return "\n".join(lines)


def main():
    now = datetime.now(timezone(timedelta(hours=8))).strftime("%Y-%m-%dT%H:%M:%S+08:00")
    doc = load()
    rs = doc.get("rulings") if isinstance(doc, dict) else doc
    m = {r.get("id"): r for r in rs}

    if len(sys.argv) < 2:
        print("用法: gen_hr_workorder.py HR-87 HR-89 | --all-pending-notch0")
        return 2

    ids = []
    if sys.argv[1] == "--all-pending-notch0":
        ids = [r["id"] for r in rs
               if str(r.get("batch") or "") == "第0批"
               and not r.get("applied") and r.get("feeds_card")]
    else:
        ids = sys.argv[1:]

    OUT_DIR.mkdir(parents=True, exist_ok=True)
    rc = 0
    for rid in ids:
        r = m.get(rid)
        if not r:
            print(f"[FAIL] {rid} 不在 human_rulings.json 里")
            rc = 1
            continue
        txt = render(r, now)
        p = OUT_DIR / f"{rid}-工单.md"
        p.write_text(txt, encoding="utf-8", newline="\r\n")
        print(f"[OK] {rid} -> {p}  ({len(txt)} 字 / must_do {len(r.get('must_do') or [])} 条)")
    return rc


if __name__ == "__main__":
    sys.exit(main())
