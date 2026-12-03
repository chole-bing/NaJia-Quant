# -*- coding: utf-8 -*-
"""D 数据源统一取数层。

职责（P-D §3.4 限流铁律的唯一实现）：
  1. registry.yaml 里每个源的 min_interval / max_concurrency / batch_only / 退避；
  2. 403 不重试（东财铁律：越重试封得越久，封禁可达 20 小时）；
  3. 统一返回 FetchResult（状态码 / 耗时 / 字段数 / 行数 / 可用性 / 证据）；
  4. 原始响应落盘到 d/data/raw/<sid>/（探测不落盘，正式取数才落）。

所有适配器只允许通过本模块发请求，禁止在 s_*.py 里裸用 requests。
"""
from __future__ import annotations

import hashlib
import json
import os
import threading
import time
import urllib3
from contextlib import contextmanager
from dataclasses import dataclass, field
from datetime import datetime
from pathlib import Path
from typing import Any

import requests
import yaml

urllib3.disable_warnings()

# ---------------------------------------------------------------- 路径
ROOT = Path(__file__).resolve().parents[2]          # quant/
D_DIR = ROOT / "d"
RAW_DIR = D_DIR / "data" / "raw"
OUT_DIR = D_DIR / "out"
REGISTRY_PATH = Path(__file__).resolve().parent / "registry.yaml"

UA = {
    "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
                  "(KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36",
    "Accept": "*/*",
    "Accept-Language": "zh-CN,zh;q=0.9",
}

DEFAULT_TIMEOUT = 10
DEFAULT_ATTEMPTS = 2          # 1 次失败后重试 1 次（探测可用 attempts=1）


# ---------------------------------------------------------------- 结果
@dataclass
class FetchResult:
    """一个源一次取数的结果。n_fields/n_rows 是"是否可用"的唯一判据。"""

    sid: str
    status: Any = "error"           # HTTP int / "offline" / "cred" / "module" / "error"
    elapsed: float = 0.0            # 纯网络耗时（不含本地限流等待）
    waited: float = 0.0             # 本地限流/信号量等待时间
    n_fields: int = 0
    n_rows: int = 0
    total_rows: int = 0             # 源端总量；n_rows 是本次实际取回的行数（0 = 未分页/即总量）
    available: bool = False         # True = 真拿到结构化记录（rows>0 且 fields>0）
    degraded: bool = False          # True = 可达但只有页面/文件，无结构化记录
    note: str = ""
    raw_bytes: int = 0
    payload: Any = None             # 解析后的数据（探测时用于证据，正式取数时入落盘）
    saved_path: str = ""

    def brief(self) -> str:
        flag = "OK" if self.available else ("降级" if self.degraded else "不可用")
        rows = f"{self.n_rows}/{self.total_rows}" if self.total_rows else str(self.n_rows)
        return (f"[{self.sid}] status={self.status} {self.elapsed:.2f}s "
                f"fields={self.n_fields} rows={rows} {flag} {self.note}")

    def as_dict(self) -> dict:
        return {
            "sid": self.sid, "status": self.status, "elapsed": round(self.elapsed, 3),
            "waited": round(self.waited, 3),
            "n_fields": self.n_fields, "n_rows": self.n_rows,
            "total_rows": self.total_rows,
            "available": self.available, "degraded": self.degraded,
            "note": self.note, "raw_bytes": self.raw_bytes, "saved_path": self.saved_path,
        }


def finalize(res: FetchResult, payload: Any = None, n_fields: int = 0, n_rows: int = 0,
             note: str = "", degraded: bool = False, total_rows: int = 0) -> FetchResult:
    """适配器解析完数据后，回填字段数/行数/可用性。

    n_fields / n_rows 必须是**量出来的**（len(行) / len(行[0])），不许硬编码。
    """
    res.payload = payload
    if n_fields or n_rows:
        res.n_fields, res.n_rows = n_fields, n_rows
    if total_rows:
        res.total_rows = total_rows
    res.available = bool(res.status == 200 and res.n_rows > 0 and res.n_fields > 0)
    res.degraded = bool(degraded and not res.available)
    if note:
        res.note = note
    return res


# ---------------------------------------------------------------- 注册表
_REG: dict[str, dict] | None = None
_SUMMARY: dict | None = None


