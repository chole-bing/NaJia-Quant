# -*- coding: utf-8 -*-
"""verify_board.py 新增检查的控制组自检

为什么必须有这个文件
--------------------
2026-11-25 踩过一次：G17 闸门首版 `ids_of()` 返回 list 却按 set 用，
`must_carry` 非空就抛 TypeError；而自检里"空清单"那个用例恰好绕过那一行，
跑出来是绿的 —— 测的是「代码没崩」，不是「判据有效」。

同样的坑对 verify_board 的三项新检查完全适用：
  · 「插件漏页」检查如果永远返回空集，它会一直是绿的，而漏页照旧发生；
  · 「POST 键错位」检查如果 AST 解析失败后静默返回空，它也会一直是绿的；
  · 「探活自检」如果 node 不在 PATH 却被当成通过，等于没验。
这三种"绿"都毫无信息量。所以这里**人为把错误造出来**，看它是否报出来。

四个用例
--------
  C1  删掉 client.js 里 /admin 那行       → plugin_pages 必须报 client_missing 含 /admin
  C2  还原                                 → 必须回到空（证明 C1 干净，不是一直红）
  C3  把 PAGES 数组结构改坏（改名）        → 必须报"解析失败"，而不是"0 项通过"
  C4  把 POST 键改成 admin/params_apply    → post_adapter_gap 必须报出该路径
  C5  还原                                 → 必须回到空

所有改动都在 try/finally 里还原，且额外留 .bak 一份。
用法：python scripts/verify_board_selftest.py   退出码 0=全绿 1=有红
"""
from __future__ import annotations

import json
import shutil
import sys
import tempfile
from pathlib import Path

QUANT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(Path(__file__).resolve().parent))

import verify_board as vb  # noqa: E402

CLIENT = QUANT / "dsh-plugin" / "njquant-board" / "lib" / "client.js"
SERVER = QUANT / "ui" / "server.py"

results = []


def record(name, passed, detail):
    results.append({"name": name, "pass": passed, "detail": detail})
    print(("  [绿] " if passed else "  [红] ") + name + "  —  " + detail)


def mutate(path, old, new, expect_old_count=1):
    """把 path 里的 old 换成 new，返回可在 finally 里调用的还原函数。"""
    txt = path.read_text(encoding="utf-8")
    n = txt.count(old)
    if n != expect_old_count:
        raise RuntimeError("%s 里 %r 出现 %d 次（期望 %d），无法确定改动唯一，"
                           "自检拒绝在模糊状态上继续" % (path.name, old, n, expect_old_count))
    bak = path.with_suffix(path.suffix + ".selftest.bak")
    shutil.copy2(path, bak)
    path.write_text(txt.replace(old, new), encoding="utf-8")

    def restore():
        path.write_text(txt, encoding="utf-8")
        try:
            bak.unlink()
        except OSError:
            pass
    return restore


