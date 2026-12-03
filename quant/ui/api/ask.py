"""看板 → dsh 的文件工单通道（路径 C）。

为什么要用文件，而不是 HTTP：
    dsh 的 agent 能力没有对外的 HTTP 入口 —— `GET /openclaw-bridge/v1/models`
    实测返回 404（插件未挂载），dsh 内核也没暴露「创建 agent 任务」的公开路由。
    而**磁盘是唯一不需要 dsh 配合的接口**：dsh 升级、换壳、重装，这条通道都不会坏。

协议（单向三态，看板只读不写 answer）：
    state/ask/<id>.json         看板写，dsh 读     {id, question, context, status:"pending"}
    state/ask/<id>.answer.json  dsh 写，看板读     {id, status:"done"|"failed", answer, finished_at}

为什么 answer 单独一个文件而不是就地改：
    dsh 侧可能是「读-处理-写」，如果就地改，看板在 dsh 处理期间会读到半截 JSON。
    两个文件各由一个写者负责，天然没有竞争。

安全约束：
    id 由服务端生成（时间戳 + 随机），且 get() 做严格格式校验 —— 防路径穿越。
    看板提交的 question 限长，避免把整页 HTML 塞进工单。
"""

from __future__ import annotations

import json
import os
import random
import re
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, List, Optional

PROJ = Path(__file__).resolve().parents[2]
ASK_DIR = PROJ / "state" / "ask"
# 消费者心跳放在工单目录**之外**：放进 ASK_DIR 会被 dsh 侧的 fs.watch 当成新工单事件，
# 心跳→扫描→心跳 自激，空转。这个坑记在这里，别再改回去。
CONSUMER_HB = ASK_DIR.parent / "ask_consumer.json"

_ID_RE = re.compile(r"^\d{8}-\d{6}-[0-9a-f]{4}$")
MAX_QUESTION = 2000
MAX_CONTEXT = 6000

# ── 多轮会话（2026-11-19 加）───────────────────────────────────────────────
# 为什么在服务端拼 prompt：
#   看板只该负责「哪些轮次算上下文」，怎么拼成 dsh 能读的一段话属于通道的事。
#   拼在 question 里而不是塞 context，是因为 dsh 侧只把 question 当任务正文喂给
#   agent（见 dsh-plugin/.../host.js 的 runAgent(ctx, skill, ticket.question, ...)），
#   塞在 context 里它不会主动去读。
MAX_HISTORY_TURNS = 6        # 完整携带的最近轮数
SUMMARY_CHARS = 60           # 更早轮次的摘要：每条截前 60 字
INLINE_ANSWER_CHARS = 800    # 单条回答在 prompt 里的上限，防止一条长答吃掉全部预算
CTX_BUDGET = MAX_QUESTION - 80  # 给【当前问题】与标题留的余量

# 可用的 agent 技能。必须与 dsh 插件 lib/agents.js 的 PROFILES 键一致——
# 两边对不上时，插件会回退到 ask（自由问答），不会报错，但上下文隔离就失效了。
# 所以这里做白名单校验：宁可明确拒绝，也不要静默降级到错误的 agent。
SKILLS = ("ask", "brief", "hypothesize", "tdx2dsl", "nl2strategy")

# ── 思考档位（2026-11-19 加）────────────────────────────────────────────────
# 为什么要有档位：看板不同功能对 dsh 的要求本来就不一样。
#   · 风控页问「这笔为什么被拦」→ 要秒回，深推等于没回；
#   · 参数页问「把 t_low 调到 0.26 会怎样」→ 必须深推连锁，快答就是害人。
# 同一个技能用同一套超时/深度，等于把这两种需求压成一种，必然有一边不满意。
#
# 档位是**工单级覆盖**，不是改技能画像：技能画像管「这个技能的默认性格」，
# 档位管「这一次任务要多少思考量」。所以档位只覆盖 depth/timeoutMs/maxTurns/emphasis，
# system 防线仍然由插件侧的 BUILTIN 决定，看板无法通过档位改坏防线。
MODES = {
    "fast": {
        "label": "快判",
        "depth": 1,
        "timeoutMs": 60000,
        "maxTurns": 6,
        "model": "",
        "emphasis": ("档位=快判：只给结论 + 最多 3 条依据（文件路径/字段/命令输出）。"
                     "不列备选、不做长篇推演、不铺陈背景；拿不准就直接说拿不准。"),
    },
    "standard": {
        "label": "标准",
        "depth": 2,
        "timeoutMs": 120000,
        "maxTurns": 12,
        "model": "",
        "emphasis": "档位=标准：先列证据（文件路径/字段），再下结论；结论放最前面 1-2 句。",
    },
    "deep": {
        "label": "深推",
        "depth": 3,
        "timeoutMs": 240000,
        "maxTurns": 20,
        "model": "",
        "emphasis": ("档位=深推：证据 → 自查（有没有编造数字/漏读文件）→ 结论 → 1 个备选方案及代价。"
                     "涉及参数时必须给连锁影响（会连带影响谁）与生效条件（改完要重跑什么）。"),
    },
}

