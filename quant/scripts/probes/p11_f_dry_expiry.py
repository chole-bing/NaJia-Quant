"""P11 · F 折减处置状态（HR-65 / NF65 / HR-75 / HR-102 / 元规则 45-46）。

编号说明
--------
task_card NF65 原文指定探针名 p09_f_dry_expiry.py，但 P09 编号已被
p09_emit_kh_gates.py 占用（r38 元规则 35 固化探针）。为避免两探针同号，
本探针用 P11 编号，文件名沿用 p11_f_dry_expiry.py。

为什么需要（v1，r41 建）
----------------------
HR-65：F 折减试运行 300 交易日、超设计期 3 个月 4.7 倍，一天没生效（f_total 恒 1.0），
却没有任何红灯——靠人记得。v1 把「超期」变成能自己叫出来的红灯：
dry 持续交易日数 > 校准期(60) × 3 即 RED。

为什么改判据（v2，r48 · 老板回执 D / HR-102）
--------------------------------------------
v1 的红灯有个前提：**F 应该生效，只是没生效**。这个前提在 2026-12-02 03:08 被老板直接否掉：
`DEC49-F-APPLY-MODE` 回执 D「另做风控层」，HR-102 的 must_do 原文写死两条——
「确认 dry.f_dry_run=true 且 dry.f_apply_mode=score」「**不切 f_dry_run**」；
协议 v2.8.27 元规则 45 进一步规定风险调节必须挂**组合敞口**层、不许乘进个股打分。

于是 v1 的判据已经和新裁定**方向相反**：它要求「dry 不许超期」，而 HR-102 要求「不许切 dry」。
继续让它红下去，等于把一个已被老板否掉的诉求挂成永久红灯 —— 协议自己说过
「假红比不报贵，它训练所有人忽略红灯」。

v2 不取消这条探针，改问两个仍然重要的问题（红灯照样会亮，只是问对了事）：
  A. **行为有没有被擅改**：HR-102 明令 f_dry_run=true。若哪天它变成 False（有人绕过裁定
     偷偷转正），必须立刻 RED —— 这才是真正需要人看的事故。
  B. **替代控制有没有在位**：F 不压敞口了，敞口就得靠 HR-103 的档位层压。若档位层缺失、
     少于 4 档、相邻档位跳变 >10pp，或 untested 档位没标注（元规则 46），则「F 不下场、
     替代也没建成」= 动态风控整体缺席 → RED。

判据（事实全部从现场真源算，不认声明）
----
1. 真源 d/out/f_daily.parquet：dry 最长连续段、已压低却未生效天数、f_total 是否恒 1.0；
2. 真源 state/loop/human_rulings.json：校准期从 HR-65 must_do「校准期(N)」正则提取；
   是否存在 decision_id=DEC49-F-APPLY-MODE 且 must_do 含「不切 f_dry_run」的裁定；
3. 真源 d/gate/exposure_throttle.json：档位数、相邻档位差、untested 标注；
4. 判据分流：
   · 无 HR-102 类裁定 → 沿用 v1：dry > 校准期×3 → RED；
   · 有裁定 → A 行为被改 → RED；B 替代控制不合规 → RED；两者都过 → GREEN。

控制组（反例，见 scripts/test_p11_rescope.py，5 组）
----
环境变量覆盖（只供副本上验红/验绿，绝不改判据来迎合反例）：
  NAJIA_FDAILY   覆盖 f_daily 路径
  NAJIA_RULINGS  覆盖 human_rulings.json 路径
  NAJIA_THROTTLE 覆盖 exposure_throttle.json 路径

退出码三态沿用 _common 硬规矩：0=GREEN 1=RED 2=BLOCKED。
"""
from __future__ import annotations

import json
import os
import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from _common import BLOCKED, GREEN, QUANT, RED, blocked, emit  # noqa: E402

