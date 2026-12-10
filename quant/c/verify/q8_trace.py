# coding: utf-8
"""Q8 回溯表（P-C §八）：把 config.json 的每个槽位逐条对回用户原话。

为什么把它从 `c/build.py` 里抽出来
--------------------------------------------------------------------------
原来这段逻辑是 `build.py` 里的 `_qa_trace_md()`，只有"出包时顺手写一下"一个调用点，
于是三件事都做不到：

1. **不可单测**：想验"某个槽位没原话时表里是不是 ❌"，得先造一个能过
   `validate_cfg` 的完整 config、再出包、再读盘 —— 测的其实是 build。
2. **不可复核**：包交到第二方手里，没有任何入口能"拿 config.json + package.json
   重算一遍 qa_trace.md，看有没有人改过"。这恰是 Q8 该防的事（表被改 = 追溯链被改）。
3. **口径会漂**：谁想再出一份回溯表（面板、M2 评委、审计），只能抄一遍格式化代码。

本模块只做三件事，**不含任何渲染/落盘副作用**：

- `trace_of(cfg, ...)`  → 结构化结果（每槽位一行，含三态 source 与 assumed 依据）
- `markdown(t)`         → 与既有 `qa_trace.md` **逐字节一致**的表
- `check_package(pkg)`  → 拿包内 config.json + package.json 复算，与包内 qa_trace.md 比字节

`build.py` 只调用 `markdown_for()`，不再自己拼字符串（P-C §零 规则 2：唯一真源）。

与 `c/render/render.py::q8_report` 的分工
--------------------------------------------------------------------------
**行级判定只有一份**：`q8_report()` 决定"哪些槽位进表、算不算可追溯"。本模块不重写
它，只做两件它不做的事：① 把行投影成给人看的表；② 补上 §八之一 的三态 `source`。

三态为什么不在这里"猜"
--------------------------------------------------------------------------
P-C §八之一 要求每个槽位带 `source` ∈ {user_quote, user_pick, system_default}，
但 `c/slots/schema.py` 的 `SlotValue` **目前没有 source 字段**（config.json 里也确实没有，
3 个真实包逐个查过）。用 `quote` + `assumed` 反推不出 `user_pick` 与
"有原话但参数是系统补的"这两者的区别 —— 前者是点选、后者是原话带私货，**结论相反**。

所以本模块**不反推**：config 里没写 `source` 就返回 `None`，并单列
`params_assumed`（有原话、但 assumed=true = 参数不是用户给的）。宁可显示"未声明"，
也不给它安一个看起来完整、实际无源的来源 —— 那正是 §八之一 点名的
"带着用户已确认的假证据"。
"""

from __future__ import annotations

import json
import sys
from pathlib import Path

from c.render import render as R
from c.param_ref import COMMISSION_RATE

C_ROOT = Path(__file__).resolve().parents[1]
PKGS = C_ROOT / "packages"

#: P-C §八之一 的三态。config 里声明了就必须是这三个之一，别的值一律当"未声明"。
SOURCE_TRI = ("user_quote", "user_pick", "system_default")


# ---------------------------------------------------------------------------
# 一、结构化回溯（每槽位一行）
# ---------------------------------------------------------------------------

def _as_slot_dict(sv: object) -> dict:
    """槽位值允许是裸值（老 config）或 dict（新 config）—— 统一成 dict。"""
    return sv if isinstance(sv, dict) else {"value": sv}


def declared_source(sv: dict) -> str | None:
    """取 config 里**自己声明**的 source。没声明 / 写了非法值 → None。

    不许从 quote+assumed 反推（见模块 docstring 末段）。
    """
    s = sv.get("source")
    return s if s in SOURCE_TRI else None


