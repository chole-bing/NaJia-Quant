# coding: utf-8
"""三个「参数台上看得见、验收集里一条断言都没有」的参数 —— 成对断言（R24-04）。

为什么要有这个文件
------------------
2026-11-26 审阅记录 R24-04：`accept/` 下 grep `w_min` / `sources_registry` /
`blacklist_force_liquidate` 全部 0 命中。这三个参数在参数台上一行一行列着、
可以改，但**没有任何一条检查能发现它们被改坏**——「看着像开关，其实没人守」。

为什么是「成对」而不是「存在性」
-------------------------------
只断言「参数存在 / 取默认值」等于没断言：把参数值改成任意别的数，那条断言照样绿。
成对断言的形状是 **设 A → X，设 B → Y，且 X ≠ Y**（证明这个值真的进了计算），
外加 **越界值必须被拦**（证明改了坏值会红）。两条合起来才叫「守住了」。

| 参数 | 行为成对（值真的生效） | 越界拦截（坏值必须红） |
|---|---|---|
| `events.w_min` | 0.0 vs 0.5 → 层内有效强度与 E_score 均改变 | default=1.5 ∉ [0,1] → ConfigError |
| `anomaly.sources_registry` | 默认登记表 34 源 vs 指向一份 1 源临时表 → 1 源（证明不是硬编码） | 指向不存在的表 → ConfigError（不在允许集合） |
| `watchlist.blacklist_force_liquidate` | false vs true → force_liquidate 由 False 变 True | default="yes" ∉ [true,false] → ConfigError |

全部走真代码路径（`d.events.resolve.resolve` / `d.f.anomaly.load_source_tiers` /
`d.gate._watch_state` / `d.gate.load_config`），不重抄一份判据。
临时配置文件写到进程 TEMP（本项目规矩：不许写 C 盘仓库内临时文件）。
"""
from __future__ import annotations

import sys
import tempfile
from pathlib import Path
from typing import Any, List, Tuple

import pandas as pd
import yaml

QUANT = Path(__file__).resolve().parents[1]
# R31（HR-15）：本文件之前只在 `quant/` 下用 `python accept/params_pair_selftest.py`
# 跑时会 `ModuleNotFoundError: No module named 'd'`（sys.path[0] 是 accept/），
# 6 条成对断言全 FAIL 且看不出是环境问题还是开关坏了。这里显式把仓库根放进 path。
for _p in (str(QUANT), str(QUANT / "ui")):
    if _p not in sys.path:
        sys.path.insert(0, _p)


def _cfg_with(param_path: str, value: Any) -> dict:
    """把真实 d/config.yaml 复制一份，只改 `param_path` 的 default，然后过 load_config 校验。

    走 `load_config(path=...)` 而不是手搓 dict：这样「越界拦截」验的是**真校验器**，
    不是测试里自己写的 if。校验器是唯一拦截点，测它才有意义。
    """
    from d.gate import load_config

    raw = yaml.safe_load((QUANT / "d" / "config.yaml").read_text(encoding="utf-8"))
    node = raw
    parts = param_path.split(".")
    for p in parts[:-1]:
        node = node[p]
    node[parts[-1]]["default"] = value
    tmp = Path(tempfile.mkdtemp(prefix="paircfg_")) / "config.yaml"
    tmp.write_text(yaml.safe_dump(raw, allow_unicode=True, sort_keys=False), encoding="utf-8")
    return load_config(path=tmp, force=True)


def _expect_config_error(param_path: str, value: Any) -> Tuple[bool, str]:
    try:
        _cfg_with(param_path, value)
    except Exception as exc:                                  # noqa: BLE001
        name = type(exc).__name__
        ok = name == "ConfigError"
        return ok, f"{param_path}={value!r} → {name}: {str(exc)[:80]}"
    return False, f"{param_path}={value!r} 未被拦（配置校验放行了坏值）"


