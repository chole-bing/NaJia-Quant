# -*- coding: utf-8 -*-
"""A/B/C/D/E 五屏「动作类」端点的真实接线（17 条里的 13 条）。

背景：为什么这批端点长期是假数
------------------------------
`ui/api/stubs.py` 里这批函数是**内存状态机**（`SESS[...]`）：
点「提交任务」就在内存里造一个 `T-20261116-01`，点「开始跑」就把
`used_backtests += 30`，点「出包」就返回 `P20261116-B-0001` 和
`pass_rate=0.75` —— 全都是编的。真实链路根本没有这些"任务对象"：
A 侧落盘的是 `runs/RUN-00x/` + `ledger.duckdb` 的 trial，B 侧是
`b/work/<formula_hash>/` 的阶段产物，C 侧是 `c/packages/`，E 侧是 `e/e.db`。

项目的既定纪律是「读不到就说读不到，不编数」，所以这里分两类处理：

**第一类 · 有真函数，直接调**
| 端点 | 真函数 | 说明 |
|---|---|---|
| `e/lock` | `e.intervene.queue.lock_set` / `lock_get` | 冻结干预是红线动作，必须落库 + 留 operator |
| `e/approve` | `e.intervene.queue.approve` | 该函数内部就强制 `operator`，否则抛 `E_HUMAN_REQUIRED` |
| `e/import` | `e.ingest.paper.ingest` | paper 通道一步到位：找 orders → 模拟成交 → 返回三件套（不写库） |

**第二类 · 没有执行入口，如实说「未接线」+ 给出真实入口**
`a/run` `a/stop` `a/task` `a/finalize` `b/parse` `b/translate` `b/verify`
`b/package` `c/draft` `c/answer` `c/mode` `c/finalize` `d/liquidate`

这些动作在本项目里**由命令行/调度器完成**（`python -m d.pipeline`、
`python -m b.batch run`、`python -m c.build --package` …），没有 HTTP 执行器。
返回 `error_code=NOT_WIRED` + `real_entry`（该跑哪条命令），
`_source=empty` 让前端显示空态而不是假成功。**这比返回编造的成功更诚实**：
审计问「这个包是谁出的」时，答案必须是 `c.build` 的产物，不能是内存里那个 `P2026...-B-0001`。

`a/form` 是 GET 只读，直接读真源（d/config.yaml 的参数表 + data/_split.yaml 的切分点）。
"""
from __future__ import annotations

from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

QUANT = Path(__file__).resolve().parents[2]


# ---------------------------------------------------------------- 通用
def _submit(key: str, params: Optional[Dict[str, Any]],
            payload: Optional[Dict[str, Any]]) -> Dict[str, Any]:
    """13 个动作的统一提交口：转给 `api/jobs.py` 起真实子进程。

    返回 job_id 后前端轮询 `GET /api/job/<id>`。409（同一动作在跑 / kh 被占）
    由 `jobs.ActionError.http` 带出来，`ui/server.py` 会按它回真实 HTTP 状态码。
    """
    from api import jobs
    try:
        r = jobs.submit(key, params or {}, payload or {})
    except jobs.ActionError as exc:
        return {
            "ok": False, "error_code": exc.code, "_source": "empty",
            "action": key, "http": exc.http, "message": exc.message,
        }
    return {
        "ok": True, "_source": "real", "action": key,
        "job_id": r["job_id"], "status": r.get("status"),
        "started_at": r.get("started_at"), "timeout": r.get("timeout"),
        "log_path": r.get("out_log"),
        "message": f"{key} 已提交：job_id={r['job_id']}（GET /api/job/<id> 查状态）",
        "message_extra": r.get("message") or "",
    }


def _e_conn():
    from e import store as ES
    return ES.connect()


def _db_error(exc: BaseException) -> Dict[str, Any]:
    return {
        "ok": False,
        "error_code": "E_DB_UNAVAILABLE",
        "_source": "empty",
        "message": f"e/e.db 打开失败：{type(exc).__name__}: {exc}",
        "real_entry": "python -m e.run_daily（或检查 e/e.db 是否被占用）",
    }