def trace_of(cfg: dict, *, cfg_id: str = "", template_id: str = "") -> dict:
    """config → 结构化回溯表。**纯函数**：不读盘、不写盘、不看时间。

    `cfg_id` / `template_id` 只用于表头。不给就现算：
    - cfg_id 由 `R.cfg_id_of(cfg)`（内容哈希，与 build 落点一致）
    - template_id 由模板注册表查（查不到就留空，不让表头把整个函数拖挂）
    """
    if not isinstance(cfg, dict):
        raise TypeError("config 必须是 dict")
    slots = cfg.get("slots") or {}
    if not isinstance(slots, dict):
        raise TypeError("config.slots 必须是 dict")

    # 行级判定复用 render 的唯一口径，不在这里重写一遍
    rep = R.q8_report(R.RenderResult(code="", cfg_id=cfg_id, template_id=template_id), cfg)

    rows: list[dict] = []
    for r in rep["rows"]:
        sv = _as_slot_dict(slots.get(r["slot"]))
        quote = (r["quote"] or "").strip()
        assumed = bool(r["assumed"])
        rows.append({
            "slot": r["slot"],
            "value": r["value"],
            # 可追溯 = 有原话。assumed 与它**正交**：原话在、参数是系统补的，两条都成立
            "quote": quote,
            "traceable": bool(r["traceable"]),
            "assumed": assumed,
            # 有原话却 assumed：说明"条件这句是用户说的，里面的数字不是"
            "params_assumed": bool(quote) and assumed,
            "source": declared_source(sv),
            "why_default": sv.get("why_default") or "",
        })

    cid = cfg_id or R.cfg_id_of(cfg)
    tid = template_id
    if not tid:
        try:
            tid = R.load_template(cfg["strategy_type"])["id"]
        except Exception:                        # noqa: BLE001  表头不该拖挂整个函数
            tid = ""

    untraceable = [r["slot"] for r in rows if not r["traceable"]]
    missing_source = [r["slot"] for r in rows if r["source"] is None]
    return {
        "cfg_id": cid,
        "template_id": tid,
        "strategy_type": cfg.get("strategy_type"),
        "rows": rows,
        "untraceable": untraceable,
        # Q8 判据只有一条：每个槽位都能对回原话（P0 §2.4 Q8）
        "passed": not untraceable,
        # 三态是否落地（现状必然非空：schema 还没 source 字段）
        "missing_source": missing_source,
        "source_complete": not missing_source,
    }


# ---------------------------------------------------------------------------
# 二、出表（与既有 qa_trace.md 逐字节一致）
# ---------------------------------------------------------------------------

def _cell(v: object) -> str:
    """表格单元。`|` 必须转义，否则一列值能把整张表撑歪（原实现已有此行为）。"""
    return str(v).replace("|", "\\|")


def markdown(t: dict, *, wide: bool = False) -> str:
    """结构化表 → Markdown。`wide=False` 时**与 build.py 旧输出逐字节一致**。

    `wide=True` 多两列（source / 依据），给 M2 评委与审计用；默认不写，
    因为默认格式已经随 3 个真实包冻结（`c/packages/P20261117-C-000{1,2,3}`），
    改它等于让所有已出包的对账全部对不上。
    """
    head = ["# Q8 逐字段回溯", "",
            f"- cfg_id: `{t['cfg_id']}`",
            f"- template: `{t['template_id']}`",
            f"- Q8 结论: {'PASS' if t['passed'] else 'FAIL'}",
            f"- 无法追溯的槽位: {t['untraceable'] or '无'}"]
    if wide:
        head.append(f"- source 未声明: {t.get('missing_source') or '无'}")
    head += ["",
             "| 槽位 | 值 | 用户原话 | 可追溯 | 系统默认 |"
             + (" source | 依据 |" if wide else ""),
             "|---|---|---|---|---|" + ("---|---|" if wide else "")]
    for r in t["rows"]:
        line = (f"| `{r['slot']}` | {_cell(r['value'])} | {_cell(r['quote']) or '（空）'} | "
                f"{'✅' if r['traceable'] else '❌'} | "
                f"{'是' if r['assumed'] else '否'} |")
        if wide:
            src = r["source"] or "未声明"
            why = r["why_default"] or ("参数为系统补" if r["params_assumed"] else "")
            line += f" {src} | {_cell(why) or '—'} |"
        head.append(line)
    head += ["", "> 右列出现（空）的槽位，等于系统替用户做了决定。",
             "> 这些行必须在出 official 包之前逐条确认。"]
    if wide:
        head.append("> source 为「未声明」= config 里没有三态字段，无法机判 user_quote / "
                    "user_pick / system_default（P-C §八之一）。")
    return "\n".join(head) + "\n"


