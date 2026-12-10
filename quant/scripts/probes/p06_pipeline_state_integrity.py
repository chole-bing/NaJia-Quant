"""P06 · 日更九步 state 历史完整性（结构不应被补跑劣化/清空）。

为什么需要这条探针
------------------
2026-11-30 第 内部轮次开发 B 路实测发现（内部编号 01 根因）：补跑流程会先清空某交易日的
state/<date>.json 再逐步覆盖；而历史日的 flow/ingest 采集步只有当日快照，无法重跑，
覆盖只会让记录变差。实证：state/pipeline/2026-11-20.json 的 updated_at=2026-11-29T21:28:04
（11-29 补跑改写了 11-20 的记录），11-27 的 flow/ingest 变成 skipped。

这类劣化不会被 G01–G20 发现（它们查账本自洽，不查"历史 state 的结构有没有被补跑破坏"）。
固化为探针，让每轮自动巡检：任何一天的九步 state 缺步、字段损坏、被清空 → RED。

判据（只认文件事实，不认声明）
------------------------------
事实 = 从 state/pipeline/<date>.json 现场读 steps[]，数出 step 数、每步是否有 status。
期望 = 每个 state 文件的 steps 长度 >= 9（九步），且每步都有 status 字段。
      若某文件 steps 缺失/长度<9/步无 status → RED（历史记录被劣化或写坏）。

这是控制组探针：正常情况下应 GREEN（证明 runner 会给绿）；结构坏了必须报红。
"""
from __future__ import annotations

import datetime
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from _common import BLOCKED, GREEN, RED, QUANT, emit  # noqa: E402

REPRO = "python scripts/probes/p06_pipeline_state_integrity.py"
# 只在反例测试里覆盖（造「跑到一半」/「挂死」两种现场），生产读默认路径
PDIR_ENV = "NAJIA_PIPELINE_DIR"
INFLIGHT_MIN = 30          # running 状态超过这么久 → 当挂死，判 RED
EXPECTED_STEPS = 9


