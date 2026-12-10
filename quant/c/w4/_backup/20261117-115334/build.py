"""C 侧（W4 / P-C）唯一落盘入口。

    python -m c.build --cfg <config.json>            # 校验 → 渲染 → 落 work/<cfg_id>/
    python -m c.build --cfg <cfg.json> --package     # 再出 packages/P<yyyymmdd>-C-NNNN/
    python -m c.build --cfg <cfg.json> --package --rank official
    python -m c.build --check <pkg_dir>              # 包的 11 项独立校验
    python -m c.build --selftest

为什么必须有这个文件：
    P-C §零 只定义了目录，没定义"谁来写、按什么顺序写"。多个执行 agent 各写一份
    落盘逻辑 → 同一条用户原话渲出不同包，而每个包单看都"合规"。这个入口是唯一
    写盘点，也是审查 agent 能复算的前提。

退出码（与 59 号 §五 对齐）：
    0 成功 / 1 失败 / 2 参数错 / 3 契约缺口（必须停下 RAISE，不许自己解释）
"""

from __future__ import annotations

import argparse
import csv
import hashlib
import json
import shutil
import sys
from datetime import datetime
from pathlib import Path

from c.render import render as R
from c.slots import schema as SCHEMA

C_ROOT = Path(__file__).resolve().parent
WORK = C_ROOT / "work"
PKGS = C_ROOT / "packages"
OUT = C_ROOT / "out"
LEDGER = C_ROOT / "_ledger"

EXIT_OK, EXIT_FAIL, EXIT_ARG, EXIT_CONTRACT = 0, 1, 2, 3


class ContractGap(Exception):
    """契约没规定、或两条规定互相打架 —— 停下报备，不许自己发明。"""


def _now() -> str:
    # 微秒：秒级精度会让"勾选时间 == 生成时间"被判成伪造（B 侧踩过，D49）
    return datetime.now().isoformat(timespec="microseconds")


def sha256_text(s: str) -> str:
    return hashlib.sha256(s.encode("utf-8")).hexdigest()


def sha256_file(p: Path) -> str:
    return hashlib.sha256(p.read_bytes()).hexdigest()


def write_text(p: Path, text: str) -> None:
    """**必须显式 newline="\\n"**。

    Windows 上 `Path.write_text()` 默认文本模式会把 `\\n` 静默改写成 `\\r\\n`，
    于是磁盘字节的 sha256 ≠ 渲染器算的 sha256。后果：
      · Q11「渲染确定性」在本机看起来通过（都从内存算），换台机器复算就 FAIL
      · 审查 agent 拿包复算，永远对不上，却查不出原因
    这是换执行方场景下最隐蔽的一类不一致，所以统一走这个函数。
    """
    with p.open("w", encoding="utf-8", newline="\n") as f:
        f.write(text)


# ---------------------------------------------------------------------------
# 校验与渲染
# ---------------------------------------------------------------------------

def validate_cfg(cfg: dict) -> list[str]:
    """config 全量校验。返回错误列表，空 = 通过。

    这里**不修不补**：任何一个值不合格都返回错误，由调用方决定退回重问。
    偷偷改成合法值，就等于系统替用户改了主意。
    """
    errs: list[str] = []
    if not isinstance(cfg, dict):
        return ["config 必须是 dict"]
    stype = cfg.get("strategy_type")
    if not stype:
        errs.append("缺 strategy_type")
    else:
        try:
            R.load_template(stype)      # 未注册 → RenderError
        except R.RenderError as e:
            errs.append(str(e))

    slots = cfg.get("slots")
    if not isinstance(slots, dict):
        return errs + ["缺 slots 字典"]
    unknown = [k for k in slots if k not in SCHEMA.SLOT_BY_KEY]
    if unknown:
        errs.append(f"未定义槽位：{unknown}（8 槽位唯一定义在 c/slots/schema.py）")

    for key, sv in slots.items():
        if key not in SCHEMA.SLOT_BY_KEY:
            continue
        value = sv.get("value") if isinstance(sv, dict) else sv
        # 传了值才校验；没传的槽位由 gap 报"缺"，这里不重复报
        if isinstance(sv, dict) and "value" not in sv:
            errs.append(f"{key} 是 dict 但没有 value 键")
            continue
        errs.extend(f"{key}: {e}" for e in SCHEMA.validate_value(key, value))
    return errs


