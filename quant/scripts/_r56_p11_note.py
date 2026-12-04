# -*- coding: utf-8 -*-
"""第 56 轮：把 P11 的真因（配置与数据冲突 301 天）写进 issue，替换掉原来的两假设说法。"""
import io
import json
import shutil
from datetime import datetime
from pathlib import Path

SD = Path("state/loop")
TS = datetime.now().strftime("%Y%m%dT%H%M%S")
now = datetime.now().astimezone().isoformat(timespec="seconds")
p = SD / "issues_56.json"
shutil.copy2(p, f"E:/_NAJIA_ARCHIVE/issues_56_bak_p11_{TS}.json")
doc = json.load(io.open(p, encoding="utf-8-sig"))

claim = ("P11 本轮转 RED，真因已定：`d/out/f_daily.parquet` 里 `f_dry_run=True` 只有最前 12 个交易日"
         "（2025-08-19 → 2025-09-03，`f_total` 全 1.0，即最初的校准期），从 2025-09-04 起全部 301 个交易日 "
         "`f_dry_run=False`、其中 94 天 `f_total≠1.0`（最低 0.85）。而 `load_config()` 的 `dry.f_dry_run=true`"
         "（HR-102 亲口要求恒 true）。**配置说 dry、数据说 live，两边已经打架 301 天** —— 不是探针误报，"
         "是「开关状态」与「实际有没有压低」长期不一致")
ev = ("p11_f_dry_expiry.py：verdict=RED / branch=behavior_changed / dry_days=12 / flipped_days=301 / "
      "f_total_not_one=94；另用 pandas 实测：dry 首日 2025-08-19、末日 2025-09-03（12 天全 f_total=1.0），"
      "live 301 天 f_total∈[0.85,1.0]、f_total≠1.0 的 94 天分布在 2025-09-04 → 2026-12-03")
crit = ("先回答一个事实题：`f_dry_run` 这一列到底是「当日是否处于 dry 期」还是「当日 F 是否被压下」？"
        "两者语义不同，判据也不同。定清楚后二选一："
        "(a) 若列语义=是否 dry 期 → 数据是对的（dry 只在校准期），P11 拿 `f_total=1.0` 当全域要求属越界，改判据；"
        "(b) 若列语义=是否压低 → 301 天在无裁定下压低，属事故，必须查配置何时被改并回滚。"
        "不许继续红着不管：`MC-P11-OBS` 挂 14 轮就是这么挂出来的")
doc_note = ("本轮查清了分布但没定语义 —— 定语义要读 compute.py 的写入逻辑与 exposure_throttle 的口径，"
            "且改哪边都会动到发单金额，留给下一轮带裁定做。本轮未改探针判据、未改 f_daily、未改配置。")

for it in doc["issues"]:
    if it["id"] == "R56-P11-F-DRY-HIST":
        it["claim"] = claim
        it["evidence"] = ev
        it["criterion"] = crit
        it["note"] = doc_note
        it["updated_at"] = now
        print("[OK] 更新 R56-P11-F-DRY-HIST")

doc["updated_at"] = now
json.dump(doc, io.open(p, "w", encoding="utf-8"), ensure_ascii=False, indent=1)
print("已写回 issues_56.json")