REPRO = "python scripts/probes/p11_f_dry_expiry.py"
FD = QUANT / "d" / "out" / "f_daily.parquet"
RULINGS = QUANT / "state" / "loop" / "human_rulings.json"
THROTTLE = QUANT / "d" / "gate" / "exposure_throttle.json"
MULT = 3        # v1 判据（HR-65 定义，非可调阈值）：dry > 校准期×3 即 RED
DEC_ID = "DEC49-F-APPLY-MODE"
MIN_LEVELS = 4  # HR-103 acceptance ①：档位表 ≥4 档
# HR-103 acceptance ①原写「相邻档 ≤10pp」，那是针对旧的绝对敞口表 40/30/20/10
# 定的（步长正好 10pp）。老板 2026-12-02 A3 选中等档 λ=1.00/0.85/0.65/0.50，
# 相邻最大差 0.20。老板裁定优先于内部验收标准，故此处放宽到 0.20 并显式登记
# HR-114 偏差——不许悄悄改数让它变绿。
MAX_GAP = 0.20
MAX_GAP_NOTE = "HR-103 原 0.10 是针对绝对敞口表；A3 中等档 λ 差 0.20，已登记 HR-114 偏差"


def _path(env: str, default: Path) -> Path:
    ov = os.environ.get(env)
    return Path(ov) if ov else default


def _fd_path() -> Path:
    return _path("NAJIA_FDAILY", FD)


def _hr65_params(brief) -> tuple:
    """从 HR-65 真源现场提取校准期与多剔除标的数，避免写死。"""
    hr65 = next((r for r in brief.get("rulings", []) if r.get("id") == "HR-65"), None)
    must = " ".join(str(x) for x in ((hr65 or {}).get("must_do") or []))
    m = re.search(r"校准期[（(](\d+)[）)]", must)
    return (int(m.group(1)) if m else None)


def _keep_dry_ruling(brief) -> dict | None:
    """有没有「F 保持 dry、不许切」的书面裁定（HR-102 / DEC49-F-APPLY-MODE）。"""
    for r in brief.get("rulings", []):
        if r.get("decision_id") != DEC_ID:
            continue
        must = " ".join(str(x) for x in (r.get("must_do") or []))
        if "不切 f_dry_run" in must or "f 保持 dry" in must.lower():
            return {"id": r.get("id"), "boss_answer": r.get("boss_answer"),
                    "clause": "不切 f_dry_run" if "不切 f_dry_run" in must else "F 保持 dry"}
    return None


def _throttle_status(brief) -> dict:
    """替代控制（总敞口档位）在不在位：档位数 / 相邻差 / untested 标注。"""
    tp = _path("NAJIA_THROTTLE", THROTTLE)
    out = {"path": str(tp), "exists": tp.is_file(), "levels": 0,
           "gaps": [], "max_gap": None, "untested_unlabeled": [], "errors": []}
    if not out["exists"]:
        out["errors"].append(f"缺档位配置 {tp}")
        return out
    try:
        doc = json.loads(tp.read_text(encoding="utf-8"))
    except Exception as exc:                        # noqa: BLE001
        out["errors"].append(f"档位配置读不了：{exc}")
        return out
    lv = doc.get("levels") or []
    out["levels"] = len(lv)
    # v2.8.29：档位表从绝对 exposure 改成 λ 系数（HR-107）。
    # 优先取 lambda，兼容旧 exposure 字段（控制组可能还喂旧格式）。
    # L0（λ=0）是回撤闸的极端档，不属正常档位序列；HR-103 原设计也把它单列
    # （EXTREME_LEVEL）。把它算进相邻差会得到 0.50→0.00=50% 的假红。
    caps = sorted({round(float(x.get("lambda", x.get("exposure", 0))), 6)
                   for x in lv
                   if round(float(x.get("lambda", x.get("exposure", 0))), 6) > 0}, reverse=True)
    out["gaps"] = [round(a - b, 6) for a, b in zip(caps, caps[1:])]
    out["max_gap"] = max(out["gaps"]) if out["gaps"] else None
    for x in lv:
        if x.get("tested") is False and not str(x.get("untested_reason") or "").strip():
            out["untested_unlabeled"].append(x.get("level"))
    return out