def _assumed_rows(res: R.RenderResult, cfg: dict) -> list[dict]:
    """assumed_fields 落盘版：每条带 why_default（P-C §零 规则 4）。

    `why_default` 优先取 config 里该槽位自带的 `why_default`（D53）。
    为什么需要这个口子：默认生成的两句话是**按"有没有 quote"二分**写的，
    覆盖不了"有原话，但原话没给出参数"这种情况 —— 例如用户说"双均线金叉买"，
    原话是真的，5/20 这两个数字却是执行方补的。此时两句话都是错的：
      · "用户未提及该字段" → 用户明明提了
      · "用户有原话但未标 quote" → quote 就写在 config 里
    所以允许执行方在抽取阶段就写清"补的是什么、为什么补"，本函数只做透传，
    **不替执行方编理由**；没写就退回原来那两句（老行为一字不变）。
    """
    slots = cfg.get("slots") or {}
    rows = []
    for item in res.assumed_fields:
        key = item["slot"]
        sv = slots.get(key)
        sv = sv if isinstance(sv, dict) else {"value": sv}
        rows.append({
            "slot": key,
            "value": sv.get("value"),
            "code": item.get("code", ""),
            "quote": sv.get("quote", ""),
            "why_default": (sv.get("why_default") or (
                "用户未提及该字段，取 schema 默认值，需用户核对"
                if not sv.get("quote") else "用户有原话但未标 quote")),
            "assumed": True,
        })
    return rows


def _qa_trace_md(res: R.RenderResult, cfg: dict) -> str:
    """Q8 逐字段回溯表。右列填不出原话 = 系统自己编的。"""
    rows = R.q8_report(res, cfg)
    lines = ["# Q8 逐字段回溯", "",
             f"- cfg_id: `{res.cfg_id}`",
             f"- template: `{res.template_id}`",
             f"- Q8 结论: {'PASS' if rows['passed'] else 'FAIL'}",
             f"- 无法追溯的槽位: {rows['untraceable'] or '无'}", "",
             "| 槽位 | 值 | 用户原话 | 可追溯 | 系统默认 |",
             "|---|---|---|---|---|"]
    for r in rows["rows"]:
        q = (r["quote"] or "").replace("|", "\\|")
        v = str(r["value"]).replace("|", "\\|")
        lines.append(f"| `{r['slot']}` | {v} | {q or '（空）'} | "
                     f"{'✅' if r['traceable'] else '❌'} | "
                     f"{'是' if r['assumed'] else '否'} |")
    lines += ["", "> 右列出现（空）的槽位，等于系统替用户做了决定。",
              "> 这些行必须在出 official 包之前逐条确认。"]
    return "\n".join(lines) + "\n"


def _q12_present(code: str) -> bool:
    return ("Q12" in code and "同时触发" in code) or "simultaneous" in code.lower()


# ---------------------------------------------------------------------------
# 落盘
# ---------------------------------------------------------------------------

def build(cfg: dict, *, package: bool = False, rank: str = "draft",
          verbose: bool = True) -> tuple[int, dict]:
    errs = validate_cfg(cfg)
    if errs:
        if verbose:
            print("!! config 校验不通过，拒绝渲染：")
            for e in errs:
                print(f"   - {e}")
        return EXIT_FAIL, {"stage": "validate", "errors": errs}

    res = R.render(cfg)
    # 确定性自证（Q11）：重渲一次，sha256 必须相同
    res2 = R.render(json.loads(json.dumps(cfg, sort_keys=True)))
    if res.sha256 != res2.sha256:
        raise ContractGap(
            f"渲染不确定：两次 sha256 不同（{res.sha256[:12]} vs {res2.sha256[:12]}）。"
            "模板里可能用了时间/随机/无序遍历（P-C §六 Q11）")

    d = WORK / res.cfg_id
    d.mkdir(parents=True, exist_ok=True)
    cfg_text = json.dumps(cfg, ensure_ascii=False, sort_keys=True, indent=2) + "\n"
    write_text(d / "config.json", cfg_text)
    write_text(d / "strategy.py", res.code)
    assumed = _assumed_rows(res, cfg)
    write_text(d / "assumed.json",
               json.dumps({"cfg_id": res.cfg_id, "n": len(assumed), "fields": assumed},
                          ensure_ascii=False, indent=2) + "\n")
    write_text(d / "qa_trace.md", _qa_trace_md(res, cfg))

    q8 = R.q8_report(res, cfg)
    summary = {
        "stage": "built", "cfg_id": res.cfg_id, "work_dir": str(d),
        "template_id": res.template_id,
        "strategy_sha256": res.sha256, "n_lines": len(res.code.splitlines()),
        "q8_passed": q8["passed"], "q8_untraceable": q8["untraceable"],
        "q11_deterministic": True, "q12_present": _q12_present(res.code),
        "n_assumed": len(assumed),
    }
    if verbose:
        print(f"渲染完成 cfg_id={res.cfg_id}  sha256={res.sha256[:12]}  行数={summary['n_lines']}")
        print(f"  Q8 {'PASS' if q8['passed'] else 'FAIL 缺原话：' + str(q8['untraceable'])}"
              f"  Q11 PASS  Q12 {'PASS' if summary['q12_present'] else 'FAIL'}")
        print(f"  assumed 字段 {len(assumed)} 个 → {d / 'assumed.json'}")

    if package:
        pkg = _make_package(d, cfg, res, rank=rank)
        summary["package_dir"] = str(pkg)
        summary["package_id"] = pkg.name
        if verbose:
            print(f"出包 → {pkg}  rank={rank}")

    return EXIT_OK, summary


