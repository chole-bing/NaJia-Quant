"""P18 · 未校验产物不许占正式预览位（内部编号 现场发现的 bug，当场固化）。

为什么有这条
------------
内部编号 给「自由文本 → 策略骨架」接线时，materialize 把 config.json 写进了
`c/work/<draft_id>/`。而 C 屏「③ 预览」的默认取数是
`c/work/*/config.json` 里 **mtime 最新**的那一份（adapt_c.adapt_c_preview 第 342 行）。
后果：一条老板随口描述、**没经过任何校验**的草稿，会把用户当下正在问答的预览顶掉，
页面上还会显示「渲染代码未返回」——看起来像预览坏了，其实是插错了位置。

这不是「不好看」，是**未校验内容冒充已校验内容**进了默认视图。
已改：materialize 落 `c/drafts/<id>/config.json`。本探针负责不让它复发。

判据（事实 vs 声明）
--------------------
事实：扫 `c/work/*/config.json` 的 `unverified` / `source` 字段。
声明：`c/work` 是「已进 C 屏正式流程的配置」目录，天然该是已校验产物。
两者对撞：出现 `unverified=true` 或 `source=自由文本` → RED。

为什么不是「文件存在就绿」：目录空也是合法的（还没生成过配置），
所以空目录给 GREEN 并写明「0 份」，不拿「没东西」当通过证据。
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from _common import BLOCKED, GREEN, QUANT, RED, blocked, emit  # noqa: E402

REPRO = "python scripts/probes/p18_draft_isolation.py"
C_WORK = QUANT / "c" / "work"
C_DRAFTS = QUANT / "c" / "drafts"


def _read(p: Path) -> dict:
    try:
        return json.loads(p.read_text(encoding="utf-8-sig"))
    except Exception:                                        # noqa: BLE001
        return {}


def main() -> int:
    if not C_WORK.is_dir():
        return blocked("P18", "未校验产物不许占正式预览位",
                       why="c/work/ 目录不存在", source=str(C_WORK), repro=REPRO,
                       impact="无法判定 C 屏预览的默认取数是否被未校验产物污染")

    cfgs = sorted(C_WORK.glob("*/config.json"))
    bad: list[str] = []
    newest = None
    for p in cfgs:
        cfg = _read(p)
        if cfg.get("unverified") is True or str(cfg.get("source") or "") == "自由文本":
            bad.append(str(p.relative_to(QUANT)).replace("\\", "/"))
        if newest is None or p.stat().st_mtime > newest.stat().st_mtime:
            newest = p

    draft_cfgs = sorted(C_DRAFTS.glob("*/config.json")) if C_DRAFTS.is_dir() else []
    newest_s = (str(newest.relative_to(QUANT)).replace("\\", "/")
                if newest is not None else "（无）")
    fact = ("c/work 下 {0} 份 config.json，其中未校验 {1} 份；"
            "预览默认取 mtime 最新一份 = {2}；c/drafts 下自由文本产物 {3} 份").format(
        len(cfgs), len(bad), newest_s, len(draft_cfgs))

    if bad:
        return emit("P18", RED, "未校验产物出现在 c/work（会顶掉 C 屏正式预览）",
                    fact=fact,
                    expect="c/work/*/config.json 中 unverified 不为 true 且 source≠自由文本",
                    actual="违规 {0} 份：{1}".format(len(bad), "、".join(bad[:5])),
                    source="c/work/*/config.json（预览默认取 mtime 最新）",
                    repro=REPRO,
                    impact="老板随口描述的草稿会冒充已审核配置出现在预览里，且渲染代码为空，"
                           "看起来像功能坏了",
                    facts={"configs": len(cfgs), "violations": len(bad),
                           "draft_configs": len(draft_cfgs)})

    return emit("P18", GREEN, "未校验产物与正式预览已隔离",
                fact=fact,
                expect="c/work 下无 unverified/自由文本来源的 config.json",
                actual="0 份违规；自由文本产物落在 c/drafts/",
                source="c/work/*/config.json + c/drafts/*/config.json",
                repro=REPRO,
                impact="这条红了 = 未校验内容进了默认视图",
                facts={"configs": len(cfgs), "violations": 0,
                       "draft_configs": len(draft_cfgs)})


if __name__ == "__main__":
    raise SystemExit(main())
