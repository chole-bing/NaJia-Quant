# -*- coding: utf-8 -*-
"""L1 调度层：计划声明 + 「该跑没跑」判定 + 可粘贴的注册命令（#34 的 L1 半边）。

为什么不一上来就注册系统定时任务
--------------------------------
注册计划任务要管理员权限，而且会在机器上留一个**看不见的**东西：
执行方换了、项目目录挪了、机器换了，任务还挂在那儿 —— 要么还在跑（用错路径），
要么以为自己还在跑。这项目的既定风格是「注册的东西必须可查、可复核」，
所以这一层只做三件事，**不代注册**：

1. **声明计划**：`d/schedule_plan.yaml` 是唯一真源（跑什么、几点跑）
2. **判定到期**：拿「今天是不是交易日」+「`state/pipeline/<今天>.json` 在不在」
   算出「该跑、没跑、过点多久」，这个判定本身就能被验收和自检
3. **生成命令**：把注册命令与 dsh 配置片段打出来，由人自己粘进终端执行

L2（dsh automation）同理：dsh 的定时器是它自己的，本模块只产出可直接贴进去的
配置片段，不越过 dsh 去改它的配置 —— 那是 dsh 的持久化，不是本项目的文件。

为什么用交易日而不是工作日
--------------------------
`d/trade_cal.py` 有权威日历（3612 天，baostock + archive + tdx 三源校验）。
用「周一至周五」近似会在节假日误判「该跑没跑」，然后人就会开始忽略告警 ——
告警一旦可以忽略，等于没有。

用法
----
    python -m d.schedule status            # 今天该不该跑、跑了没
    python -m d.schedule check             # 同上，MISSED 时落 state/pipeline/ALERT_<日期>.json（退出码 3）
    python -m d.schedule emit-register     # 打印注册计划任务的命令
    python -m d.schedule emit-dsh          # 打印 dsh automation 配置片段
    python -m d.schedule --selftest        # 自检
"""
from __future__ import annotations

import json
import re
from datetime import date, datetime, timedelta
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

QUANT = Path(__file__).resolve().parents[1]
PLAN_YAML = QUANT / "d" / "schedule_plan.yaml"
PIPE_DIR = QUANT / "state" / "pipeline"

# 九步全绿才算真跑完（与 P06 EXPECTED_STEPS 对齐）。不是"文件存在"就算数。
EXPECTED_STEPS = 9
VERDICTS = ("DONE", "MISSED", "PENDING", "NOT_DUE", "UNKNOWN", "INCOMPLETE")

DEFAULT_PLAN: Dict[str, Any] = {
    "name": "纳佳量化 · 九步流水线",
    "at": "15:05",
    "entry": "python -m d.pipeline --as-of {today}",
    "working_dir": str(QUANT),
    "only_trade_day": True,
    "note": "收盘后跑九步；只在交易日跑（日历取 d/trade_cal.py）",
}


def _load_plan() -> Tuple[Dict[str, Any], Optional[str]]:
    plan = dict(DEFAULT_PLAN)
    if PLAN_YAML.is_file():
        try:
            import yaml
            got = yaml.safe_load(PLAN_YAML.read_text(encoding="utf-8")) or {}
            if isinstance(got, dict):
                plan.update({k: v for k, v in got.items() if v is not None})
                return plan, None
        except Exception as exc:                                # noqa: BLE001
            return plan, f"读 {PLAN_YAML.name} 失败，用内置默认值：{exc}"
    return plan, None


def _is_trade_day(d: date) -> Tuple[Optional[bool], str]:
    """→ (是否交易日 | None=日历不可用, 来源说明)。"""
    try:
        from d import trade_cal as tc
        cal = tc.load()
        if cal is None:
            return None, "trade_cal 不可用"
        days = max(cal.days) if cal.days else None
        if days is not None and d > days:
            return None, f"日历只覆盖到 {days}，{d} 无法判定"
        return bool(cal.is_trade_day(d)), "trade_cal"
    except Exception as exc:                                    # noqa: BLE001
        return None, f"trade_cal 异常：{exc}"


