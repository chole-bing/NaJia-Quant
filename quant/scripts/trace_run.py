# -*- coding: utf-8 -*-
"""HR-44 / PT 运行时参数血缘采集器（真实执行路径，非手写 trace）。

做法：跑真实的 ``replay_risk.replay()``（读 e/e.db，只读），在运行中包裹三个
「真正读参数」的函数，把每次读到的**运行时返回值**连同当时的 callsite 记下来：

    replay_risk._principal   -> chain.total_asset
    d.gate.limits.load_limits -> chain.max_total_pos / chain.max_industry_pos
    d.gate.limits.fee_for     -> cost.COMMISSION_RATE / cost.MIN_COMMISSION（代码字面量）

source 判定不是猜的：
    - 值 == params.yaml 的 default -> yaml_default
    - 值 != default                 -> override（含被改成非法值的实验）
    - 值来自代码字面量             -> hardcoded

非法值反例：把 accept/params.yaml 某参数改坏后重跑本脚本，trace 里该参数自然是
override，且 range 校验不过 -> verdict=red / invalid=true。脚本 exit=1（运行中的
红信号），不做任何「回落默认值」。

用法（cwd=quant）：
    .venv/Scripts/python.exe scripts/trace_run.py --run-id PT-R34-001-normal
    .venv/Scripts/python.exe scripts/trace_run.py --run-id PT-R34-002-illegal \
        --assert-override chain.total_asset
"""
from __future__ import annotations

import argparse
import inspect
import json
import sys
from datetime import datetime, timedelta, timezone
from pathlib import Path

SCRIPTS = Path(__file__).resolve().parent
QUANT = SCRIPTS.parent
for _p in (str(SCRIPTS), str(QUANT)):
    if _p not in sys.path:
        sys.path.insert(0, _p)

import yaml  # noqa: E402

import replay_risk  # noqa: E402
from d.gate import limits as limits_mod  # noqa: E402

OUT_DIR = QUANT / "state" / "run_trace"
SOURCES = ("yaml_default", "override", "hardcoded")

_STATE: dict = {
    "doc": None,            # 运行时真正解析出来的 params.yaml 文档
    "eff": {},              # path -> effective_param（保序）
    "steps": {},            # name -> step（保序）
    "order": [],
    "fee_step_done": False,
}


def _now() -> str:
    return datetime.now(timezone(timedelta(hours=8))).isoformat(timespec="seconds")


def _rel_callsite(file: str | Path, line: int) -> str:
    """quant 内相对路径 + 行号，check_run_trace 可直接解析到真实文件。"""
    return f"{Path(file).resolve().relative_to(QUANT).as_posix()}:{line}"


def _line_of(func, needle: str) -> int:
    """从真实源码定位 needle 所在行；定位不到就返回函数首行（绝不瞎编行号）。"""
    try:
        src, start = inspect.getsourcelines(func)
    except (OSError, TypeError):
        try:
            return inspect.getsourcelines(func)[1]
        except Exception:  # noqa: BLE001
            return 0
    for i, line in enumerate(src):
        if needle in line:
            return start + i
    return start


def _row(path: str) -> dict:
    for r in (_STATE["doc"] or {}).get("params") or []:
        if r.get("path") == path:
            return r
    return {}


def _in_range(value, rng) -> bool | None:
    if not isinstance(rng, list) or len(rng) != 2:
        return None
    try:
        v = float(value)
        return float(rng[0]) <= v <= float(rng[1])
    except (TypeError, ValueError):
        return False


def _source(row: dict, value) -> str:
    default = row.get("default")
    if default is None:
        return "yaml_default"
    try:
        same = abs(float(value) - float(default)) < 1e-12
    except (TypeError, ValueError):
        same = str(value) == str(default)
    return "yaml_default" if same else "override"


def _add_eff(path: str, value, source: str, callsite: str, *, counterfactual: bool = False) -> None:
    if source not in SOURCES:
        raise ValueError(f"非法 source={source!r}，只许 {SOURCES}")
    row = _row(path)
    rec: dict = {
        "path": path,
        "value": value,
        "source": source,
        "callsite": callsite,
        "default": row.get("default"),
        "range": row.get("range"),
        "in_range": _in_range(value, row.get("range")),
    }
    if counterfactual:
        rec["counterfactual"] = True
    _STATE["eff"][path] = rec


STEP_ORDER = (
    "replay_risk._principal",
    "d.gate.limits.load_limits",
    "replay_risk.replay",
    "d.gate.limits.fee_for",
    "replay_risk.inject_overrun",
)