def _next_pkg_id(pkgs: Path) -> str:
    """台账原子分配：扫已有最大序号 +1。不许用时间戳当序号（并发会撞）。"""
    date = datetime.now().strftime("%Y%m%d")
    used = set()
    for p in pkgs.glob(f"P{date}-C-*"):
        tail = p.name.rsplit("-", 1)[-1]
        if tail.isdigit():
            used.add(int(tail))
    n = 1
    while n in used:
        n += 1
    return f"P{date}-C-{n:04d}"


def _make_package(work_dir: Path, cfg: dict, res: R.RenderResult, *,
                  rank: str = "draft") -> Path:
    PKGS.mkdir(parents=True, exist_ok=True)
    pid = _next_pkg_id(PKGS)
    d = PKGS / pid
    d.mkdir(parents=True)
    for name in ("config.json", "strategy.py", "assumed.json", "qa_trace.md"):
        shutil.copy2(work_dir / name, d / name)

    q8 = R.q8_report(res, cfg)
    pj = {
        "package_id": pid,
        "cfg_id": res.cfg_id,
        "strategy_type": cfg["strategy_type"],
        "template_id": res.template_id,
        "config_sha256": sha256_file(d / "config.json"),
        "strategy_sha256": sha256_file(d / "strategy.py"),
        "n_lines": len(res.code.splitlines()),
        "q8_passed": q8["passed"],
        "q8_untraceable": q8["untraceable"],
        "q12_present": _q12_present(res.code),
        "render_deterministic": True,
        "assumed_fields": [a["slot"] for a in _assumed_rows(res, cfg)],
        "rank": rank,
        "mode": "guided",
        "kh_run_id": None,
        "kh_result_dir": None,
        "gates": {f"Q{i}": None for i in (1, 2, 3, 4, 5, 6, 7, 8, 11, 12)},
        "created_at": _now(),
        "created_by": "c.build",
        "review_status": "PENDING_SECOND_PARTY",
    }
    write_text(d / "package.json",
               json.dumps(pj, ensure_ascii=False, indent=2) + "\n")
    return d


# ---------------------------------------------------------------------------
# 包校验（11 项）—— 审查 agent 与 dsh 都靠它，口径必须唯一
# ---------------------------------------------------------------------------

REQUIRED_PJ = ("package_id", "cfg_id", "strategy_type", "template_id",
               "config_sha256", "strategy_sha256", "n_lines", "q8_passed",
               "q12_present", "rank", "mode", "created_at", "review_status")


def _res(ok: bool | None, detail: str) -> dict:
    return {"ok": ok, "detail": detail}