# ── 意图 → (技能, 档位) ────────────────────────────────────────────────────
# 键与 ui/static/nav_common.js 的 PAGE_ASK_SLOT 一一对应（同一份页面语义），
# 这样「哪一页」就自动决定了「谁来回、想多深」，前端不必各写一遍。
# 第三列写理由，是为了以后有人问「为什么风控是快判」时不用翻聊天记录。
INTENTS = {
    "overview": ("brief", "deep", "总览研判要把一堆数字翻成能当天做决定的判断"),
    "risk": ("ask", "fast", "风控页问的是『这笔能不能过/为什么被拦』，迟到的答案没有价值"),
    "review": ("ask", "standard", "复盘归因要证据链，但不需要全量推演"),
    "params": ("ask", "deep", "参数是连锁的，改一个动一串，快答等于害人"),
    "mining": ("hypothesize", "deep", "因子挖掘要发散后收敛，必须给足思考和轮次"),
    "convert": ("tdx2dsl", "fast", "公式翻译零发散，想得越久越容易自由发挥"),
    "pitch": ("nl2strategy", "standard", "转译要读真源、给风险，但不必推演全市场"),
    "admin": ("ask", "fast", "控制台是排障第一站，要快"),
    "help": ("ask", "fast", "术语解释不需要翻文件，慢就是错"),
}


class AskError(ValueError):
    """工单参数不合法（ID 格式、内容超长）。"""


def _ensure() -> None:
    ASK_DIR.mkdir(parents=True, exist_ok=True)


def _new_id() -> str:
    return "{}-{:04x}".format(datetime.now().strftime("%Y%m%d-%H%M%S"),
                              random.randint(0, 0xFFFF))


def _atomic_write(path: Path, payload: Dict[str, Any]) -> None:
    """先写 .tmp 再 os.replace：看板可能在任何时刻读，不能让它看到半个文件。"""
    tmp = path.with_suffix(path.suffix + ".tmp")
    tmp.write_text(json.dumps(payload, ensure_ascii=False, indent=1), encoding="utf-8")
    os.replace(tmp, path)


def resolve(intent: Optional[str] = None, skill: Optional[str] = None,
            mode: Optional[str] = None) -> Dict[str, Any]:
    """把「哪一页 / 哪个技能 / 哪个档位」收敛成工单要带的三件事。

    优先级：显式 skill/mode > 意图表 > 兜底 ask。
    刻意不让前端必须传三样：前端只传 intent（页面名）就够了，
    少一个可选参数，就少一处「两边填得不一样」的机会。

    mode 为 None 时**不下发 profile**——意思是「沿用这个技能画像自己的深度」。
    这一点很重要：总览研判（brief）画像本身是 depth=3，若这里硬塞一个 standard
    反而把它降级了。档位只在「页面/用户明确要求」时才覆盖技能默认值。
    """
    it = (intent or "").strip()
    base_skill, base_mode = INTENTS[it][:2] if it in INTENTS else ("ask", None)
    s = (skill or "").strip() or base_skill
    if s not in SKILLS:
        raise AskError("未知技能 {!r}，可用：{}".format(s, ", ".join(SKILLS)))
    m = (mode or "").strip() or base_mode
    if m and m not in MODES:
        raise AskError("未知档位 {!r}，可用：{}".format(m, ", ".join(MODES)))
    spec = MODES.get(m) if m else None
    return {
        "intent": it if it in INTENTS else "",
        "skill": s,
        "mode": m or "",
        "mode_label": spec["label"] if spec else "跟随技能默认",
        "profile": {
            "depth": spec["depth"],
            "timeoutMs": spec["timeoutMs"],
            "maxTurns": spec["maxTurns"],
            "model": spec.get("model") or "",
            "emphasis": spec["emphasis"],
        } if spec else None,
    }


def create(question: str, context: Optional[Dict[str, Any]] = None,
           skill: Optional[str] = None, intent: Optional[str] = None,
           mode: Optional[str] = None) -> Dict[str, Any]:
    """看板提交一个问题，返回工单（含 id）。

    skill 决定由哪个 agent 处理：不同技能用不同会话，避免上下文互相污染；
    mode 决定这一次要想多深（fast/standard/deep），由 intent（页面）自动带出。
    """
    q = (question or "").strip()
    if not q:
        raise AskError("问题不能为空")
    if len(q) > MAX_QUESTION:
        raise AskError("问题过长（{} > {} 字符）".format(len(q), MAX_QUESTION))
    got = resolve(intent, skill, mode)
    ctx_raw = json.dumps(context or {}, ensure_ascii=False)
    if len(ctx_raw) > MAX_CONTEXT:
        raise AskError("上下文过大（{} > {} 字符）".format(len(ctx_raw), MAX_CONTEXT))

    _ensure()
    aid = _new_id()
    ticket = {
        "id": aid,
        "question": q,
        "skill": got["skill"],
        "intent": got["intent"],
        "mode": got["mode"],
        "mode_label": got["mode_label"],
        "profile": got["profile"],
        "context": context or {},
        "status": "pending",
        "created_at": datetime.now().isoformat(timespec="seconds"),
        # 给 dsh 侧的明确指令：告诉它该产出什么，避免它自由发挥
        "expects": ("一段中文分析，结论在前、证据在后；涉及数字必须注明来源字段"
                    if got["mode"] != "fast" else
                    "结论 + 最多 3 条依据；不列备选，不铺陈背景"),
    }
    _atomic_write(ASK_DIR / "{}.json".format(aid), ticket)
    return ticket


