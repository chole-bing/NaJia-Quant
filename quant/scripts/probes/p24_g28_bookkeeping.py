"""P24 · G28 的账本必须真有人维护（否则「PASS 对应最新快照」是句空话）。

为什么有这条（2026-12-03 第 内部轮次实测，人工发现的 bug）
------------------------------------------------------
G28 的判据：闸门通过后若再改产物，必须复跑闸门并写 regate。它读两个字段——
`loop_state.gate_passed_at` 和 `loop_state.post_gate_writes`。

**而维护这两个字段的唯一脚本是 `scripts/r49_close_round.py`，轮次写死 49**：
    G49 = SD / "gate_49.json"
    subprocess.run([PY, GATE, "--round", "49"])
第 内部轮次起它根本跑不了 → `post_gate_writes` 永远是 `[]` → G28 读到空就报
「之后无写入 → PASS 对应的是最新快照」。

实测现场：本轮 16:3x 我先跑了闸门拿 PASS，**之后又改了 report_53-driver.md**，
再跑闸门，G28 照样绿，理由是「之后无写入」。G28 从 内部编号 起一直在空过，
而它要防的正是 内部编号 那次事故（PASS 验的是已经改过的快照）。

判据（四条，全绿才 GREEN）
--------------------------
  0. 本轮闸门结果必须**落账**（v2.8.33 内部编号 升级）：`loop_state.gate_last_round` 必须等于本轮。
     2026-12-03 内部编号 实测：闸门 FAIL 的那一轮在账本上毫无痕迹，`gate_passed_at` 仍指上一轮 →
     读账的人分不出「没跑闸门」和「跑了没过」。落账脚本 `scripts/g28_bookkeeping.py`
     （轮次无关，`--round` 传入，写盘走 write_json_safe）。
     两态判定：
       · 本轮 PASS/WARN → `gate_passed_at` 必须 >= `result_<NN>.started_at`，且 `gate_passed_round == NN`；
       · 本轮 FAIL      → `gate_last_round == NN` 且 `gate_passed_at` 只能来自更早轮次
                          （FAIL 还把通过时刻记在本轮窗口内 = 真混账）。
  1. `gate_passed_at` 不得早于 `gate_<NN>.json.generated_at`（超过 120s 容差）——
     否则「通过」这个时刻早于它验的那份快照，等于没验；
  2. 有 `post_gate_writes` 就必须有更晚的 `regate`——登记了写入却没复跑，PASS 已作废；
  3. 收口工具必须**轮次无关**：存在 `scripts/close_round_postwrite.py` 且其源码里
     `--round` 与 gate 路径都是算出来的，不许出现 `gate_49` 这种写死。

控制组（2026-12-04 实测三红，均 exit=1）
------
  NAJIA_GATE_STATE=<副本>  用改过的 loop_state 验红（不动生产状态文件）
  NAJIA_GATE_JSON=<副本>   用改过的 gate_<NN>.json 验红
  · `gate_last_round` 改成上一轮 → 判据 0 红（"跨轮混账"）；
  · 声称本轮 PASS 但 `gate_passed_at` 在本轮起跑前 → 判据 0 红（"早于本轮起跑"）；
  · post_gate_writes 塞一条晚于 regate 的写入 → 判据 2 独立红
    （最后写入 18:30 vs 最后 regate 17:55）。
"""
from __future__ import annotations

import ast
import io
import json
import os
import re
import sys
from datetime import datetime
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from _common import GREEN, QUANT, RED, blocked, emit  # noqa: E402

REPRO = "python scripts/probes/p24_g28_bookkeeping.py"
SD = QUANT / "state" / "loop"
TOOL = QUANT / "scripts" / "close_round_postwrite.py"
HARD = re.compile(r"gate_\d+\.json$")


def _load(p: Path) -> dict:
    return json.load(io.open(p, encoding="utf-8-sig")) if p.is_file() else {}


def _dt(s):
    try:
        d = datetime.fromisoformat(str(s).replace("Z", "+00:00"))
    except Exception:                                  # noqa: BLE001
        return None
    # 内部编号 修：账本里 started_at 是本地无时区，而 gate_passed_at 可能带 +08:00 / Z，
    # 直接比较抛 TypeError: can't compare offset-naive and offset-aware datetimes，
    # 整条探针 BROKEN（不是判红，是连判都判不了）。统一转成本地时间后去掉时区再比。
    if d.tzinfo is not None:
        d = d.astimezone().replace(tzinfo=None)
    return d