def load_registry(force: bool = False) -> tuple[dict[str, dict], dict]:
    """返回 (按 sid 索引的源表, 原始 registry 文档)。"""
    global _REG, _SUMMARY
    if _REG is None or force:
        with open(REGISTRY_PATH, encoding="utf-8") as f:
            doc = yaml.safe_load(f)
        _REG = {s["sid"]: s for s in doc["sources"]}
        _SUMMARY = {k: v for k, v in doc.items() if k != "sources"}
    return _REG, _SUMMARY


def source_meta(sid: str) -> dict:
    reg, _ = load_registry()
    if sid not in reg:
        raise KeyError(f"registry.yaml 未登记该源: {sid}")
    return reg[sid]


# ---------------------------------------------------------------- 限流登记
#
# 为什么要有登记：registry.yaml 里的 36 处 min_interval 此前只是**写在配置里的死值**。
# 没有任何日志能证明「实际间隔 ≥ 声明值」，被源方限流封 IP 时也查不出是哪一层漏了。
# 登记只写「一次 hold 的实际间隔」，不做任何聚合 —— 聚合交给 verify_ratelimit()，
# 这样原始证据不被加工，可反复复核。

RATE_DIR = ROOT / "logs" / "ratelimit"
_LOG_LOCK = threading.Lock()
#: 限流登记写失败只喊一次（R47）：调用极频繁，逐条 stderr 会淹掉真正的日志。
_LOG_WRITE_WARNED = False
#: 实际间隔容差（秒）。time.sleep 精度 + 单调时钟抖动，1ms 足够。
_GAP_EPS = 1e-3


def _record_limit(sid: str, info: dict, min_interval: float, jitter: float) -> None:
    """追加一条限流登记。异常仍不抛（登记失败绝不能阻塞取数），但**不再静默**。"""
    try:
        RATE_DIR.mkdir(parents=True, exist_ok=True)
        now = datetime.now()
        path = RATE_DIR / (now.strftime("%Y-%m-%d") + ".jsonl")
        gap_actual = info.get("gap_actual")
        rec = {
            "ts": now.strftime("%Y-%m-%dT%H:%M:%S.%f")[:-3],
            "pid": os.getpid(),
            "sid": sid,
            "min_interval": round(float(min_interval), 4),
            "jitter": round(float(jitter), 4),
            "gap_target": info.get("gap_target"),
            "gap_actual": gap_actual,
            "waited": info.get("waited"),
            # 首次请求没有「上一个起点」，无从比较 → ok=None（不可证，不计违规）
            "ok": None if gap_actual is None else bool(gap_actual + _GAP_EPS >= float(min_interval)),
        }
        line = json.dumps(rec, ensure_ascii=False)
        with _LOG_LOCK:
            with open(path, "a", encoding="utf-8") as f:
                f.write(line + "\n")
    except Exception as _exc:                               # noqa: BLE001
        # R47（2026-12-01）修：原实现是裸 `pass` —— 限流登记写不下就静默丢，
        # 而这份 jsonl 正是验收 D1「能否证明实际间隔 ≥ min_interval」的唯一证据源。
        # 证据丢了而验收照常通过，属于「把审计痕迹抹掉」。限流器调用极频繁，
        # 所以每个进程只喊一次（用模块级标记），既不刷屏也不静默。
        global _LOG_WRITE_WARNED
        if not _LOG_WRITE_WARNED:
            _LOG_WRITE_WARNED = True
            import sys as _sys

            print(f"⚠ d.sources.base: 限流登记写入失败（{type(_exc).__name__}: {_exc}）"
                  f"→ 目标 {path}；本次运行的实际间隔**无证据**，验收 D1 会因此缺样本。"
                  f"后续同类失败不再重复打印。", file=_sys.stderr)