# ---------------------------------------------------------------- 多轮会话上下文
def _clip(text: Any, n: int) -> str:
    """压成单行并截断。摘要行必须短，否则「摘要」就成了第二份全文。"""
    s = " ".join(str(text or "").split())
    return s if len(s) <= n else s[: n - 1] + "…"


def compose_prompt(question: str, history: Optional[List[Dict[str, Any]]] = None,
                   older: Optional[List[Any]] = None,
                   session_id: Optional[str] = None,
                   turn: Optional[int] = None) -> str:
    """把多轮上下文拼进工单的 prompt。

    规则（与前端一致，两端都实现是为了「前端没带 session 时仍能拼」）：
      · 最近 6 轮（用户问 + dsh 答）完整带入，单条回答最多 800 字；
      · 更早的轮次只带一行摘要，问/答各截前 60 字；
      · 总长度受 MAX_QUESTION 约束——超了就把最老的完整轮降级成摘要，
        再超就截断，绝不让 dsh 收到超长工单。
    """
    q = str(question or "").strip()
    hist = [h for h in (history or [])
            if isinstance(h, dict) and (h.get("q") or h.get("a"))]
    olds = [str(x) for x in (older or []) if str(x or "").strip()]
    if not hist and not olds:
        return q

    # 前端理论上只传最近 6 轮；后端再兜一道，防止别的调用方把 20 轮塞进来。
    if len(hist) > MAX_HISTORY_TURNS:
        extra = hist[:-MAX_HISTORY_TURNS]
        hist = hist[-MAX_HISTORY_TURNS:]
        for i, h in enumerate(extra):
            olds.append("[第{}轮] 问：{} → 答：{}".format(
                h.get("n") or (i + 1),
                _clip(h.get("q"), SUMMARY_CHARS), _clip(h.get("a"), SUMMARY_CHARS)))

    head = "【会话上下文】"
    meta = []
    if session_id:
        meta.append("会话 {}".format(session_id))
    if turn:
        meta.append("第 {} 轮".format(turn))
    if meta:
        head += "（" + " · ".join(meta) + "）"

    # 完整轮从旧到新编号；编号优先用前端给的 n（保证跨端一致）
    blocks = []
    nums = []
    for i, h in enumerate(hist):
        n = h.get("n") or (i + 1)
        nums.append(n)
        blocks.append("第{}轮 问：{}\n第{}轮 答：{}".format(
            n, _clip(h.get("q"), INLINE_ANSWER_CHARS),
            n, _clip(h.get("a"), INLINE_ANSWER_CHARS)))

    tail_budget = len(head) + len("\n【当前问题】\n") + len(q) + 2
    # 超预算：最老的完整轮降级为摘要，直到装得下
    while blocks and tail_budget + sum(len(b) + 1 for b in blocks) > CTX_BUDGET:
        h = hist.pop(0)
        n = nums.pop(0)
        blocks.pop(0)
        olds.append("[第{}轮] 问：{} → 答：{}".format(
            n, _clip(h.get("q"), SUMMARY_CHARS), _clip(h.get("a"), SUMMARY_CHARS)))

    parts = [head]
    if blocks:
        parts.append("\n".join(blocks))
    if olds:
        parts.append("（更早轮次摘要）\n" + "\n".join("- " + _clip(x, SUMMARY_CHARS * 2 + 6)
                                                    for x in olds))
    body = "\n\n".join(parts)

    # 极端情况（单轮答案就超长）：硬截上下文，保住当前问题
    overflow = len(body) + tail_budget - MAX_QUESTION
    if overflow > 0:
        body = body[: max(0, len(body) - overflow - 1)] + "…"
    return body + "\n\n【当前问题】\n" + q


