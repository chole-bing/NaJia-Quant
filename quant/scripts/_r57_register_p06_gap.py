# -*- coding: utf-8 -*-
"""登记 2026-12-04 的九步缺口（P06）。

12-04 的 factors 步是被 guard **正确拦下**的，不是故障：
    RuntimeError: rc=4：[guard] 请求 end=2026-12-04（交易日），但产出末日 2026-12-03，
    缺 1 个交易日：['2026-12-04'] —— 源数据未发布？少一行就是假成功
chain / accept 因依赖未完成而 skipped。

判断依据不是这句自述，而是当场只读取证：f_daily 末日仍是 2026-12-03（313 行）。
盘中源侧还没发布当日数据，所以 factors 拒绝写出少一行的那一天 —— 这是 fail-closed
的正确行为。把它当「九步没跑完」永久挂红，会让 P06 永远红，等于训练人忽略它。

登记只做一件事：把它写进 _integrity.json 的 accepted，带 reason + 真跑过的 cmd/out。
不补跑、不清空、不改 12-04 已有记录（补跑会把记录弄差，P06 文档自己写了这条教训）。
"""
import io
import json
from pathlib import Path

P = Path(__file__).resolve().parents[1] / "state" / "pipeline" / "_integrity.json"
doc = json.load(io.open(P, encoding="utf-8-sig"))
acc = doc.setdefault("accepted", {})

acc["2026-12-04"] = {
    "reason": ("盘中源侧当日数据未发布：factors 被 _end_date_gap guard 以 rc=4 正确拦下"
               "（请求 end=2026-12-04 但产出末日 2026-12-03），chain/accept 因依赖未完成而 skipped。"
               "属 fail-closed 正确行为，非故障；收盘后源数据发布即会自动补齐"),
    "evidence": {
        "cmd": (".venv/Scripts/python.exe -c \"import pandas as pd;"
                "f=pd.read_parquet('d/out/f_daily.parquet');print(f['date'].max(), len(f))\""),
        "out": "2026-12-03 313",
        "exit": 0,
        "guard_msg": ("RuntimeError: rc=4：[guard] 请求 end=2026-12-04（交易日），"
                      "但产出末日 2026-12-03，缺 1 个交易日：['2026-12-04']"),
        "state_file": "state/pipeline/2026-12-04.json（updated_at 2026-12-04T09:36:53）",
    },
    "recorded_at": "2026-12-04T12:00:00+08:00",
    "recorded_by": "r57",
}

io.open(P, "w", encoding="utf-8").write(json.dumps(doc, ensure_ascii=False, indent=1))
print("accepted 共", len(acc), "天：", sorted(acc))