# ---------------------------------------------------------------- A 屏
def adapt_a_form(params: Optional[Dict[str, Any]] = None) -> Dict[str, Any]:
    """`GET /api/a/form`：参数表单初值 = d/config.yaml 真源 + data/_split.yaml 切分点。

    原来 stub 里那套 `pool_size=62` / `seg1="2019–2021"` 是写死的样例，
    与 d/config.yaml 实际值无关；改过参数后表单仍显示旧样例，等于骗人。
    """
    from api import config_bridge as cb
    from d import data_root as dr

    srcs, err = cb.read_config_yaml()
    fields: List[Dict[str, Any]] = []
    for path, view in sorted((srcs or {}).items()):
        fields.append({
            "key": str(view.get("key") or path),
            "label": str(view.get("label") or path),
            "type": "number",
            "value": view.get("value"),
            "disp": view.get("disp"),
            "help": str(view.get("doc") or view.get("desc") or ""),
            "src": path,
            "tier": view.get("tier"),
            "readonly": True,
        })
    try:
        cut = dr.cutover_date()
    except Exception as exc:                                    # noqa: BLE001
        cut = None
        err = err or f"切分点读取失败：{exc}"

    groups = [{
        "key": "split",
        "title": "一、训练 / 测试切分（唯一真源 data/_split.yaml）",
        "fields": [{
            "key": "cutover_date",
            "label": "切分点",
            "type": "text",
            "value": cut,
            "help": "dev 模式的数据读取上限。改动必须走 d.data_root.set_cutover()，"
                    "会自动追加 data/_split_history.csv 留痕（手改 yaml 不留痕，验收时对不上）",
            "readonly": True,
        }],
    }, {
        "key": "params",
        "title": f"二、当前生效参数（d/config.yaml，共 {len(fields)} 项，只读）",
        "fields": fields,
    }]

    return {
        "_source": "real" if srcs else "empty",
        "locked": False,
        "lock_notice": "参数锁定发生在 RUN 开跑那一刻（params_locked_at 落台账），"
                       "锁在后端判定，不靠界面置灰。此处只展示当前生效值。",
        "groups": groups,
        "note": err or "参数值来自 d/config.yaml 真源；切分点来自 data/_split.yaml。",
        "_adapter": "config_bridge.read_config_yaml + d.data_root.cutover_date",
    }


def post_a_task(params: Optional[Dict[str, Any]] = None,
                payload: Optional[Dict[str, Any]] = None) -> Dict[str, Any]:
    """`POST /api/a/task`：跑九步计划（d.pipeline --dry-run），真实子进程。"""
    return _submit("a/task", params, payload)


def post_a_run(params: Optional[Dict[str, Any]] = None,
               payload: Optional[Dict[str, Any]] = None) -> Dict[str, Any]:
    """`POST /api/a/run`：真跑 `python -m d.pipeline --as-of <date>`（900s，独占 kh）。"""
    return _submit("a/run", params, payload)


def post_a_stop(params: Optional[Dict[str, Any]] = None,
                payload: Optional[Dict[str, Any]] = None) -> Dict[str, Any]:
    """`POST /api/a/stop`：真的杀 a/run 的进程树；没在跑就如实说没有。"""
    return _submit("a/stop", params, payload)


def post_a_finalize(params: Optional[Dict[str, Any]] = None,
                    payload: Optional[Dict[str, Any]] = None) -> Dict[str, Any]:
    """`POST /api/a/finalize`：出 official 包（c.build，与 c/finalize 同一条链路）。"""
    return _submit("a/finalize", params, payload)


# ---------------------------------------------------------------- B 屏
def post_b_parse(params: Optional[Dict[str, Any]] = None,
                 payload: Optional[Dict[str, Any]] = None) -> Dict[str, Any]:
    """`POST /api/b/parse`：`python -m b.batch ingest`（inbox 新源码入库）。"""
    return _submit("b/parse", params, payload)