def create_turn(question: str, context: Optional[Dict[str, Any]] = None,
                skill: Optional[str] = None, intent: Optional[str] = None,
                mode: Optional[str] = None, session_id: Optional[str] = None,
                turn: Optional[int] = None,
                history: Optional[List[Dict[str, Any]]] = None,
                older: Optional[List[Any]] = None,
                client_id: Optional[str] = None) -> Dict[str, Any]:
    """带会话信息的工单：拼 prompt → 复用 create() → 回写 session_id/turn。

    刻意不改进 create()：那条路径被自检与旧前端依赖，签名与落盘结构都不能动。
    这里只是「create + 两个字段」，坏掉也影响不到单次问答。

    client_id 是前端给这一条提问的稳定 id：排队重投时若上一次其实已经落盘
    （只是响应丢了），这里直接返回原工单，避免「重试变重复」。
    """
    q = str(question or "").strip()
    if client_id:
        for row in list_recent(50):
            if row.get("client_id") == client_id:
                return row
    ctx = dict(context or {})
    # history/older 已经拼进 prompt 了，再留在 context 里只会让工单体积翻倍
    ctx.pop("history", None)
    ctx.pop("older", None)
    prompt = compose_prompt(q, history, older, session_id, turn)
    ticket = create(prompt, ctx, skill=skill, intent=intent, mode=mode)
    ticket["session_id"] = str(session_id or "")
    ticket["turn"] = int(turn or 1)
    ticket["client_id"] = str(client_id or "")
    ticket["question_raw"] = q
    ticket["history_turns"] = len([h for h in (history or []) if isinstance(h, dict)])
    # create() 已落盘一次，这里补字段后原子重写，避免出现「有 id 没 session_id」的中间态
    _atomic_write(ASK_DIR / "{}.json".format(ticket["id"]), ticket)
    return ticket


def get(ask_id: str) -> Dict[str, Any]:
    """查工单状态与答案。id 不合法直接拒（防路径穿越）。"""
    if not _ID_RE.match(ask_id or ""):
        raise AskError("工单 ID 格式不合法")
    path = ASK_DIR / "{}.json".format(ask_id)
    if not path.is_file():
        raise AskError("工单不存在：{}".format(ask_id))
    ticket = json.loads(path.read_text(encoding="utf-8"))

    ans_path = ASK_DIR / "{}.answer.json".format(ask_id)
    if ans_path.is_file():
        try:
            ans = json.loads(ans_path.read_text(encoding="utf-8"))
            ticket["status"] = ans.get("status") or "done"
            ticket["answer"] = ans.get("answer")
            ticket["finished_at"] = ans.get("finished_at")
            ticket["answer_model"] = ans.get("model")
        except Exception as exc:
            ticket["status"] = "failed"
            ticket["answer"] = "答案文件损坏：{}".format(exc)
    else:
        ticket.setdefault("status", "pending")
        ticket.setdefault("answer", None)

    ticket["waiting_seconds"] = _waiting_seconds(ticket)
    return ticket


def _waiting_seconds(ticket: Dict[str, Any]) -> Optional[int]:
    """排队多久了。前端据此提示「dsh 可能没开着」。"""
    try:
        started = datetime.fromisoformat(str(ticket.get("created_at")))
        end = (datetime.fromisoformat(str(ticket["finished_at"]))
               if ticket.get("finished_at") else datetime.now())
        return max(0, int((end - started).total_seconds()))
    except Exception:
        return None


def list_recent(limit: int = 20) -> List[Dict[str, Any]]:
    """最近的工单（新的在前），供控制台列表用。"""
    _ensure()
    rows: List[Dict[str, Any]] = []
    for p in sorted(ASK_DIR.glob("*.json"), reverse=True):
        if p.name.endswith(".answer.json") or p.name.endswith(".tmp"):
            continue
        # 「_」开头是通道自身的元数据（消费者心跳等），不是工单
        if p.name.startswith("_"):
            continue
        try:
            t = json.loads(p.read_text(encoding="utf-8"))
        except Exception:
            continue
        aid = str(t.get("id") or "")
        ans = ASK_DIR / "{}.answer.json".format(aid)
        t["status"] = "pending"
        if ans.is_file():
            t["status"] = "done"
        rows.append(t)
        if len(rows) >= limit:
            break
    return rows


def _beat_as_utc(raw: Any) -> datetime:
    """把心跳时间归一成 aware 的 UTC datetime；解析不了就抛，绝不静默兜底。

    为什么必须归一：dsh 插件写的是带 Z 的 UTC（`...Z`），`fromisoformat` 在
    3.11+ 会返回 aware；而 `datetime.now()` 是 naive，两者相减直接 TypeError。
    旧实现用 `except: pass` 吞掉，age=None → alive=False，于是「消费者其实在线」
    被误判成离线，dsh 提问永远等不到应答。这里统一按 UTC-aware 比较。

    · 带 Z / 带偏移：解析后 astimezone(UTC) 归一；
    · 不带时区（naive，旧写入方/自检会这样写）：按本机时区解释后转 UTC
      （等价于旧 `datetime.now()` 的语义），避免把 naive 硬当 UTC 造成 8 小时偏差。
    """
    s = str(raw or "").strip()
    if not s:
        raise ValueError("beat_at 为空")
    # 3.11 以下 fromisoformat 不认 Z，显式换成 +00:00 兼容
    if s.endswith("Z"):
        s = s[:-1] + "+00:00"
    ts = datetime.fromisoformat(s)
    if ts.tzinfo is None:
        # naive：按本机时区解释，再转 UTC（astimezone 对 naive 默认用本地时区）
        return ts.astimezone(timezone.utc)
    return ts.astimezone(timezone.utc)


