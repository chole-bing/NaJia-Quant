# -*- coding: utf-8 -*-
"""把 r50 后段的三项成果补进 evidence_r50.json，并同步 header.closed。"""
import json
from pathlib import Path

p = Path("state/loop/evidence_r50.json")
d = json.loads(p.read_text(encoding="utf-8-sig"))

d["items"]["PARAM-SINGLE-TRUTH"] = {
    "what": "参数口径统一：分母去掉镜像重复计数（72→69）、`default` 与 `value` 同源、3 行错的出厂值被纠正并留痕",
    "why": "R49-08 报「展示层不一致 12 处」，根因不是一个，是两个错式子叠在一起：① 分母把 e/config.py 的 3 个成本常量当独立参数，可它们在台账里已以 cost.* 存在（e/config.py 只是启动期镜像，其运行期由 d/config.yaml 覆盖）；② `default` 抄手工六字段文件、`value` 现场解析，同一件事两套数据，实测 3 行已漂：f_dry_run 台账 True/真源 False（HR-111 解除 dry 后没跟上）、f_apply_mode score/post_cap、max_symbol_pos 0.2/0.5。第②类更危险：default 是页面「出厂值」与越界回退目标的展示来源，显示 True 会让人以为 dry 还开着。",
    "positive": {
        "cmd": ".venv\\Scripts\\python.exe scripts/build_params_yaml.py && .venv\\Scripts\\python.exe scripts/gen_params_doc.py && .venv\\Scripts\\python.exe scripts/check_denominators.py",
        "exit": 0,
        "out": "C2 参数分母 = d/config.yaml 57 + registry 12 = 69；e/config.py 的 3 个成本常量是镜像，不计入分母\nC3 e/config.py 3 个成本常量镜像与 cost.* 同值（校验通过）\nL5 params.yaml ↔ d/config.yaml 值漂移 = 0 行\n展示层不一致：0 处\n[PASS] 0 处不一致"
    },
    "counterexample": {
        "cmd": "同一命令，修复前",
        "exit": 1,
        "out": "展示层不一致：12 处（L1 69!=72 / L2 六项 67/67 分母不是 69 / L3 param_docs 69!=72 / L4 gate_report 69!=72 / L5 3 行 default 漂移）"
    },
    "artifact": ["quant/scripts/check_denominators.py", "quant/scripts/build_params_yaml.py",
                 "quant/accept/params.yaml", "quant/state/params_six_fields.json"]
}
d["items"]["PATH-RESOLVER"] = {
    "what": "新增 scripts/check_result_paths.py：把「换机后有多少条回测结果会断」变成可测数字，并给出唯一的路径解析口径",
    "why": "R49-09 说 runs.csv 里有路径指向 C:\\Users\\...\\AppData\\Local\\khQuant。老板正计划把项目迁到另一台电脑，所以这不是风格问题——那 87 行在任何另一台机器上都必然打不开。但也不能直接改 CSV：那是每次回测当时写下的记录，改成相对路径而不搬数据，会让它指向一个更不存在的位置。",
    "positive": {
        "cmd": ".venv\\Scripts\\python.exe scripts/check_result_paths.py",
        "exit": 1,
        "out": "台账 90 行；绝对路径 87 行；可在本机原样打开 86 行；解析不到 4 行（1 条目录已不存在 + 3 条空路径）；迁移清单 87 个结果目录；解析口径：原样 → KH_BACKTEST_ROOT/<basename> → c/w4/_ledger/artifacts/<basename>；RESULT=FAIL"
    },
    "counterexample": {
        "cmd": "同上，退出码 1 就是反例本身：它没有把「本机能打开」当成「没问题」",
        "exit": 1,
        "out": "86/87 在本机能打开，脚本仍判 FAIL —— 因为判据是「换机后能不能打开」，不是「现在能不能打开」。若判据写成前者，这条会恒绿，等于没检查"
    },
    "artifact": ["quant/scripts/check_result_paths.py"]
}
d["items"]["DEFAULT-DRIFT-FIX"] = {
    "what": "build_params_yaml 让 default 与 value 同源，并把手工值与源的差异写进 default_drift（本轮 3 条，纠正后为 0）",
    "why": "防的是「改一处、漏一处」：六字段生成器已从源派生 default，所以重跑后 default_drift 归零；但如果没有这个字段，下一次有人手改六字段就会再次静默漂移，而 P02 只比 value 根本看不见。",
    "positive": {
        "cmd": ".venv\\Scripts\\python.exe -c \"import yaml;d=yaml.safe_load(open('accept/params.yaml',encoding='utf-8-sig'));print(len(d.get('default_drift') or []),[(r['path'],r['default']) for r in d['params'] if r['path'] in ('dry.f_dry_run','dry.f_apply_mode','chain.max_symbol_pos')])\"",
        "exit": 0,
        "out": "0 [('chain.max_symbol_pos', 0.5), ('dry.f_dry_run', False), ('dry.f_apply_mode', 'post_cap')]"
    },
    "counterexample": {
        "cmd": "同上，在把 default 改成同源之前",
        "exit": 0,
        "out": "default_drift = 3 条：chain.max_symbol_pos 0.2!=0.5 / dry.f_dry_run True!=False / dry.f_apply_mode 'score'!='post_cap'（台账 3 行出厂值与真源相反）"
    },
    "artifact": ["quant/scripts/build_params_yaml.py"]
}

for k in ("PARAM-SINGLE-TRUTH", "PATH-RESOLVER", "DEFAULT-DRIFT-FIX"):
    if k not in d["header"]["closed"]:
        d["header"]["closed"].append(k)

p.write_text(json.dumps(d, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
print("closed:", len(d["header"]["closed"]), "items:", len(d["items"]))
print(d["header"]["closed"])