def markdown_for(cfg: dict, *, cfg_id: str = "", template_id: str = "",
                 wide: bool = False) -> str:
    """`build.py` 的唯一调用点：config → qa_trace.md 文本。"""
    return markdown(trace_of(cfg, cfg_id=cfg_id, template_id=template_id), wide=wide)


# ---------------------------------------------------------------------------
# 三、从文件复算 / 复核包
# ---------------------------------------------------------------------------

def load_json(p: Path) -> dict:
    return json.loads(Path(p).read_text(encoding="utf-8"))


def from_files(config_path: Path, package_path: Path | None = None, *,
               wide: bool = False) -> dict:
    """输入 `config.json` + `package.json`（后者可缺）→ 回溯表。

    表头的 cfg_id / template_id 取自 package.json（出包时冻结的值）优先，
    缺了就按 config 现算 —— **不许**因为 package.json 不在就报错，单独看
    一份 config 也想得出追溯表。
    """
    cfg = load_json(config_path)
    cid = tid = ""
    if package_path is not None:
        pj = load_json(package_path)
        cid = pj.get("cfg_id") or ""
        tid = pj.get("template_id") or ""
    t = trace_of(cfg, cfg_id=cid, template_id=tid)
    return {"trace": t, "markdown": markdown(t, wide=wide),
            "config_path": str(config_path),
            "package_path": str(package_path) if package_path else None}


def check_package(pkg_dir: Path) -> dict:
    """复核一个包：包内 qa_trace.md 是否 == 拿包内 config.json 重算的结果。

    这是 Q8 的**防篡改**环节：表被改 = 追溯链被改，而包上声明的 `q8_passed`
    仍是 true。只核 `assumed.json` 或只读 `q8_passed` 都发现不了。
    """
    pkg = Path(pkg_dir)
    cfg_p, pj_p, md_p = pkg / "config.json", pkg / "package.json", pkg / "qa_trace.md"
    miss = [p.name for p in (cfg_p, pj_p, md_p) if not p.exists()]
    if miss:
        return {"ok": None, "detail": f"缺文件 {miss}，无法判定（缺材料不算通过）"}
    r = from_files(cfg_p, pj_p)
    want, got = r["markdown"], md_p.read_text(encoding="utf-8")
    if want == got:
        t = r["trace"]
        return {"ok": True,
                "detail": f"逐字节一致（{len(t['rows'])} 行，"
                          f"Q8={'PASS' if t['passed'] else 'FAIL'}，"
                          f"source 未声明 {len(t['missing_source'])} 个）",
                "trace": t}
    # 指出第一处差异，别只报"不一致"——审查方要能定位
    wl, gl = want.splitlines(), got.splitlines()
    for i, (a, b) in enumerate(zip(wl, gl), 1):
        if a != b:
            return {"ok": False, "detail": f"第 {i} 行不同：期望 {a!r} / 实际 {b!r}",
                    "trace": r["trace"]}
    return {"ok": False,
            "detail": f"行数不同：期望 {len(wl)} 行 / 实际 {len(gl)} 行",
            "trace": r["trace"]}