# ---------------------------------------------------------------- events.w_min
def _w_min_pair() -> Tuple[bool, str]:
    """w_min 0.0 vs 0.5：层内有效强度必须真的被钳住，E_score 随之改变。"""
    from d.events.resolve import resolve

    as_of = "2026-11-26"
    ev = pd.DataFrame([
        {"event_id": "E1", "theme_id": "t1", "level": "L1", "w_base": 0.2,
         "scope": "market", "symbols": "", "effective_date": as_of, "note": "成对断言夹具"},
    ])
    a = resolve(ev, as_of, n_example_ignored=0, w_min=0.0)
    b = resolve(ev, as_of, n_example_ignored=0, w_min=0.5)
    eff_a = a["levels"]["L1"]["themes"][0]["items"][0]["effective"]
    eff_b = b["levels"]["L1"]["themes"][0]["items"][0]["effective"]
    clamped = b["levels"]["L1"]["themes"][0]["items"][0]["w_min_clamped"]
    ok = (abs(eff_a - 0.2) < 1e-9) and (abs(eff_b - 0.5) < 1e-9) and clamped \
        and (abs(a["e_score"] - b["e_score"]) > 1e-6)
    return ok, (f"w_min=0.0 → 层内有效强度 {eff_a}、E_score {a['e_score']:.6f}；"
                f"w_min=0.5 → {eff_b}（w_min_clamped={clamped}）、E_score {b['e_score']:.6f}")


# ------------------------------------------------- anomaly.sources_registry
def _registry_pair() -> Tuple[bool, str]:
    """默认 34 源 vs cfg 指向 1 源临时表：证明读的是**配置值**，不是硬编码常量。"""
    from d.f import anomaly as AN

    n_default = len(AN.load_source_tiers())
    tmp = Path(tempfile.mkdtemp(prefix="reg_")) / "registry.yaml"
    tmp.write_text(yaml.safe_dump(
        {"sources": [{"sid": "only_one", "tracking_days": 7}]}, allow_unicode=True),
        encoding="utf-8")
    cfg = {"anomaly": {"sources_registry": {"default": str(tmp)}}}
    got = AN.load_source_tiers(cfg=cfg)
    ok = (n_default == 34) and (list(got) == ["only_one"]) and (n_default != len(got))
    return ok, (f"默认 registry → {n_default} 源；cfg 指向 1 源临时表 → {len(got)} 源 "
                f"({list(got)})")


# ------------------------------------------- watchlist.blacklist_force_liquidate
def _block_buy_pair() -> Tuple[bool, str]:
    """blacklist_block_buy True vs False：黑名单命中时「禁买」必须真的跟着变。"""
    from d.gate import _watch_state

    base = {"watchlist": {"source": {"default": "none"},
                          "watch_coeff": {"default": 1.0},
                          "blacklist_force_liquidate": {"default": False}}}
    on = {"watchlist": dict(base["watchlist"], blacklist_block_buy={"default": True})}
    off = {"watchlist": dict(base["watchlist"], blacklist_block_buy={"default": False})}
    on_r, off_r = _watch_state(on), _watch_state(off)
    ok = (on_r["block_buy"] is True) and (off_r["block_buy"] is False)
    return ok, (f"blacklist_block_buy=true → block_buy={on_r['block_buy']}；"
                f"false → {off_r['block_buy']}")


# ------------------------------------------------- levels.enforce_monotone
def _enforce_monotone_pair() -> Tuple[bool, str]:
    """enforce_monotone True vs False：倒挂配置在 True 时必须被拒、False 时必须放行。

    这不是「默认值存在性」断言：同一个倒挂输入，两个开关值给出两种结果（红 vs 绿），
    才证明这个参数真的进了校验分支（原实现写死校验、开关改了无作用）。
    """
    raw = yaml.safe_load((QUANT / "d" / "config.yaml").read_text(encoding="utf-8"))
    # 造一个必然倒挂的层级权重：W_L0=0.1 < W_L1=0.9
    inv = {k: dict(v) for k, v in raw["levels"].items() if isinstance(v, dict)}
    # W_L0/W_L1 在真实 config 里是 locked 参数，只改 default 会被 locked_value 盖回去，
    # 所以 default 与 locked_value 同时改，否则这个成对断言测的就不是校验分支。
    inv["W_L0"] = dict(inv["W_L0"], default=0.1, locked_value=0.1)
    inv["W_L1"] = dict(inv["W_L1"], default=0.9, locked_value=0.9)

    def _write(enforce: bool) -> Path:
        body = dict(raw)
        lv = dict(inv)
        lv["enforce_monotone"] = dict(inv["enforce_monotone"], default=enforce)
        body["levels"] = lv
        p = Path(tempfile.mkdtemp(prefix="mono_")) / "config.yaml"
        p.write_text(yaml.safe_dump(body, allow_unicode=True, sort_keys=False),
                     encoding="utf-8")
        return p

    from d.gate import load_config
    strict_err = ""
    try:
        load_config(path=_write(True), force=True)
    except Exception as exc:                                  # noqa: BLE001
        strict_err = f"{type(exc).__name__}: {str(exc)[:60]}"
    lax_ok = False
    try:
        load_config(path=_write(False), force=True)
        lax_ok = True
    except Exception as exc:                                  # noqa: BLE001
        lax_ok = False
        lax_err = f"{type(exc).__name__}: {exc}"
    ok = bool(strict_err.startswith("ConfigError")) and lax_ok
    detail = (f"倒挂 W_L0=0.1<W_L1=0.9：enforce=True → {strict_err or '未拦（开关没生效）'}；"
              f"enforce=False → {'放行' if lax_ok else '仍被拦（开关没生效）'}")
    return ok, detail