def post_b_translate(params: Optional[Dict[str, Any]] = None,
                     payload: Optional[Dict[str, Any]] = None) -> Dict[str, Any]:
    """`POST /api/b/translate`：`python -m b.batch run`（900s，独占 kh）。"""
    return _submit("b/translate", params, payload)


def post_b_verify(params: Optional[Dict[str, Any]] = None,
                  payload: Optional[Dict[str, Any]] = None) -> Dict[str, Any]:
    """`POST /api/b/verify`：`python -m b.batch status --brief`（读真实对拍状态）。"""
    return _submit("b/verify", params, payload)


def post_b_package(params: Optional[Dict[str, Any]] = None,
                   payload: Optional[Dict[str, Any]] = None) -> Dict[str, Any]:
    """`POST /api/b/package`：`b.batch promote-official`；缺包时由真模块报真错。"""
    return _submit("b/package", params, payload)


# ---------------------------------------------------------------- C 屏
def post_c_mode(params: Optional[Dict[str, Any]] = None,
                payload: Optional[Dict[str, Any]] = None) -> Dict[str, Any]:
    """`POST /api/c/mode`：模式落盘 c/work/ui_mode.json（含历史 jsonl）。"""
    return _submit("c/mode", params, payload)


def post_c_answer(params: Optional[Dict[str, Any]] = None,
                  payload: Optional[Dict[str, Any]] = None) -> Dict[str, Any]:
    """`POST /api/c/answer`：答案落盘 c/work/ui_answers.json（含历史 jsonl）。"""
    return _submit("c/answer", params, payload)


def post_c_draft(params: Optional[Dict[str, Any]] = None,
                 payload: Optional[Dict[str, Any]] = None) -> Dict[str, Any]:
    """`POST /api/c/draft`：`c.build --package --rank draft`。"""
    return _submit("c/draft", params, payload)


def post_c_finalize(params: Optional[Dict[str, Any]] = None,
                    payload: Optional[Dict[str, Any]] = None) -> Dict[str, Any]:
    """`POST /api/c/finalize`：`c.build --package --rank official`。"""
    return _submit("c/finalize", params, payload)


# ---------------------------------------------------------------- D 屏
def post_d_liquidate(params: Optional[Dict[str, Any]] = None,
                     payload: Optional[Dict[str, Any]] = None) -> Dict[str, Any]:
    """`POST /api/d/liquidate`：只生成 `d/out/orders_<日期>_liquidate.csv`。

    红线：本地不下单、不写成交、不显示「已清仓」。界面只能提示人工执行。
    """
    return _submit("d/liquidate", params, payload)


# ---------------------------------------------------------------- E 屏
def post_e_lock(params: Optional[Dict[str, Any]] = None,
                payload: Optional[Dict[str, Any]] = None) -> Dict[str, Any]:
    """`POST /api/e/lock`：冻结 / 解冻干预（**真写 e/e.db**）。

    语义（来自 e/intervene/queue.lock_set）：锁的是**干预**（自动调参 / 自动减仓），
    不是信号 —— 信号照常产出，指令清单照常生成，只是不允许自动改参数。

    两类准入：
      · 冻结（locked=true）：必须手输「确认」+ 必须留 operator（谁锁的）。
        无署名不留痕，等于把红线动作变成匿名操作。
      · 解冻（locked=false）：必须留 operator，reason 建议写。
    请求不带 `locked` 字段时按「查询当前状态」处理（只读，方便前端先渲染）。
    """
    from e.intervene import queue as Q

    p = payload or {}
    try:
        conn = _e_conn()
    except Exception as exc:                                    # noqa: BLE001
        return _db_error(exc)
    try:
        if "locked" not in p:
            st = Q.lock_get(conn)
            return {
                "ok": True, "_source": "real",
                "locked": bool(st.get("global")),
                "detail": st,
                "signals_running": True,
                "note": "锁的是干预（自动调参 / 自动减仓），不是信号："
                        "信号照常产出，指令清单照常生成",
            }
        locked = bool(p.get("locked"))
        operator = str(p.get("operator") or "").strip()
        reason = str(p.get("reason") or "").strip()
        if locked and str(p.get("confirm") or "") != "确认":
            return {"ok": False, "error_code": "CONFIRM_REQUIRED", "locked": False,
                    "_source": "real",
                    "message": "冻结干预需手输「确认」两个字（防止误点）"}
        if not operator:
            return {"ok": False, "error_code": "OPERATOR_REQUIRED", "locked": False,
                    "_source": "real",
                    "message": "必须填 operator（谁操作的）：锁是红线动作，无署名不留痕"}
        st = Q.lock_set(conn, locked,
                        reason=reason or ("人工冻结" if locked else "人工解冻"),
                        operator=operator)
        return {"ok": True, "_source": "real", "locked": bool(st.get("global")),
                "detail": st, "signals_running": True,
                "message": f"干预已{'冻结' if locked else '解冻'}（operator={operator}）"}
    except Exception as exc:                                    # noqa: BLE001
        return _db_error(exc)
    finally:
        try:
            conn.close()
        except Exception:                                       # noqa: BLE001
            pass