def check_work_tree() -> dict:
    """扫 `c/packages/` 下所有包，逐个复核。返回汇总（有问题就点名）。"""
    out: dict[str, dict] = {}
    for p in sorted(PKGS.glob("P*-C-*")):
        if not p.is_dir():
            continue
        out[p.name] = check_package(p)
    bad = [k for k, v in out.items() if v["ok"] is not True]
    return {"n": len(out), "failed": bad, "packages": out,
            "ok": not bad and bool(out)}


# ---------------------------------------------------------------------------
# 自检
# ---------------------------------------------------------------------------

def _cfgs():
    """三条用例：全有原话 / 缺原话 / 带 declared source。都取自真实包的形状。"""
    full = {
        "strategy_type": "ma_cross",
        "slots": {
            "universe": {"value": "510300.SH", "quote": "沪深300ETF"},
            "direction": {"value": "only_long", "quote": "只做多"},
            "entry": {"value": "CROSS(MA(CLOSE,5),MA(CLOSE,20))",
                      "quote": "双均线金叉买死叉卖", "assumed": True,
                      "why_default": "用户未指定双均线天数；5/20 取自提示词示例"},
            "exit": {"value": "CROSS(MA(CLOSE,20),MA(CLOSE,5))",
                     "quote": "双均线金叉买死叉卖", "assumed": True,
                     "why_default": "用户未指定双均线天数；5/20 取自提示词示例"},
            "sizing": {"value": "full", "quote": "满仓"},
            "timeframe": {"value": "1d", "quote": "日线"},
            "filters": {"value": ["CLOSE>MA(CLOSE,60)"], "quote": "加趋势过滤",
                        "assumed": True, "why_default": "60 日系统补，需核对"},
            "costs": {"value": {"commission_rate": COMMISSION_RATE, "slippage_ticks": 1},
                      "quote": "按默认成本"},
        },
    }
    gap = {
        "strategy_type": "ma_cross",
        "slots": {
            "universe": {"value": "510300.SH", "quote": "沪深300ETF"},
            "entry": {"value": "CROSS(MA(CLOSE,5),MA(CLOSE,20))"},   # 无 quote
        },
    }
    picked = json.loads(json.dumps(full))
    picked["slots"]["sizing"] = {"value": "full", "quote": "满仓",
                                 "source": "user_pick", "assumed": True,
                                 "why_default": "该项来自候选项点选，非用户原话"}
    return full, gap, picked


