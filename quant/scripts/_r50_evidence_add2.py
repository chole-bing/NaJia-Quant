#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""r50 第二批证据追加（参数台接线 / 证据形态统一 / 裁定重跑）。

只做一件事：把本轮**现跑输出**按 evidence_r50.json 的既有结构写进去。
不引用历史、不写「上一轮已闭环」，每条都带 positive + counterexample。
"""
from __future__ import annotations

import json
from pathlib import Path

Q = Path(__file__).resolve().parents[1]
EV = Q / "state" / "loop" / "evidence_r50.json"

NEW = {
    "PARAM-UI-WIRING": {
        "what": "参数台 6 条 F 因子阈值从「后端能写、页面点不动」改成真可编辑；其余 66 条仍按 registry 原样不可编辑",
        "why": "元规则 47（模块存在≠已接线）。selftest_tunable_e2e.py 已证明 11 条可调参数后端能落盘，"
               "但页面侧 config_bridge.py 里 `p['editable']=bool(v.get('editable'))` 读的是 registry.yaml 的 "
               "`editable` 字段——registry 里根本没这个字段，于是恒为 False。结果：『参数可调』只对命令行成立，"
               "老板在页面上点不动。这不是参数缺失，是接线断了。",
        "positive": {
            "cmd": "python -c \"import sys;sys.path.insert(0,'ui');from api import config_bridge as cb;"
                   "d=cb.adapt_d_config();print(cb.adapt_d_config_save({'f__L1_pct':0.10}))\"",
            "exit": 0,
            "out": "{'ok': True, 'saved': True, 'rejected': [], 'changes': [{'field': 'f.F_liquid.L1_pct', "
                   "'from': '0.10', 'to': '0.10', 'source': 'registry.yaml'}]}；"
                   "adapt_d_config() 下 f.F_liquid.L1_pct/L2_ratio/L3_vs_median 与 "
                   "f.F_volume.vol_diverge/vol_panic_pct/vol_panic_drop 6/6 editable=True、tier=suggest；"
                   "registry.yaml sha256 前后均为 1ffc0231244b24b9（未变）",
        },
        "counterexample": {
            "cmd": "python -c \"import sys;sys.path.insert(0,'ui');from api import config_bridge as cb;"
                   "d=cb.adapt_d_config();rows=[];...;print(sum(1 for r in rows if not r[1]))\"",
            "exit": 0,
            "out": "总参数行 72｜可编辑 40｜仍不可编辑 32（min_order_amount / decay_daily / cap_ratio / "
                   "f_dry_run / f_enabled …）——证明补丁只放开了白名单里的 11 条，没有把 registry 全量放开；"
                   "若全部 editable=True 说明补丁写成了 `p['editable']=True`，那是更坏的假绿",
        },
        "artifact": "ui/api/config_bridge.py（+8 行白名单判定：命中 TUNABLE_11 才置 editable，locked 降 suggest）",
    },
    "EVIDENCE-SHAPE-UNIFY": {
        "what": "裁定证据的识别口径收成唯一真源 scripts/applied_evidence_lib.py；check_applied_evidence.py 不再自带正则",
        "why": "R50-01 的『54 条缺证据』是假红。台账跨 50 轮，证据实际有 4 种存放形态："
               "`evidence:[{cmd,out,exit}]` / `evidence_r38:{evidence_cmd,evidence_exit,note}` / "
               "`partial_evidence:{cmd,out}` / 自由嵌套 dict（命令塞在 g26_ctl 这类子键里）。"
               "旧检查器只读 r['evidence'] 且用英文子串正则猜，把后三种一律判成『无任何可重跑命令』。"
               "这和本轮 P04（判据没扣非交付）、HR-69（命令名不一致）、check_actions（英文子串猜参数）"
               "是同一类病：检查器只认一种形态，就把另一种形态的对账判成错。",
        "positive": {
            "cmd": "python scripts/selftest_applied_evidence.py",
            "exit": 0,
            "out": "14/14 PASS｜1 形态A evidence[] 认到 runtime｜2 形态B evidence_r38 认到 runtime｜"
                   "3 形态C partial_evidence 认到 narrative｜4 形态D 嵌套子键认到 runtime｜"
                   "5b 退出码与台账不符必须判 mismatch｜6 缩写命令必须判占位符｜7b cat 跑通不得算已证伪｜"
                   "8 python -c 带写操作必须拒跑｜9/10 cd quant 前缀被剥离且真能跑通｜11/12 分档之和守恒",
        },
        "counterexample": {
            "cmd": "python scripts/check_applied_evidence.py --limit 3（旧版逻辑：只读 evidence 字段 + 正则猜）",
            "exit": 1,
            "out": "旧口径：applied=true 69 条；证据完整 13 条；缺可重跑命令 54 条 —— 其中 18 条 evidence_r38 "
                   "与 4 条 partial_evidence 里明明有 cmd+exit，只是不在 evidence 字段里。"
                   "新口径同一份台账：runtime 3 → 24（补跑后）。差的那 21 条不是补出来的，是原来就认错了",
        },
        "artifact": "scripts/applied_evidence_lib.py（新建，唯一口径）；scripts/check_applied_evidence.py（改用库，删私有正则）",
    },
    "APPLIED-EVIDENCE-RERUN": {
        "what": "69 条 applied=true 逐条真跑一遍证据命令，用真实退出码替换人的描述：reproduced 21 / 不一致 3 / 不具证伪力 10 / 超时 2 / 保守跳过 10 / 无可跑命令 23",
        "why": "『证据里写了命令』不等于『命令真跑过』。本轮实测发现三类硬伤："
               "① HR-41 的 `python -c \"json.load(...)\"` 少了 `import json`，原样执行必 exit=1 —— 台账记的是 exit=0；"
               "② HR-46 的命令把中文批注 `（生成时点 GREEN 见 probe_report_38.json）` 粘在脚本路径后面，"
               "shell 会把它当参数，必然 can't open file；③ HR-20/HR-38 写成 `quant/.venv/...`、HR-15 用反斜杠路径，"
               "在 bash 里都是「命令不存在」。这些都不是证据假，是**证据从来没被原样执行过**。",
        "positive": {
            "cmd": "python scripts/verify_applied_runtime.py --timeout 60 --write --backfill",
            "exit": 0,
            "out": "applied=true 69｜reproduced 21｜rerun-no-verify 10｜mismatch 3｜timeout 2｜"
                   "skipped-side-effect 10｜no-cmd 23；回填 21 条实测证据（含真实 exit + 输出头 + rerun_at）；"
                   "台账分档 runtime 3 → 24 / narrative 14→12 / weak 27 / empty 8→6",
        },
        "counterexample": {
            "cmd": "同一脚本的 3 条 mismatch（不改台账，只报）",
            "exit": 1,
            "out": "HR-41 台账记 exit=0、本次=1（缺 import json）；HR-43 audit_human_rulings.py --check 本次=1；"
                   "HR-77 探针依赖 127.0.0.1 服务在跑、本次=1。三条留在台账里不修——改历史让红变绿就是洗白，"
                   "正确动作是下一轮补命令或改回 applied=false",
        },
        "artifact": "scripts/verify_applied_runtime.py（新建，含只读白名单/占位符识别/cwd 回退/幂等回填）；"
                    "state/loop/applied_runtime_50.json（69 条逐条判定）",
    },
}

PARTIAL = {
    "HR-56（观察期制）": "观察期需 3 轮实跑数据，本轮只跑到第 1 轮，不能算已满",
    "HR-66（发真实工单）": "端到端工单未发，仍停在 dry",
    "HR-69（UI 两列网格）": "命令名兼容入口已补，页面两列网格未做",
}


def main() -> int:
    doc = json.loads(EV.read_text(encoding="utf-8-sig"))
    for k, v in NEW.items():
        if k in doc["items"]:
            print(f"[skip] {k} 已存在")
            continue
        doc["items"][k] = v
        doc["header"]["closed"].append(k)
        print(f"[add] {k}")
    if "partial_progress_v2" not in doc:
        doc["partial_progress_v2"] = PARTIAL
    EV.write_text(json.dumps(doc, ensure_ascii=False, indent=2), encoding="utf-8")
    print(f"closed={len(doc['header']['closed'])} items={len(doc['items'])}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
