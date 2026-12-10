# -*- coding: utf-8 -*-
"""kh（khQuant）行情库与可执行文件的**唯一**路径来源。

为什么要这一层
--------------
kh 的数据根与 `kh.exe` 原先散在 4 个模块里各写一份绝对路径：
`b/export_bars.py`、`b/verify/run_kh.py`、`c/slots/schema.py`、`c/w4/run_kh_c.py`（共 6 行）。
2026-11-24 人工把 kh 从 `E:\\量化\\khQuant` 搬到 `E:\\Quant\\khQuant` 之后，
4 处里漏改任何一处都不会报"路径写错了"，只会表现成
「行情根目录不存在 → 合法标的被判不可用 / 回测 0 笔交易」，
把根因埋在一层业务语义后面（R1-01 就是这样被发现的）。

解析顺序：环境变量优先，缺省落到本机实测值
------------------------------------------
`KH_HOME`       缺省 `E:\\Quant\\khQuant`
`KH_DATA_ROOT`  缺省 `<KH_HOME>/data`（改它等于换行情库，属"数据源变更"）
`KH_EXE`        缺省 `<KH_HOME>/kh.exe`

约定
----
· 本文件是全仓**唯一**允许出现 kh 绝对路径字面量的地方，其它模块一律 import。
· 只做路径解析，不读数据、不建目录、不校验业务语义。
· 想知道当前解析到哪、文件在不在，调 `describe()`（看板与自检用）。
· 环境变量指到不存在的路径时**不静默回落**：`require_ready()` 直接报出实际解析值
  与来源，避免"库搬了、环境变量还指着旧位置"被伪装成"库里没这只票"。
"""
from __future__ import annotations

import json
import os
from pathlib import Path

#: 显式配置文件（可随包分发；只存相对/可移植信息，不写死本机用户目录）
CONFIG_FILE = Path(__file__).resolve().parent / "kh_paths.config.json"

#: 已知默认安装位置（按顺序探测，命中的条件：kh.exe 与 data/ 同时存在）
DEFAULT_CANDIDATES = (
    r"E:\Quant\khQuant",
    r"D:\Quant\khQuant",
    r"D:\khQuant",
)


class KhHomeNotFound(FileNotFoundError):
    """三级探测都没找到 kh 安装根。**显式报错，不静默兜底。**"""


def _probe_ok(root: Path) -> bool:
    return (root / "kh.exe").is_file() and (root / "data").is_dir()


def discover_kh_home() -> tuple[Path, str, list[str]]:
    """三级探测：环境变量 → 配置文件 → 已知默认位置。

    返回 (kh_home, source, tried)。都探不到抛 KhHomeNotFound，错误里列出试过的位置。
    """
    tried: list[str] = []

    env = (os.environ.get("KH_HOME") or "").strip()
    if env:
        p = Path(env)
        tried.append(f"env KH_HOME={p}")
        if _probe_ok(p):
            return p, "env:KH_HOME", tried
        raise KhHomeNotFound(
            f"KH_HOME 显式指向 {p}，但那里没有 kh.exe + data/（试过：{tried}）。"
            "不回落默认位置——避免“库搬了、环境变量还指着旧位置”被伪装成“库里没这只票”。"
        )

    if CONFIG_FILE.is_file():
        try:
            cfg = json.loads(CONFIG_FILE.read_text(encoding="utf-8"))
        except Exception as exc:                              # noqa: BLE001
            raise KhHomeNotFound(f"配置文件 {CONFIG_FILE} 读取失败：{exc}") from exc
        raw = str(cfg.get("kh_home") or "").strip()
        if raw:
            p = Path(raw)
            tried.append(f"config {CONFIG_FILE.name}:kh_home={p}")
            if _probe_ok(p):
                return p, f"config:{CONFIG_FILE.name}", tried
            raise KhHomeNotFound(
                f"配置文件里的 kh_home={p} 无效（缺 kh.exe 或 data/）。试过：{tried}"
            )

    for cand in DEFAULT_CANDIDATES:
        p = Path(cand)
        tried.append(f"default {p}")
        if _probe_ok(p):
            return p, "default", tried

    raise KhHomeNotFound(
        "找不到 kh 安装根（需要同时存在 kh.exe 与 data/）。试过：" + "；".join(tried)
        + f"；请设置环境变量 KH_HOME 或写入 {CONFIG_FILE}"
    )


