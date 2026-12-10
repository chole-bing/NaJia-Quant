# -*- coding: utf-8 -*-
"""P04 反例自测（内部编号/NF59）：证明「result.probe.red 集合 != probe_report red 集合」时 P04 必须 RED。

做法：搭临时沙盒 tmp/（= QUANT 根），放入 scripts/probes/{_common.py,p04_ledger_reconcile.py}
与 内部状态目录/{recheck_34,result_34,issues_34,probe_report_34}.json 副本，然后：
  用例1 绿：原样副本 → P04 exit=0（GREEN）
  用例2 红：从 result.probe.red 里手工删掉一个 id（模拟 内部编号 手填漏 P07）→ P04 exit=1（RED）
  用例3 红：result.probe.red 整个字段删掉 → P04 exit=1（RED）
退出码 0=3/3 通过。不碰生产文件，全部在临时目录。
"""
import json, shutil, sys, tempfile
from pathlib import Path

QUANT = Path(__file__).resolve().parents[2]
LOOP = QUANT / "state" / "loop"
NN = max(int(f.stem.split("_")[1]) for f in LOOP.glob("recheck_*.json")
         if f.stem.split("_")[1].isdigit())

def run_p04(sandbox: Path) -> int:
    import subprocess
    r = subprocess.run([sys.executable, str(sandbox / "scripts" / "probes" / "p04_ledger_reconcile.py")],
                       capture_output=True, text=True)
    return r.returncode