def consumer_status() -> Dict[str, Any]:
    """dsh 侧工单消费者是否在线。

    为什么要有这个：工单通道唯一会「静默失效」的地方，就是 dsh 里的消费者没起来
    （插件没加载 / dsh 没开）。此前看板只能说「pending 不降 = 可能没消费者」，
    是猜。现在插件每次扫完都写心跳，看板直接读心跳，在线就是在线。

    三态：alive=True 在线 / False 心跳过期（离线）/ None 时间格式算不出来（未知）。
    「算不出来」绝不能写成「离线」——那是把通道缺陷伪装成 dsh 没开，误导排障。
    """
    if not CONSUMER_HB.is_file():
        return {"alive": False, "mode": "unknown", "age_s": None, "pid": None,
                "note": "无心跳文件：dsh 侧消费者从未启动（或插件未加载）"}
    try:
        hb = json.loads(CONSUMER_HB.read_text(encoding="utf-8"))
    except Exception as exc:
        return {"alive": False, "mode": "unknown", "age_s": None, "pid": None,
                "note": "心跳文件损坏：{}".format(exc)}

    raw = hb.get("beat_at")
    try:
        ts = _beat_as_utc(raw)
        age = max(0, int((datetime.now(timezone.utc) - ts).total_seconds()))
    except Exception as exc:
        # 不许再 `except: pass`：解析失败是「未知」，不是「离线」，且要带原文。
        return {"alive": None, "mode": hb.get("mode"), "age_s": None,
                "pid": hb.get("pid"), "processed": hb.get("processed"),
                "last_event_at": hb.get("last_event_at"),
                "note": "心跳时间格式无法解析：{}（{}）".format(raw, exc)}

    # 30 秒没心跳就当离线：watch 模式下只有事件才写心跳，所以插件会每 20 秒补一次
    alive = age <= 30
    return {"alive": alive, "mode": hb.get("mode"), "age_s": age,
            "pid": hb.get("pid"), "processed": hb.get("processed"),
            "last_event_at": hb.get("last_event_at"),
            "note": "" if alive else "心跳已过期（{}s）→ dsh 可能已关闭或插件未加载".format(age)}


def summary() -> Dict[str, Any]:
    """通道健康度：给控制台显示「dsh 有没有在处理工单」。"""
    rows = list_recent(50)
    pending = sum(1 for r in rows if r["status"] == "pending")
    cs = consumer_status()
    return {
        "channel": "file-ticket",
        "dir": str(ASK_DIR),
        "dir_exists": ASK_DIR.is_dir(),
        "recent": len(rows),
        "pending": pending,
        "consumer": cs,
        "note": ("消费者在线（{}）".format(cs.get("mode") or "?")
                 if cs["alive"] is True else
                 ("状态未知：{}".format(cs.get("note")) if cs["alive"] is None else
                  "离线：{}。工单会存着，dsh 一开就立刻排空——不会丢，但不会及时".format(cs.get("note")))),
    }


# ---------------------------------------------------------------- 端点入口
# 这两个函数是给 server.py 的 ADAPTERS / POST_ADAPTERS 用的，
# 放在这里而不是写进 server.py：路由表已经够长，业务逻辑不该再往里塞。

def handle_get(params: Optional[Dict[str, Any]] = None) -> Dict[str, Any]:
    """GET /api/ask            → 最近工单列表 + 通道健康度
       GET /api/ask?id=<id>    → 单张工单的状态与答案
    """
    params = params or {}
    aid = str(params.get("id") or "").strip()
    if aid:
        return get(aid)
    return {"items": list_recent(int(params.get("limit") or 20)),
            "summary": summary(),
            "intents": [{"intent": k, "skill": v[0], "mode": v[1], "why": v[2]}
                        for k, v in INTENTS.items()],
            "modes": [{"mode": k, "label": v["label"], "depth": v["depth"],
                       "timeout_ms": v["timeoutMs"], "max_turns": v["maxTurns"]}
                      for k, v in MODES.items()]}


def handle_create(params: Optional[Dict[str, Any]] = None,
                  payload: Optional[Dict[str, Any]] = None) -> Dict[str, Any]:
    """POST /api/ask {question, context, intent|skill, mode} → 建工单，返回 id 供前端轮询。

    2026-11-19 扩展：请求里带 session_id / turn / history / older 时走 create_turn
    （多轮会话）；一个都不带时仍走原来的 create，老前端与自检的行为一字不变。
    """
    payload = payload or {}
    q = payload.get("question") or (params or {}).get("question")
    context = payload.get("context")
    if context is not None and not isinstance(context, dict):
        raise AskError("context 必须是对象")
    pick = lambda k: payload.get(k) or (params or {}).get(k)  # noqa: E731

    sid = pick("session_id")
    turn = pick("turn")
    hist = payload.get("history")
    older = payload.get("older")
    if isinstance(context, dict):
        # 前端把 history 放在 context 里（「作为 context 传后端」）；
        # 顶层字段优先，方便脚本/自检直接调。
        if hist is None:
            hist = context.get("history")
        if older is None:
            older = context.get("older")
    if sid or turn or hist or older:
        if hist is not None and not isinstance(hist, list):
            raise AskError("history 必须是数组")
        if older is not None and not isinstance(older, list):
            raise AskError("older 必须是数组")
        return create_turn(str(q or ""), context, skill=pick("skill"),
                           intent=pick("intent"), mode=pick("mode"),
                           session_id=sid, turn=turn, history=hist, older=older,
                           client_id=pick("client_id"))

    return create(str(q or ""), context,
                  skill=pick("skill"), intent=pick("intent"), mode=pick("mode"))


