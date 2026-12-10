"""C 侧（W4 / P-C）唯一落盘入口。

    python -m c.build --cfg <config.json>            # 校验 → 渲染 → 落 work/<cfg_id>/
    python -m c.build --cfg <cfg.json> --package     # 再出 packages/P<yyyymmdd>-C-NNNN/
    python -m c.build --cfg <cfg.json> --package --rank official
    python -m c.build --check <pkg_dir>              # 包的 11 项独立校验
    python -m c.build --verify-trace <pkg_dir>       # Q8 回溯表复算 + 比字节（防篡改）
    python -m c.build --run-kh <pkg_dir> [--dry-run]  # 经 c/verify/run_kh 真跑一次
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
import re
import shutil
import sys
from datetime import datetime
from pathlib import Path

from c import kh_plan as KP
from c import strategy_registry as SR
from c.render import render as R
from c.slots import schema as SCHEMA
from c.verify import q12 as Q12
from c.verify import q8_trace as Q8TRACE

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

def _literal_gaps(cfg: dict) -> list[str]:
    """F-3：条件表达式里的数字，要么能在原话里找到，要么显式标 assumed。

    为什么需要这条：Q8 只问"有没有 quote"。于是下面这种包能全绿——
        entry.value = "CROSS(MA(CLOSE,3),MA(CLOSE,7))"
        entry.quote = "双均线金叉买死叉卖"
    原话里根本没有 3 和 7，可 Q8 PASS、C7 PASS。这是追溯链最后的洞：
    **任何值只要挂一句真原话就能过**。

    这里做的是机械可判的近似：把值里的数字抠出来，逐个看它是否出现在原话里。
    出现在原话里 → 可以认为"用户说了这个数"；没出现 → 必须是 assumed=true
    （那它就会进 assumed.json 被要求核对）。不追求语义级推理，只堵"挂真原话夹带私货"。
    """
    errs: list[str] = []
    slots = cfg.get("slots") or {}
    for key in ("entry", "exit", "filters"):
        sv = slots.get(key)
        if not isinstance(sv, dict):
            continue
        val = sv.get("value")
        if val is None:
            continue
        quote = (sv.get("quote") or "").strip()
        if sv.get("assumed") or not quote:
            continue                    # 已声明是系统补的 / 没原话的，交给 Q8 管
        text = val if isinstance(val, str) else json.dumps(val, ensure_ascii=False)
        lits = re.findall(r"\d+(?:\.\d+)?", text)
        missing = sorted({x for x in lits if x not in quote})
        if missing:
            errs.append(f"{key}: 值里的数字 {missing} 在原话「{quote}」里找不到 —— "
                        f"要么给出处，要么标 assumed: true")
    return errs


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

    # 池骨架（pool_selection）允许多标的 universe；其它骨架仍然只收单只。
    # 这个开关必须由模板声明推导，不许由调用方随手传 —— 否则「宽松」会漏给择时策略。
    allow_multi = False
    if stype:
        try:
            # load_template 返回的是**骨架 yaml**（registry 已把策略解析成骨架），
            # 所以判据取 tpl["id"]，不是 tpl["skeleton"]（那键不存在，实测为 None）。
            allow_multi = (R.load_template(stype) or {}).get("id") == "pool_selection"
        except Exception:                                        # noqa: BLE001
            allow_multi = False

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
        errs.extend(f"{key}: {e}" for e in SCHEMA.validate_value(key, value,
                                                                  allow_multi=allow_multi))

    # D55：标的不仅要形状对，行情库里还得真有这只票
    if isinstance(slots.get("universe"), dict) and slots["universe"].get("value"):
        errs.extend(SCHEMA.check_universe_available(slots["universe"]["value"],
                                                    allow_multi=allow_multi))

    # F-3：值里的数字不许凭空出现
    errs.extend(_literal_gaps(cfg))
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
    """Q8 逐字段回溯表。右列填不出原话 = 系统自己编的。

    格式与行级判定已抽到 `c/verify/q8_trace.py`（可单测、可拿包复核字节），
    这里只做委派 —— **不许在本文件里再拼一次表格**，那会让"出包时的表"
    与"复核时的表"变成两份实现，而 Q8 的全部意义就是这两份必须对得上。
    """
    return Q8TRACE.markdown_for(cfg, cfg_id=res.cfg_id, template_id=res.template_id)


def _q12_present(code: str) -> bool:
    """**已废弃，仅供对照**：这是一个存在性判定，加一行注释就能骗过。

    D55 起 C8 改用 `c.verify.q12.q12_check()` 的行为级断言。
    保留这个函数只为了让审查方能一眼看出两者差别（自检 B13 用它做反例）。
    """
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
    # 确定性自证（Q11）：重渲一次，sha256 必须相同。
    # 两次 sha 都要落进包里（B5）——只留一个布尔 `render_deterministic` 的话，
    # 复核方无法判断"一致"是这次算出来的，还是写死的常量。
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

    # D55：universe / timeframe / costs 不进 strategy.py，靠这份 plan 才「有落点」。
    # 缺槽位就写不出 plan —— 让它 None，由 C12 点名，不在这里替它编。
    try:
        plan = KP.from_slots(cfg)
        KP.validate_window(plan)          # 内部编号 10：越界即拒绝出包，不是事后红
        write_text(d / "kh_plan.json",
                   json.dumps(plan, ensure_ascii=False, indent=2) + "\n")
    except KeyError as e:
        plan = None
        if verbose:
            print(f"  ! 未能生成 kh_plan.json：{e}")

    q8 = R.q8_report(res, cfg)
    summary = {
        "stage": "built", "cfg_id": res.cfg_id, "work_dir": str(d),
        "template_id": res.template_id,
        "strategy_sha256": res.sha256, "n_lines": len(res.code.splitlines()),
        "q8_passed": q8["passed"], "q8_untraceable": q8["untraceable"],
        "q11_deterministic": True,
        "q12_present": True,
        "q12_behavioral": Q12.q12_check(res.code)["ok"],
        "n_assumed": len(assumed),
        "kh_plan_file": "kh_plan.json" if plan else None,
        "slot_coverage": {k: v["reads"] for k, v in R.slot_coverage(res.code, cfg).items()},
    }
    if verbose:
        print(f"渲染完成 cfg_id={res.cfg_id}  sha256={res.sha256[:12]}  行数={summary['n_lines']}")
        print(f"  Q8 {'PASS' if q8['passed'] else 'FAIL 缺原话：' + str(q8['untraceable'])}"
              f"  Q11 PASS  Q12 {'PASS' if summary['q12_behavioral'] else 'FAIL（行为级）'}")
        print(f"  assumed 字段 {len(assumed)} 个 → {d / 'assumed.json'}")
        dead = [k for k, v in R.slot_coverage(res.code, cfg).items()
                if v["carrier"] == "code" and v["reads"] == 0]
        if dead:
            print(f"  !! 槽位空转（收下但代码不读）：{dead}")

    if package:
        pkg = _make_package(d, cfg, res, rank=rank,
                            sha_pair=(res.sha256, res2.sha256))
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
                  rank: str = "draft",
                  sha_pair: tuple[str, str] | None = None,
                  target: Path | None = None,
                  note: str = "") -> Path:
    """出包。包号用 `mkdir(exist_ok=False)` 当锁抢——见下面注释。

    `target` 给定时是**重发**（re-emit）：把一个已存在的包按它自己的 config.json
    用当前渲染器重算一遍，包号不变。用途只有一个——包里 strategy.py 是旧模板的
    产物、重渲对不上（C6 FAIL）时，把它修回"config 的确定性函数"。
    重发不改判定口径、不改 rank，只在 `reemit_history` 里留旧 sha 与时间。
    """
    PKGS.mkdir(parents=True, exist_ok=True)
    d = None
    if target is not None:
        d = target
        if not d.is_dir():
            raise ContractGap(f"重发目标不是目录：{d}")
    else:
        # D55：原来 `_next_pkg_id` 是"扫已有最大号 +1"，注释写着"原子分配"，
        # 实际连调两次会返回同一个号（实测），两个进程并发出包就会撞。
        # 真正原子的做法是把"占号"交给文件系统：mkdir 不带 exist_ok，
        # 撞了就换下一个号重试。判据从"我算出来没人用"变成"系统说这一步只有我成功"。
        for _ in range(200):
            pid = _next_pkg_id(PKGS)
            cand = PKGS / pid
            try:
                cand.mkdir(parents=False, exist_ok=False)
            except FileExistsError:
                continue
            d = cand
            break
        if d is None:
            raise ContractGap("连续 200 次都没抢到包号，拒绝继续（不许覆盖已有包）")

    names = ["config.json", "strategy.py", "assumed.json", "qa_trace.md"]
    if (work_dir / "kh_plan.json").exists():
        names.append("kh_plan.json")
    for name in names:
        shutil.copy2(work_dir / name, d / name)

    old: dict = {}
    if target is not None and (d / "package.json").exists():
        old = json.loads((d / "package.json").read_text(encoding="utf-8"))

    q8 = R.q8_report(res, cfg)
    q12 = Q12.q12_check(res.code)
    # B5 要求包里落"两次真实渲染的 sha256"。两次都来自本次运行：
    #   sha_a = 第一次渲染（写进 strategy.py 的那份）
    #   sha_b = 第二次独立渲染（同一 config，sort_keys 后重渲）
    # 落盘后的实际字节 sha 也一并给出，好让复核方区分"渲染一致"与"落盘没被改"。
    disk_sha = sha256_file(d / "strategy.py")
    sha_a, sha_b = sha_pair if sha_pair else (res.sha256, res.sha256)
    pj = {
        "package_id": d.name,
        "cfg_id": res.cfg_id,
        "strategy_type": cfg["strategy_type"],
        # 用途分级（内部编号 修订，老板 2026-12-01 00:36）：
        # 「开发出来了」与「能交付生产」是两件事，必须分开记。
        # 落 package.json 而不是 config.json —— 后者进 config_sha256，加字段会让
        # 存量包 C4 全红。缺失时不默认 production（缺省 unspecified，两头都不许糊）。
        "logic_class": SR.logic_class_of(cfg["strategy_type"]),
        "template_id": res.template_id,
        "config_sha256": sha256_file(d / "config.json"),
        "strategy_sha256": disk_sha,
        "n_lines": len(res.code.splitlines()),
        "q8_passed": q8["passed"],
        "q8_untraceable": q8["untraceable"],
        "q12_present": q12["ok"],
        "q12_evidence": q12["detail"],
        "render_deterministic": sha_a == sha_b,
        "assumed_fields": [a["slot"] for a in _assumed_rows(res, cfg)],
        # D55：assumed 的核对状态必须自己有一格，否则"未核对"和"已核对"无从区分
        "assumed_review": {"status": "PENDING", "confirmed_by": None,
                           "confirmed_at": None, "note": ""},
        "kh_plan_file": "kh_plan.json" if (d / "kh_plan.json").exists() else None,
        "rank": rank,
        "mode": "guided",
        "kh_run_id": None,
        "kh_result_dir": None,
        # 内部编号 01（裁定 A_8keys_rebuild）：gates 固定 8 键 G1–G8，G2 为 RETIRED 记录。
        # 旧写法 Q1..Q8+Q11+Q12 共 10 键，P-Z B1 判 gates 键数=8 因此 FAIL。
        "gates": {f"G{i}": {"gate_id": f"G{i}", "status": "ACTIVE", "passed": None,
                            "value": None, "threshold": None,
                            "note": "出包时尚未判定（没有记录 ≠ 通过）"}
                  for i in (1, 3, 4, 5, 6, 7, 8)},
        "created_at": _now(),
        "created_by": "c.build",
        "review_status": "PENDING_SECOND_PARTY",
    }
    # G2 于 2026-11-16 裁撤（P-A §G2），但记录必须保留：passed 必须为 null。
    pj["gates"]["G2"] = {"gate_id": "G2", "status": "RETIRED", "passed": None,
                         "value": None, "threshold": None,
                         "note": "G2 与 G4 判同一 RankIC t，G4⊇G2、独家拦下 0 条（2026-11-16 裁撤）"}
    # 渲染确定性（旧 Q11）不占 gates 的 8 个名额，落到顶层 gate_extra，
    # 既让 B1 的键数=8 成立，又不丢 sha_a/sha_b 这两份可复核证据。
    pj["gate_extra"] = {}
    pj["gate_extra"]["Q11"] = {
        "sha_a": sha_a,
        "sha_b": sha_b,
        "equal": sha_a == sha_b,
        "n_renders": 2,
        "note": note or ("两次独立渲染（第 2 次对 config 做 sort_keys 后重渲）；"
                         f"落盘字节 sha256={disk_sha}"),
    }
    if old:
        # 重发：包号/创建时间/评审状态是历史，不许被顺手改掉。
        # 回测记录（kh_run_id / kh_result_dir / kh_runs）与 assumed 的核对结论**不是**
        # 渲染产物，是别人做过的动作，重发更不许清掉——清掉就等于"重渲一次把用户的
        # 核对和一次真回测抹了"。
        pj["package_id"] = old.get("package_id", d.name)
        pj["created_at"] = old.get("created_at", pj["created_at"])
        pj["review_status"] = old.get("review_status", pj["review_status"])
        pj["rank"] = old.get("rank", pj["rank"])
        for k in ("kh_run_id", "kh_result_dir", "kh_runs"):
            if k in old:
                pj[k] = old[k]
        if isinstance(old.get("assumed_review"), dict):
            pj["assumed_review"] = old["assumed_review"]
        pj["reemit_history"] = list(old.get("reemit_history") or []) + [{
            "at": _now(), "by": "c.build --reemit",
            "prev_strategy_sha256": old.get("strategy_sha256"),
            "prev_config_sha256": old.get("config_sha256"),
            "new_strategy_sha256": disk_sha,
            "reason": note or "重发：包内 strategy.py 与当前渲染器的重渲结果不一致（C6）",
        }]
    write_text(d / "package.json",
               json.dumps(pj, ensure_ascii=False, indent=2) + "\n")
    return d


# ---------------------------------------------------------------------------
# 重发（re-emit）：把已存在的包按它自己的 config.json 重算一遍
# ---------------------------------------------------------------------------

def reemit(pkg: Path, *, note: str = "", verbose: bool = True) -> tuple[int, dict]:
    """按包内 config.json 重渲并覆盖包内产物。包号、rank、created_at 不变。

    存在理由（不是"方便"）：模板会随契约演进（例如 D55 给 ma_cross 加了 filters
    生效段），旧包里的 strategy.py 就成了**旧模板的产物**——此时 C5 通过（磁盘 ==
    声明）而 C6 失败（重渲 ≠ 声明）。这两个数都是真的，只是包的 self-declaration
    指向了一个已经不存在的渲染器版本。修法只有一条：用当前渲染器重算，
    并把旧 sha 记进 reemit_history，而不是手改 package.json 把声明改成新的。
    """
    pkg = Path(pkg)
    pkg_json = pkg / "package.json"
    cfg_json = pkg / "config.json"
    if not pkg_json.exists() or not cfg_json.exists():
        raise ContractGap(f"{pkg} 缺 package.json 或 config.json，不是可重发的包")
    cfg = json.loads(cfg_json.read_text(encoding="utf-8"))
    errs = validate_cfg(cfg)
    if errs:
        if verbose:
            print("!! config 校验不通过，拒绝重发：")
            for e in errs:
                print(f"   - {e}")
        return EXIT_FAIL, {"stage": "validate", "errors": errs}

    res = R.render(cfg)
    res2 = R.render(json.loads(json.dumps(cfg, sort_keys=True)))
    if res.sha256 != res2.sha256:
        raise ContractGap(
            f"渲染不确定：两次 sha256 不同（{res.sha256[:12]} vs {res2.sha256[:12]}）")

    # 先落到 work/<cfg_id>（与 build 同一条路径），再由 _make_package 拷进包
    d = WORK / res.cfg_id
    d.mkdir(parents=True, exist_ok=True)
    write_text(d / "config.json",
               json.dumps(cfg, ensure_ascii=False, sort_keys=True, indent=2) + "\n")
    write_text(d / "strategy.py", res.code)
    assumed = _assumed_rows(res, cfg)
    write_text(d / "assumed.json",
               json.dumps({"cfg_id": res.cfg_id, "n": len(assumed), "fields": assumed},
                          ensure_ascii=False, indent=2) + "\n")
    write_text(d / "qa_trace.md", _qa_trace_md(res, cfg))
    try:
        plan = KP.from_slots(cfg)
        KP.validate_window(plan)          # 内部编号 10：重发路径同样不许越界
        write_text(d / "kh_plan.json",
                   json.dumps(plan, ensure_ascii=False, indent=2) + "\n")
    except KeyError:
        pass

    pj_old = json.loads(pkg_json.read_text(encoding="utf-8"))
    dst = _make_package(d, cfg, res, rank=pj_old.get("rank", "draft"),
                        sha_pair=(res.sha256, res2.sha256), target=pkg,
                        note=note or "重发：包内 strategy.py 与当前渲染器的重渲结果不一致（C6）")
    ck = check_pkg(dst)
    if verbose:
        print(f"重发完成 {dst.name}  strategy_sha256={res.sha256[:12]}  "
              f"校验={ck['verdict']} pass={ck['n_pass']} fail={ck['n_fail']} skip={ck['n_skip']}")
    return (EXIT_OK if ck["verdict"] == "PASS" else EXIT_FAIL), {
        "package_dir": str(dst), "check": ck}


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
        # D55：原来这里直接 return，于是"11 项校验"在缺文件时只输出 1 项，
        # 报告里写 pass=0 fail=1，读的人以为"11 项里 1 项没过"。
        # 缺文件时其余项一律 ok=None（SKIP 不算通过），项数保持不变。
        for cid in ("C2", "C3", "C4", "C5", "C6", "C7", "C8", "C9",
                    "C10", "C11", "C12", "C13", "C15"):
            add(cid, _res(None, f"缺 {miss}，无法判定"))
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

    # C8 Q12 买卖互斥：**真跑一遍**，不看代码里有没有那两个字
    # 原实现是 `"Q12" in code and "同时触发" in code`，加一行注释就能过。
    code = (pkg / "strategy.py").read_text(encoding="utf-8")
    try:
        qb = Q12.q12_check(code)
        # 与 C7 对称：既要求"复算通过"，也要求"包自己声明的就是 true"。
        # 只核复算的话，一个把 q12_present 写成 false 的包也能过 —— 那等于
        # 包里的声明可以随便写，反正没人看。
        add("C8", _res(qb["ok"] and pj.get("q12_present") is True,
                       f"行为级：{qb['detail']}；声明={pj.get('q12_present')}"))
    except Exception as e:  # noqa: BLE001
        add("C8", _res(False, f"产物跑不起来，无法验证 Q12：{type(e).__name__}: {e}"))

    # C9 无未替换占位符
    ph = R._placeholders(code)
    add("C9", _res(not ph, f"残留占位符：{ph[:5]}" if ph else "无残留占位符"))

    # C10 rank/mode 合法（自由草稿包不许 official）
    rank, mode = pj.get("rank"), pj.get("mode")
    bad_combo = (rank == "official" and mode == "freeform")
    add("C10", _res(not bad_combo and rank in ("draft", "official"),
                    f"rank={rank} mode={mode}" + ("（freeform 不许 official）" if bad_combo else "")))

    # C11 自己签自己
    #
    # 2026-11-19 改：原写法只认 `PENDING_SECOND_PARTY`，于是出现一个反向耦合——
    # 第二方评审一旦把状态改成 REVIEWED，这条反而 FAIL，连带 accept 的 B5（它跑本
    # check）也从 PASS 掉下来。等于「评审完了反而更差」，把评审路径堵死了。
    # 改成两态，但「自签」仍然拦得住：
    #   · PENDING_SECOND_PARTY                → PASS（评审尚未进行，合法状态）
    #   · REVIEWED + reviewed_by 非空         → PASS（第二方评过，且留了名）
    #   · REVIEWED 但 reviewed_by 为空        → FAIL（这就是自签，B11 用例正是它）
    #   · 其它值                              → FAIL
    _rs = pj.get("review_status")
    _by = str(pj.get("reviewed_by") or "").strip()
    if _rs == "PENDING_SECOND_PARTY":
        _c11_ok, _c11_msg = True, f"review_status={_rs}（待第二方评审，执行方未自签）"
    elif _rs == "REVIEWED" and _by:
        _c11_ok, _c11_msg = True, f"review_status=REVIEWED reviewed_by={_by}（已由第二方评审）"
    elif _rs == "REVIEWED":
        _c11_ok, _c11_msg = False, "review_status=REVIEWED 但 reviewed_by 为空 → 视同执行方自签"
    else:
        _c11_ok, _c11_msg = False, (f"review_status={_rs}"
                                    "（应为 PENDING_SECOND_PARTY 或 REVIEWED+reviewed_by）")
    add("C11", _res(_c11_ok, _c11_msg))

    # C12 槽位覆盖（D55）：Q8 只查"代码行→槽位"，这里补"槽位→承载者"
    cov = R.slot_coverage(code, cfg)
    plan = None
    if (pkg / "kh_plan.json").exists():
        plan = json.loads((pkg / "kh_plan.json").read_text(encoding="utf-8"))
    gaps: list[str] = []
    # 内部编号：手抄副本必须能被真源复核。漂移 → C12 红 → 拒绝出包，不降级放行。
    if plan is not None:
        try:
            KP.verify_sources(plan)
        except KP.SourceDriftError as e:
            gaps.append(f"kh_plan 真源校验不过：{e}")
        # 内部编号 反例要求：把 kh_plan 的 commission_rate 改成 0.00025，闸门必须红。
        # 做法是从 config 现算一份再逐键比 —— 真源没变但副本被改，只有复算能抓到
        # （source_sha256 抓的是另一端：真源变了而副本没跟上）。
        try:
            _expect = KP.from_slots(cfg)
        except Exception as e:  # noqa: BLE001
            gaps.append(f"kh_plan 无法从 config 复算，无从判断副本是否被改："
                        f"{type(e).__name__}: {e}")
        else:
            for _k in ("trade_cost", "stock_list", "kline_period"):
                _got, _want = plan.get(_k), _expect.get(_k)
                if _got != _want:
                    gaps.append(f"kh_plan.{_k} 与 config 复算不一致（副本被改过？"
                                f" 期望 {_want!r} 实际 {_got!r}）")
    for key, row in cov.items():
        if row["carrier"] == "code":
            if row["reads"] < 1:
                gaps.append(f"{key} 写进了 config 但产物里没读它（死变量）")
        else:
            plan_key = KP.SLOT_TO_PLAN.get(key)
            if plan is None:
                gaps.append(f"{key} 由 .kh 承载，但包里没有 kh_plan.json，无从确认")
            elif not plan.get(plan_key):
                gaps.append(f"{key} 在 kh_plan 里没有 {plan_key}")
    add("C12", _res(not gaps,
                    "；".join(gaps) or f"{len(cov)} 个槽位都有承载者"
                    f"（code {sum(1 for v in cov.values() if v['carrier'] == 'code')}"
                    f" / kh {sum(1 for v in cov.values() if v['carrier'] == 'kh')}）"))

    # C13 assumed 未核对不许出 official（D55）
    ar = pj.get("assumed_review") or {}
    n_as = len(pj.get("assumed_fields") or [])
    if pj.get("rank") == "official" and n_as > 0:
        confirmed = (ar.get("status") == "CONFIRMED" and bool(ar.get("confirmed_by")))
        add("C13", _res(confirmed,
                        f"rank=official 但有 {n_as} 个 assumed 未核对"
                        f"（assumed_review={ar.get('status')}，by={ar.get('confirmed_by')}）"
                        if not confirmed else
                        f"{n_as} 个 assumed 已由 {ar.get('confirmed_by')} 核对"))
    else:
        add("C13", _res(True, f"rank={pj.get('rank')}，{n_as} 个 assumed 不需要 official 级核对"))

    # C15 值里的数字必须有出处（F-3）
    lg = _literal_gaps(cfg)
    add("C15", _res(not lg, "；".join(lg) or "条件里的数字都能追到原话或已标 assumed"))
    return _finish(rows)


def _finish(rows: list[dict]) -> dict:
    n_fail = sum(1 for r in rows if r["ok"] is False)
    n_skip = sum(1 for r in rows if r["ok"] is None)
    return {"verdict": "PASS" if n_fail == 0 and n_skip == 0 else "FAIL",
            "n_pass": len(rows) - n_fail - n_skip, "n_fail": n_fail, "n_skip": n_skip,
            "detail": rows}


# ---------------------------------------------------------------------------
# assumed 的核对回写（D55 / C13 的配套入口）
# ---------------------------------------------------------------------------

#: 执行方自己的名字。这些名字不许代签"用户已核对 assumed"——与 C11 同精神。
_NO_SELF_SIGN = {"c.build", "cbuild", "执行方", "executor", "agent", "w4"}


def confirm_assumed(pkg: Path, *, by: str, note: str = "") -> int:
    """把包里的 assumed 标成"已由某人核对"。**执行方不得自签。**

    为什么必须有这一步：C13 要求 official 包的 assumed 全部 CONFIRMED，
    但在此之前没有任何入口能写入这个状态 —— 于是"未核对"和"已核对"在数据上
    长得一模一样，C13 一上线就会把所有包都判死。
    """
    by = (by or "").strip()
    if not by:
        print("!! --by 必填：必须写清是谁核对的")
        return EXIT_ARG
    if by.lower() in _NO_SELF_SIGN:
        print(f"!! {by!r} 是执行方自己的标识，不得代签 assumed 核对（C11 同精神）")
        return EXIT_ARG
    p = Path(pkg) / "package.json"
    if not p.exists():
        print(f"!! 找不到 {p}")
        return EXIT_ARG
    pj = json.loads(p.read_text(encoding="utf-8"))
    n = len(pj.get("assumed_fields") or [])
    if n == 0:
        print("该包没有 assumed 字段，无需核对")
        return EXIT_OK
    pj["assumed_review"] = {"status": "CONFIRMED", "confirmed_by": by,
                            "confirmed_at": _now(), "note": note}
    write_text(p, json.dumps(pj, ensure_ascii=False, indent=2) + "\n")
    print(f"已记录：{n} 个 assumed 由「{by}」核对" + (f"（依据：{note}）" if note else ""))
    print("注意：这只改 assumed 的核对状态，**不动** review_status（那属第二方评审）")
    return EXIT_OK


# ---------------------------------------------------------------------------
# 自检
# ---------------------------------------------------------------------------

def _selftest() -> list[tuple[str, bool, str]]:
    import tempfile
    res: list[tuple[str, bool | None, str]] = []

    def check(name: str, cond: bool, detail: str = "") -> None:
        res.append((name, bool(cond), str(detail)))

    def skip(name: str, why: str) -> None:
        # 依赖出包的用例在出包失败时记 SKIP：既不算 PASS（不许缩表充绿），也不算 FAIL（不是它自己的错）
        res.append((name, None, str(why)))

    # 内部编号：strategy_type 不再硬编码字面量（P03 判据 2），从策略注册表取默认策略。
    cfg = SR.default_cfg()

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
        # 出包一旦失败，依赖包的用例不许因 KeyError 整组消失：逐条记 SKIP 后照常打印
        if not (rc == EXIT_OK and s1.get("package_dir")):
            _why = f"出包失败 rc={rc} stage={s1.get('stage')} errors={s1.get('errors')}"
            for _nm in (
                "B6 包内五件齐",
                "B6b 落盘字节 sha256 = 渲染器 sha256（LF 未被改成 CRLF）",
                "B6c 产物里一个 \r 都没有",
                "B7 自检包全部校验项 PASS",
                "B7b 校验项数固定（不许因缺文件缩表）",
                "B8 同一 config 幂等（cfg_id 相同、不新建 work 目录）",
                "B9 改 strategy.py → C5 FAIL，且 C6 仍 PASS（映射关系没坏）",
                "B10 改 config.json → C4 FAIL 且 C6 FAIL（重渲对不上声明）",
                "B11 执行方自签 REVIEWED → C11 报 FAIL（P-Z B7 同精神）",
                "B12 freeform 包不许 rank=official（P-C §七 代码级拦截）",
                "B13 反例：一行注释就能让旧的 Q12 存在性判定返回 True",
                "B14 没有 kh_plan.json → C12 点名 .kh 槽位无承载者",
                "B15 前提：这一版包真的带 assumed 字段",
                "B15a official 但 assumed 未核对 → C13 FAIL",
                "B15b 执行方自签 assumed 核对被拒",
                "B15c 缺 --by 被拒",
                "B15d 用户核对后写入 CONFIRMED",
                "B15e 核对后 C13 PASS 且 review_status 未被顺手改掉",
                "B16 值里凭空出现的数字被拒（挂真原话夹带私货）",
                "B16b 标了 assumed 就放行（改由核对环节兜）",
                "B17 行情库里没有的标的被拒",
            ):
                skip(_nm, _why)
        else:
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
            check("B7 自检包全部校验项 PASS", ck["verdict"] == "PASS",
                  f"pass={ck['n_pass']} fail={ck['n_fail']} skip={ck['n_skip']}")
            check("B7b 校验项数固定（不许因缺文件缩表）", len(ck["detail"]) == 14,
                  str(len(ck["detail"])))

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

            # ---- D55 新增的四道闸门，逐条自检 ----

            # B13 存在性判定能被一行注释骗过 —— 这就是 C8 改成行为级的理由
            fake = "# Q12 同时触发，本日跳过\n"
            try:
                q12_ok = Q12.q12_check(fake)["ok"]
            except Exception:                      # 连 khHandlebar 都没有，直接判不过
                q12_ok = False
            check("B13 反例：一行注释就能让旧的 Q12 存在性判定返回 True",
                  _q12_present(fake) is True and not q12_ok,
                  f"旧判定 {_q12_present(fake)} / 行为级 {q12_ok}")

            # B14 C12：把 kh_plan.json 抽走 → universe/timeframe/costs 三个槽位没人认领
            pkg2 = tmp / "packages" / "no-plan"
            shutil.copytree(pkg, pkg2)
            pj3 = json.loads((pkg2 / "package.json").read_text(encoding="utf-8"))
            pj3.update(rank="draft", mode="guided", review_status="PENDING_SECOND_PARTY")
            write_text(pkg2 / "package.json", json.dumps(pj3, ensure_ascii=False, indent=2) + "\n")
            (pkg2 / "kh_plan.json").unlink()
            ck6 = check_pkg(pkg2)
            d6 = {r["id"]: r for r in ck6["detail"]}
            check("B14 没有 kh_plan.json → C12 点名 .kh 槽位无承载者",
                  d6["C12"]["ok"] is False and "kh_plan" in d6["C12"]["detail"],
                  d6["C12"]["detail"])

            # B14b 内部编号 反例原案：把 kh_plan 的 commission_rate 改成 0.00025，闸门必须红。
            # 这是「真源没变、副本被人改过」的形态，只有从 config 复算能抓到。
            pkg2b = tmp / "packages" / "tampered-plan"
            shutil.copytree(pkg, pkg2b)
            pj3b = json.loads((pkg2b / "package.json").read_text(encoding="utf-8"))
            pj3b.update(rank="draft", mode="guided", review_status="PENDING_SECOND_PARTY")
            write_text(pkg2b / "package.json", json.dumps(pj3b, ensure_ascii=False, indent=2) + "\n")
            _pl = json.loads((pkg2b / "kh_plan.json").read_text(encoding="utf-8"))
            _orig_cr = _pl["trade_cost"]["commission_rate"]
            _pl["trade_cost"]["commission_rate"] = 0.00025  # 内部编号-EXEMPT-SELFTEST（B14b 反例夹具，tmp 副本）
            write_text(pkg2b / "kh_plan.json", json.dumps(_pl, ensure_ascii=False, indent=2) + "\n")
            d6b = {r["id"]: r for r in check_pkg(pkg2b)["detail"]}
            check("B14b 改 kh_plan 的 commission_rate → C12 必须红且点名 trade_cost",
                  d6b["C12"]["ok"] is False and "trade_cost" in d6b["C12"]["detail"],
                  f"原值 {_orig_cr} → 0.00025；{d6b['C12']['detail']}")  # 内部编号-EXEMPT-SELFTEST

            # B15 C13：official + 未核对 assumed → FAIL；代签被判不信；用户核对后 → PASS
            cfg_asm = json.loads(json.dumps(cfg))
            cfg_asm["slots"]["entry"] = {"value": "CROSS(MA(CLOSE,5),MA(CLOSE,20))",
                                         "quote": "双均线金叉买", "assumed": True,
                                         "why_default": "天数用户未指定，取 5/20 baseline"}
            rc_a, s_a = build(cfg_asm, package=True, verbose=False)
            pkg3 = Path(s_a["package_dir"])
            pj4 = json.loads((pkg3 / "package.json").read_text(encoding="utf-8"))
            check("B15 前提：这一版包真的带 assumed 字段",
                  rc_a == EXIT_OK and len(pj4["assumed_fields"]) == 1, str(pj4["assumed_fields"]))
            pj4.update(rank="official", mode="guided", review_status="PENDING_SECOND_PARTY",
                       assumed_review={"status": "PENDING", "confirmed_by": None})
            write_text(pkg3 / "package.json", json.dumps(pj4, ensure_ascii=False, indent=2) + "\n")
            d7 = {r["id"]: r for r in check_pkg(pkg3)["detail"]}
            check("B15a official 但 assumed 未核对 → C13 FAIL",
                  d7["C13"]["ok"] is False, d7["C13"]["detail"])
            check("B15b 执行方自签 assumed 核对被拒", confirm_assumed(pkg3, by="c.build") == EXIT_ARG)
            check("B15c 缺 --by 被拒", confirm_assumed(pkg3, by="") == EXIT_ARG)
            check("B15d 用户核对后写入 CONFIRMED", confirm_assumed(pkg3, by="用户", note="M2 表已过") == EXIT_OK)
            d8 = {r["id"]: r for r in check_pkg(pkg3)["detail"]}
            check("B15e 核对后 C13 PASS 且 review_status 未被顺手改掉",
                  d8["C13"]["ok"] is True and d8["C11"]["ok"] is True,
                  f"{d8['C13']['detail']} / {d8['C11']['detail']}")

            # B16 C15：值里的数字在原话里找不到、又没标 assumed → 拒
            bad_lit = json.loads(json.dumps(cfg))
            bad_lit["slots"]["entry"] = {"value": "CROSS(MA(CLOSE,3),MA(CLOSE,7))",
                                         "quote": "双均线金叉买死叉卖"}
            errs_lit = validate_cfg(bad_lit)
            check("B16 值里凭空出现的数字被拒（挂真原话夹带私货）",
                  any("数字" in e for e in errs_lit), str(errs_lit))
            ok_lit = json.loads(json.dumps(bad_lit))
            ok_lit["slots"]["entry"]["assumed"] = True
            check("B16b 标了 assumed 就放行（改由核对环节兜）",
                  not any("数字" in e for e in validate_cfg(ok_lit)),
                  str(validate_cfg(ok_lit)))

            # B17 标的必须是行情库里真有的代码
            bad_u = json.loads(json.dumps(cfg))
            bad_u["slots"]["universe"] = {"value": "999999.SH", "quote": "我随便写的"}
            check("B17 行情库里没有的标的被拒",
                  any("行情库" in e for e in validate_cfg(bad_u)), str(validate_cfg(bad_u)))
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
    ap.add_argument("--verify-trace", help="复算包的 qa_trace.md 并与包内文件比字节（Q8 防篡改）")
    ap.add_argument("--run-kh", help="拿包的 kh_plan.json 起跑 kh（经 c.verify.run_kh）")
    ap.add_argument("--dry-run", action="store_true", help="配合 --run-kh：只校验环境，不启动 kh")
    ap.add_argument("--confirm-assumed", help="把包里的 assumed 标为已核对（需配 --by）")
    ap.add_argument("--by", help="核对人（执行方不得自填）")
    ap.add_argument("--note", default="", help="核对依据")
    ap.add_argument("--reemit", help="按包内 config.json 重渲并覆盖包内产物（包号不变）")
    ap.add_argument("--selftest", action="store_true")
    a = ap.parse_args()

    if a.selftest:
        res = _selftest()
        for name, ok, det in res:
            mark = {True: "PASS", False: "FAIL", None: "SKIP"}[ok]
            print(f"{mark} {name}" + (f"  | {det}" if ok is not True else ""))
        n = sum(1 for _, ok, _ in res if ok)
        print(f"\n{n}/{len(res)} PASS")
        return EXIT_OK if n == len(res) else EXIT_FAIL

    if a.confirm_assumed:
        return confirm_assumed(Path(a.confirm_assumed), by=a.by or "", note=a.note)

    if a.reemit:
        try:
            rc, _ = reemit(Path(a.reemit), note=a.note)
            return rc
        except ContractGap as e:
            print(f"\n>>> 契约冲突（退出码 {EXIT_CONTRACT}）：{e}")
            return EXIT_CONTRACT

    if a.check:
        ck = check_pkg(Path(a.check))
        for r in ck["detail"]:
            mark = {True: "PASS", False: "FAIL", None: "SKIP"}[r["ok"]]
            print(f"{mark:>4} {r['id']:>4} {r['detail']}")
        print(f"\n结论 {ck['verdict']}  pass={ck['n_pass']} fail={ck['n_fail']} skip={ck['n_skip']}")
        return EXIT_OK if ck["verdict"] == "PASS" else EXIT_FAIL

    if a.verify_trace:
        # Q8 的防篡改口：表被改 = 追溯链被改，而包上 q8_passed 仍是 true
        ck = Q8TRACE.check_package(Path(a.verify_trace))
        mark = {True: "PASS", False: "FAIL", None: "SKIP"}[ck["ok"]]
        print(f"{mark} {a.verify_trace}  {ck['detail']}")
        return EXIT_OK if ck["ok"] else EXIT_FAIL

    if a.run_kh:
        # 实跑入口只经 c/verify/run_kh（C 侧 kh 调用的稳定接缝），
        # 不在这里直接 import w4/ —— 换实现时这一行不用动（P-C §零）。
        from c.verify import run_kh as RUN_KH
        run = None
        try:
            # 锁由调用方抢（run_kh 不嵌套抢锁）；dry-run 不启动进程，不需要互斥
            if not a.dry_run:
                RUN_KH.acquire_lock(f"build-{Path(a.run_kh).name}")
            try:
                run = RUN_KH.run_package(Path(a.run_kh), dry_run=a.dry_run)
            finally:
                if not a.dry_run:
                    RUN_KH.release_lock()
        except RUN_KH.KhLocked as e:
            print(f"!! {e}")
            return EXIT_FAIL
        except RUN_KH.KhError as e:
            print(f"!! {e}")
            return EXIT_FAIL
        print(json.dumps(run.as_dict(), ensure_ascii=False, indent=2))
        return EXIT_OK if run.exit_code == 0 else EXIT_FAIL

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