def _closed_round() -> int:
    """取「账已结清」的那一轮：result_<NN>.json 与 gate_<NN>.json 同时存在。

    为什么不直接用 loop_state.round：闸门 PASS 后 round 已经推进到 N+1，
    而 result/gate 仍是 N 的。直接读 loop_state.round 会去找 result_54.json
    （不存在），四条判据全红——那是把「下一轮还没开始」误报成「G28 空过」。
    """
    n = 0
    for p in SD.glob("result_*.json"):
        tail = p.stem.rsplit("_", 1)[-1]
        if tail.isdigit() and (SD / ("gate_%s.json" % tail)).is_file():
            n = max(n, int(tail))
    return n


def _hardcoded_paths(src: str) -> list[str]:
    """只认**代码里的**字符串常量是否写死轮次路径，不认注释与 docstring。

    第一版直接用正则扫全文，命中的是本文档顶部那句「G49 = SD / gate_49.json」
    ——那是解释 bug 用的举例，不是写死。判据被自己的注释打红，等于判据不可用。
    """
    try:
        tree = ast.parse(src)
    except SyntaxError:
        return ["<源码无法解析>"]
    skip = set()
    if tree.body and isinstance(tree.body[0], ast.Expr) \
            and isinstance(tree.body[0].value, ast.Constant) \
            and isinstance(tree.body[0].value.value, str):
        skip.add(id(tree.body[0].value))
    hard = []
    for node in ast.walk(tree):
        if isinstance(node, ast.Constant) and isinstance(node.value, str) \
                and id(node) not in skip and HARD.search(node.value):
            hard.append(node.value)
    return sorted(set(hard))