# ---------------------------------------------------------------- 自检
def selftest(verbose: bool = True) -> tuple[int, int]:
    """档位与意图的自检。不写 state/ask（用临时目录），不动真工单。

    防的失效：档位表写了但没接进工单、页面意图与 INTENTS 键对不上、
    快判被悄悄升级成深推（或反过来），以及「技能默认深度被档位误降级」。
    """
    import tempfile

    global ASK_DIR, CONSUMER_HB
    ok = bad = 0

    def chk(name: str, cond: bool, detail: str = "") -> None:
        nonlocal ok, bad
        if cond:
            ok += 1
            if verbose:
                print(f"[PASS] {name}" + (f" — {detail}" if detail else ""))
        else:
            bad += 1
            print(f"[FAIL] {name}" + (f" — {detail}" if detail else ""))

    old_dir, old_hb = ASK_DIR, CONSUMER_HB
    tmp = Path(tempfile.mkdtemp(prefix="njq-ask-"))
    ASK_DIR = tmp / "ask"
    CONSUMER_HB = tmp / "ask_consumer.json"
    try:
        # ① 意图表 → (skill, mode) 必须与页面语义一致
        want = {"overview": ("brief", "deep"), "risk": ("ask", "fast"),
                "params": ("ask", "deep"), "convert": ("tdx2dsl", "fast"),
                "mining": ("hypothesize", "deep"), "pitch": ("nl2strategy", "standard")}
        for k, (s, m) in want.items():
            got = resolve(intent=k)
            chk(f"意图 {k} → {s}/{m}", (got["skill"], got["mode"]) == (s, m),
                f"{got['skill']}/{got['mode']}")

        # ② 不给 intent 时不下发 profile（否则会降级技能自己的深度）
        chk("无意图不下发 profile", resolve(skill="brief")["profile"] is None,
            str(resolve(skill="brief")["mode"]))
        chk("显式 mode 覆盖意图", resolve(intent="risk", mode="deep")["mode"] == "deep")

        # ③ 三个档位的思考量必须单调（快 < 标准 < 深）
        d = [MODES[m]["depth"] for m in ("fast", "standard", "deep")]
        t = [MODES[m]["timeoutMs"] for m in ("fast", "standard", "deep")]
        chk("档位深度单调", d == sorted(d) and len(set(d)) == 3, str(d))
        chk("档位超时单调", t == sorted(t) and len(set(t)) == 3, str(t))

        # ④ 工单必须把档位落盘（dsh 侧读的是文件，不是内存）
        tk = create("自检问题", {"page": "/d"}, intent="risk")
        chk("工单带 intent/mode", (tk["intent"], tk["mode"]) == ("risk", "fast"),
            f"{tk['intent']}/{tk['mode']}")
        chk("工单带 profile.depth", (tk.get("profile") or {}).get("depth") == 1,
            str((tk.get("profile") or {}).get("depth")))
        disk = json.loads((ASK_DIR / f"{tk['id']}.json").read_text(encoding="utf-8"))
        chk("落盘工单与返回一致", disk.get("mode") == tk["mode"] and disk.get("profile") == tk["profile"])

        # ⑤ 异常输入要明确拒绝，不能静默降级（降级成错误 agent 比报错更难查）
        for bad_kw, label in (({"skill": "nope"}, "未知技能"),
                              ({"mode": "ultra"}, "未知档位")):
            try:
                resolve(**bad_kw)
                chk(f"拒绝{label}", False, "没有抛错")
            except AskError:
                chk(f"拒绝{label}", True)

        # ⑥ 离线要如实报离线；心跳新就报在线
        st = consumer_status()
        chk("无心跳报离线", st["alive"] is False and "心跳" in (st.get("note") or ""), st.get("note", ""))
        import datetime as _dt
        CONSUMER_HB.write_text(json.dumps({
            "pid": 1, "mode": "watch", "beat_at": _dt.datetime.now().isoformat(timespec="seconds"),
            "handled": 3, "inflight": 0}), encoding="utf-8")
        st2 = consumer_status()
        chk("心跳新报在线", st2["alive"] is True and st2["mode"] == "watch", str(st2.get("age_s")))

        # ⑦ 元数据文件不能被当成工单（_consumer.json 曾放在此目录，前车之鉴）
        (ASK_DIR / "_meta.json").write_text('{"x":1}', encoding="utf-8")
        ids = [r.get("id") for r in list_recent(50)]
        chk("列表忽略 _ 前缀", "_meta" not in ids, str(ids[:3]))
    finally:
        ASK_DIR, CONSUMER_HB = old_dir, old_hb
        try:
            import shutil
            shutil.rmtree(tmp, ignore_errors=True)
        except Exception:
            pass

    if verbose:
        print(f"\n合计 PASS {ok} / FAIL {bad}")
    return ok, bad