def _pipeline_file(d: date) -> Optional[Path]:
    p = PIPE_DIR / f"{d.isoformat()}.json"
    return p if p.is_file() else None


def _latest_pipeline() -> Optional[Tuple[str, str]]:
    """最近一次九步 state。只认 YYYY-MM-DD.json，排除登记账本与告警快照。

    内部编号 修复：旧版只排除 *.acceptD.json，却把 `_integrity.json`（登记账本）、
    `ALERT_<date>.json`（缺跑告警）也算进"流水线产物"。字典序里下划线 `_` (0x5F)
    排在数字 '2' (0x32) 之后，于是 `_integrity.json` 恒为 files[-1]，
    status() 对外报 `last_pipeline.as_of="_integrity"` —— 一个不存在的日期。
    与 P06 探针对齐：只把 <date>.json 当九步 state，其余 json 一律不看。
    """
    if not PIPE_DIR.is_dir():
        return None
    files = [f for f in sorted(PIPE_DIR.glob("*.json"))
             if re.match(r"^\d{4}-\d{2}-\d{2}\.json$", f.name)]
    if not files:
        return None
    try:
        d = json.loads(files[-1].read_text(encoding="utf-8"))
    except Exception:                                           # noqa: BLE001
        return None
    return str(d.get("as_of") or files[-1].stem), str(d.get("updated_at") or "")


def _state_health(p: Path) -> Dict[str, Any]:
    """从九步 state 读健康度：ok/failed/skipped 计数。坏文件当 0 ok，不装作绿。"""
    try:
        steps = json.loads(p.read_text(encoding="utf-8")).get("steps")
        if not isinstance(steps, list):
            return {"ok": 0, "failed": 0, "skipped": 0, "total": 0, "readable": False}
        return {
            "ok": sum(1 for s in steps if isinstance(s, dict) and s.get("status") == "ok"),
            "failed": sum(1 for s in steps if isinstance(s, dict) and s.get("status") == "failed"),
            "skipped": sum(1 for s in steps if isinstance(s, dict) and s.get("status") == "skipped"),
            "total": len(steps),
            "readable": True,
        }
    except Exception:                                           # noqa: BLE001
        return {"ok": 0, "failed": 0, "skipped": 0, "total": 0, "readable": False}


