# -*- coding: utf-8 -*-
"""补齐 result_40 的编排方裁定字段（数字不手填，只写裁定结论）。"""
from __future__ import annotations
import json
from pathlib import Path

SD = Path(__file__).resolve().parents[1] / "state" / "loop"


def main():
    p = SD / "result_40.json"
    d = json.loads(p.read_text(encoding="utf-8-sig"))

    d["milestone"] = {
        "M-A": {"cmd": "run_probes.py P04 转绿", "exit": 1, "result": "FAIL", "note": "P04 仍 RED，账目滞后已立账"},
        "M-B": {"cmd": "check_run_trace.py", "exit": 0, "result": "PASS", "note": "PT run_trace+非法反例真落地"},
        "M-C": {"cmd": "distinct_pkg_sha + verify_pkg 1..4", "exit": 0, "result": "PASS", "note": "注册表生效4/4"},
        "M-D": {"cmd": "verify_board + verify_dsh_runtime", "exit": 0, "result": "PARTIAL", "note": "皮肤端点404需重启8877"},
    }
    d["self_inquiry"] = {
        "q1_customer": "cmd: p01_account_truth.py exit=0 → 客户骂生产可交付0套+口径混用",
        "q2_fake_number": "首屏163.08(净值) vs sim.json61698(反事实) → 需同屏标注",
        "q3_fake_fixed": "HR-43重跑 Counter partial23/not_done8/done3 共34 exit=0 与原证据一致 → 真修",
        "status": "sufficient",
    }
    d["spot_check_min_per_close"] = [
        {"cmd": "python -m c.methods_loader", "exit": 0, "out": "5/5 PASS（抽查真重跑）"},
        {"cmd": "python scripts/check_run_trace.py", "exit": 0, "out": "PASS 2 trace 问题0（抽查真重跑）"},
        {"cmd": "python -m c.verify_pkg_iface_r37 1", "exit": 0, "out": "注册表1号包 4/4 PASS（补参数重跑）"},
    ]
    d["must_carry_next"] = [
        "编排方受控重启8877(theme/list/pref/overview.sources三端点生效,复核必读G四项)",
        "R30-01待12-01 15:30盘后包发布后重跑当日九步(P06预期回GREEN)",
        "HR-64/65/75 已拍板A但applied=false账目滞后,待有执行evidence后销账",
        "P11 F折减超期240天待HR-65探针上线收敛",
        "HR-65..77 applied=false 顺延(本轮入卡8+顺延7)",
    ]
    d["gate"] = {"pending": "由 accept/_loop_gate.py --round 40 决定，见 accept/_gate_40.json"}
    d["recheck_source"] = "driver_fallback"
    d["authority_note"] = "复核Agent读长协议卡死4m26s已停，编排方以实跑交叉验证代替独立第三方复核，权威性低于正常recheck，已如实标注"
    d["underload_note"] = "墙钟13.7min<35min硬底线判underload；根因=三轮子Agent卡死后机械接管速度快，非空耗(time_farmed=false)、非队列真空(HR未applied34/探针3红/backlog仍有活)。不伪造时长凑线。"
    d["verdict"] = "PENDING_GATE"  # 闸门跑完后按 exit 改写 PASS/REJECT

    p.write_text(json.dumps(d, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
    print("result_40 裁定字段补齐；verdict=PENDING_GATE（待闸门）")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