def selftest_beat(verbose: bool = True) -> tuple[int, int]:
    """HR-66 心跳时区三反例自测（不写真实 state/ask）。

    跑法：`python ui/api/ask.py --beat`（或 `python ui/api/ask_selftest.py`）。
    反例①②③分别锁住：aware-Z 在线 / naive 不误判 / 缺失 beat 报「未知」不报「离线」。
    另加「5 分钟前 UTC+Z 必须判离线」，防止修时区时把过期心跳一起放过。
    """
    import tempfile

    global CONSUMER_HB
    ok = bad = 0

    def chk(name: str, cond: bool, detail: str = "") -> None:
        nonlocal ok, bad
        if cond:
            ok += 1
            if verbose:
                print(f"[PASS] {name}" + (f" — {detail}" if detail else ""))
        else:
            bad += 1
            print(f"[FAIL] {name}" + (f" — {detail}" if detail else ""))

    def utc_iso(seconds_ago: int) -> str:
        t = datetime.now(timezone.utc).timestamp() - seconds_ago
        return datetime.fromtimestamp(t, timezone.utc).isoformat(
            timespec="seconds").replace("+00:00", "Z")

    old_hb = CONSUMER_HB
    tmp = Path(tempfile.mkdtemp(prefix="njq-ask-beat-"))
    CONSUMER_HB = tmp / "ask_consumer.json"
    try:
        # ① aware-Z 心跳（dsh 插件真实写法）刚写过 → 必须在线
        CONSUMER_HB.write_text(json.dumps({
            "pid": 7, "mode": "watch", "beat_at": utc_iso(0)}), encoding="utf-8")
        s1 = consumer_status()
        chk("反例① aware-Z 心跳判在线", s1["alive"] is True and s1["age_s"] is not None,
            json.dumps(s1, ensure_ascii=False))

        # ② naive 心跳（旧写入方）刚写过 → 也不能误判离线
        CONSUMER_HB.write_text(json.dumps({
            "pid": 7, "mode": "watch",
            "beat_at": datetime.now().isoformat(timespec="seconds")}), encoding="utf-8")
        s2 = consumer_status()
        chk("反例② naive 心跳不误判离线", s2["alive"] is True and s2["age_s"] is not None,
            json.dumps(s2, ensure_ascii=False))

        # ③ 缺失 beat_at → alive=None + 明确 note，不许当成离线
        CONSUMER_HB.write_text(json.dumps({"pid": 7, "mode": "watch"}), encoding="utf-8")
        s3 = consumer_status()
        chk("反例③ 缺失 beat 报未知不报离线",
            s3["alive"] is None and "无法解析" in (s3.get("note") or ""),
            json.dumps(s3, ensure_ascii=False))

        # ④ 5 分钟前的 UTC+Z → 必须离线（修时区不能连带放过过期心跳）
        CONSUMER_HB.write_text(json.dumps({
            "pid": 7, "mode": "watch", "beat_at": utc_iso(300)}), encoding="utf-8")
        s4 = consumer_status()
        chk("反例④ 5分钟前UTC+Z判离线", s4["alive"] is False and (s4["age_s"] or 0) >= 295,
            json.dumps(s4, ensure_ascii=False))

        # ⑤ 格式损坏的 beat → 同上，note 必须带原文
        CONSUMER_HB.write_text(json.dumps({
            "pid": 7, "mode": "watch", "beat_at": "not-a-time"}), encoding="utf-8")
        s5 = consumer_status()
        chk("反例⑤ 坏格式带原文",
            s5["alive"] is None and "not-a-time" in (s5.get("note") or ""),
            json.dumps(s5, ensure_ascii=False))
    finally:
        CONSUMER_HB = old_hb
        try:
            import shutil
            shutil.rmtree(tmp, ignore_errors=True)
        except Exception:
            pass

    if verbose:
        print(f"\n合计 PASS {ok} / FAIL {bad}")
    return ok, bad