def _selftest() -> list[tuple[str, bool, str]]:
    import tempfile
    res: list[tuple[str, bool, str]] = []

    def check(name: str, cond: bool, detail: str = "") -> None:
        res.append((name, bool(cond), str(detail)))

    full, gap, picked = _cfgs()

    # ---- T1 与 build.py 旧实现逐字节一致（真实包） ----
    pkgs = sorted(p for p in PKGS.glob("P*-C-*") if (p / "qa_trace.md").exists())
    if pkgs:
        ok_all, detail = True, []
        for p in pkgs:
            r = check_package(p)
            ok_all = ok_all and r["ok"] is True
            detail.append(f"{p.name}={r['ok']}")
        check(f"T1 真实包复算逐字节一致（{len(pkgs)} 个）", ok_all, " ".join(detail))
        # 覆盖度：P0001/2/3 三个交付包必须都在里面
        names = {p.name for p in pkgs}
        need = {"P20261117-C-0001", "P20261117-C-0002", "P20261117-C-0003"}
        check("T1b 三个交付包都在扫描范围内", need <= names,
              f"缺 {sorted(need - names)}")
    else:
        check("T1 真实包复算逐字节一致（0 个包）", False, "c/packages 下一个包都没有，无从复核")

    # ---- T2 幂等：同一 config 算两次字节一致（呼应 Q11 精神） ----
    a = markdown_for(full, cfg_id="x", template_id="single_timing")
    b = markdown_for(full, cfg_id="x", template_id="single_timing")
    check("T2 同一 config 出表两次逐字节一致", a == b)

    # ---- T3 表头/列名/尾注格式 ----
    lines = a.splitlines()
    check("T3 表头与列名固定（5 列）",
          lines[0] == "# Q8 逐字段回溯" and lines[7] == "| 槽位 | 值 | 用户原话 | 可追溯 | 系统默认 |"
          and lines[8] == "|---|---|---|---|---|", "\n".join(lines[:9]))
    check("T3b 尾注两行在（提醒逐条确认）",
          lines[-2].startswith("> 右列出现（空）") and lines[-1].startswith("> 这些行必须在出 official"))

    # ---- T4 有原话 → ✅；assumed 与可追溯正交 ----
    t = trace_of(full, cfg_id="x")
    row = next(r for r in t["rows"] if r["slot"] == "entry")
    check("T4 原话在但参数是系统补的：可追溯✅ 且 系统默认=是",
          row["traceable"] is True and row["assumed"] is True and row["params_assumed"] is True,
          f"{row['traceable']}/{row['assumed']}")

    # ---- T5 缺原话 → ❌、进 untraceable、Q8 判 FAIL ----
    t2 = trace_of(gap)
    r2 = next(r for r in t2["rows"] if r["slot"] == "entry")
    check("T5 无原话的槽位判 ❌ 且 Q8 结论 FAIL",
          r2["traceable"] is False and t2["passed"] is False
          and t2["untraceable"] == ["entry"], f"{t2['untraceable']}")
    check("T5b 表里该行原话显示（空）、系统默认显示 是",
          "| `entry` | CROSS(MA(CLOSE,5),MA(CLOSE,20)) | （空） | ❌ | 是 |"
          in markdown(t2), "见表格行")

    # ---- T6 source 三态：未声明不许瞎填 ----
    t3 = trace_of(full, cfg_id="x")
    check("T6 config 无 source 字段 → source 一律 None（不许由 quote+assumed 反推）",
          all(r["source"] is None for r in t3["rows"]), str(t3["missing_source"]))
    t4 = trace_of(picked, cfg_id="x")
    rs = next(r for r in t4["rows"] if r["slot"] == "sizing")
    check("T6b config 声明的 source 原样采用", rs["source"] == "user_pick", str(rs["source"]))
    bad_src = json.loads(json.dumps(picked))
    bad_src["slots"]["sizing"]["source"] = "用户说的"     # 非法值
    check("T6c 非法 source 值按未声明处理（不许自创第四态）",
          next(r for r in trace_of(bad_src)["rows"]
               if r["slot"] == "sizing")["source"] is None)

    # ---- T7 wide 模式多出 source 列，但不改默认输出 ----
    w = markdown_for(full, cfg_id="x", wide=True)
    check("T7 wide 多出 source/依据 两列且默认输出不变",
          " source | 依据 |" in w and " source" not in markdown_for(full, cfg_id="x"))

    # ---- T8 值里的 | 不许撑破表格 ----
    pipe = json.loads(json.dumps(full))
    pipe["slots"]["entry"] = {"value": "A|B", "quote": "说|了"}
    ln = [x for x in markdown_for(pipe, cfg_id="x").splitlines() if x.startswith("| `entry`")][0]
    import re
    n_cols_sep = len(re.findall(r"(?<!\\)\|", ln))     # 未转义的 | 才是列分隔
    check("T8 值/原话里的 | 被转义（仍是 5 列 = 6 个分隔符）",
          n_cols_sep == 6 and "A\\|B" in ln and "说\\|了" in ln, ln)

    # ---- T9 空 slots 不崩 ----
    try:
        empty = markdown_for({"strategy_type": "ma_cross", "slots": {}})
        check("T9 空 slots 仍能出表（0 行数据，表头仍在）",
              "| 槽位 | 值 | 用户原话 | 可追溯 | 系统默认 |" in empty
              and not any(x.startswith("| `") for x in empty.splitlines()))
    except Exception as e:                            # noqa: BLE001
        check("T9 空 slots 仍能出表（0 行数据，表头仍在）", False, f"{type(e).__name__}: {e}")

    # ---- T10 from_files：只给 config.json 也能出表 ----
    tmp = Path(tempfile.mkdtemp())
    try:
        cp = tmp / "config.json"
        cp.write_text(json.dumps(full, ensure_ascii=False), encoding="utf-8")
        r = from_files(cp)
        check("T10 只给 config.json 也能出表（cfg_id 现算 12 位）",
              len(r["trace"]["cfg_id"]) == 12 and r["trace"]["template_id"] == "single_timing",
              f"{r['trace']['cfg_id']} / {r['trace']['template_id']}")

        # ---- T11 反例：改一个字的 qa_trace.md 必须被判 FAIL（证明复核有效） ----
        if pkgs:
            import shutil
            src = pkgs[-1]
            fake = tmp / "tampered"
            shutil.copytree(src, fake)
            (fake / "qa_trace.md").write_text(
                (fake / "qa_trace.md").read_text(encoding="utf-8").replace("✅", "❌", 1),
                encoding="utf-8")
            ck = check_package(fake)
            check("T11 反例：篡改 qa_trace.md 一个字符 → 复核 FAIL（点名行号）",
                  ck["ok"] is False and "行不同" in ck["detail"], ck["detail"][:80])
            check("T11b 缺文件的包判 None（缺材料不算通过）",
                  check_package(tmp / "nope")["ok"] is None)
        else:
            check("T11 反例：篡改 qa_trace.md 一个字符 → 复核 FAIL（点名行号）", False,
                  "无真实包可复制")
            check("T11b 缺文件的包判 None（缺材料不算通过）",
                  check_package(tmp / "nope")["ok"] is None)
    finally:
        import shutil
        shutil.rmtree(tmp, ignore_errors=True)

    return res


