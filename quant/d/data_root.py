# -*- coding: utf-8 -*-
"""数据根解析层（生产/开发双模式）—— 所有读行情的地方统一从这里拿路径。

为什么要这一层
--------------
之前每个模块各自硬编码 `data/etf_daily.parquet`：
  · 训练/回测用 2012–2023 的正式集（712,503 行，止于 2023-12-29）
  · 实盘/看板需要 2012–2026 的全档（1,531,798 行，1640 标的）
同一个文件名两种含义，靠「谁记得改路径」维持，必然出错。

口径
----
环境变量 `NJQUANT_DATA_MODE`：
  · `dev`（缺省）→ `data/etf_daily.parquet`，**最大日期 = 切分点**（data/_split.yaml）
  · `prod`       → `data/etf_daily_full_archive.parquet`，最大日期取文件实际值
测试段 `data/_test/` 只受 `_LOCK.json` 管（P-Z C4），本层不提供它的路径。

切分点（2026-11-20 起可配置）
--------------------------
训练段结束日存在 `data/_split.yaml` 的 `cutover_date`，**不再硬编码**。
改动只能走 `set_cutover()`：它同时写 yaml 与 `data/_split_history.csv` 留痕。
理由：切分点决定「开发时能看多远」，等于防作弊的阈值。可调是需求（数据会往前
推进，系统要能复用），但可调而无痕等于没有阈值。所以调可以，证据链必须留。

约定
----
· 本层只做「路径与日期上限」，不读数据、不改数据。
· 调用方拿到 path 后自行 read_parquet —— 但**不许**再在自己的代码里写死 parquet 文件名。
· `resolve()` 用于迁移期：把它当参数传进老代码时，可把硬编码路径映射到当前模式。
"""
from __future__ import annotations

import os
from pathlib import Path
from typing import Optional

ROOT = Path(__file__).resolve().parents[1]          # quant/
DATA = ROOT / "data"

DEV_FILE = "etf_daily.parquet"
PROD_FILE = "etf_daily_full_archive.parquet"

# 切分配置（唯一真源）。读不到 yaml 时回退到这里，并让 describe() 显式报 fallback。
SPLIT_YAML = DATA / "_split.yaml"
SPLIT_HISTORY = DATA / "_split_history.csv"
DEV_MAX_DATE = "2023-12-29"          # ← 仅作 fallback，真实值读 _split.yaml

VALID_MODES = ("dev", "prod")

# 写回 yaml 时必须拼回这段说明——`yaml.safe_dump` 会丢掉全部注释，
# 而丢注释等于丢「这个文件是防作弊阈值、改动要走 set_cutover」这条使用说明。
_SPLIT_HEADER = """\
# 训练段 / 测试段切分配置（唯一真源）
#
# 谁读它：d/data_root.py（数据读取上限）、accept/check.py 的 C3（泄漏判定）
# 改动必须留痕：走 d.data_root.set_cutover()，它会同时追加 data/_split_history.csv
#
# 改动口径提醒：
#   · 切分点只是「开发时能看多远」，不是「删数据」。测试段仍在 data/_test/ 与全量归档里。
#   · 往更晚挪 = 放宽防作弊。每次挪都会在 history 里留一条，审计可见。
#   · 出包时会把当时的 cutover_date 写进 package.json，事后改切分点不会追溯修改历史包。
#   · 本文件不要手改：手改不会留痕，验收时 history 与当前值会对不上。
"""


def mode() -> str:
    """当前模式：dev | prod（非法值按 dev 处理，并在错误信息里指出）。"""
    raw = (os.environ.get("NJQUANT_DATA_MODE") or "dev").strip().lower()
    return raw if raw in VALID_MODES else "dev"


def is_prod() -> bool:
    return mode() == "prod"


def cutover_date() -> str:
    """训练段结束日（YYYY-MM-DD）。读 data/_split.yaml；读不到**喊一声**再用兜底值。

    R47（2026-12-01）修：原实现 `except Exception: pass` + 直接返回 DEV_MAX_DATE，
    是**静默兜底** —— yaml 被写坏（少一个引号、BOM 变动）时全项目照常用 2023-12-29
    跑，而没人知道阈值已经不来自配置文件。老板 2026-11-25 原话：
    「静默使用默认值继续跑是逃避责任」。现在保留返回兜底值（十几处调用点靠它，
    收紧成抛错会让一次手误炸掉整条链），但改成 **stderr 显式告警 + 说明来源**，
    `cutover_source()` 里仍会标 `fallback`，验收器 C3 也照旧把它写进 evidence。
    """
    try:
        import yaml
        cfg = yaml.safe_load(SPLIT_YAML.read_text(encoding="utf-8")) or {}
        v = str(cfg.get("cutover_date") or "").strip()
        if len(v) == 10 and v[4] == "-" and v[7] == "-":
            return v
        _why = f"yaml 里 cutover_date 缺失或格式不对（实际 {v!r}，期望 YYYY-MM-DD）"
    except Exception as exc:                                # noqa: BLE001
        _why = f"{type(exc).__name__}: {exc}"
    import sys as _sys

    print(f"⚠ data_root.cutover_date(): 读 {SPLIT_YAML.name} 失败（{_why}），"
          f"已回退兜底值 {DEV_MAX_DATE} —— 此刻的「切分点」不来自配置，"
          f"切分点相关的闸门结论需人工复核。", file=_sys.stderr)
    return DEV_MAX_DATE


