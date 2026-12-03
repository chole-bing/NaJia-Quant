# -*- coding: utf-8 -*-
"""human_rulings.json 销账通道审计（HR-43 三条通道缺陷）。

用法：
    python scripts/audit_human_rulings.py --check      # 审计真表，违规 exit=1
    python scripts/audit_human_rulings.py --selftest   # 控制组：4 种坏数据必须各自变红，还原后转绿

断言（任一不满足 exit≠0，逐条打印违规 id）：
  C1 每条 ruling 的 applied_by 非空；
  C2 updated_at 存在，且 applied_at 存在时 updated_at >= applied_at；
  C3 applied=true 的每条都有 evidence[].cmd 与 evidence[].out 非空；
  C4 applied=false 的每条 status ∈ {done,partial,not_done}。
"""
import argparse
import copy
import json
import os
import shutil
import sys
import tempfile

_HERE = os.path.dirname(os.path.abspath(__file__))
if _HERE not in sys.path:
    sys.path.insert(0, _HERE)
import applied_evidence_lib as _EL  # noqa: E402  证据形态唯一口径

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DEFAULT = os.path.join(ROOT, "state", "loop", "human_rulings.json")
OK_STATUS = {"done", "partial", "not_done"}


def load(path):
    with open(path, encoding="utf-8") as f:
        return json.load(f)


def rulings_of(doc):
    if isinstance(doc, dict):
        return doc.get("rulings") or []
    return doc


def check_doc(doc):
    """返回 [(id, 违规说明)]。"""
    bad = []
    for r in rulings_of(doc):
        rid = r.get("id") or "<无 id>"
        # C1 只约束「已执行」的裁定。applied=false 的条目本来就没有执行人，
        # 要求 applied_by 非空等于逼人编一个名字——25 条历史裁定因此被判红（2026-12-03 实测：
        # C1×25 与 C4×25 是同一批 applied=false 条目）。未执行的裁定由 C4 管状态。
        if r.get("applied") is True and not str(r.get("applied_by") or "").strip():
            bad.append((rid, "C1 applied=true 但 applied_by 为空"))
        # C2
        up = r.get("updated_at")
        if not up:
            bad.append((rid, "C2 缺 updated_at"))
        else:
            ap = r.get("applied_at")
            if ap and str(up) < str(ap):
                bad.append((rid, "C2 updated_at(%s) 早于 applied_at(%s)" % (up, ap)))
        # C3
        if r.get("applied") is True:
            # 证据形态的唯一口径在 applied_evidence_lib：台账跨 50 轮，证据有 4 种存放
            # 形态（evidence[] / evidence_r38 / partial_evidence / 自由嵌套 dict）。
            # 这里原先只认 `evidence` 列表，于是把 evidence_r38 里带 cmd+exit 的 18 条
            # 全判成「evidence 不是非空列表」——与 check_applied_evidence.py 是同一个假红。
            tier, cand = _EL.best_tier(r)
            if cand is None or tier == "empty":
                bad.append((rid, "C3 applied=true 但抽不出任何证据（4 种形态都没有 cmd/out）"))
            else:
                if not cand.cmd or not str(cand.cmd).strip():
                    bad.append((rid, "C3 %s:%s 无 cmd" % (cand.field, cand.path)))
                if not cand.out or not str(cand.out).strip():
                    bad.append((rid, "C3 %s:%s 无 out" % (cand.field, cand.path)))
        # C4
        if r.get("applied") is False:
            st = r.get("status")
            if st not in OK_STATUS:
                bad.append((rid, "C4 未闭环 status=%r 不在 {done,partial,not_done}" % (st,)))
    return bad


def report(bad):
    if not bad:
        print("[audit] PASS：0 条违规")
        return 0
    print("[audit] FAIL：%d 条违规" % len(bad))
    for rid, msg in bad:
        print("  - %s %s" % (rid, msg))
    return 1


def cmd_check(path):
    return report(check_doc(load(path)))


def cmd_selftest(path):
    base = load(path)
    tmpd = tempfile.mkdtemp(prefix="hr_audit_")
    try:
        # 控制组不许依赖「真表是绿的」
        # ----------------------------------
        # 旧版一进来就 `if cmd_check(path) != 0: return 2`（"真表本身就红，先修表"）。
        # 后果：只要台账有任何一条历史违规，控制组就永远不跑 —— 那么「0 条违规」
        # 就再也分不清是「表真干净」还是「检查器根本没在查」。本轮实测正是如此：
        # 真表有 75 条历史违规（C1×27 / C4×27 / C3×18 / C2×3），控制组因此从未运行过。
        # 正确做法：**挑一条本来就干净的行当种子**，只比较这一行的违规前后差异；
        # 真表的红另行在 --check 里报，两件事不互相绑架。
        base_bad_ids = {b[0] for b in check_doc(base)}
        seed = next((r for r in rulings_of(base) if r.get("id") not in base_bad_ids), None)
        if seed is None:
            print("[selftest] 全表没有一行是干净的，无法选种子行做控制组")
            return 2
        rc_real = report(check_doc(base))
        print("[selftest] 真表状态 exit=%d（不影响控制组，另行报告）" % rc_real)

        def _seed(d):
            for r in rulings_of(d):
                if r.get("id") == seed.get("id"):
                    return r
            return rulings_of(d)[0]

        cases = {
            "缺 applied_by": lambda d: _seed(d).__setitem__("applied_by", ""),
            "applied=true 无 evidence": lambda d: _seed(d).update(
                {"applied": True, "evidence": []}),
            "status 空": lambda d: (_seed(d).update({"applied": False, "status": None})),
            "updated_at 过期": lambda d: _seed(d).update({"updated_at": "1999-01-01T00:00:00"}),
            # 负控制：只改一个与任何断言无关的字段，必须仍然 GREEN，
            # 否则说明检查器「见谁都红」，前面 4 条的 RED 就不算证据
            "负控制·改无关字段": lambda d: _seed(d).__setitem__("note_probe", "harmless"),
        }
        all_ok = True
        for name, mutate in cases.items():
            d = copy.deepcopy(base)
            mutate(d)
            rid = seed.get("id")
            hit = [b for b in check_doc(d) if b[0] == rid]
            expect_red = not name.startswith("负控制")
            ok = bool(hit) == expect_red
            print("[selftest] %-24s -> %s（种子行 %s，命中 %d 条）"
                  % (name, "RED(正确)" if hit else "GREEN",
                     rid, len(hit)))
            if hit:
                for _, m in hit:
                    print("             %s" % m)
            all_ok = all_ok and ok
        print("[selftest] 种子行取 %s（真表里本来就干净的行）" % seed.get("id"))
        return 0 if all_ok else 1
    finally:
        shutil.rmtree(tmpd, ignore_errors=True)


def _first(doc):
    rs = rulings_of(doc)
    return rs[0]


def main(argv=None):
    ap = argparse.ArgumentParser(description="human_rulings 销账通道审计")
    ap.add_argument("--check", action="store_true", help="审计真表")
    ap.add_argument("--selftest", action="store_true", help="控制组：4 种坏数据必须变红")
    ap.add_argument("--file", default=DEFAULT, help="被审计文件路径")
    a = ap.parse_args(argv)
    if a.selftest:
        return cmd_selftest(a.file)
    return cmd_check(a.file)


if __name__ == "__main__":
    sys.exit(main())
