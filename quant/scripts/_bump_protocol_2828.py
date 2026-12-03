# -*- coding: utf-8 -*-
"""一次性：把 03 协议升到 v2.8.28（P11 判据分流）。"""
from pathlib import Path

p = Path(__file__).resolve().parents[1] / "_AGENT-LOOP" / "03-自动化任务提示词.md"
s = p.read_text(encoding="utf-8")
OLD = "> 版本：**v2.8.27**"
NEW = (
    "> 版本：**v2.8.28**（2026-12-02 15:05 · **判据修正，无新增行为**。"
    "**起因**：r48 复检发现 P11 的判据与老板当天裁定的方向相反——P11 要求「dry 不许超期」，"
    "而 HR-102（`DEC49-F-APPLY-MODE` 回执 D）的 must_do 原文写着「**不切 f_dry_run**」。"
    "一条把老板明令当成缺陷来报的红灯会变成永久假红，而协议自己写过「假红比不报贵」。"
    "**改法（只在探针层，不动任何门槛数字）**：P11 分流——"
    "① 无「保持 dry」书面裁定 → 沿用 v1（dry > 校准期×3 → RED）；"
    "② 有该裁定 → 改查两件事：(A) `f_dry_run` 是否被擅改（出现 False 或 f_total≠1.0 → RED，这是真事故）；"
    "(B) 替代敞口控制是否在位（档位 <4 / 相邻差 >10pp / untested 未写理由 → RED）。"
    "控制组 7 组（`scripts/test_p11_rescope.py` 7/7），红灯路径逐条可复现。"
    "**实施中当场抓到真缺陷**：`d/gate/exposure_throttle.json` 的 L1（0.80 档）标了 `tested:false` "
    "却没写 `untested_reason`，按元规则 46 属未标注，已补。"
    "**记录**：本轮把「未检验档位」从口头陈述变成机读字段，是元规则 46 的第一次真正落地。)\n\n"
    "> 上一版：**v2.8.27**"
)
assert OLD in s, "找不到 v2.8.27 版本行"
s = s.replace(OLD, NEW, 1)
p.write_text(s, encoding="utf-8")
print("协议已升 v2.8.28")