fails = []
tmpd = Path(tempfile.mkdtemp(prefix="p04_selftest_"))
try:
    # 沙盒结构：tmpd/scripts/probes + tmpd/内部状态目录
    (tmpd / "scripts" / "probes").mkdir(parents=True)
    (tmpd / "state" / "loop").mkdir(parents=True)
    for name in ("_common.py", "p04_ledger_reconcile.py"):
        shutil.copy(QUANT / "scripts" / "probes" / name, tmpd / "scripts" / "probes" / name)
    # v2.8.31：P04 改为 import 闸门的 `_NONDELIV_PREFIX`（唯一真源），沙盒必须带上
    # accept/_loop_gate.py，否则用例全部 exit=2（BLOCKED）——内部编号 首跑实测 0/5 就是这么来的。
    (tmpd / "accept").mkdir(parents=True, exist_ok=True)
    shutil.copy(QUANT / "accept" / "_loop_gate.py", tmpd / "accept" / "_loop_gate.py")
    for name in (f"recheck_{NN}.json", f"result_{NN}.json", f"issues_{NN}.json", f"probe_report_{NN}.json"):
        shutil.copy(LOOP / name, tmpd / "state" / "loop" / name)
    # 沙盒内自建一致基线：只测 probe.red 集合比对逻辑。若真表恰有 recheck/issues
    # 矛盾（如 内部编号 的 PROBE-P06 被实测回开），不影响本自测的判据验证。
    iss_path = tmpd / "state" / "loop" / f"issues_{NN}.json"
    iss = json.loads(iss_path.read_text(encoding="utf-8-sig"))
    closed_ids = {str(it.get("id")) for it in json.loads(
        (tmpd / "state" / "loop" / f"recheck_{NN}.json").read_text(encoding="utf-8-sig")).get("items", [])
        if str(it.get("verdict", "")).lower() in ("closed", "done", "fixed", "pass")}
    for it in iss.get("issues") or []:
        if str(it.get("id")) in closed_ids:
            it["status"] = "closed"
    iss_path.write_text(json.dumps(iss, ensure_ascii=False, indent=1), encoding="utf-8")

    # 构造非空 red 基线：当前账本可能两侧 red 均为空（如 内部编号 收轮后全绿），
    # 「删 1 个 id」用例无处可删会 IndexError（内部编号 实测崩溃）。改为两侧同时注入
    # 一个假红 id P07X（probe_report 里记 RED + result.probe.red 记同 id），
    # 使基线一致且非空，再用例2只从 result 侧删掉它 → 集合不等 → P04 必须 RED。
    FAKE = "P07X"
    pr_path = tmpd / "state" / "loop" / f"probe_report_{NN}.json"
    pr = json.loads(pr_path.read_text(encoding="utf-8-sig"))
    pr.setdefault("results", []).append({"probe": FAKE, "verdict": "RED",
                                         "title": "自测注入的假红条"})
    pr_path.write_text(json.dumps(pr, ensure_ascii=False, indent=1), encoding="utf-8")
    res_path = tmpd / "state" / "loop" / f"result_{NN}.json"
    res = json.loads(res_path.read_text(encoding="utf-8-sig"))
    # 内部编号：基线必须与报告侧同源。内部编号 的 result 是 内部编号 字段上线前写的（无 probe.red），
    # 只注入 FAKE 会让 result 侧只剩 ['P07X']、报告侧还有真实红条 → 用例1 假红。
    _real_reds = {str(r.get("probe")) for r in pr.get("results") or []
                  if r.get("verdict") == "RED" and r.get("probe")}
    res.setdefault("probe", {})["red"] = sorted({FAKE} | _real_reds)
    res_path.write_text(json.dumps(res, ensure_ascii=False, indent=1), encoding="utf-8")

    rc = run_p04(tmpd)
    print(f"[{'PASS' if rc == 0 else 'FAIL'}] 用例1 注入假红后两侧一致: exit={rc} 期望 0")
    fails.append(rc != 0)

    res["probe"]["red"].remove(FAKE)  # 只从 result 侧删掉（复刻 内部编号 手填漏 P07 的方向）
    res_path.write_text(json.dumps(res, ensure_ascii=False, indent=1), encoding="utf-8")
    rc = run_p04(tmpd)
    print(f"[{'PASS' if rc == 1 else 'FAIL'}] 用例2 手工从 result.probe.red 删 1 个 id（{FAKE}）: exit={rc} 期望 1")
    fails.append(rc != 1)

    del res["probe"]["red"]
    res_path.write_text(json.dumps(res, ensure_ascii=False, indent=1), encoding="utf-8")
    rc = run_p04(tmpd)
    print(f"[{'PASS' if rc == 1 else 'FAIL'}] 用例3 删掉 result.probe.red 字段: exit={rc} 期望 1")
    fails.append(rc != 1)

    # ---- 自指边界（2026-12-02 第 内部轮次实测缺陷）：
    # P04 自己红了就会出现在报告红名单里，result 写不写它都不等 → 来回抖动不收敛。
    # 修法是比对时两侧剔除 P04；下面两例钉死「剔除生效」和「剔除后仍能抓真差异」。
    pr.setdefault("results", []).append({"probe": "P04", "verdict": "RED",
                                         "title": "自测注入的自指红条"})
    pr_path.write_text(json.dumps(pr, ensure_ascii=False, indent=1), encoding="utf-8")
    # 结果侧 = 报告红名单**剔除 P04 之后**的真实值（不许拍脑袋写 [FAKE]：
    # 报告里还有真实红条 P11，只写 FAKE 会造出一个假差异，用例4 就会假失败）
    expect_red = sorted({str(r.get("probe")) for r in pr["results"]
                         if r.get("verdict") == "RED" and r.get("probe")} - {"P04"})
    res["probe"]["red"] = expect_red
    res_path.write_text(json.dumps(res, ensure_ascii=False, indent=1), encoding="utf-8")
    rc = run_p04(tmpd)
    print(f"[{'PASS' if rc == 0 else 'FAIL'}] 用例4 报告含自指 P04、result 不含 → 不判红: exit={rc} 期望 0")
    fails.append(rc != 0)

    res["probe"]["red"] = sorted(set(expect_red) | {"P11Z"})  # 剔除自指后仍有真差异 → 必须 RED
    res_path.write_text(json.dumps(res, ensure_ascii=False, indent=1), encoding="utf-8")
    rc = run_p04(tmpd)
    print(f"[{'PASS' if rc == 1 else 'FAIL'}] 用例5 剔除自指后仍有真差异（P11Z）→ 抓得住: exit={rc} 期望 1")
    fails.append(rc != 1)

    # ---- 非交付条目剔除（v2.8.31 / 内部编号 新增）：
    # 用例6：recheck 多一条审计镜像条 → 必须剔除后仍 GREEN（否则「开发方做对了」被判成打架）
    # 用例7：recheck 多一条真交付条目 → 必须 RED（证明剔除没有顺手把真活也放过）
    rc_items = json.loads((tmpd / "state" / "loop" / f"recheck_{NN}.json")
                          .read_text(encoding="utf-8-sig"))["items"]
    res["probe"]["red"] = expect_red                      # 复位：排除用例5 的遗留差异
    res_path.write_text(json.dumps(res, ensure_ascii=False, indent=1), encoding="utf-8")
    rc_path = tmpd / "state" / "loop" / f"recheck_{NN}.json"

    def _with_extra(new_id: str) -> int:
        items = [dict(x) for x in rc_items]
        items.append({"id": new_id, "verdict": "closed"})
        rc_path.write_text(json.dumps({"round": NN, "items": items},
                                      ensure_ascii=False, indent=1), encoding="utf-8")
        return run_p04(tmpd)

    rc6 = _with_extra("AUDIT-SELFTEST-MIRROR")
    print(f"[{'PASS' if rc6 == 0 else 'FAIL'}] 用例6 recheck 多一条审计镜像条（AUDIT-SELFTEST-MIRROR）→ 剔除后不判红: exit={rc6} 期望 0")
    fails.append(rc6 != 0)

    rc7 = _with_extra("REAL-EXTRA-X")
    print(f"[{'PASS' if rc7 == 1 else 'FAIL'}] 用例7 recheck 多一条真交付条目（REAL-EXTRA-X）→ 必须 RED: exit={rc7} 期望 1")
    fails.append(rc7 != 1)
finally:
    shutil.rmtree(tmpd, ignore_errors=True)

n_pass = 7 - sum(fails)
print(f"\n控制组结果：{n_pass}/7 通过")
sys.exit(0 if not any(fails) else 1)