def check_pkg(pkg: Path) -> dict:
    """11 项。`ok=None` 表示无法判定（材料缺失），**不算通过**。"""
    rows: list[dict] = []

    def add(cid: str, r: dict) -> None:
        rows.append({"id": cid, **r})

    # C1 必需文件
    need = ["package.json", "config.json", "strategy.py", "qa_trace.md", "assumed.json"]
    miss = [n for n in need if not (pkg / n).exists()]
    add("C1", _res(not miss, f"缺文件：{miss}" if miss else "五个必需文件齐"))
    if miss:
        return _finish(rows)

    pj = json.loads((pkg / "package.json").read_text(encoding="utf-8"))

    # C2 字段齐
    lack = [k for k in REQUIRED_PJ if k not in pj]
    add("C2", _res(not lack, f"缺字段：{lack}" if lack else f"{len(REQUIRED_PJ)} 个必需字段齐"))

    # C3 package_id 与目录名一致 + 格式
    import re
    pid_ok = pj.get("package_id") == pkg.name
    fmt_ok = bool(re.fullmatch(r"P\d{8}-C-\d{4}", str(pkg.name)))
    add("C3", _res(pid_ok and fmt_ok,
                   f"id={pj.get('package_id')} dir={pkg.name} 格式={'对' if fmt_ok else '错'}"))

    # C4 config 未被改（与声明 sha256 一致）
    got = sha256_file(pkg / "config.json")
    add("C4", _res(got == pj.get("config_sha256"),
                   f"config.json 实际 {got[:12]} vs 声明 {str(pj.get('config_sha256'))[:12]}"))

    # C5 strategy 未被改
    got = sha256_file(pkg / "strategy.py")
    add("C5", _res(got == pj.get("strategy_sha256"),
                   f"strategy.py 实际 {got[:12]} vs 声明 {str(pj.get('strategy_sha256'))[:12]}"))

    # C6 重渲复算：拿包内 config 重渲，sha256 必须等于包内 strategy.py
    #    这一项是"执行方换人"的核心防线：它证明 strategy.py 是 config 的确定性函数，
    #    而不是谁手改过的产物。
    cfg = json.loads((pkg / "config.json").read_text(encoding="utf-8"))
    try:
        re_res = R.render(cfg)
        re_sha = re_res.sha256
        add("C6", _res(re_sha == pj.get("strategy_sha256"),
                       f"重渲 {re_sha[:12]} vs 声明 {str(pj.get('strategy_sha256'))[:12]}"))
    except Exception as e:  # noqa: BLE001
        add("C6", _res(False, f"重渲失败：{e}"))

    # C7 Q8：非默认槽位要么有原话，要么显式 assumed
    assum = json.loads((pkg / "assumed.json").read_text(encoding="utf-8"))
    q8 = R.q8_report(re_res, cfg) if "re_res" in dir() else {"passed": False, "untraceable": ["(渲染失败)"]}
    add("C7", _res(q8["passed"] and pj.get("q8_passed") is True,
                   f"复算 Q8={'PASS' if q8['passed'] else 'FAIL'}；"
                   f"声明={pj.get('q8_passed')}；无法追溯={q8['untraceable'] or '无'}"))

    # C8 Q12 买卖互斥必须在代码里（不许只写在文档）
    code = (pkg / "strategy.py").read_text(encoding="utf-8")
    add("C8", _res(_q12_present(code), "product 内置买卖互斥判断" if _q12_present(code)
                   else "代码里找不到买卖互斥判断（P-C Q12）"))

    # C9 无未替换占位符
    ph = R._placeholders(code)
    add("C9", _res(not ph, f"残留占位符：{ph[:5]}" if ph else "无残留占位符"))

    # C10 rank/mode 合法（自由草稿包不许 official）
    rank, mode = pj.get("rank"), pj.get("mode")
    bad_combo = (rank == "official" and mode == "freeform")
    add("C10", _res(not bad_combo and rank in ("draft", "official"),
                    f"rank={rank} mode={mode}" + ("（freeform 不许 official）" if bad_combo else "")))

    # C11 自己签自己
    add("C11", _res(pj.get("review_status") == "PENDING_SECOND_PARTY",
                    f"review_status={pj.get('review_status')}（执行方不得自签 REVIEWED）"))
    return _finish(rows)


def _finish(rows: list[dict]) -> dict:
    n_fail = sum(1 for r in rows if r["ok"] is False)
    n_skip = sum(1 for r in rows if r["ok"] is None)
    return {"verdict": "PASS" if n_fail == 0 and n_skip == 0 else "FAIL",
            "n_pass": len(rows) - n_fail - n_skip, "n_fail": n_fail, "n_skip": n_skip,
            "detail": rows}


# ---------------------------------------------------------------------------
# 自检
# ---------------------------------------------------------------------------