def _force_liquidate_pair() -> Tuple[bool, str]:
    from d.gate import _watch_state

    base = {"watchlist": {"source": {"default": "none"},
                          "watch_coeff": {"default": 1.0},
                          "blacklist_block_buy": {"default": True},
                          "blacklist_force_liquidate": {"default": False}}}
    on = {"watchlist": dict(base["watchlist"],
                            blacklist_force_liquidate={"default": True})}
    off_r = _watch_state(base)
    on_r = _watch_state(on)
    ok = (off_r["force_liquidate"] is False and on_r["force_liquidate"] is True
          and off_r["block_buy"] == on_r["block_buy"] is True)
    return ok, (f"default=false → force_liquidate={off_r['force_liquidate']}；"
                f"true → {on_r['force_liquidate']}（block_buy 两侧均为 {on_r['block_buy']}）")


def _selftest() -> List[Tuple[str, bool, str]]:
    out: List[Tuple[str, bool, str]] = []

    def run(name: str, fn) -> None:
        try:
            ok, detail = fn()
        except Exception as exc:                              # noqa: BLE001
            ok, detail = False, f"{type(exc).__name__}: {exc}"
        out.append((name, ok, detail))

    run("w_min 行为成对（0.0 vs 0.5 改变层内强度与 E_score）", _w_min_pair)
    run("w_min 越界拦截（default=1.5 ∉ [0,1] 必须 ConfigError）",
        lambda: _expect_config_error("events.w_min", 1.5))
    run("sources_registry 生效值成对（34 源 vs cfg 指 1 源）", _registry_pair)
    run("sources_registry 越界拦截（指向不在允许集合的表必须 ConfigError）",
        lambda: _expect_config_error("anomaly.sources_registry", "d/sources/__not_a_registry__.yaml"))
    run("blacklist_force_liquidate 行为成对（false→False / true→True）", _force_liquidate_pair)
    run("blacklist_force_liquidate 越界拦截（default='yes' ∉ [true,false] 必须 ConfigError）",
        lambda: _expect_config_error("watchlist.blacklist_force_liquidate", "yes"))
    run("blacklist_block_buy 行为成对（true→block_buy=True / false→False）", _block_buy_pair)
    run("blacklist_block_buy 越界拦截（default='yes' 必须 ConfigError）",
        lambda: _expect_config_error("watchlist.blacklist_block_buy", "yes"))
    run("enforce_monotone 行为成对（倒挂：True→ConfigError / False→放行）",
        _enforce_monotone_pair)
    run("enforce_monotone 越界拦截（default='maybe' 必须 ConfigError）",
        lambda: _expect_config_error("levels.enforce_monotone", "maybe"))
    return out


if __name__ == "__main__":
    import sys

    rows = _selftest()
    n = sum(1 for r in rows if r[1])
    for name, ok, detail in rows:
        print(f"{'PASS' if ok else 'FAIL'} {name}  [{detail}]")
    print(f"\n{n}/{len(rows)} PASS")
    sys.exit(0 if n == len(rows) else 1)