def selftest_session(verbose: bool = True) -> tuple[int, int]:
    """多轮会话上下文的独立自检（不写真实 state/ask）。

    为什么不塞进 selftest()：那个函数是验收基线（18 项），新增项会改变尾行数字。
    多轮是新能力，单独一套用例，跑法：`python -m ui.api.ask --session`。
    """
    import tempfile

    global ASK_DIR, CONSUMER_HB
    ok = bad = 0

    def chk(name: str, cond: bool, detail: str = "") -> None:
        nonlocal ok, bad
        if cond:
            ok += 1
            if verbose:
                print(f"[PASS] {name}" + (f" — {detail}" if detail else ""))
        else:
            bad += 1
            print(f"[FAIL] {name}" + (f" — {detail}" if detail else ""))

    old_dir, old_hb = ASK_DIR, CONSUMER_HB
    tmp = Path(tempfile.mkdtemp(prefix="njq-ask-sess-"))
    ASK_DIR = tmp / "ask"
    CONSUMER_HB = tmp / "ask_consumer.json"
    try:
        # ① 无上下文时不加壳，保持单次问答的 prompt 原样
        chk("无上下文不包装 prompt", compose_prompt("裸问题") == "裸问题")

        # ② 7 轮 → 最近 6 轮完整 + 最老 1 条摘要（问/答各 60 字内）
        hist = [{"n": i + 1, "q": "问题{}".format(i + 1) * 3,
                 "a": "回答{}".format(i + 1) * 3} for i in range(7)]
        p = compose_prompt("当前问题", hist)
        chk("上下文含当前问题标记", "【当前问题】" in p and p.rstrip().endswith("当前问题"), str(len(p)))
        chk("最近 6 轮完整带入", "第7轮 问：" in p and "第2轮 问：" in p and "第1轮 问：" not in p,
            "第7轮={} 第1轮={}".format("第7轮 问：" in p, "第1轮 问：" in p))
        chk("最老一轮降级摘要", "（更早轮次摘要）" in p and "[第1轮] 问：" in p, p[:60])

        # ③ 超长 history 必须仍 ≤ MAX_QUESTION（不能拿超长工单灌 dsh）
        big = [{"n": i + 1, "q": "问" * 900, "a": "答" * 5000} for i in range(6)]
        p2 = compose_prompt("短问题", big)
        chk("超长上下文被压到上限内", len(p2) <= MAX_QUESTION, "len={}".format(len(p2)))

        # ④ 工单必须落 session_id / turn / 原始问题，且历史不重复存进 context
        tk = create_turn("第二问", {"page": "/d", "history": hist},
                         intent="risk", session_id="s-demo", turn=2,
                         history=hist[:2], older=["旧问题 → 旧回答"])
        chk("工单带 session_id", tk.get("session_id") == "s-demo", str(tk.get("session_id")))
        chk("工单带 turn", tk.get("turn") == 2, str(tk.get("turn")))
        chk("工单保留原始问题", tk.get("question_raw") == "第二问", str(tk.get("question_raw")))
        chk("上下文已拼进 prompt", "【会话上下文】" in tk["question"], tk["question"][:40])
        chk("history 不重复留在 context", "history" not in tk.get("context", {}),
            str(sorted(tk.get("context", {}).keys())))

        disk = json.loads((ASK_DIR / "{}.json".format(tk["id"])).read_text(encoding="utf-8"))
        chk("session_id/turn 已落盘", disk.get("session_id") == "s-demo" and disk.get("turn") == 2)
        chk("工单档位仍来自意图表", (disk.get("intent"), disk.get("mode")) == ("risk", "fast"),
            "{}/{}".format(disk.get("intent"), disk.get("mode")))

        # ⑤ 老路径 create() 一个字段都不该多
        legacy = create("老问题", {"page": "/d"}, intent="risk")
        chk("create() 未掺入会话字段", "session_id" not in legacy and "turn" not in legacy,
            str(sorted(legacy.keys()))[:80])

        # ⑥ handle_create 无新字段时走老路，有新字段时才走多轮
        r1 = handle_create(None, {"question": "老调用", "intent": "risk"})
        chk("handle_create 老请求不变", "session_id" not in r1 and r1.get("question") == "老调用")
        r2 = handle_create(None, {"question": "新调用", "intent": "risk",
                                  "session_id": "s-1", "turn": 3})
        chk("handle_create 新请求走多轮", r2.get("session_id") == "s-1" and r2.get("turn") == 3)

        # ⑦ 排队重投的幂等：同一个 client_id 不能变成两张工单
        n_before = len(list_recent(50))
        a1 = create_turn("重投问题", intent="risk", session_id="s-dup", turn=1,
                         client_id="c-dup-1")
        a2 = create_turn("重投问题", intent="risk", session_id="s-dup", turn=1,
                         client_id="c-dup-1")
        chk("同 client_id 重投不重复建单",
            a1["id"] == a2["id"] and a2.get("client_id") == "c-dup-1",
            "{} vs {}".format(a1["id"], a2["id"]))
        chk("重投后工单数只增一张", len(list_recent(50)) == n_before + 1,
            "{} -> {}".format(n_before, len(list_recent(50))))
    finally:
        ASK_DIR, CONSUMER_HB = old_dir, old_hb
        try:
            import shutil
            shutil.rmtree(tmp, ignore_errors=True)
        except Exception:
            pass

    if verbose:
        print(f"\n合计 PASS {ok} / FAIL {bad}")
    return ok, bad


if __name__ == "__main__":
    import sys as _sys
    try:
        _sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    except Exception:
        pass
    if "--session" in _sys.argv:
        _ok, _bad = selftest_session()
    elif "--beat" in _sys.argv:
        _ok, _bad = selftest_beat()
    elif "--selftest" in _sys.argv:
        # 任务卡验收入口：基线 18 项 + HR-66 心跳三反例一起跑
        a, b = selftest()
        c, d = selftest_beat()
        _ok, _bad = a + c, b + d
    else:
        _ok, _bad = selftest()
    _sys.exit(1 if _bad else 0)