def _main() -> int:
    import argparse
    ap = argparse.ArgumentParser(prog="python -m c.verify.q8_trace",
                                description="Q8 逐字段回溯表（生成 / 复核）")
    ap.add_argument("--config", help="config.json 路径（生成时必填）")
    ap.add_argument("--package-json", help="package.json 路径（取表头 cfg_id/template_id）")
    ap.add_argument("--check", help="复核一个已出的包目录（比字节）")
    ap.add_argument("--check-all", action="store_true", help="复核 c/packages/ 下所有包")
    ap.add_argument("--wide", action="store_true", help="多出 source/依据 两列")
    ap.add_argument("--json", action="store_true", help="输出结构化结果而不是 Markdown")
    ap.add_argument("--selftest", action="store_true")
    a = ap.parse_args()

    if a.selftest:
        rows = _selftest()
        for name, ok, det in rows:
            print(f"{'PASS' if ok else 'FAIL'} {name}" + (f"  | {det}" if not ok else ""))
        n = sum(1 for _, ok, _ in rows if ok)
        print(f"\n{n}/{len(rows)} PASS")
        return 0 if n == len(rows) else 1

    if a.check_all:
        rep = check_work_tree()
        for name, r in rep["packages"].items():
            mark = {True: "PASS", False: "FAIL", None: "SKIP"}[r["ok"]]
            print(f"{mark:>4} {name}  {r['detail']}")
        print(f"\n共 {rep['n']} 个包，失败 {rep['failed'] or '无'}")
        return 0 if rep["ok"] else 1

    if a.check:
        r = check_package(Path(a.check))
        print(f"{'PASS' if r['ok'] else 'FAIL'} {a.check}  {r['detail']}")
        return 0 if r["ok"] else 1

    if not a.config:
        ap.print_help()
        return 2
    r = from_files(Path(a.config),
                   Path(a.package_json) if a.package_json else None, wide=a.wide)
    if a.json:
        print(json.dumps({k: v for k, v in r.items() if k != "markdown"},
                         ensure_ascii=False, indent=2))
    else:
        sys.stdout.write(r["markdown"])
    return 0


if __name__ == "__main__":
    raise SystemExit(_main())