def main():
    print("verify_board 新检查 · 控制组\n")

    # ── C1 / C2 插件漏页 ────────────────────────────────────────────────
    restore = mutate(CLIENT, "      { key: '/admin', label: '控制台' },\n", "")
    try:
        srv, cli, nav, err = vb.plugin_pages()
        miss = sorted(srv - cli)
        record("C1 删掉 client.js 的 /admin → 必须报漏页",
               ("/admin" in miss) and not err,
               "client_missing=%s errors=%s" % (miss, err))
    finally:
        restore()
    srv, cli, nav, err = vb.plugin_pages()
    record("C2 还原后 → 漏页为空（证明 C1 不是常红）",
           (sorted(srv - cli) == []) and not err,
           "backend=%d client=%d nav=%d errors=%s" % (len(srv), len(cli), len(nav), err))

    # ── C3 结构被改坏 → 必须报解析失败，不能"0 项通过" ──────────────────
    restore = mutate(CLIENT, "const PAGES = [", "const PAGES_RENAMED = [")
    try:
        srv, cli, nav, err = vb.plugin_pages()
        record("C3 PAGES 结构改名 → 必须报解析失败（不是绿）",
               bool(err) and any("PAGES" in e for e in err),
               "errors=%s client_parsed=%d" % (err, len(cli)))
    finally:
        restore()

    # ── C4 / C5 POST 键错位 ────────────────────────────────────────────
    restore = mutate(SERVER, '"admin/params/apply": admin_api.apply_preset',
                     '"admin/params_apply": admin_api.apply_preset')
    try:
        gaps, n_keys, n_post = vb.post_adapter_gap()
        # 注意判据方向：gaps 报的是 **ROUTES 侧的 presenter_key**（那个查不到适配器的键），
        # 不是被改坏的适配器键。首版这里写成 admin/params_apply 判红了一次 ——
        # 检测是对的，是我的断言写反了方向。留着这段注释，免得下次又反向。
        hit = [g for g in gaps if g["presenter_key"] == "admin/params/apply"
               and g["path"] == "/api/admin/params/apply"]
        record("C4 键写成 admin/params_apply → 必须报错位",
               bool(hit),
               "gaps=%s" % (gaps[:3] if gaps else []))
    finally:
        restore()
    gaps, n_keys, n_post = vb.post_adapter_gap()
    record("C5 还原后 → 错位为空（证明 C4 不是常红）",
           gaps == [],
           "错位=%d 适配器键=%d POST 路由=%d" % (len(gaps), n_keys, n_post))

    # ── C6 探活自检本身不能"未执行=通过" ────────────────────────────────
    ok, msg = vb.probe_selftest()
    record("C6 探活自检返回明确三态（True/False/None）",
           ok is True,
           "ok=%r detail=%s" % (ok, msg[:160]))

    # ── C7/C8 HR-62 reason_class 反例（真做）：code 类必须判红 exit≠0，business 只登记 exit=0 ──
    # 用临时目录伪造 job json（不碰真 state/jobs），走与 main 完全同一条判定链：
    # failed_action_details() → actions_exit_code()。code 类在 main 里进 hard_fail → 返回 1。
    tmpdir = tempfile.mkdtemp(prefix="hr62_selftest_")
    try:
        def _job(name, summary, status="failed"):
            doc = {"job_id": name, "action": "b/package", "status": status,
                   "error_summary": summary}
            (Path(tmpdir) / (name + ".json")).write_text(
                json.dumps(doc, ensure_ascii=False), encoding="utf-8")

        # C7 反例一：失败原因伪造成 code 类（无业务特征词，纯代码缺陷）
        _job("b-package-20990101-000001-c000", "TypeError: cannot unpack non-iterable NoneType object")
        reg = vb.failed_action_details(jobs_dir=tmpdir)
        rc = reg.get("b/package", {}).get("reason_class")
        exit_code = vb.actions_exit_code(reg)
        record("C7 失败伪造成 code 类（TypeError）→ reason_class=code 且退出码≠0",
               rc == "code" and exit_code != 0,
               "reason_class=%r actions_exit_code=%d detail=%s" % (
                   rc, exit_code, reg.get("b/package", {}).get("detail", "")))

        # C8 反例二：分类改回 business（真实 r37 b/package 的契约冲突文案）
        _job("b-package-20990101-000002-b000",
             ">>> 契约冲突（退出码 3）：P20261130-B-0001 已是 official，不许二次升级")
        reg2 = vb.failed_action_details(jobs_dir=tmpdir)
        rc2 = reg2.get("b/package", {}).get("reason_class")
        exit_code2 = vb.actions_exit_code(reg2)
        record("C8 分类改回 business（契约冲突已是 official）→ 只登记不判红退出码=0",
               rc2 == "business" and exit_code2 == 0,
               "reason_class=%r actions_exit_code=%d detail=%s" % (
                   rc2, exit_code2, reg2.get("b/package", {}).get("detail", "")))
    finally:
        shutil.rmtree(tmpdir, ignore_errors=True)

    # C9 显式 reason_class 字段优先（作业系统将来直标）
    tmpdir = tempfile.mkdtemp(prefix="hr62_selftest_")
    try:
        doc = {"job_id": "b-package-20990101-000003-e000", "action": "b/package",
               "status": "failed", "reason_class": "code", "error_summary": "随便什么都行"}
        (Path(tmpdir) / "b-package-20990101-000003-e000.json").write_text(
            json.dumps(doc, ensure_ascii=False), encoding="utf-8")
        reg3 = vb.failed_action_details(jobs_dir=tmpdir)
        exit_code3 = vb.actions_exit_code(reg3)
        record("C9 作业 JSON 显式 reason_class=code → 判红退出码≠0（显式字段优先）",
               reg3.get("b/package", {}).get("reason_class") == "code" and exit_code3 != 0,
               "reg=%s exit=%d" % (reg3.get("b/package"), exit_code3))
    finally:
        shutil.rmtree(tmpdir, ignore_errors=True)

    red = [r for r in results if not r["pass"]]
    print("\n合计 %d 项：绿 %d / 红 %d" % (len(results), len(results) - len(red), len(red)))
    if red:
        print("\n未通过：")
        for r in red:
            print("  · " + r["name"] + " :: " + r["detail"])
        return 1
    print("全部通过：三项新检查在人为制造错误时都会报红，不是摆设。")
    return 0


if __name__ == "__main__":
    sys.exit(main())