def _add_step(name: str, callsite: str, params: list[str], *,
              counterfactual: bool = False, assumption: str = "") -> None:
    if name in _STATE["steps"]:
        for p in params:
            if p not in _STATE["steps"][name]["params_read"]:
                _STATE["steps"][name]["params_read"].append(p)
        return
    step: dict = {
        "seq": len(_STATE["order"]) + 1,
        "name": name,
        "callsite": callsite,
        "params_read": list(params),
    }
    if counterfactual:
        step["counterfactual"] = True
        step["assumption"] = assumption
    _STATE["steps"][name] = step
    _STATE["order"].append(name)


# ---- 运行时包裹：只在内存改函数引用，不改任何源文件 -------------------------
_ORIG_SAFE_LOAD = yaml.safe_load
_ORIG_PRINCIPAL = replay_risk._principal
_ORIG_LOAD_LIMITS = replay_risk.load_limits
_ORIG_FEE_FOR = replay_risk.fee_for

_CS_PRINCIPAL = _rel_callsite(SCRIPTS / "replay_risk.py", _line_of(_ORIG_PRINCIPAL, 'row["value"]'))
_CS_LIMITS = _rel_callsite(
    QUANT / "d" / "gate" / "limits.py", _line_of(limits_mod.load_limits, "float(idx[key])"))
_CS_FEE = _rel_callsite(
    QUANT / "d" / "gate" / "limits.py", _line_of(limits_mod.fee_for, "def fee_for"))


def _traced_safe_load(stream, *args, **kwargs):
    doc = _ORIG_SAFE_LOAD(stream, *args, **kwargs)
    if isinstance(doc, dict) and str(doc.get("schema", "")).startswith("njquant.params"):
        _STATE["doc"] = doc
    return doc


def _wrapped_principal():
    value = _ORIG_PRINCIPAL()                      # 真实执行：拿到运行时的本金
    _add_step("replay_risk._principal", _rel_callsite(
        SCRIPTS / "replay_risk.py", _line_of(_ORIG_PRINCIPAL, "def _principal")),
        ["chain.total_asset"])
    _add_eff("chain.total_asset", value,
             _source(_row("chain.total_asset"), value), _CS_PRINCIPAL)
    return value


def _wrapped_load_limits(path=None):
    out = _ORIG_LOAD_LIMITS(path)                  # 真实执行：limits 由原函数解析
    for key in limits_mod.LIMIT_KEYS:
        short = key.split(".", 1)[1]
        value = out.get(short)                     # 用运行时实际交给 check_intent 的值
        _add_eff(key, value, _source(_row(key), value), _CS_LIMITS)
    _add_step("d.gate.limits.load_limits", _rel_callsite(
        SCRIPTS / "replay_risk.py", _line_of(replay_risk.replay, "load_limits()")),
        list(limits_mod.LIMIT_KEYS))
    return out


def _wrapped_fee_for(amount, rate=0.0003, minimum=5.0):
    # 这两项在 params.yaml 有对应 path，但运行时值来自代码字面量 -> hardcoded
    _add_eff("cost.COMMISSION_RATE", rate, "hardcoded", _CS_FEE)
    _add_eff("cost.MIN_COMMISSION", minimum, "hardcoded", _CS_FEE)
    if not _STATE["fee_step_done"]:
        _add_step("d.gate.limits.fee_for", _rel_callsite(
            SCRIPTS / "replay_risk.py", _line_of(replay_risk.inject_overrun, "fee_for(")),
            ["cost.COMMISSION_RATE", "cost.MIN_COMMISSION"],
            counterfactual=True,
            assumption="注入越界用例使用合成成交额，非真实成交（元规则 37）")
        _STATE["fee_step_done"] = True
    return _ORIG_FEE_FOR(amount, rate, minimum)


def _seed_steps() -> None:
    _add_step("replay_risk._principal", _rel_callsite(
        SCRIPTS / "replay_risk.py", _line_of(_ORIG_PRINCIPAL, "def _principal")), [])
    _add_step("d.gate.limits.load_limits", _rel_callsite(
        SCRIPTS / "replay_risk.py", _line_of(replay_risk.replay, "load_limits()")), [])
    _add_step("replay_risk.replay", _rel_callsite(
        SCRIPTS / "replay_risk.py", _line_of(replay_risk.replay, "def replay")), [])
    _add_step("d.gate.limits.fee_for", _CS_FEE, [])
    _add_step("replay_risk.inject_overrun", _rel_callsite(
        SCRIPTS / "replay_risk.py", _line_of(replay_risk.inject_overrun, "def inject_overrun")),
        [], counterfactual=True, assumption="合成越界用例，非真实成交（元规则 37）")