def post_e_approve(params: Optional[Dict[str, Any]] = None,
                   payload: Optional[Dict[str, Any]] = None) -> Dict[str, Any]:
    """`POST /api/e/approve`：人工批准一条干预指令（**真写 e/e.db**）。

    准入由 `queue.transition` 自己判定（状态机 + 冷却 + 额度 + OCR 通道），
    这里只做三件事：要求 id、要求 operator、把 QueueError 翻成可读拒绝原因。
    不去前端复制一份规则 —— 复制出来的规则迟早与后端不一致。
    """
    from e.intervene import queue as Q

    p = payload or {}
    iid = str(p.get("id") or "").strip()
    account = str(p.get("account") or "sim").strip() or "sim"
    operator = str(p.get("operator") or "").strip()
    note = str(p.get("note") or "").strip()

    if not iid:
        return {"ok": False, "error_code": "BAD_REQUEST", "_source": "empty",
                "message": "缺少 id（要批准哪条干预指令）"}
    if not operator:
        return {"ok": False, "error_code": "HUMAN_REQUIRED", "_source": "empty",
                "message": "批准必须写 operator：E_HUMAN_REQUIRED（人工在环是硬约束）"}

    try:
        conn = _e_conn()
    except Exception as exc:                                    # noqa: BLE001
        return _db_error(exc)
    try:
        iv = Q.get(conn, account, iid)
        if not iv:
            return {"ok": False, "error_code": "NOT_FOUND", "_source": "real",
                    "message": f"{account} 账户下没有干预指令 {iid}"}
        out = Q.approve(conn, account, iid, operator, note=note)
        return {"ok": True, "_source": "real", "approved": True,
                "intervention": out, "message": f"{iid} 已批准（operator={operator}）"}
    except PermissionError as exc:
        return {"ok": False, "error_code": "HUMAN_REQUIRED", "_source": "real",
                "message": str(exc)}
    except Q.QueueError as exc:
        return {"ok": False, "error_code": "TRANSITION_REJECTED", "_source": "real",
                "message": str(exc), "hint": "状态机 / 冷却期 / 额度任一不满足都会被拒，"
                                             "拒绝理由以本条 message 为准"}
    except Exception as exc:                                    # noqa: BLE001
        return _db_error(exc)
    finally:
        try:
            conn.close()
        except Exception:                                       # noqa: BLE001
            pass