def _initial() -> tuple[Path | None, str, list[str], str | None]:
    try:
        home, src, tried = discover_kh_home()
        return home, src, tried, None
    except KhHomeNotFound as exc:
        return None, "not_found", [], str(exc)


_KH_HOME, _SOURCE, _TRIED, _DISCOVERY_ERROR = _initial()

#: kh 安装根（含 kh.exe 与 data/）；探测失败时为 None，require_ready() 会显式报错
KH_HOME = _KH_HOME
#: kh 行情库根，下辖 SH/ SZ/ BJ/ 三个市场目录，每只票一个 `<代码>.db`
KH_DATA_ROOT = Path(os.environ.get("KH_DATA_ROOT") or str(KH_HOME / "data")) if KH_HOME else None
#: kh 可执行文件
KH_EXE = Path(os.environ.get("KH_EXE") or str(KH_HOME / "kh.exe")) if KH_HOME else None

#: kh 回测结果落盘的**基目录**（其下为 `backtest_results/<strategy_...>`）。
#: kh 自身按用户级 AppData 落盘，不是 `<KH_HOME>/backtest_results`，故单列一项；
#: 台账 `b/_ledger/runs.csv` 的 `result_dir` 存的就是相对它的相对路径（R8-02）。
#: 内部编号：默认值不再是本机绝对路径字面量，改为运行时按 LOCALAPPDATA 派生。
KH_RESULT_ROOT = Path(os.environ.get("KH_RESULT_ROOT") or str(
    Path(os.environ.get("LOCALAPPDATA") or str(Path.home() / "AppData" / "Local"))
    / "khQuant"))

#: 环境变量名 → 是否被覆盖，供 describe() 标注来源
_ENV_KEYS = ("KH_HOME", "KH_DATA_ROOT", "KH_EXE", "KH_RESULT_ROOT")

#: run.kh 里 `system.userdata_path` 的相对标识。
#: 包里**只存这个串**，运行时由 `materialize_run_kh()` 换成真根（D内部编号 01=A）。
KH_DATA_TOKEN = "kh_data"


class KhPathNotRelative(ValueError):
    """包内出现了盘符绝对路径。包是可搬的东西，绝对路径搬过去就指到别人机器上。"""


def materialize_run_kh(kh_cfg: "str | Path", out_dir: "str | Path | None" = None) -> Path:
    """把包里那份**相对标识**的 run.kh 解析成一份可交给 kh 的绝对配置。

    规则（D内部编号 01=A）：
    · `strategy_file` 必须是相对路径，相对 run.kh 所在目录；出现盘符直接抛
      `KhPathNotRelative`——不许"看起来能跑"地留在包里。
    · `system.userdata_path` 必须是 `KH_DATA_TOKEN`（或相对串），运行时换成
      探测到的 `KH_DATA_ROOT`；探测不到抛 `KhHomeNotFound`，不静默兜底。
    · 结果写到 `out_dir`（缺省系统临时目录），原文件一个字节不动。

    为什么要"运行时再拼"：12 个 w4 包的 run.kh 指向的旧根在 2026-11-24 已被整体删除，
    照旧写法一跑必失败；换台机器同样失败。包内保存机器地址 = 包不能搬。
    """
    import tempfile

    src = Path(kh_cfg).resolve()
    cfg = json.loads(src.read_text(encoding="utf-8"))
    base = src.parent

    raw_strat = str((cfg.get("strategy_file") or "")).strip()
    if not raw_strat:
        raise FileNotFoundError(f"{src} 里没有 strategy_file")
    p = Path(raw_strat)
    if p.is_absolute():
        raise KhPathNotRelative(
            f"{src} 的 strategy_file 是绝对路径 {p}；包内只许存相对标识（如 strategy.py），"
            f"绝对路径一律运行时拼。请用 scripts/relativize_run_kh.py 重写该包。")
    strat = (base / p).resolve()
    if not strat.is_file():
        raise FileNotFoundError(f"{src} 的 strategy_file 解析到 {strat}，但文件不在位")

    sysblk = cfg.setdefault("system", {})
    raw_data = str(sysblk.get("userdata_path") or "").strip()
    if raw_data in ("", KH_DATA_TOKEN) or not Path(raw_data).is_absolute():
        if KH_DATA_ROOT is None or not Path(KH_DATA_ROOT).is_dir():
            raise KhHomeNotFound(
                f"run.kh 要的是相对标识 {raw_data or KH_DATA_TOKEN!r}，但运行时探不到 kh 行情根"
                f"（KH_HOME={KH_HOME}，KH_DATA_ROOT={KH_DATA_ROOT}）；"
                f"设 KH_HOME 或用 python -m d.kh_paths 看探测详情。不回落默认值。")
        sysblk["userdata_path"] = str(KH_DATA_ROOT)
    else:
        raise KhPathNotRelative(
            f"{src} 的 system.userdata_path 是绝对路径 {raw_data}；改成 {KH_DATA_TOKEN!r}")

    cfg["strategy_file"] = str(strat)
    out = Path(out_dir) if out_dir else Path(tempfile.gettempdir())
    out.mkdir(parents=True, exist_ok=True)
    dst = out / (src.stem + ".resolved.kh")
    dst.write_text(json.dumps(cfg, ensure_ascii=False, indent=4) + "\n", encoding="utf-8")
    return dst


