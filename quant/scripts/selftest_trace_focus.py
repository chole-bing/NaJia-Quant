# -*- coding: utf-8 -*-
"""selftest_trace_focus.py · 运行追踪「参数反查」的控制组

为什么要有这个文件
------------------
r49 实测：`focused` 字段原来只有一个 `yaml_default`，取自**当前** accept/params.yaml；
而运行记录里的 `default` 是**运行时**的值。两处数值不同却共用「与默认值一致」这句判词 ——
PT-R45-002-bad-default 上实测「yaml 默认值 100000 · 与默认值一致」，而那次运行实际用的是 5000。
读者看到的结论与事实相反，正好砸在这页存在的理由上。

控制组（红绿都必须出现）：
  C1 运行后被改过的参数（5000 vs 100000）→ yaml_changed_since_run 必须 true、note 非空、
     且 differs_from_default 仍按**运行时**默认值判（false 才是对的，因为当时就是 5000）
  C2 正常 run（未改过）→ yaml_changed_since_run 必须 false、note 为 None
  C3 不存在的参数 → recorded 必须 false、消息含「未记录」，不许凭空造 effective_params

用法：
  .venv/Scripts/python.exe scripts/selftest_trace_focus.py      # exit 0 = 三组全对
"""
from __future__ import annotations

import sys
from pathlib import Path

QUANT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(QUANT / "ui"))

from api import trace_api  # noqa: E402

CASES = [
    # (名称, run_id, 参数查询, 期望字段 dict)
    ("C1 运行后被改过的参数", "PT-R45-002-bad-default-total-asset", "total_asset",
     {"recorded": True, "yaml_changed_since_run": True, "differs_from_default": False,
      "run_time_default": 5000}),
    ("C2 未改过的正常 run", "PT-R34-001-normal", "total_asset",
     {"recorded": True, "yaml_changed_since_run": False}),
    ("C3 不存在的参数", "PT-R45-002-bad-default-total-asset", "no.such.param",
     {"recorded": False}),
]


def main() -> int:
    bad = 0
    for name, run_id, q, want in CASES:
        doc = trace_api.get_trace({"run_id": run_id, "p": q})
        f = doc.get("focused")
        if f is None:
            print("[FAIL] %s —— focused 字段缺失（前端拿到 undefined 会永远 hidden）" % name)
            bad += 1
            continue
        diffs = []
        for k, v in want.items():
            got = f.get(k)
            if got != v:
                diffs.append("%s=%r（期望 %r）" % (k, got, v))
        if name.startswith("C1") and not f.get("note"):
            diffs.append("note 为空（改过参数却不说明，读者仍会误读）")
        if name.startswith("C3"):
            if "未记录" not in str(f.get("message", "")):
                diffs.append("message 未显式写「未记录」")
            if f.get("entries"):
                diffs.append("不存在的参数却返回了 entries（凭空造数据）")
        ok = not diffs
        print("[%s] %s\n      %s" % ("OK  " if ok else "FAIL", name,
                                     "；".join(diffs) if diffs else
                                     "run_time_default=%r yaml_now=%r changed=%s"
                                     % (f.get("run_time_default"), f.get("yaml_default_now"),
                                        f.get("yaml_changed_since_run"))))
        if not ok:
            bad += 1

    print("-" * 66)
    print("控制组 %d 个，失败 %d 个" % (len(CASES), bad))
    return 0 if bad == 0 else 1


if __name__ == "__main__":
    sys.exit(main())