def verify_ratelimit(days: int = 7, min_sources: int = 3) -> dict:
    """读限流登记，回答验收 D1 的问题：**能否证明实际间隔 ≥ min_interval**。

    返回：
      sources: 每源 {n_calls, n_comparable, n_violation, min_gap, min_interval, verdict}
      verdict: "proven" / "insufficient" / "violated" / "no_log"
        - proven      ：至少 min_sources 个源、每源至少 2 次可比请求、0 违规
        - violated    ：存在实际间隔 < min_interval 的记录（这是真问题）
        - insufficient：有日志但样本太少（每源只有 1 次 → 无法比较，即此前 D1 的状态）
        - no_log      ：一条登记都没有
    """
    import glob as _glob

    files = sorted(_glob.glob(str(RATE_DIR / "*.jsonl")))[-max(1, int(days)):]
    if not files:
        return {"status": "no_log", "files": [], "sources": {},
                "verdict": "no_log",
                "note": f"{RATE_DIR.relative_to(ROOT)} 下没有登记文件 —— 限流不可证"}

    agg: dict[str, dict] = {}
    total = 0
    for p in files:
        try:
            with open(p, "r", encoding="utf-8") as f:
                for line in f:
                    line = line.strip()
                    if not line:
                        continue
                    try:
                        rec = json.loads(line)
                    except Exception:
                        continue
                    total += 1
                    sid = rec.get("sid") or "?"
                    # 以 "__" 开头的是自检/演练用的假源，不能算进「可证」统计
                    if sid.startswith("__"):
                        continue
                    a = agg.setdefault(sid, {
                        "n_calls": 0, "n_comparable": 0, "n_violation": 0,
                        "min_gap": None, "min_interval": rec.get("min_interval", 0.0),
                        "max_gap": None,
                    })
                    a["n_calls"] += 1
                    gap = rec.get("gap_actual")
                    if gap is None:
                        continue
                    a["n_comparable"] += 1
                    if rec.get("ok") is False:
                        a["n_violation"] += 1
                    a["min_gap"] = gap if a["min_gap"] is None else min(a["min_gap"], gap)
                    a["max_gap"] = gap if a["max_gap"] is None else max(a["max_gap"], gap)
        except Exception:
            continue      # 单个日志文件读坏不阻塞整体复核

    violations = []
    for sid, a in agg.items():
        if a["n_violation"] > 0:
            a["verdict"] = "violated"
            violations.append(sid)
        elif a["n_comparable"] >= 2:
            a["verdict"] = "proven"
        else:
            a["verdict"] = "insufficient"      # 只有 1 次请求，间隔无从比较
        if a["min_gap"] is not None:
            a["min_gap"] = round(a["min_gap"], 4)
        if a["max_gap"] is not None:
            a["max_gap"] = round(a["max_gap"], 4)

    proven = [s for s, a in agg.items() if a["verdict"] == "proven"]
    if violations:
        verdict = "violated"
        note = f"实际间隔小于 min_interval 的源：{violations}"
    elif len(proven) >= min_sources:
        verdict = "proven"
        note = f"{len(proven)} 个源可证间隔合规（每源 ≥2 次可比请求、0 违规）"
    else:
        verdict = "insufficient"
        note = (f"仅 {len(proven)} 个源可证（需 ≥{min_sources}）；"
                f"其余源请求次数 ≤1，间隔无从比较 —— 这就是此前 D1 『规则空过』的形态")

    return {"status": "ok", "files": [Path(p).name for p in files], "records": total,
            "sources": agg, "verdict": verdict, "note": note}


# ---------------------------------------------------------------- 限流器
class RateLimitViolation(RuntimeError):
    """声明 min_interval 被调低到已强制执行间隔之下（≥50ms）时抛出。

    HR-57 反例要求：把某源声明间隔设为比实际等待小 50ms，limiter 必须
    拒绝发请求（返回可判定的错误，不是静默继续）——防止「调低声明消红」。
    """


#: 声明值调低拦截阈值：差距 ≥50ms 视为篡改声明，<50ms 视为时钟噪声放行
_FLOOR_TOL_S = 0.05
#: 每源已强制执行过的最大 min_interval（进程内；hold 时更新）
_ENFORCED_FLOOR: dict[str, float] = {}

#: 从上次请求**结束**时刻起算的固定余量（HR-57：+0.1s）。
#: 取值理由：Windows time.sleep/时钟量化实测偏差可达 ~15ms（2026-11-30 日志里
#: sina 0.297s<0.3s、szse 0.985s<1.0s 的直接根源），加上进程调度抖动，0.1s
#: 固定余量 ≈ 最小声明间隔(0.3~1.0s)的 10%~33%，既能吞掉计时噪声又不明显
#: 拉长采集周期（对 1.5s 的 em_push2 仅 +6.7%）。
_END_MARGIN_S = 0.1