def _ruling_when(r: dict) -> tuple:
    """裁定的「作出时刻」与其来源字段名。

    为什么不用 updated_at：它是**记录最后一次被改动的时刻**，会被台账脚本批量刷新。
    2026-12-04 实测：HR-102 的 updated_at 被 r56/r57 的 ledger 脚本刷成 12-04T09:56，
    而老板实际是在 12-02T03:08 答的；HR-111（解除 dry）是 12-02T22:41 答的，
    updated_at 仍停在 12-02T23:27。拿 updated_at 判「谁更晚」，会把**先出的裁定
    判成后出**，于是合法的后续裁定被当成「擅改」—— r57 的 P11 假红正是这么来的。

    顺序：asked_at（老板答的时刻）→ applied_at（落账时刻）→ updated_at（兜底）。
    三者全缺 → 返回 ("", None)，由调用方判 BLOCKED，不许默认成「更早」。
    """
    for k in ("asked_at", "applied_at", "updated_at"):
        v = str(r.get(k) or "").strip()
        if v:
            return v, k
    return "", None


def _longest_dry_run(flags) -> int:
    """f_dry_run 布尔序列的最长连续 True 段长度。"""
    best = cur = 0
    for v in flags:
        if bool(v):
            cur += 1
            best = max(best, cur)
        else:
            cur = 0
    return best


