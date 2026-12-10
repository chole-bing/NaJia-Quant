"""LLM 通道：项目内调用大模型的唯一出口。

对应《项目体检与AI大脑接入方案.md》§3.2 的五条铁律：

  1. 模型不产出数字 —— 本模块只做传输与留痕；数值一律由调用方从代码注入。
  2. 失败显式降级 —— available() 返回 (False, 原因)，绝不回退样例、绝不编造。
  3. 全量留痕 —— 每次调用落 llm/out/<日期>/<skill>.json（prompt_hash / usage / raw / verdict）。
  4. 模型不碰文件 —— 本模块只回 dict，不存在任何写 d/ e/ 产物的代码路径。
  5. 模型不越权 —— 产出的参数 diff 需人确认后走 ui/api/config_bridge 的写盘通道。

设计为 OpenAI 兼容协议：换 DeepSeek / Qwen / GLM / 本地 vLLM 只改 config.yaml 的 base_url + model。
"""

from __future__ import annotations

import hashlib
import json
import os
import time
from datetime import datetime
from pathlib import Path
from typing import Any, Dict, Optional, Tuple

import yaml

PKG_DIR = Path(__file__).resolve().parent
PROJ = PKG_DIR.parent
CONFIG_PATH = PKG_DIR / "config.yaml"
OUT_DIR = PKG_DIR / "out"
PROMPTS_DIR = PKG_DIR / "prompts"

_CONFIG_CACHE: Optional[Dict[str, Any]] = None


class LLMUnavailable(RuntimeError):
    """通道不可用（缺 key / 缺配置 / 网络失败）。调用方必须把它转成页面上的显式提示。"""


class LLMRejected(RuntimeError):
    """模型返回了，但没过 schema 或领域校验。"""


# ------------------------------------------------------------------ 配置
def config(reload: bool = False) -> Dict[str, Any]:
    global _CONFIG_CACHE
    if _CONFIG_CACHE is None or reload:
        if not CONFIG_PATH.is_file():
            raise LLMUnavailable("缺 llm/config.yaml")
        _CONFIG_CACHE = yaml.safe_load(CONFIG_PATH.read_text(encoding="utf-8")) or {}
    return _CONFIG_CACHE


def _load_env() -> None:
    """读项目根 .env（KEY=VALUE），已存在的环境变量优先，不覆盖。"""
    env = PROJ / ".env"
    if not env.is_file():
        return
    for line in env.read_text(encoding="utf-8", errors="ignore").splitlines():
        line = line.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        k, v = line.split("=", 1)
        k, v = k.strip(), v.strip().strip('"').strip("'")
        if k and k not in os.environ:
            os.environ[k] = v


def available() -> Tuple[bool, str]:
    """返回 (可用, 原因)。原因直接给页面用，必须是人话。"""
    try:
        cfg = config()
    except LLMUnavailable as exc:
        return False, str(exc)
    _load_env()
    key_env = str(cfg.get("api_key_env") or "DEEPSEEK_API_KEY")
    if not os.environ.get(key_env):
        return False, "缺 {}".format(key_env)
    if not str(cfg.get("base_url") or "").strip():
        return False, "缺 base_url"
    return True, "ok"


# ------------------------------------------------------------------ 校验
def _type_ok(value: Any, rule: str) -> bool:
    if rule == "str":
        return isinstance(value, str)
    if rule == "num":
        return isinstance(value, (int, float)) and not isinstance(value, bool)
    if rule == "int":
        return isinstance(value, int) and not isinstance(value, bool)
    if rule == "list":
        return isinstance(value, list)
    if rule == "dict":
        return isinstance(value, dict)
    if rule == "bool":
        return isinstance(value, bool)
    return True


def validate(data: Any, schema: Dict[str, Any], where: str = "root") -> None:
    """极简 schema 校验：{key: "str|num|int|list|dict|bool", ...}，值可为 dict 表示嵌套。

    schemas 里出现但 data 缺失 → reject；data 多出的键不视为错误（模型偶尔多给说明字段）。
    不做全量 JSON Schema，是因为依赖越少，这个通道越不可能因为环境崩掉。
    """
    if not isinstance(data, dict):
        raise LLMRejected("{}: 顶层不是对象".format(where))
    for key, rule in schema.items():
        if key not in data:
            raise LLMRejected("{}: 缺字段 {}".format(where, key))
        val = data[key]
        if isinstance(rule, dict):
            if not isinstance(val, dict):
                raise LLMRejected("{}: {} 应为对象".format(where, key))
            validate(val, rule, "{}.{}".format(where, key))
        elif isinstance(rule, list):
            if not isinstance(val, list):
                raise LLMRejected("{}: {} 应为数组".format(where, key))
            item_schema = rule[0] if rule and isinstance(rule[0], dict) else None
            if item_schema:
                for i, item in enumerate(val):
                    validate(item, item_schema, "{}.{}[{}]".format(where, key, i))
        elif not _type_ok(val, str(rule)):
            raise LLMRejected("{}: {} 类型应为 {}，实际 {}".format(
                where, key, rule, type(val).__name__))