class RateLimiter:
    """源级并发闸门 + 串行间隔（任务卡 §3.4 的唯一实现，适配器不可绕过）。

      - min_interval  ：同一源相邻两次请求的硬下限（2026-12-01 修复后：
                        ① 抖动只加不减——旧实现 jitter*(0.5-rand)*2 会让
                        gap_target 跌破 min_interval（em_push2 1.36s<1.5s 根因）；
                        ② 从上次请求**结束**时刻计时 + _END_MARGIN_S 固定余量，
                        并用有界补睡循环消灭 sleep 少睡（sina 0.297s<0.3s、
                        szse 0.985s<1.0s 根因）；
                        ③ 声明值被调低 ≥50ms 时直接拒绝发请求（RateLimitViolation））
      - max_concurrency：进程内同时进行的请求数上限（Semaphore）
      - batch_only    ：强制并发=1，且请求不重叠（baostock：10–15 次查询后卡死）

    所有 HTTP 必须走 `with limiter(sid).hold():`；`http_request` 已经这么做，
    适配器里不许再自己开 requests。

    每次 hold 会向 `logs/ratelimit/<date>.jsonl` 追加一条登记（含实际间隔），
    供 `verify_ratelimit()` 复核。登记失败不影响取数。
    """

    def __init__(self, min_interval: float = 0.0, jitter: float = 0.0,
                 max_concurrency: int = 1, batch_only: bool = False, sid: str = "?"):
        self.sid = sid
        self.min_interval = max(0.0, float(min_interval))
        self.jitter = max(0.0, float(jitter))
        self.batch_only = bool(batch_only)
        self.max_concurrency = 1 if batch_only else max(1, int(max_concurrency or 1))
        self._sem = threading.Semaphore(self.max_concurrency)
        self._last = 0.0            # 上次请求起点（monotonic）
        self._last_end = None       # 上次请求结束点（hold 退出时写）
        self._lock = threading.Lock()

    def _wait_locked(self) -> dict:
        now = time.monotonic()
        prev = self._last or None
        prev_end = self._last_end
        # 抖动只加不减：gap_target 永远 ≥ min_interval（修复旧实现的负向抖动）
        gap = self.min_interval + (self.jitter * _rand() if self.jitter else 0.0)
        target = now
        if prev:
            target = max(target, prev + gap)              # 起点间隔下限
        if prev_end is not None:
            # HR-57：从上次请求结束时刻计时 + 固定余量
            target = max(target, prev_end + self.min_interval + _END_MARGIN_S)
        # 有界补睡循环：time.sleep 在 Windows 上可能少睡 ~15ms，睡不够就补
        for _ in range(1000):
            rem = target - time.monotonic()
            if rem <= 0:
                break
            time.sleep(rem)
        self._last = time.monotonic()
        info = {
            "gap_target": round(gap, 4),
            "gap_actual": round(self._last - prev, 4) if prev else None,
            "waited": round(max(target - now, 0.0), 4),
        }
        # 登记本源已强制执行过的最大声明间隔（供调低声明拦截用）
        _ENFORCED_FLOOR[self.sid] = max(_ENFORCED_FLOOR.get(self.sid, 0.0),
                                        self.min_interval)
        return info

    def wait(self) -> None:          # 兼容旧调用
        with self._lock:
            self._wait_locked()

    @contextmanager
    def hold(self):
        # HR-57 反例守卫：声明值被调低到已强制间隔之下（差 ≥50ms）→ 拒绝发请求
        floor = _ENFORCED_FLOOR.get(self.sid, 0.0)
        if floor > 0 and (floor - self.min_interval) >= _FLOOR_TOL_S - 1e-9:
            raise RateLimitViolation(
                f"[{self.sid}] 声明 min_interval={self.min_interval}s 低于本进程已"
                f"强制执行的 {floor}s（差距≥{_FLOOR_TOL_S}s）——拒绝发请求，"
                f"禁止调低声明消红（HR-57）")
        with self._sem:              # 并发上限（batch_only 时为 1）
            with self._lock:         # 间隔串行
                info = self._wait_locked()
            _record_limit(self.sid, info, self.min_interval, self.jitter)
            try:
                yield
            finally:
                # 记录本次请求结束时刻：下一次 hold 从这里起算 + 余量
                with self._lock:
                    self._last_end = time.monotonic()


def _rand() -> float:
    import random
    return random.random()


_LIMITERS: dict[str, RateLimiter] = {}
_LIMIT_LOCK = threading.Lock()


def limiter(sid: str) -> RateLimiter:
    with _LIMIT_LOCK:
        if sid not in _LIMITERS:
            meta = source_meta(sid)
            _LIMITERS[sid] = RateLimiter(
                min_interval=meta.get("min_interval", 0.0),
                jitter=meta.get("jitter", 0.0),
                max_concurrency=meta.get("max_concurrency", 1),
                batch_only=meta.get("batch_only", False),
                sid=sid,          # 登记要用，别丢
            )
        return _LIMITERS[sid]