def status(now: Optional[datetime] = None) -> Dict[str, Any]:
    """今天该不该跑、跑了没、迟到多久。"""
    now = now or datetime.now()
    today = now.date()
    plan, plan_err = _load_plan()
    at = str(plan.get("at") or "15:05")
    try:
        hh, mm = (int(x) for x in at.split(":"))
        due_at = now.replace(hour=hh, minute=mm, second=0, microsecond=0)
    except Exception:                                           # noqa: BLE001
        due_at = now.replace(hour=15, minute=5, second=0, microsecond=0)

    health: Dict[str, Any] = {"ok": 0, "failed": 0, "skipped": 0, "total": 0, "readable": False}
    is_td, cal_src = _is_trade_day(today)
    if is_td is None:
        verdict, human = "UNKNOWN", f"无法判定今天是否交易日（{cal_src}）"
    elif not is_td:
        verdict, human = "NOT_DUE", f"{today} 非交易日，今天不该跑"
    else:
        f = _pipeline_file(today)
        if f is not None:
            health = _state_health(f)
            if health["readable"] and health["ok"] >= EXPECTED_STEPS and health["failed"] == 0:
                verdict, human = "DONE", f"{today} 九步全 ok（{f.name}）"
            else:
                # 产物存在 ≠ 九步真跑完。与 P06 同一判据：ok 不足 9 或有 failed
                # 一律不能记 DONE，否则看板会把"chain 404 失败"显示成"已跑完"。
                verdict = "INCOMPLETE"
                human = (f"{today} 有产物但九步未全 ok：ok={health['ok']}/{EXPECTED_STEPS}"
                         f" failed={health['failed']} skipped={health['skipped']}"
                         f"（{f.name}，不是 DONE）")
        elif now < due_at:
            verdict, human = "PENDING", f"{today} 是交易日，计划 {at} 跑，现在还没到点"
        else:
            late = now - due_at
            mins = int(late.total_seconds() // 60)
            verdict, human = "MISSED", f"{today} 是交易日、计划 {at} 跑，现在已过点 {mins} 分钟且没有产物"

    last = _latest_pipeline()
    return {
        "ok": True,
        "as_of": now.strftime("%Y-%m-%d %H:%M:%S"),
        "today": today.isoformat(),
        "step_health": health,
        "is_trade_day": is_td,
        "calendar_source": cal_src,
        "plan": {"at": at, "entry": plan.get("entry"), "name": plan.get("name"),
                 "only_trade_day": plan.get("only_trade_day")},
        "plan_source": str(PLAN_YAML) if PLAN_YAML.is_file() else "内置默认值（未落 yaml）",
        "plan_error": plan_err,
        "verdict": verdict,
        "message": human,
        "last_pipeline": {"as_of": last[0], "updated_at": last[1]} if last else None,
        "next": _next_due(now, plan),
    }


def _next_due(now: datetime, plan: Dict[str, Any]) -> Optional[str]:
    """下一个应跑时点（跳过非交易日）。用于「今天跑完了，下次什么时候」。"""
    at = str(plan.get("at") or "15:05")
    try:
        hh, mm = (int(x) for x in at.split(":"))
    except Exception:                                           # noqa: BLE001
        hh, mm = 15, 5
    for i in range(0, 15):
        d = (now + timedelta(days=i)).date()
        cand = datetime(d.year, d.month, d.day, hh, mm)
        if cand <= now:
            continue
        ok, _src = _is_trade_day(d)
        if ok is None:
            # 日历没覆盖到这一天：不装作知道，但也不能因此给不出「下次什么时候」。
            # 退回工作日近似（与 freshness 的 weekday_approx 同一套处理：
            # 近似值可以给，但必须让人知道是近似的）。
            ok = d.weekday() < 5
        if ok:
            return cand.strftime("%Y-%m-%d %H:%M")
    return None


def emit_register() -> str:
    """打印注册用命令。**不代执行** —— 注册要管理员权限，且留下的东西必须有人认得。

    用 PS 的 Register-ScheduledTask 而不是 schtasks：
    schtasks 没有「工作目录」参数，只能靠 shell 拼 `cd /d` 才能让 `-m d.pipeline`
    找到包；Register-ScheduledTask 原生有 -WorkingDirectory，少一层壳。
    """
    plan, _ = _load_plan()
    at = str(plan.get("at") or "15:05")
    entry = str(plan.get("entry") or DEFAULT_PLAN["entry"])
    wd = str(plan.get("working_dir") or QUANT)
    name = "NanjiaQuant-Pipeline"
    py = str(QUANT / ".venv" / "Scripts" / "python.exe")
    return "\n".join([
        "# 在【管理员】PS 终端里依次执行（本工具不代注册）：",
        "#",
        "# 为什么是管理员：Register-ScheduledTask 写系统任务库，普通权限会被拒。",
        "# 为什么每天跑、由 pipeline 自己判交易日：日历会变（节假日调整、数据推进），",
        "# 交易日判定放在代码里（trade_cal），系统层只负责「每天叫一次」，",
        "# 这样换日历不用重注册任务。非交易日 d.pipeline 会 SkipStep 并写原因。",
        "",
        f'$act = New-ScheduledTaskAction -Execute "{py}" -Argument "-m d.pipeline" -WorkingDirectory "{wd}"',
        f'$trg = New-ScheduledTaskTrigger -Daily -At {at}',
        f'Register-ScheduledTask -TaskName "{name}" -Action $act -Trigger $trg -Description "{plan.get("name")}"',
        "",
        "# 查看 / 删除：",
        f'Get-ScheduledTask -TaskName "{name}" | Get-ScheduledTaskInfo',
        f'Unregister-ScheduledTask -TaskName "{name}" -Confirm:$false',
        "",
        f"# 计划内容：{plan.get('name')} · 每天 {at} · 入口 {entry}",
    ])


def emit_dsh() -> str:
    """打印 dsh automation 配置片段（由人在 dsh 侧创建，本工具不写 dsh 配置）。"""
    plan, _ = _load_plan()
    at = str(plan.get("at") or "15:05")
    hh, mm = (at.split(":") + ["0"])[:2]
    return "\n".join([
        "# dsh automation（L2）配置片段 —— 在 dsh 里新建 automation 时填这些：",
        "#",
        "#   rrule : FREQ=DAILY;BYHOUR=%s;BYMINUTE=%s" % (int(hh), int(mm)),
        "#   prompt: 跑纳佳量化九步流水线：在 quant 目录执行 .venv\\Scripts\\python.exe -m d.pipeline；",
        "#           若 d.pipeline 报「非交易日」则跳过并如实说明，不要重试。",
        "#",
        "# 为什么两层都要：L1（系统计划任务）只保证「叫醒」，机器没开机/休眠时不会补跑；",
        "# dsh automation 在 dsh 活着的时候能补一次。两层互补、不重复：",
        "#   L1 = 系统级兜底（开机就跑，不依赖 dsh）",
        "#   L2 = 会话级补跑（dsh 在的时候补 L1 漏掉的那次）",
        "# 两层都指向同一个入口 d.pipeline，产物只有一份（state/pipeline/<日期>.json），",
        "# 同一天第二次跑会覆盖同一份状态文件，所以补跑不会产生两份数据。",
    ])


def alert(now: Optional[datetime] = None, write: bool = True) -> Dict[str, Any]:
    """缺跑判定落地（ruling_3 DR3-01 约束②）：MISSED 时落 ALERT 文件。

    为什么单独一条命令而不是塞进 status：status 是只读查询（看板会高频调），
    写文件必须由「唤起方」显式要求。ALERT 落 state/pipeline/ALERT_<日期>.json，
    同一交易日重复跑覆盖同一份（不产生第二份事实）。

    退出码：0 = 无需告警；3 = MISSED 已落盘。automation 的 prompt 只看这个退出码。
    """
    now = now or datetime.now()
    s = status(now)
    out = {"alert": False, "verdict": s.get("verdict"), "message": s.get("message"),
           "path": None}
    if s.get("verdict") == "MISSED":
        payload = {
            "kind": "MISSED_PIPELINE",
            "date": s.get("today"),
            "detected_at": now.isoformat(timespec="seconds"),
            "plan": s.get("plan"),
            "message": s.get("message"),
            "last_pipeline": s.get("last_pipeline"),
            "action": "补跑 .venv\\Scripts\\python.exe -m d.pipeline --as-of <该交易日>",
        }
        path = PIPE_DIR / f"ALERT_{s.get('today')}.json"
        if write:
            PIPE_DIR.mkdir(parents=True, exist_ok=True)
            path.write_text(json.dumps(payload, ensure_ascii=False, indent=2), encoding="utf-8")
        out.update({"alert": True, "path": str(path)})
    return out


def _selftest() -> List[tuple]:
    res: List[tuple] = []
    plan, err = _load_plan()
    res.append(("计划可读", bool(plan.get("at")), f"at={plan.get('at')} err={err}"))

    s = status()
    res.append(("status 有判定", s.get("verdict") in VERDICTS,
                f"verdict={s.get('verdict')} msg={s.get('message')}"))
    res.append(("status 带日历来源", bool(s.get("calendar_source")),
                f"calendar_source={s.get('calendar_source')} is_trade_day={s.get('is_trade_day')}"))

    # 内部编号 回归（B 路）：_latest_pipeline 不得把登记账本 _integrity.json 当最新流水线。
    lp = _latest_pipeline()
    res.append(("latest_pipeline 只认日期 state",
                lp is not None and bool(re.match(r"^\d{4}-\d{2}-\d{2}$", lp[0])),
                f"as_of={lp[0] if lp else None}（不得是 _integrity/ALERT）"))

    # 内部编号 回归（B 路）：有产物但九步未全 ok → INCOMPLETE，不许记 DONE。
    # 用今天真实 state（12-01 chain failed）现场验证；若今天是 9/9 则跳过为 PASS 并标注。
    today_state = _pipeline_file(date.today())
    if today_state is not None:
        h = _state_health(today_state)
        got = status()["verdict"]
        expect_incomplete = h["ok"] < EXPECTED_STEPS or h["failed"] > 0
        ok_incomplete = (got == "INCOMPLETE") if expect_incomplete else (got == "DONE")
        res.append(("产物存在≠九步全绿", ok_incomplete,
                    f"ok={h['ok']}/{EXPECTED_STEPS} failed={h['failed']} → verdict={got}"))
    else:
        res.append(("产物存在≠九步全绿", True, "今日无 state 文件，反例不适用"))

    from d import trade_cal as tc
    cal = tc.load()
    probe = None
    if cal is not None and cal.days:
        d0 = min(cal.days)
        for i in range(0, 400):
            d = d0 + timedelta(days=i)
            if not cal.is_trade_day(d):
                probe = d
                break
    if probe is not None:
        r = status(now=datetime(probe.year, probe.month, probe.day, 16, 0))
        res.append(("非交易日判 NOT_DUE", r["verdict"] == "NOT_DUE",
                    f"探针 {probe} -> {r['verdict']}"))
    else:
        res.append(("非交易日判 NOT_DUE", False, "日历里找不到非交易日，无法验证"))

    st = emit_register()
    res.append(("注册命令含 WorkingDirectory", "WorkingDirectory" in st and "Register-ScheduledTask" in st,
                f"{len(st.splitlines())} 行"))
    res.append(("emit_dsh 含 rrule", "FREQ=DAILY" in emit_dsh(), "配置片段可粘贴"))

    # 缺跑告警（DR3-01 约束②）：取一个「交易日、无产物、早于现存最新产物」的探针
    probe_alert = None
    if cal is not None and cal.days:
        for d in sorted(cal.days):
            if _pipeline_file(d) is not None:
                continue
            if not cal.is_trade_day(d):
                continue
            later = PIPE_DIR / f"{d.isoformat()}.json"
            if any(p.name[:10] > d.isoformat() for p in PIPE_DIR.glob("*.json")):
                probe_alert = d
                break
    if probe_alert is not None:
        a = alert(now=datetime(probe_alert.year, probe_alert.month, probe_alert.day, 16, 0),
                  write=False)
        res.append(("交易日缺产物 → ALERT", a.get("alert") is True,
                    f"探针 {probe_alert} -> verdict={a.get('verdict')}"))
    else:
        res.append(("交易日缺产物 → ALERT", False, "找不到「有更晚产物且当日缺产物」的探针"))
    return res


def main(argv: Optional[List[str]] = None) -> int:
    import sys
    argv = list(argv if argv is not None else sys.argv[1:])
    if not argv or "--selftest" in argv:
        rows = _selftest()
        n = sum(1 for r in rows if r[1])
        for name, ok, detail in rows:
            print(f"{'PASS' if ok else 'FAIL'} | {name} | {detail}")
        print(f"\n{n}/{len(rows)} PASS")
        return 0 if n == len(rows) else 1
    cmd = argv[0]
    if cmd == "status":
        print(json.dumps(status(), ensure_ascii=False, indent=2))
        return 0
    if cmd in ("check", "alert"):
        out = alert()
        print(json.dumps(out, ensure_ascii=False, indent=2))
        return 3 if out.get("alert") else 0
    if cmd == "emit-register":
        print(emit_register())
        return 0
    if cmd == "emit-dsh":
        print(emit_dsh())
        return 0
    print(__doc__)
    return 2


if __name__ == "__main__":
    import sys
    sys.exit(main(sys.argv[1:]))