# ------------------------------------------------------------------ 留痕
def _trace_path(skill: str) -> Path:
    day = datetime.now().strftime("%Y%m%d")
    d = OUT_DIR / day
    d.mkdir(parents=True, exist_ok=True)
    return d / "{}.json".format(skill)


def _trace(skill: str, record: Dict[str, Any]) -> Path:
    path = _trace_path(skill)
    hist = []
    if path.is_file():
        try:
            hist = json.loads(path.read_text(encoding="utf-8"))
            hist = hist if isinstance(hist, list) else [hist]
        except Exception:
            hist = []
    hist.append(record)
    path.write_text(json.dumps(hist, ensure_ascii=False, indent=1), encoding="utf-8")
    return path


# ------------------------------------------------------------------ 调用
def chat_json(
    skill: str,
    system: str,
    user: str,
    schema: Dict[str, Any],
    *,
    overrides: Optional[Dict[str, Any]] = None,
    retries: Optional[int] = None,
) -> Dict[str, Any]:
    """调用模型并要求返回 JSON，通过 schema 校验后返回 dict。

    失败三种：
      LLMUnavailable —— 通道不可用（调用方显示「AI 未启用 + 原因」）
      LLMRejected    —— 模型回了但没过校验（调用方显示「AI 输出未通过校验」，附原因）
      其它异常       —— 原样抛出，调用方自己兜

    注意：本函数**不会**在失败时返回任何兜底数据。要兜底只能由调用方显式实现。
    """
    ok, why = available()
    if not ok:
        raise LLMUnavailable(why)

    import requests

    cfg = config()
    merged = dict(cfg.get("defaults") or {})
    merged.update(((cfg.get("skills") or {}).get(skill) or {}))
    merged.update(overrides or {})

    base_url = str(cfg["base_url"]).rstrip("/")
    model = str(merged.get("model") or cfg.get("model") or "deepseek-chat")
    api_key = os.environ[str(cfg.get("api_key_env") or "DEEPSEEK_API_KEY")]
    timeout = float(merged.get("timeout") or 60)
    tries = int(retries if retries is not None else (merged.get("retries") or 2))

    payload = {
        "model": model,
        "messages": [{"role": "system", "content": system},
                     {"role": "user", "content": user}],
        "temperature": float(merged.get("temperature") or 0.2),
        "max_tokens": int(merged.get("max_tokens") or 4000),
        "response_format": {"type": "json_object"},
    }
    prompt_hash = hashlib.sha256(
        (system + "\x00" + user + "\x00" + model).encode("utf-8")).hexdigest()[:16]

    last_err: Optional[Exception] = None
    for attempt in range(tries + 1):
        started = time.time()
        try:
            resp = requests.post(
                base_url + "/chat/completions",
                headers={"Authorization": "Bearer " + api_key,
                         "Content-Type": "application/json"},
                json=payload, timeout=timeout)
            elapsed = int((time.time() - started) * 1000)
            if resp.status_code != 200:
                raise RuntimeError("HTTP {}: {}".format(
                    resp.status_code, resp.text[:200]))
            body = resp.json()
            raw = (body.get("choices") or [{}])[0].get("message", {}).get("content") or ""
            usage = body.get("usage") or {}
            try:
                data = json.loads(raw)
            except Exception as exc:
                raise LLMRejected("返回不是合法 JSON: {}".format(str(exc)[:80]))
            validate(data, schema, skill)
            _trace(skill, {"at": datetime.now().isoformat(timespec="seconds"),
                           "skill": skill, "model": model, "prompt_hash": prompt_hash,
                           "prompt_version": str(merged.get("prompt_version") or ""),
                           "attempt": attempt, "elapsed_ms": elapsed, "usage": usage,
                           "verdict": "passed", "data": data})
            return data
        except LLMRejected as exc:
            last_err = exc
            _trace(skill, {"at": datetime.now().isoformat(timespec="seconds"),
                           "skill": skill, "model": model, "prompt_hash": prompt_hash,
                           "attempt": attempt, "verdict": "rejected",
                           "reason": str(exc)[:400]})
            continue
        except Exception as exc:  # 网络 / HTTP / 解析
            last_err = exc
            _trace(skill, {"at": datetime.now().isoformat(timespec="seconds"),
                           "skill": skill, "model": model, "prompt_hash": prompt_hash,
                           "attempt": attempt, "verdict": "error",
                           "reason": str(exc)[:400]})
            if attempt < tries:
                time.sleep(1.5 * (attempt + 1))
            continue

    if isinstance(last_err, LLMRejected):
        raise LLMRejected(str(last_err))
    raise LLMUnavailable("调用失败（{} 次）：{}".format(
        tries + 1, str(last_err)[:160]))


def load_prompt(name: str) -> str:
    p = PROMPTS_DIR / "{}.md".format(name)
    if not p.is_file():
        raise LLMUnavailable("缺提示词 llm/prompts/{}.md".format(name))
    return p.read_text(encoding="utf-8")


if __name__ == "__main__":
    print(json.dumps({"available": available(), "config": config()},
                     ensure_ascii=False, indent=1))