# ---------------------------------------------------------------- HTTP
_session = requests.Session()
# Windows「系统代理」（注册表）可能指向已停止的本地代理，requests 默认 trust_env=True 会读它，
# 结果所有请求 ProxyError；而站点本身可直连。关掉 trust_env（2026-11-17 实测直连全部可用）。
_session.trust_env = False


def _headers(referer: str | None = None, extra: dict | None = None) -> dict:
    h = dict(UA)
    if referer:
        h["Referer"] = referer
    if extra:
        h.update(extra)
    return h


def _decode(resp: requests.Response, encoding: str | None) -> str:
    if encoding:
        return resp.content.decode(encoding, "replace")
    ctype = resp.headers.get("Content-Type", "").lower()
    for enc in ("utf-8", "gbk"):
        try:
            return resp.content.decode(enc)
        except UnicodeDecodeError:
            continue
    return resp.content.decode("utf-8", "replace")


def http_request(
    sid: str,
    url: str,
    *,
    method: str = "GET",
    referer: str | None = None,
    headers: dict | None = None,
    json_body: Any = None,
    data: Any = None,
    encoding: str | None = None,
    timeout: int = DEFAULT_TIMEOUT,
    attempts: int | None = None,
    parse: str = "json",           # json | text | html | bytes
    keep_raw: bool = False,
    allow_redirects: bool = True,
) -> FetchResult:
    """统一的带限流/重试请求。

    限流：整个请求在 `limiter(sid).hold()` 内完成（min_interval + max_concurrency +
    batch_only 三条铁律都在 base 里生效，适配器绕不过）。
    403：一律不重试（东财铁律，越重试封得越久），与 attempts 无关。
    """
    meta = source_meta(sid)
    if attempts is None:
        attempts = int(meta.get("attempts", DEFAULT_ATTEMPTS))
    attempts = max(1, int(attempts))
    lim = limiter(sid)

    last_exc: Exception | None = None
    status: Any = "error"
    body = b""
    elapsed = 0.0
    waited = 0.0
    note = ""
    resp: requests.Response | None = None

    for i in range(1, attempts + 1):
        w0 = time.monotonic()
        try:
            with lim.hold():
                waited += time.monotonic() - w0      # 信号量 + 最小间隔的本地等待
                t0 = time.monotonic()
                resp = _session.request(
                    method.upper(), url,
                    headers=_headers(referer, headers),
                    json=json_body, data=data,
                    timeout=timeout, verify=False, allow_redirects=allow_redirects,
                )
                elapsed = time.monotonic() - t0      # 纯网络耗时
            status = resp.status_code
            body = resp.content
            if status == 403:
                note = "HTTP 403（风控拒绝，按铁律不重试）"
                break
            if status >= 500 and i < attempts:
                time.sleep(0.8 * i)
                continue
            break
        except Exception as e:  # noqa: BLE001 —— 网络层异常一律记录后重试
            elapsed = time.monotonic() - w0
            last_exc = e
            status = f"error:{type(e).__name__}"
            if i < attempts:
                time.sleep(0.8 * i)
                continue

    if resp is None or (last_exc is not None and not body):
        return FetchResult(sid=sid, status=status, elapsed=elapsed, waited=waited,
                           note=(note or f"{type(last_exc).__name__}: {str(last_exc)[:100]}"))

    txt = _decode(resp, encoding) if body else ""
    payload: Any = None
    n_fields = n_rows = 0

    try:
        if parse == "json":
            payload = json.loads(txt) if txt else None
            n_fields, n_rows = _shape(payload)
        elif parse in ("text", "html"):
            payload = txt
            n_fields, n_rows = (0, 0)
        else:
            payload = body
    except Exception as e:  # noqa: BLE001
        note = f"{note} 解析失败 {type(e).__name__}"

    saved = ""
    if keep_raw and body:
        saved = save_raw(sid, body, _guess_ext(parse))

    return FetchResult(
        sid=sid, status=status, elapsed=elapsed, waited=waited,
        n_fields=n_fields, n_rows=n_rows,
        available=bool(status == 200 and n_rows > 0 and n_fields > 0),
        note=note, raw_bytes=len(body), payload=payload, saved_path=saved,
    )