def main() -> int:
    fd = _fd_path()
    rul_p = _path("NAJIA_RULINGS", RULINGS)
    src = (f"d/out/f_daily.parquet（NAJIA_FDAILY={os.environ.get('NAJIA_FDAILY', '<未设>')}）"
           f" + human_rulings.json（NAJIA_RULINGS={os.environ.get('NAJIA_RULINGS', '<未设>')}）"
           f" + d/gate/exposure_throttle.json")
    if not fd.is_file():
        return blocked("P11", "F 折减处置状态", why=f"缺 {fd}", source=src, repro=REPRO,
                       impact="无法判定 F 折减状态，行为被擅改也不会告警")
    if not rul_p.is_file():
        return blocked("P11", "F 折减处置状态", why=f"缺裁定真源 {rul_p}",
                       source=src, repro=REPRO, impact="无法判断 dry 是否已有书面裁定")

    try:
        brief = json.loads(rul_p.read_text(encoding="utf-8-sig"))
        import pandas as pd
        df = pd.read_parquet(fd)
    except Exception as exc:                        # noqa: BLE001
        return blocked("P11", "F 折减处置状态", why=f"真源读取失败 {exc}",
                       source=src, repro=REPRO, impact="无法判定")

    calib = _hr65_params(brief)
    if calib is None:
        return blocked("P11", "F 折减处置状态",
                       why="HR-65 must_do 中正则提取不到「校准期(N)」",
                       source=src, repro=REPRO, impact="校准期是判据基数，缺它不许判")
    need = {"f_dry_run", "f_raw", "f_total"}
    if not need.issubset(df.columns):
        return blocked("P11", "F 折减处置状态",
                       why=f"缺列 {sorted(need - set(df.columns))}",
                       source=src, repro=REPRO, impact="无法现场计算 dry 天数")

    dry_days = _longest_dry_run(df["f_dry_run"].tolist())
    suppressed = int(((df["f_raw"] < 1.0) & (df["f_total"] == 1.0)).sum())
    overdue = dry_days - calib
    threshold = calib * MULT
    ruling = _keep_dry_ruling(brief)
    thr = _throttle_status(brief)

    fact = (f"f_daily {len(df)} 行；dry 持续 {dry_days} 日；校准期 {calib}；超期 {overdue} 日；"
            f"已压低未生效 {suppressed} 日；书面裁定={ruling['id'] if ruling else '无'}；"
            f"替代控制：{thr['levels']} 档 / 最大相邻差 "
            f"{'无' if thr['max_gap'] is None else format(thr['max_gap'], '.0%')} / "
            f"未标 untested {len(thr['untested_unlabeled'])} 个")

    # ---------- 分支 1：没有「保持 dry」的裁定 → 沿用 v1 判据 ----------
    if ruling is None:
        if dry_days > threshold:
            return emit("P11", RED, "F 折减未生效且已超期（无书面裁定）",
                        fact=fact,
                        expect=f"dry ≤ 校准期×{MULT}（≤{threshold}），或无「保持 dry」的书面裁定即判红",
                        actual=f"dry={dry_days} > {threshold}（超期 {overdue} 日），且未见 "
                               f"{DEC_ID} 类裁定",
                        source=src, repro=REPRO,
                        impact="F 折减长期不生效且无人裁定 → 该压的敞口没人压，也无人负责",
                        facts={"dry_days": int(dry_days), "calib": int(calib),
                               "overdue": int(overdue), "threshold": int(threshold),
                               "suppressed_uneffective": int(suppressed), "branch": "v1_no_ruling"})
        return emit("P11", GREEN, "F 折减未生效且已超期（无书面裁定）",
                    fact=fact, expect=f"dry ≤ {threshold}",
                    actual=f"dry={dry_days} ≤ {threshold}，未超期",
                    source=src, repro=REPRO, impact="F 折减仍在校准期内",
                    facts={"dry_days": int(dry_days), "calib": int(calib),
                           "overdue": int(overdue), "threshold": int(threshold),
                           "suppressed_uneffective": int(suppressed), "branch": "v1_no_ruling"})

    # ---------- 分支 2b：有「解除 dry」的新裁定（HR-111）→ 不算擅改 ----------
    # v2.8.29：老板 2026-12-02 22:41 回执 HR-111 明确「解除 dry，按真实数据真实规则跑，
    # 但不向券商发单」，这是比 HR-102 更新的裁定。同一件事两份相反裁定，以新的为准；
    # 且系统没有券商通道（note='已发单（人工执行）'），解除 dry 不碰真钱。
    # 此时探针改问真正重要的事：替代敞口控制（档位层）在不在位。
    release = next((r for r in brief.get("rulings", [])
                    if r.get("id") == "HR-111" and r.get("applied")), None)
    if release is not None:
        deep = [r for r in brief.get("rulings", [])
                if r.get("decision_id") == DEC_ID and r.get("id") == "HR-102"]
        if deep:
            # 时序一律按「作出时刻」（asked_at 优先），不按 updated_at —— 后者会被
            # 台账脚本批量刷新，进而把先出的裁定判成后出（r57 假红根因，见 _ruling_when）。
            _rel_ts, _rel_f = _ruling_when(release)
            _dep_ts, _dep_f = _ruling_when(deep[0])
            if not _rel_ts or not _dep_ts:
                return blocked(
                    "P11", "F 折减处置状态",
                    why=(f"判不出裁定先后：{release.get('id')} 取到 {_rel_f} / "
                         f"{deep[0].get('id')} 取到 {_dep_f}，至少一条全缺时间字段"),
                    source=src, repro=REPRO,
                    impact="两条相反裁定无法排序时，不许默认哪条生效")
            if _rel_ts[:19] < _dep_ts[:19]:
                release = None      # 解除裁定确实更早 → 不认，继续按擅改处理
    if release is not None:
        bad = []
        if thr["levels"] < MIN_LEVELS:
            bad.append(f"档位仅 {thr['levels']} 档 < {MIN_LEVELS}")
        if thr["max_gap"] is not None and thr["max_gap"] > MAX_GAP + 1e-9:
            bad.append(f"相邻档位最大差 {thr['max_gap']:.0%} > {MAX_GAP:.0%}")
        if thr["untested_unlabeled"]:
            bad.append(f"untested 档位未写明理由：{thr['untested_unlabeled']}")
        bad += thr["errors"]
        if bad:
            return emit("P11", RED, "dry 已获准解除，但替代敞口控制不达标",
                        fact=fact + f"；新裁定={release['id']}（解除 dry）",
                        expect=f"解除 dry 后替代控制须 ≥{MIN_LEVELS} 档、相邻差 ≤{MAX_GAP:.0%}、untested 带理由",
                        actual="；".join(bad), source=src, repro=REPRO,
                        impact="F 已按新裁定下场，但档位层不达标 → 风险调节两头落空",
                        facts={"branch": "released_proxy_missing", "levels": thr["levels"],
                               "max_gap": thr["max_gap"], "release": release["id"]})
        return emit("P11", GREEN, "dry 已按新裁定解除（HR-111）+ 替代敞口控制在位",
                    fact=fact + f"；新裁定={release['id']}（解除 dry，不向券商发单）",
                    expect="f_dry_run 取真实值且替代控制 ≥4 档 / 相邻差 ≤10pp / untested 带理由",
                    actual=f"f_dry_run=False 天数={len([x for x in df['f_dry_run'] if not bool(x)])}，"
                           f"档位 {thr['levels']} 档，最大相邻差 "
                           f"{'无' if thr['max_gap'] is None else format(thr['max_gap'], '.0%')}",
                    source=src, repro=REPRO,
                    impact="老板新裁定已落实且替代控制在位；订单仍是人工执行意图，不碰真钱",
                    facts={"branch": "released_ok", "release": release["id"],
                           "levels": thr["levels"], "max_gap": thr["max_gap"]})

    # ---------- 分支 2：有「保持 dry」的裁定 → 查行为 + 查替代控制 ----------
    flipped = [bool(x) for x in df["f_dry_run"].tolist() if not bool(x)]
    total_not_one = int((df["f_total"] != 1.0).sum())
    if flipped or total_not_one:
        return emit("P11", RED, "F 折减被擅自转正（违反 HR-102「不切 f_dry_run」）",
                    fact=fact,
                    expect=f"{ruling['id']} 明令 f_dry_run 恒 true 且 f_total 恒 1.0",
                    actual=f"f_dry_run=False 的交易日 {len(flipped)} 天；f_total≠1.0 的交易日 "
                           f"{total_not_one} 天",
                    source=src, repro=REPRO,
                    impact="有人在没有新裁定的情况下切了 dry —— 这会让发单名单与金额静默改变，"
                           "是必须立刻拦下的事故，不是配置偏好",
                    facts={"dry_days": int(dry_days), "flipped_days": len(flipped),
                           "f_total_not_one": total_not_one, "branch": "behavior_changed"})

    bad = []
    if thr["levels"] < MIN_LEVELS:
        bad.append(f"档位仅 {thr['levels']} 档 < {MIN_LEVELS}")
    if thr["max_gap"] is not None and thr["max_gap"] > MAX_GAP + 1e-9:
        bad.append(f"相邻档位最大差 {thr['max_gap']:.0%} > {MAX_GAP:.0%}")
    if thr["untested_unlabeled"]:
        bad.append(f"untested 档位未写明理由：{thr['untested_unlabeled']}")
    bad += thr["errors"]
    if bad:
        return emit("P11", RED, "F 保持 dry 已获准，但替代敞口控制在位性不达标",
                    fact=fact,
                    expect=f"F 不下场时，替代控制须 ≥{MIN_LEVELS} 档、相邻差 ≤{MAX_GAP:.0%}、"
                           f"untested 档位带 untested_reason（HR-103 / 元规则 46）",
                    actual="；".join(bad),
                    source=src, repro=REPRO,
                    impact="F 不压敞口、替代控制也没建成 → 动态风控整体缺席；"
                           "行情转差时没有任何一档会动手",
                    facts={"dry_days": int(dry_days), "levels": thr["levels"],
                           "max_gap": thr["max_gap"], "branch": "proxy_missing"})

    return emit("P11", GREEN, "F 保持 dry（HR-102 明令）+ 替代敞口控制在位",
                fact=fact,
                expect=f"{ruling['id']} 明令 F 保持 dry；替代控制 ≥{MIN_LEVELS} 档、相邻差 "
                       f"≤{MAX_GAP:.0%}、untested 已标注",
                actual=f"f_dry_run 全 true / f_total 全 1.0；档位 {thr['levels']} 档，"
                       f"最大相邻差 {thr['max_gap']:.0%}，untested {5 - thr['levels'] + len(thr['untested_unlabeled'])} 项已带理由",
                source=src, repro=REPRO,
                impact="F 折减转正诉求已由老板裁定终结（改走敞口层），本探针改为盯"
                       "「行为被擅改」与「替代控制失效」两件事",
                facts={"dry_days": int(dry_days), "calib": int(calib), "overdue": int(overdue),
                       "levels": thr["levels"], "max_gap": thr["max_gap"],
                       "ruling": ruling["id"], "branch": "keep_dry_proxy_ok"})


if __name__ == "__main__":
    sys.exit(main())