def _selftest() -> list[tuple[str, bool, str]]:
    import tempfile
    res: list[tuple[str, bool, str]] = []

    def check(name: str, cond: bool, detail: str = "") -> None:
        res.append((name, bool(cond), str(detail)))

    cfg = {
        "strategy_type": "ma_cross",
        "slots": {
            "universe": {"value": "510300.SH", "quote": "就做沪深300ETF"},
            "entry": {"value": "CROSS(MA(CLOSE,5),MA(CLOSE,20))", "quote": "5日线上穿20日线买"},
            "exit": {"value": "CLOSE<MA(CLOSE,20)", "quote": "收盘跌破20日线卖"},
            "timeframe": {"value": "1d", "quote": "看日线"},
            "sizing": {"value": "full", "quote": "满仓"},
            "direction": {"value": "only_long", "quote": "只做多"},
            "filters": {"value": [], "quote": "没有过滤"},
            "costs": {"value": {"commission_rate": 0.00025, "slippage_ticks": 1},
                      "quote": "按默认成本"},
        },
    }

    check("B1 合法 config 通过校验", validate_cfg(cfg) == [], str(validate_cfg(cfg)))

    bad = json.loads(json.dumps(cfg))
    bad["strategy_type"] = "no_such_type"
    check("B2 未注册策略类型被拒", any("未在" in e for e in validate_cfg(bad)))

    bad2 = json.loads(json.dumps(cfg))
    bad2["slots"]["entry"]["value"] = "跌了就卖"
    check("B3 不可计算的入场条件被拒（不是可执行策略）",
          any("entry" in e for e in validate_cfg(bad2)), str(validate_cfg(bad2)))

    bad3 = json.loads(json.dumps(cfg))
    bad3["slots"]["foo"] = {"value": 1}
    check("B4 未定义槽位被拒（不许自己发明槽位）",
          any("未定义槽位" in e for e in validate_cfg(bad3)))

    # 落盘（重定向到临时根，避免污染真实 work/）
    global WORK, PKGS
    old_work, old_pkgs = WORK, PKGS
    tmp = Path(tempfile.mkdtemp())
    WORK, PKGS = tmp / "work", tmp / "packages"
    try:
        rc, s1 = build(cfg, package=True, verbose=False)
        check("B5 出包成功", rc == EXIT_OK and s1.get("package_id") is not None, str(rc))
        pkg = Path(s1["package_dir"])
        check("B6 包内五件齐", all((pkg / n).exists() for n in
                                ("package.json", "config.json", "strategy.py",
                                 "qa_trace.md", "assumed.json")),
              str(sorted(p.name for p in pkg.iterdir())))
        # 跨平台字节一致：一旦某处用了默认文本模式写成 CRLF，换台机器复算就判 FAIL
        raw = (pkg / "strategy.py").read_bytes()
        check("B6b 落盘字节 sha256 = 渲染器 sha256（LF 未被改成 CRLF）",
              sha256_file(pkg / "strategy.py") == s1["strategy_sha256"],
              f"{sha256_file(pkg / 'strategy.py')[:12]} vs {s1['strategy_sha256'][:12]}")
        check("B6c 产物里一个 \\r 都没有", b"\r" not in raw,
              f"含 {raw.count(bytes([13]))} 个 CR")

        ck = check_pkg(pkg)
        check("B7 自检包 11 项全 PASS", ck["verdict"] == "PASS",
              f"pass={ck['n_pass']} fail={ck['n_fail']} skip={ck['n_skip']}")

        # 幂等：同一 config 再跑一次 → 同一 cfg_id、复写同一 work 目录，不新建
        rc2, s2 = build(cfg, package=False, verbose=False)
        check("B8 同一 config 幂等（cfg_id 相同、不新建 work 目录）",
              rc2 == EXIT_OK and s2["cfg_id"] == s1["cfg_id"])

        # C5 与 C6 分工不同，两条都要单独验：
        #   C5 = 磁盘文件 vs 声明        （文件被人动过）
        #   C6 = 重渲结果 vs 声明        （config→code 的映射坏了）
        sp = pkg / "strategy.py"
        orig = sp.read_text(encoding="utf-8")
        write_text(sp, orig.replace("ENTRY_EXPR =", "ENTRY_EXPR=", 1))
        ck2 = check_pkg(pkg)
        ids = [r["id"] for r in ck2["detail"] if r["ok"] is False]
        check("B9 改 strategy.py → C5 FAIL，且 C6 仍 PASS（映射关系没坏）",
              "C5" in ids and "C6" not in ids, str(ids))
        write_text(sp, orig)

        # 篡改 config → C4 必须 FAIL
        cp = pkg / "config.json"
        c2 = json.loads(cp.read_text(encoding="utf-8"))
        c2["slots"]["sizing"]["value"] = "half"
        write_text(cp, json.dumps(c2, ensure_ascii=False, sort_keys=True, indent=2) + "\n")
        ck3 = check_pkg(pkg)
        ids3 = [r["id"] for r in ck3["detail"] if r["ok"] is False]
        check("B10 改 config.json → C4 FAIL 且 C6 FAIL（重渲对不上声明）",
              "C4" in ids3 and "C6" in ids3, str(ids3))

        # 自签 REVIEWED → C11 FAIL
        pj = json.loads((pkg / "package.json").read_text(encoding="utf-8"))
        pj["review_status"] = "REVIEWED"
        write_text(pkg / "package.json", json.dumps(pj, ensure_ascii=False, indent=2) + "\n")
        write_text(sp, orig)
        write_text(cp, json.dumps(cfg, ensure_ascii=False, sort_keys=True, indent=2) + "\n")
        ck4 = check_pkg(pkg)
        ids4 = [r["id"] for r in ck4["detail"] if r["ok"] is False]
        check("B11 执行方自签 REVIEWED → C11 报 FAIL（P-Z B7 同精神）",
              "C11" in ids4, str(ids4))

        # freeform + official 组合不许
        pj2 = json.loads((pkg / "package.json").read_text(encoding="utf-8"))
        pj2.update(rank="official", mode="freeform", review_status="PENDING_SECOND_PARTY")
        write_text(pkg / "package.json", json.dumps(pj2, ensure_ascii=False, indent=2) + "\n")
        ck5 = check_pkg(pkg)
        ids5 = [r["id"] for r in ck5["detail"] if r["ok"] is False]
        check("B12 freeform 包不许 rank=official（P-C §七 代码级拦截）",
              "C10" in ids5, str(ids5))
    finally:
        WORK, PKGS = old_work, old_pkgs
        shutil.rmtree(tmp, ignore_errors=True)

    return res