def main() -> int:
    argv = sys.argv[1:]
    nn = None
    if "--round" in argv:
        try:
            nn = int(argv[argv.index("--round") + 1])
        except (IndexError, ValueError):
            return blocked("P24", "--round 后面没给整数", source="argv", repro=REPRO)
    if not nn:
        nn = _closed_round()
    if not nn:
        return blocked("P24", "没有任何一轮同时有 result_*.json 与 gate_*.json，无法判定",
                       source=str(SD), repro=REPRO)

    st_p = Path(os.environ.get("NAJIA_GATE_STATE") or (SD / "loop_state.json"))
    st = _load(st_p)
    if not st:
        return blocked("P24", "读不到 loop_state（%s），无法判定 G28 的账是否有人维护"
                       % st_p, source=str(st_p), repro=REPRO)

    res_p = SD / ("result_%d.json" % nn)
    gate_p = Path(os.environ.get("NAJIA_GATE_JSON") or (SD / ("gate_%d.json" % nn)))
    res, gate = _load(res_p), _load(gate_p)

    gp = _dt(st.get("gate_passed_at"))
    started = _dt(res.get("started_at"))
    gen = _dt(gate.get("generated_at"))
    pgw = st.get("post_gate_writes") if isinstance(st.get("post_gate_writes"), list) else []
    reg = gate.get("regate") if isinstance(gate.get("regate"), list) else []
    # 内部编号 修（判据自己在犯错·第 6 例）：post_gate_writes 是**跨轮累积**的全局账，
    # 而旧版只在「当前这一轮的 gate_<NN>.json」里找 regate —— 写入发生在第 82/内部轮次，
    # 复跑闸门也发生在第 内部轮次，却拿第 内部轮次的 gate 去找 regate，必然 0 条 → 结构性假红。
    # 实测：内部编号 报「写入 17 条 / regate 0 条」，而 gate_83.json 里就有 08:00:50 / 08:01:16
    # 两条 regate，其中 08:01:16 晚于最后一条写入 08:01:15。
    # 修法：regate 的搜索范围改成**全部 gate_*.json**（写入本来就是全局的，账也必须全局对）。
    # 控制组隔离：设了 NAJIA_GATE_JSON 时只认那一份（夹具不能被生产账救活）。
    reg_src = {str(gate_p.name): len(reg)}
    if not os.environ.get("NAJIA_GATE_JSON"):
        for _gp in sorted(SD.glob("gate_*.json")):
            if _gp.name == gate_p.name:
                continue
            g2 = _load(_gp)
            r2 = g2.get("regate") if isinstance(g2.get("regate"), list) else []
            if r2:
                reg = reg + r2
                reg_src[_gp.name] = len(r2)

    checks = []

    # 判据 1：本轮的闸门结果必须落账，且 PASS 必须落在本轮窗口内
    # ------------------------------------------------------------------
    # 2026-12-03 内部编号 实测：第一版判据只问「gate_passed_at 是否 >= 本轮起跑」，
    # 而 内部编号 的闸门是 FAIL（3 条门槛没过）——压根不存在「本轮的通过时刻」，
    # 于是拿 内部编号 的 16:34 去对 内部编号 的 17:35，判「跨轮混账」。
    # 这个红抓到的是**一半真话**：账本确实混账，但混账的原因不是「时间抄错」，
    # 而是 loop_state 里压根没有 `gate_last_round` / `gate_last_verdict` ——
    # FAIL 的那一轮在账本上等于没跑过，读账的人分不清「没跑」和「没通过」。
    # 所以判据改成两态（由 scripts/g28_bookkeeping.py 落账）：
    #   · 本轮 PASS/WARN → gate_passed_at 必须在本轮窗口内，且 gate_passed_round == NN；
    #   · 本轮 FAIL      → 账本必须**记着这次 FAIL**，且通过时刻只能来自更早的轮次
    #                      （FAIL 还敢声称本轮有通过时刻，才是真混账）。
    last_r = st.get("gate_last_round")
    last_v = str(st.get("gate_last_verdict") or "").upper()
    passed_r = st.get("gate_passed_round")
    gv = str(gate.get("verdict") or "").upper()
    if gp is None or started is None:
        checks.append(("① 通过时刻落在本轮窗口内", False,
                       "gate_passed_at=%r / result.started_at=%r 解析不出时间"
                       % (st.get("gate_passed_at"), res.get("started_at"))))
    elif last_r is None:
        checks.append(("① 本轮闸门结果已落账", False,
                       "loop_state 缺 gate_last_round：第 %d 轮的闸门结果没人落账 → "
                       "G28 只能拿上一轮的账对账（跑 scripts/g28_bookkeeping.py --round %d）"
                       % (nn, nn)))
    elif int(last_r) != nn:
        checks.append(("① 本轮闸门结果已落账", False,
                       "gate_last_round=%s ≠ 本轮 %d：本轮闸门（verdict=%s）没落账 → 跨轮混账"
                       % (last_r, nn, gv or "?")))
    elif last_v in ("PASS", "WARN"):
        ok1 = gp >= started and (passed_r is None or int(passed_r) == nn)
        checks.append(("① 通过时刻落在本轮窗口内", ok1,
                       "账本记本轮 %s；gate_passed_at=%s vs 本轮起跑 %s → %s"
                       % (last_v, gp.isoformat(timespec="seconds"),
                          started.isoformat(timespec="seconds"),
                          "本轮内" if ok1 else "早于本轮起跑（跨轮混账）")))
    else:
        # 本轮没通过：通过时刻必须来自更早的轮次，不许冒充本轮
        ok1 = (passed_r is not None and int(passed_r) < nn and gp < started) or \
              (passed_r is None and gp < started)
        checks.append(("① 本轮闸门结果已落账（未通过也必须留痕）", ok1,
                       "账本记本轮 %s（gate_last_round=%s）；gate_passed_at=%s 来自第 %s 轮 → %s"
                       % (last_v or "?", last_r, gp.isoformat(timespec="seconds"),
                          passed_r if passed_r is not None else "?",
                          "FAIL 已留痕，通过时刻属更早轮次" if ok1
                          else "FAIL 却把通过时刻记在本轮窗口内（真混账）")))

    # 判据 2：快照必须被某个「通过时刻」锚住（gate_passed_at 或某条 regate 都算）
    # 第一版写成「gate_passed_at 必须 >= generated_at」，实测立刻打红：regate 会重跑闸门、
    # 把 gate_<NN>.json 整份重写，generated_at 自然晚于最初那次通过。**复跑是 G28 要求的
    # 正确行为**，却被判成「通过早于快照」。所以锚点应取 max(通过, 最后 regate)。
    reg_at = [x for x in reg if isinstance(x, dict) and _dt(x.get("at"))]
    anchor = max([x for x in (gp, *(_dt(x["at"]) for x in reg_at)) if x], default=None)
    if last_v not in ("PASS", "WARN"):
        # 本轮闸门没通过 → 不存在「本轮的通过时刻」，拿上一轮的 gate_passed_at 去和
        # 本轮的快照比对，比的不是同一件事。判据①已经要求「FAIL 必须留痕且通过时刻
        # 属更早轮次」；这里只校验本轮快照本身可解析（有 generated_at），
        # 不再要求「锚点不早于快照」——那对 FAIL 轮结构性必红，是假红。
        checks.append(("② 快照被通过时刻锚住", gen is not None,
                       "本轮 %s，无本轮通过时刻可锚；快照 generated_at=%s（%d 条 regate）→ "
                       "不据此声称 PASS 有效，改由判据① 判 FAIL 是否留痕"
                       % (last_v or "?", gen.isoformat(timespec="seconds") if gen else "缺",
                          len(reg_at))))
    elif anchor is None or gen is None:
        checks.append(("② 快照被通过时刻锚住", False,
                       "gate_%d.json 缺 generated_at（或时间解析失败）" % nn))
    else:
        lead = (anchor - gen).total_seconds()   # >=0 = 锚点不早于快照
        ok2 = lead >= -120
        checks.append(("② 快照被通过时刻锚住", ok2,
                       "快照 %s / 锚点 %s（gate_passed_at 与 %d 条 regate 取最晚）→ "
                       "锚点%s快照 %.0fs（容差 120s）"
                       % (gen.isoformat(timespec="seconds"),
                          anchor.isoformat(timespec="seconds"), len(reg_at),
                          "不早于" if lead >= 0 else "早于", abs(lead))))

    # 判据 3：有写入就必须有更晚的 regate
    if not pgw:
        checks.append(("③ 有写入必有更晚的 regate", True,
                       "post_gate_writes 为空 → 无写入可对账"))
    else:
        w_last = max((_dt(x.get("at")) for x in pgw if isinstance(x, dict)
                      and _dt(x.get("at"))), default=None)
        r_last = max((_dt(x.get("at")) for x in reg if isinstance(x, dict)
                      and _dt(x.get("at"))), default=None)
        ok3 = bool(w_last and r_last and r_last >= w_last)
        checks.append(("③ 有写入必有更晚的 regate", ok3,
                       "最后写入 %s / 最后 regate %s（写入 %d 条 / regate %d 条，"
                       "regate 来源 %s）"
                       % (w_last.isoformat(timespec="seconds") if w_last else "无",
                          r_last.isoformat(timespec="seconds") if r_last else "无",
                          len(pgw), len(reg), reg_src)))

    # 判据 4：收口工具轮次无关
    tool_p = Path(os.environ.get("NAJIA_POSTWRITE_TOOL") or TOOL)
    if not tool_p.is_file():
        checks.append(("④ 收口工具轮次无关", False, "缺 %s" % tool_p.name))
    else:
        src = io.open(tool_p, encoding="utf-8", errors="ignore").read()
        has_round = "--round" in src
        hard = _hardcoded_paths(src)
        ok4 = has_round and not hard
        checks.append(("④ 收口工具轮次无关", ok4,
                       "%s：--round 参数=%s；代码里写死的轮次路径=%s"
                       % (tool_p.name, has_round, hard or "无")))

    failed = [c for c in checks if not c[1]]
    fact = "；".join("%s → %s（%s）" % (c[0], "ok" if c[1] else "FAIL", c[2]) for c in checks)
    actual = ("round=%d ｜ gate_passed_at=%s ｜ pgw=%d 条 ｜ regate=%d 条 ｜ verdict=%s"
              % (nn, st.get("gate_passed_at"), len(pgw), len(reg), gate.get("verdict")))

    if failed:
        return emit("P24", RED, "G28 的账没人维护，「PASS 对应最新快照」是空话",
                    fact=fact,
                    expect="通过时刻在本轮窗口内、不早于快照；有写入必有更晚 regate；工具轮次无关",
                    actual=actual,
                    source="内部状态目录/loop_state.json + gate_%d.json + scripts/close_round_postwrite.py" % nn,
                    repro=REPRO,
                    impact="闸门在产物已被改动后仍报 PASS，内部编号 的原始事故（PASS 验的是"
                           "已不存在的快照）会原样复发，且从账面上看不出来")
    return emit("P24", GREEN, "G28 的账有轮次无关的工具维护，且通过时刻锚在本轮窗口",
                fact=fact,
                expect="①通过时刻在本轮窗口 ②不早于快照 ③写入必有更晚 regate ④工具轮次无关",
                actual=actual,
                source="内部状态目录/loop_state.json + gate_%d.json" % nn,
                repro=REPRO,
                impact="无：闸门后每次写入都有 regate 对账，跨轮混账会被判据 ① 直接点破")


if __name__ == "__main__":
    sys.exit(main())