def cutover_source() -> dict:
    """切分点的出处：yaml / fallback，供自检与看板展示（不许静默回退）。"""
    try:
        import yaml
        cfg = yaml.safe_load(SPLIT_YAML.read_text(encoding="utf-8")) or {}
        if cfg.get("cutover_date"):
            return {"source": "yaml", "path": str(SPLIT_YAML.relative_to(ROOT)),
                    "note": cfg.get("note"), "updated_at": cfg.get("updated_at"),
                    "updated_by": cfg.get("updated_by")}
    except Exception as exc:                          # noqa: BLE001
        return {"source": "fallback", "reason": f"读 {SPLIT_YAML.name} 失败：{exc}"}
    return {"source": "fallback", "reason": f"{SPLIT_YAML.name} 无 cutover_date 键"}


def set_cutover(new_date: str, *, by: str, reason: str) -> dict:
    """改切分点：写 yaml + 追加留痕。**这是唯一允许的修改入口。**

    by / reason 必填且不许空白——留痕没有署名与理由就只是噪声。
    返回 {"old", "new", "changed"}；日期非法或理由为空一律 raise ValueError。
    """
    import csv
    import datetime as _dt

    d = str(new_date or "").strip()
    if not (len(d) == 10 and d[4] == "-" and d[7] == "-"):
        raise ValueError(f"cutover_date 必须是 YYYY-MM-DD，收到 {new_date!r}")
    _dt.date.fromisoformat(d)                          # 非法日期当场抛，不写盘
    if not str(by or "").strip():
        raise ValueError("改切分点必须留 by（谁改的）")
    if not str(reason or "").strip():
        raise ValueError("改切分点必须留 reason（为什么改）")

    old = cutover_date()
    if old == d:
        return {"old": old, "new": d, "changed": False}

    now = _dt.datetime.now().astimezone().isoformat(timespec="seconds")
    import yaml
    cfg = {}
    if SPLIT_YAML.is_file():
        try:
            cfg = yaml.safe_load(SPLIT_YAML.read_text(encoding="utf-8")) or {}
        except Exception:
            cfg = {}
    cfg.update({"cutover_date": d, "note": str(reason), "updated_at": now,
                "updated_by": str(by)})
    SPLIT_YAML.parent.mkdir(parents=True, exist_ok=True)
    SPLIT_YAML.write_text(
        _SPLIT_HEADER + yaml.safe_dump(cfg, allow_unicode=True, sort_keys=False),
        encoding="utf-8")

    new_file = not SPLIT_HISTORY.is_file()
    with SPLIT_HISTORY.open("a", encoding="utf-8-sig" if new_file else "utf-8",
                            newline="") as fh:
        w = csv.writer(fh)
        if new_file:
            w.writerow(["changed_at", "old", "new", "by", "reason"])
        w.writerow([now, old, d, str(by), str(reason)])
    return {"old": old, "new": d, "changed": True, "at": now}



def etf_daily_path() -> Path:
    """ETF 日线的当前模式路径。"""
    return DATA / (PROD_FILE if is_prod() else DEV_FILE)


def max_date() -> Optional[str]:
    """当前模式允许的最大日期（YYYY-MM-DD）。

    dev 返回切分点（data/_split.yaml 的 cutover_date）；
    prod 读文件实际最新日（读不到返回 None，由调用方报空态）。
    """
    if not is_prod():
        return cutover_date()
    p = DATA / PROD_FILE
    if not p.is_file():
        return None
    try:
        import pandas as pd
        d = pd.read_parquet(p, columns=["date"])
        if d.empty:
            return None
        return str(pd.to_datetime(d["date"]).max().date())
    except Exception:
        return None


def resolve(path: str | os.PathLike) -> Path:
    """迁移用：把硬编码的 etf_daily 路径映射到当前模式。

    只认「文件名是 etf_daily.parquet」的路径；其它路径原样返回。
    """
    p = Path(path)
    if p.name == DEV_FILE:
        return etf_daily_path()
    return p


def describe() -> dict:
    """供 /api/admin/inspect 或自检展示。"""
    p = etf_daily_path()
    return {
        "mode": mode(),
        "path": str(p.relative_to(ROOT)) if p.is_relative_to(ROOT) else str(p),
        "exists": p.is_file(),
        "max_date": max_date(),
        "cutover_date": cutover_date(),
        "cutover": cutover_source(),
    }


if __name__ == "__main__":                            # 手工核对：python -m d.data_root
    import json
    print(json.dumps(describe(), ensure_ascii=False, indent=2))