def _main() -> int:
    ap = argparse.ArgumentParser(prog="python -m c.build", description="C 侧唯一落盘入口")
    ap.add_argument("--cfg", help="config.json 路径")
    ap.add_argument("--package", action="store_true", help="出包到 packages/")
    ap.add_argument("--rank", choices=["draft", "official"], default="draft")
    ap.add_argument("--check", help="校验一个已出的包目录")
    ap.add_argument("--selftest", action="store_true")
    a = ap.parse_args()

    if a.selftest:
        res = _selftest()
        for name, ok, det in res:
            print(f"{'PASS' if ok else 'FAIL'} {name}" + (f"  | {det}" if not ok else ""))
        n = sum(1 for _, ok, _ in res if ok)
        print(f"\n{n}/{len(res)} PASS")
        return EXIT_OK if n == len(res) else EXIT_FAIL

    if a.check:
        ck = check_pkg(Path(a.check))
        for r in ck["detail"]:
            mark = {True: "PASS", False: "FAIL", None: "SKIP"}[r["ok"]]
            print(f"{mark:>4} {r['id']:>4} {r['detail']}")
        print(f"\n结论 {ck['verdict']}  pass={ck['n_pass']} fail={ck['n_fail']} skip={ck['n_skip']}")
        return EXIT_OK if ck["verdict"] == "PASS" else EXIT_FAIL

    if not a.cfg:
        ap.print_help()
        return EXIT_ARG
    p = Path(a.cfg)
    if not p.exists():
        print(f"!! 找不到 {p}")
        return EXIT_ARG
    try:
        cfg = json.loads(p.read_text(encoding="utf-8"))
        rc, _ = build(cfg, package=a.package, rank=a.rank)
        return rc
    except ContractGap as e:
        print(f"\n>>> 契约冲突（退出码 {EXIT_CONTRACT}）：{e}")
        print(">>> 停下 RAISE 报备，不许自己解释（59 号 §五）")
        return EXIT_CONTRACT


if __name__ == "__main__":
    sys.exit(_main())