def post_e_import(params: Optional[Dict[str, Any]] = None,
                  payload: Optional[Dict[str, Any]] = None) -> Dict[str, Any]:
    """`POST /api/e/import`：paper 通道导入（读 d/out/orders_*.csv → 模拟成交）。

    `paper.ingest` 本身不写库、不联网，只做「找 orders → 模拟 → 返回三件套」，
    所以可以安全地在 HTTP 线程里同步执行。csv_export / ocr / manual 三通道
    仍走各自的入库脚本，这里如实说明未接线。
    """
    from e.ingest import paper as P

    p = payload or {}
    channel = str(p.get("channel") or "paper").strip()
    if channel != "paper":
        return {"ok": False, "error_code": "CHANNEL_NOT_WIRED", "_source": "empty",
                "message": f"通道 {channel} 尚无 HTTP 入口；仅 paper 通道已接通"
                           f"（读 d/out/orders_*.csv 模拟成交）",
                "real_entry": "python -m e.run_daily（csv_export / ocr 走它的入库步骤）"}
    date = str(p.get("date") or "").strip()
    account = str(p.get("account") or "sim").strip() or "sim"
    if not date:
        return {"ok": False, "error_code": "BAD_REQUEST", "_source": "empty",
                "message": "缺少 date（要导入哪个交易日，YYYY-MM-DD 或 YYYYMMDD）"}
    try:
        res = P.ingest(date, account)
    except Exception as exc:                                    # noqa: BLE001
        return {"ok": False, "error_code": "INGEST_FAILED", "_source": "empty",
                "message": f"{type(exc).__name__}: {exc}"}
    n_fill = len(res.get("fills") or [])
    n_skip = len(res.get("skips") or [])
    if res.get("source") == "none":
        return {"ok": False, "error_code": "NO_ORDERS_FILE", "_source": "empty",
                "message": f"{date} 没有对应的 orders 文件（d/out/orders_*.csv）",
                "detail": res}
    return {
        "ok": True, "_source": "real",
        "date": res.get("date"), "account": res.get("account"),
        "orders_files": res.get("orders_files") or [],
        "orders": res.get("orders"), "fills": n_fill, "skips": n_skip,
        "message": f"读到 {res.get('orders')} 笔委托 → 模拟成交 {n_fill} 笔、跳过 {n_skip} 笔"
                   f"（未写库：本接口只做模拟，入库走 e.run_daily）",
        "detail": res,
    }


# ---------------------------------------------------------------- 动作注册表
# 13 个动作已全部真接线（M4）：清单不再由「各端点自述 real_entry」推导，
# 而是直接从 api/jobs.ACTIONS 取——那一份是命令白名单的唯一真源。
def _action_fns():
    from api import jobs
    fns = {
        "a/task": post_a_task, "a/run": post_a_run, "a/stop": post_a_stop,
        "a/finalize": post_a_finalize,
        "b/parse": post_b_parse, "b/translate": post_b_translate,
        "b/verify": post_b_verify, "b/package": post_b_package,
        "c/mode": post_c_mode, "c/answer": post_c_answer,
        "c/draft": post_c_draft, "c/finalize": post_c_finalize,
        "d/liquidate": post_d_liquidate,
    }
    return tuple((a, fns[a]) for a in jobs.ACTIONS)


_NOT_WIRED_FNS = _action_fns()


def not_wired_catalog(params: Optional[Dict[str, Any]] = None) -> Dict[str, Any]:
    """`GET /api/meta/not_wired`：动作已全部接线，动作清单为空。

    两个集合仍分开（内部编号 11）：`items` 只数**界面动作**（现为 0 条）；
    `channels` 单列**通道级**未接线（e/import 的 csv_export / ocr / manual），
    永不并进动作计数。
    """
    items: List[Dict[str, Any]] = []
    channels = [{
        "endpoint": "/api/e/import",
        "key": "e/import(csv_export / ocr / manual)",
        "real_entry": "python -m e.run_daily（csv_export / ocr 走它的入库步骤）",
        "why": "只有 paper 通道接通；其余通道返回 CHANNEL_NOT_WIRED",
    }]
    return {
        "_source": "real",
        "count": len(items),
        "items": items,
        "channels": channels,
        "channels_count": len(channels),
        "note": "13 个动作已全部接通 POST /api/job/<action>；"
                "作业状态落 state/jobs/，前端轮询 GET /api/job/<id>。",
        "_adapter": "adapt_actions.not_wired_catalog（动作清单来自 api/jobs.ACTIONS）",
    }