def http_get(sid: str, url: str, **kw) -> FetchResult:
    return http_request(sid, url, method="GET", **kw)


def http_post_json(sid: str, url: str, body: Any, **kw) -> FetchResult:
    kw.setdefault("headers", {})
    kw["headers"] = {**kw["headers"], "Content-Type": "application/json"}
    return http_request(sid, url, method="POST", json_body=body, **kw)


def http_post_form(sid: str, url: str, body: dict, **kw) -> FetchResult:
    return http_request(sid, url, method="POST", data=body,
                        headers=kw.pop("headers", {"Content-Type":
                                                   "application/x-www-form-urlencoded"}), **kw)


# ---------------------------------------------------------------- 解析辅助
def _shape(payload: Any) -> tuple[int, int]:
    """从 JSON 结构推断 (字段数, 行数)。

    行数 = 最深层"记录列表"的长度；字段数 = 该记录 dict 的键数。
    找不到记录列表时退回顶层键数。
    """
    best_fields, best_rows, best_depth = 0, 0, -1

    def walk(node: Any, depth: int) -> None:
        nonlocal best_fields, best_rows, best_depth
        if isinstance(node, list):
            if node and isinstance(node[0], dict):
                if depth > best_depth or (depth == best_depth and len(node) > best_rows):
                    best_fields, best_rows, best_depth = len(node[0]), len(node), depth
            for item in node[:3]:
                walk(item, depth + 1)
        elif isinstance(node, dict):
            if node and all(not isinstance(v, (dict, list)) for v in node.values()):
                if depth > best_depth:
                    best_fields, best_rows, best_depth = len(node), 1, depth
            for v in node.values():
                walk(v, depth + 1)

    walk(payload, 0)
    if best_rows == 0 and isinstance(payload, dict):
        return len(payload), 0
    return best_fields, best_rows


def parse_html_rows(html: str, *, row_tag: str = "tr", min_cols: int = 2,
                    max_rows: int = 5000, drop_empty: bool = True) -> tuple[list[list[str]], int]:
    """无结构化 API 的站点：从 HTML 表格取 <tr>/<td>，返回 (行列表, 列数)。

    只在适配器里"确实能解析出 ≥1 行"时才用；解析不出来就如实报不可用。
    drop_empty=True 丢掉全空行——中债收益率表是 JS 渲染，服务端只给空壳行，
    不过滤会把"空表"误判成"有 17 行数据"。
    """
    import re
    rows: list[list[str]] = []
    for tr in re.findall(rf"<{row_tag}\b[^>]*>(.*?)</{row_tag}>", html, re.S | re.I)[:max_rows]:
        cells = re.findall(r"<t[dh]\b[^>]*>(.*?)</t[dh]>", tr, re.S | re.I)
        cells = [re.sub(r"<[^>]+>", "", c).strip() for c in cells]
        cells = [re.sub(r"&nbsp;", " ", c).strip() for c in cells]
        if len(cells) < min_cols:
            continue
        if drop_empty and not any(c for c in cells):
            continue
        rows.append(cells)
    ncols = max((len(r) for r in rows), default=0)
    return rows, ncols


def count_text_table(txt: str, sep: str = "|") -> tuple[int, int]:
    """文本表格（郑商所 .txt）：返回 (行数, 列数)。"""
    lines = [ln for ln in txt.splitlines() if ln.count(sep) >= 2]
    if not lines:
        return 0, 0
    cols = max(len(ln.split(sep)) for ln in lines)
    return len(lines), cols


# ---------------------------------------------------------------- 落盘
def save_raw(sid: str, body: bytes, ext: str = "bin") -> str:
    d = RAW_DIR / sid
    d.mkdir(parents=True, exist_ok=True)
    h = hashlib.sha256(body).hexdigest()[:12]
    day = time.strftime("%Y%m%d")
    path = d / f"{day}_{h}.{ext}"
    path.write_bytes(body)
    return str(path)


def _guess_ext(parse: str) -> str:
    return {"json": "json", "html": "html", "text": "txt"}.get(parse, "bin")


def save_parquet(df, name: str) -> str:
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    path = OUT_DIR / name
    df.to_parquet(path, index=False)
    return str(path)


# ---------------------------------------------------------------- 工具
def today() -> str:
    return time.strftime("%Y-%m-%d")


def now_ts() -> str:
    return time.strftime("%Y-%m-%d %H:%M:%S")