def rel_result_dir(path: "str | Path | None") -> str:
    """把回测结果目录写成相对 `KH_RESULT_ROOT` 的路径；不在其下才退回绝对路径。"""
    if not path:
        return ""
    p = Path(path)
    try:
        return p.resolve().relative_to(KH_RESULT_ROOT.resolve()).as_posix()
    except ValueError:
        return str(p)


def resolve_result_dir(value: "str | Path | None") -> "Path | None":
    """台账里的 `result_dir` → 绝对路径。相对值按 `KH_RESULT_ROOT` 拼接。"""
    if not value:
        return None
    p = Path(value)
    return p if p.is_absolute() else (KH_RESULT_ROOT / p)


def _source(name: str) -> str:
    return "env" if (os.environ.get(name) or "").strip() else "default"


def describe() -> dict:
    """当前解析结果 + 来源 + 存在性。给看板/自检用，不抛异常。"""
    return {
        "discovery": {"source": _SOURCE, "tried": _TRIED,
                      "ok": _DISCOVERY_ERROR is None, "error": _DISCOVERY_ERROR},
        "home": {"path": str(KH_HOME) if KH_HOME else "",
                 "source": _source("KH_HOME") if KH_HOME else "not_found",
                 "exists": bool(KH_HOME and KH_HOME.exists())},
        "data_root": {"path": str(KH_DATA_ROOT) if KH_DATA_ROOT else "",
                      "source": _source("KH_DATA_ROOT") if KH_DATA_ROOT else "not_found",
                      "exists": bool(KH_DATA_ROOT and KH_DATA_ROOT.is_dir())},
        "exe": {"path": str(KH_EXE) if KH_EXE else "",
                "source": _source("KH_EXE") if KH_EXE else "not_found",
                "exists": bool(KH_EXE and KH_EXE.is_file())},
        "result_root": {"path": str(KH_RESULT_ROOT), "source": _source("KH_RESULT_ROOT")},
        "override_keys": [k for k in _ENV_KEYS if _source(k) == "env"],
    }


def require_ready() -> tuple[Path, Path]:
    """返回 (data_root, exe)；探测失败或任一不在位就抛错并带上来源。

    fail-closed：调用方（回测入口）宁可当场失败，也不要用一个不存在的根跑出
    0 笔交易的"成功"结果。
    """
    if _DISCOVERY_ERROR:
        raise KhHomeNotFound(_DISCOVERY_ERROR + f"；可用 python -m d.kh_paths 查看探测详情")
    missing = []
    if not (KH_DATA_ROOT and KH_DATA_ROOT.is_dir()):
        missing.append(f"行情库根 {KH_DATA_ROOT}（来源 {_source('KH_DATA_ROOT')}）")
    if not (KH_EXE and KH_EXE.is_file()):
        missing.append(f"kh.exe {KH_EXE}（来源 {_source('KH_EXE')}）")
    if missing:
        raise FileNotFoundError("kh 环境不在位：" + "；".join(missing)
                                + "；可设 KH_HOME / KH_DATA_ROOT / KH_EXE 覆盖")
    return KH_DATA_ROOT, KH_EXE


if __name__ == "__main__":                           # 手工核对：python -m d.kh_paths
    import json
    print(json.dumps(describe(), ensure_ascii=False, indent=2))