def collect(run_id: str, account: str = "sim", *, assert_override: str | None = None) -> dict:
    _STATE.update({"doc": None, "eff": {}, "steps": {}, "order": [], "fee_step_done": False})
    _seed_steps()

    yaml.safe_load = _traced_safe_load
    replay_risk._principal = _wrapped_principal
    replay_risk.load_limits = _wrapped_load_limits
    replay_risk.fee_for = _wrapped_fee_for

    replay_res = None
    inject_res = None
    runtime_error = None
    try:
        replay_res = replay_risk.replay(account)          # 真实 run
    except Exception as e:                                # noqa: BLE001  红要留痕
        runtime_error = f"{type(e).__name__}: {e}"
    try:
        inject_res = replay_risk.inject_overrun()         # 控制组（反事实）
    except Exception as e:                                # noqa: BLE001
        runtime_error = (runtime_error + " | " if runtime_error else "") + \
                        f"inject_overrun {type(e).__name__}: {e}"

    for step in _STATE["steps"].values():
        if step["name"] == "replay_risk.replay":
            step["params_read"] = ["chain.total_asset", "chain.max_total_pos",
                                   "chain.max_industry_pos"]

    invalid_reasons: list[str] = []
    for path, eff in _STATE["eff"].items():
        if eff.get("in_range") is False:
            invalid_reasons.append(
                f"{path}={eff['value']!r} 超出 range {eff['range']}（source={eff['source']}，未回落默认值）")
    if runtime_error:
        invalid_reasons.append(f"运行时异常：{runtime_error}")

    no_fallback = None
    if assert_override:
        eff = _STATE["eff"].get(assert_override)
        observed = eff["value"] if eff else None
        src = eff["source"] if eff else None
        no_fallback = {
            "assert_path": assert_override,
            "observed_value": observed,
            "yaml_default": eff["default"] if eff else None,
            "observed_source": src,
            "passed": bool(eff and src == "override" and observed != eff["default"]),
        }
        if not no_fallback["passed"]:
            invalid_reasons.append(
                f"反控制失败：{assert_override} 未被记为 override（疑似静默回落默认值）")

    return {
        "schema": "njquant.run_trace/v1",
        "run_id": run_id,
        "created_at": _now(),
        "generator": "scripts/trace_run.py",
        "entrypoint": f"scripts/replay_risk.py::replay(account={account})",
        "driver_source": "e/e.db (read_only)",
        "counterfactual": False,          # 本 run 本身是真事；反事实步骤各自单独标
        "verdict": "red" if invalid_reasons else "green",
        "invalid": bool(invalid_reasons),
        "invalid_reasons": invalid_reasons,
        "steps": [_STATE["steps"][n] for n in STEP_ORDER if n in _STATE["steps"]],
        "effective_params": list(_STATE["eff"].values()),
        "run_evidence": {
            "counterfactual": False,
            "trades_total": replay_res["trades_total"] if replay_res else None,
            "executed": replay_res["executed"] if replay_res else None,
            "suppressed_total": replay_res["suppressed_total"] if replay_res else None,
            "cash": replay_res["cash"] if replay_res else None,
            "equity": replay_res["equity"] if replay_res else None,
            "exposure": replay_res["exposure"] if replay_res else None,
        },
        "control_evidence": {
            "counterfactual": True,
            "assumption": "注入越界用例，非真实成交（元规则 37）",
            "injected": inject_res["injected"] if inject_res else None,
            "observed_gates": inject_res["observed_gates"] if inject_res else None,
            "all_suppressed": inject_res["all_suppressed"] if inject_res else None,
        },
        "no_silent_fallback": no_fallback,
    }


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description="PT 运行时参数血缘采集（真实 replay）")
    ap.add_argument("--run-id", required=True)
    ap.add_argument("--account", default="sim")
    ap.add_argument("--assert-override", default=None,
                    help="断言某 path 必须被记为 override（反例实验用）")
    ap.add_argument("--dry-run", action="store_true", help="只打印不落盘")
    a = ap.parse_args(argv)

    trace = collect(a.run_id, a.account, assert_override=a.assert_override)
    text = json.dumps(trace, ensure_ascii=False, indent=2)
    if not a.dry_run:
        OUT_DIR.mkdir(parents=True, exist_ok=True)
        path = OUT_DIR / f"{a.run_id}.json"
        path.write_text(text + "\n", encoding="utf-8")
        print(f"写盘：{path.relative_to(QUANT).as_posix()}")

    print(f"run_id={trace['run_id']} verdict={trace['verdict']} invalid={trace['invalid']} "
          f"steps={len(trace['steps'])} effective_params={len(trace['effective_params'])}")
    for eff in trace["effective_params"]:
        print(f"  {eff['path']}={eff['value']!r} source={eff['source']} callsite={eff['callsite']} "
              f"in_range={eff['in_range']}")
    if trace["no_silent_fallback"]:
        nf = trace["no_silent_fallback"]
        print(f"  no_silent_fallback: observed={nf['observed_value']!r} "
              f"default={nf['yaml_default']!r} source={nf['observed_source']} passed={nf['passed']}")
    for r in trace["invalid_reasons"]:
        print(f"  [RED] {r}")
    return 0 if trace["verdict"] == "green" else 1


if __name__ == "__main__":
    raise SystemExit(main())