def main() -> int:
    import os
    pdir = Path(os.environ[PDIR_ENV]) if os.environ.get(PDIR_ENV) else (QUANT / "state" / "pipeline")
    if not pdir.is_dir():
        return emit(
            "P06", RED, "日更九步 state 历史完整性",
            fact=f"目录不存在：{pdir}",
            expect="state/pipeline/ 目录存在且含九步 state",
            actual="目录缺失",
            source=str(pdir),
            repro=REPRO,
            impact="日更账本链无落盘目录，九步记录无法追溯",
        )

    # 只检查日期命名的 state（排除 *.acceptD.json 等验收快照）
    import re
    files = sorted(
        f for f in pdir.glob("*.json")
        if re.match(r"^\d{4}-\d{2}-\d{2}\.json$", f.name)
    )
    if not files:
        return emit(
            "P06", RED, "日更九步 state 历史完整性",
            fact="state/pipeline/ 下无 <date>.json 九步 state",
            expect="至少 1 个 <date>.json 且 steps>=9",
            actual="0 个",
            source=str(pdir),
            repro=REPRO,
            impact="日更账本链从未落盘，九步无从追溯",
        )

    # 已登记接受的历史缺口（内部编号 复议：接受实跑回补，但判据更严）
    # 格式：{"accepted": {"2026-11-20": {"reason": "...", "evidence": {"cmd": "...", "out": "..."}}}}
    # 只认带 reason + evidence 的登记；没证据的登记一律当没登记（不许用它洗绿）。
    broken = []
    detail = []
    inflight = []
    accepted_hit = []
    accepted = {}
    reg = pdir / "_integrity.json"
    if reg.is_file():
        try:
            accepted = (json.loads(reg.read_text(encoding="utf-8-sig")) or {}).get("accepted") or {}
        except Exception as e:  # noqa: BLE001
            broken.append(f"_integrity.json 解析失败：{e}")
        dropped = [k for k, v in accepted.items()
                   if not (isinstance(v, dict) and v.get("reason") and v.get("evidence"))]
        if dropped:
            broken.append(f"_integrity.json 有 {len(dropped)} 条登记缺 reason/evidence，按未登记处理：{dropped}")
        accepted = {k: v for k, v in accepted.items()
                    if isinstance(v, dict) and v.get("reason") and v.get("evidence")}

    for f in files:
        try:
            d = json.loads(f.read_text(encoding="utf-8-sig"))
        except Exception as e:  # noqa: BLE001
            broken.append(f"{f.name}: JSON 解析失败 {e}")
            continue
        steps = d.get("steps")
        if not isinstance(steps, list):
            broken.append(f"{f.name}: steps 缺失或非数组")
            continue
        n = len(steps)
        no_status = sum(1 for s in steps if not isinstance(s, dict) or "status" not in s)
        # 关键修正（内部编号）：数 status==ok 的步数，不数数组长度。
        # 2026-11-30 23:52 的实跑回补把 11-20/11-26/11-28 的记录都补成了 9 条，
        # 但其中 2 步 skipped、1 步 accept failed —— 按长度判会直接变绿，
        # 这就是「条数凑齐 ≠ 九步真的跑成功」的假绿。
        ok_steps = [s for s in steps if isinstance(s, dict) and s.get("status") == "ok"]
        bad_steps = [s.get("key") for s in steps
                     if isinstance(s, dict) and s.get("status") in ("failed", "error")]
        skip_steps = [s.get("key") for s in steps
                      if isinstance(s, dict) and s.get("status") == "skipped"]
        date = f.name[:-5]
        detail.append(f"{date}: ok={len(ok_steps)}/{EXPECTED_STEPS}"
                      + (f" failed={bad_steps}" if bad_steps else "")
                      + (f" skipped={skip_steps}" if skip_steps else ""))
        if no_status:
            broken.append(f"{f.name}: {no_status} 步缺 status 字段")
        if len(ok_steps) < EXPECTED_STEPS:
            # 内部编号 修：管线正在跑时，今日 state 是「逐步骤落盘」的，跑到第 1 步就只有 1 条
            # status=running。旧判据把这一瞬间当「结构坏了」判 RED —— 2026-12-01 17:2x
            # 同一轮里实测绿了又红，就是这个假红。正在跑 ≠ 坏了，改判 BLOCKED（缺数据无法判定），
            # 但如果 running 卡了超过 INFLIGHT_MIN 分钟，那就是真挂死，仍然判 RED。
            running = [s for s in steps if isinstance(s, dict) and s.get("status") == "running"]
            if running and date == max(x.name[:-5] for x in files):
                upd = str(d.get("updated_at") or "")
                age = None
                try:
                    dt = datetime.datetime.fromisoformat(upd)
                    # 带时区/不带时区两种写法都要吃得下（真 state 是本地无时区，
                    # 反例用 astimezone 写的是带时区），否则相减直接 TypeError
                    base = datetime.datetime.now(dt.tzinfo) if dt.tzinfo else datetime.datetime.now()
                    age = (base - dt).total_seconds() / 60.0
                except ValueError:
                    age = None
                if age is not None and age <= INFLIGHT_MIN:
                    inflight.append(f"{date}（{len(steps)}/{EXPECTED_STEPS} 步，"
                                    f"第 {len(steps)} 步 {running[0].get('key')} 运行中，"
                                    f"updated_at={upd}，{age:.1f} 分钟前）")
                    continue
                broken.append(f"{f.name}: 第 {len(steps)} 步 status=running 已卡 "
                              f"{'?' if age is None else f'{age:.0f}'} 分钟（> {INFLIGHT_MIN}），按挂死处理")
                continue
            if date in accepted:
                accepted_hit.append(f"{date}（{accepted[date]['reason']}）")
            else:
                broken.append(
                    f"{f.name}: ok={len(ok_steps)}<{EXPECTED_STEPS}"
                    + (f"，failed={bad_steps}" if bad_steps else "")
                    + (f"，skipped={skip_steps}" if skip_steps else ""))
        elif date in accepted:
            detail.append(f"{date}: 登记已失效（现已 {len(ok_steps)} 步 ok），应从 _integrity.json 撤除")

    # 内部编号 修：原为 `detail[:6]` 静默截断——输出说「检查 8 个交易日」却只列 6 个日期，
    # 读者无法核对哪两天被省了，也让 12-01/12-02（连续窗口里的两天）在清单里消失，
    # 只看清单会以为日更停在 11-30。同类病 内部编号 已在 g27_judge 上修过一次
    # （少报比不报更坏：它让人以为「已经看全了」）。这里改成：能全列就全列，
    # 真要截断必须显式写出「另 N 天未列 / 共 M 天」。
    _CAP = 20
    if len(detail) <= _CAP:
        fact = f"检查 {len(files)} 个交易日 state：" + "；".join(detail)
    else:
        fact = (f"检查 {len(files)} 个交易日 state：" + "；".join(detail[:_CAP])
                + f"；…另 {len(detail) - _CAP} 天未在此列出（共 {len(detail)} 天）")
    if accepted_hit:
        fact += f"；已登记接受 {len(accepted_hit)} 天：" + "、".join(accepted_hit)

    # 内部编号 必须两条数一起报：只给一个总数，读者无法区分「历史烂账」与「今天还在断」。
    #   历史缺口 = ok<9 的交易日数（含已登记接受的，登记只是解释原因，不改变缺口事实）
    #   当前连续 = 从最新交易日往前数，连续几天 9/9 真成功（撞到第一个不达标就停）
    _gap_days, _streak = 0, 0
    _per_day = []
    _steps_map = {}
    for f in files:
        try:
            _d = json.loads(f.read_text(encoding="utf-8-sig"))
        except Exception:  # noqa: BLE001
            _gap_days += 1
            _per_day.append((f.name[:-5], False))
            _steps_map[f.name[:-5]] = []
            continue
        _st = _d.get("steps") if isinstance(_d.get("steps"), list) else []
        _okn = sum(1 for s in _st if isinstance(s, dict) and s.get("status") == "ok")
        _good = (_okn >= EXPECTED_STEPS)
        _per_day.append((f.name[:-5], _good))
        _steps_map[f.name[:-5]] = [
            {"step": (s.get("step") or s.get("name") or "?"),
             "status": s.get("status")} for s in _st if isinstance(s, dict)]
        if not _good:
            _gap_days += 1
    for _date, _good in reversed(_per_day):
        if _good:
            _streak += 1
        else:
            break
    # 内部编号：只报「当前连续 3 天」这个数是不够审计的 —— 读者无法核对是哪 3 天、
    # 每天 9 步是不是真都 ok。这里把窗口逐日逐步摊开，让那个数字可被复算。
    # 注意：本段只增加输出，不改判据（改 P06 判据须老板勾选 + 升协议版本，元规则 39）。
    _window = []
    for _date, _good in reversed(_per_day):
        if not _good:
            break
        _rows = _steps_map.get(_date, [])
        _window.append({"date": _date,
                        "ok_steps": sum(1 for r in _rows if r["status"] == "ok"),
                        "steps": _rows})
    _window.reverse()
    _facts = {
        "gap_days": _gap_days,
        "accepted_days": len(accepted_hit),
        "consecutive_ok_days": _streak,
        "consecutive_window": _window,
        "checked_days": len(files),
        "expected_steps": EXPECTED_STEPS,
        "latest_date": _per_day[-1][0] if _per_day else None,
    }
    fact += (f"｜历史缺口 {_gap_days} 天（其中已登记接受 {len(accepted_hit)} 天）/ "
             f"当前连续 {_streak} 天九步全 ok（基准日 {_facts['latest_date']}）")
    if _window:
        fact += "｜连续窗口明细：" + " / ".join(
            "%s(%d/%d)" % (w["date"], w["ok_steps"], EXPECTED_STEPS) for w in _window)
    # 内部编号 04 真修（内部编号）：上面那串「2026-11-30(9/9)」仍是**聚合数**——审阅方据此判
    # 「只给聚合数，无法核对每天 9 步是不是真都 ok」。明细此前只躺在 facts.consecutive_window
    # 里（机读），人看 fact 那句话确实看不到。这里把**基准日**的 9 步逐个摊成一行：
    # 窗口里每天若是 9/9，其逐步状态必然与基准日同为 ok；但凡有一天不是 9/9，
    # 它就不会进窗口（窗口定义是连续 9/9）。所以「基准日逐步 + 各日 ok 数」合起来
    # 就是完整明细，且长度有界（9 项），不会把 fact 撑爆成几千字。
    if _window:
        _last = _window[-1]
        fact += "｜基准日逐步：" + " / ".join(
            "%s %s" % (r.get("step"), r.get("status")) for r in _last.get("steps") or [])
        fact += (f"（窗口内其余 {len(_window) - 1} 天同为 9/9；逐步明细全量见 facts.consecutive_window）"
                 if len(_window) > 1 else "")

    if broken:
        return emit(
            "P06", RED, "日更九步 state 历史完整性",
            fact=fact,
            expect=f"每个 <date>.json 有 {EXPECTED_STEPS} 步 status==ok（不是 9 条记录，是 9 步真成功）",
            actual="未达标 " + "；".join(broken),
            source="state/pipeline/<date>.json",
            repro=REPRO,
            impact="九步没有真跑完（skipped/failed），日更连续达标判据失真（内部编号 01 根因）；"
                   "注意：补跑把记录补成 9 条也会被这条判据挡住，不会再有「条数凑齐就变绿」",
            facts=_facts,
        )
    if inflight:
        return emit(
            "P06", BLOCKED, "日更九步 state 历史完整性",
            fact=fact + "；运行中：" + "、".join(inflight),
            expect=f"每个 <date>.json 有 {EXPECTED_STEPS} 步 status==ok",
            actual=("今日九步管线正在执行（逐步骤落盘），此刻无法判定是否 9/9 成功 —— "
                    "**不是通过、也不是失败**；等管线结束后复跑本探针即可判定"),
            source="state/pipeline/<date>.json（updated_at 判定运行中）",
            repro=REPRO,
            impact="若把「运行中」当绿，等于用半份 state 冒充九步达标；若当红，则每轮都假红",
            facts=_facts,
        )
    return emit(
        "P06", GREEN, "日更九步 state 历史完整性",
        fact=fact,
        expect=f"每个 <date>.json 有 {EXPECTED_STEPS} 步 status==ok",
        actual=f"{len(files)} 个 state 九步全 ok" + (f"（{len(accepted_hit)} 天为已登记缺口）" if accepted_hit else "")
               + f"；历史缺口 {_gap_days} / 当前连续 {_streak}",
        source="state/pipeline/<date>.json",
        repro=REPRO,
        impact="无",
        facts=_facts,
    )


if __name__ == "__main__":
    sys.exit(main())
