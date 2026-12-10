# -*- coding: utf-8 -*-
"""P39 · 客户入口 8877 必须真的活着（元规则 35：发现真缺陷当轮固化成探针）。

为什么有这条（2026-12-07 驱动实测）
--------------------------------
老板双击打开的是 `http://127.0.0.1:8877/`（客户入口）。当天实测：
`/api/meta/health` → ConnectionRefused，`netstat` 里 8877 无监听 —— **入口是死的**。
而 `verify_board.py` 是**自起临时端口**验「页面可达 10/10」，它验的是自己拉起的服务，
不是客户入口。两者混为一谈的结果：验收全绿、老板打不开。

判据（与 内部编号 身份探活同一口径，禁止只看 TCP 通）
--------------------------------------------------
· GET `127.0.0.1:8877/api/meta/health` 必须 HTTP 200；
· 且 JSON 必须有身份字段 `service`（`data.service` 或顶层 `service` 都算——
  UI 统一信封是 `{ok,endpoint,method,source,ts,data}`，身份在 `data.service`）；
· 三态：通且带身份 → GREEN；端口不通 → **RED**（不是 BLOCKED：「该活着却没活」就是缺陷，
  BLOCKED 会让它在卡片上消失）；能通但没身份字段 → RED。

拉起命令（本探针不自己起：入口的存活是老板可见的事实，探针只判不代劳）
    .venv\\Scripts\\python.exe ui/server.py --port 8877 --quiet

控制组（--selftest）：四条判据注入 + 一条对未监听端口的真实失败例。
"""
from __future__ import annotations

import json
import socket
import sys
import urllib.error
import urllib.request

HOST, PORT = "127.0.0.1", 8877
URL = f"http://{HOST}:{PORT}/api/meta/health"


def _service_of(payload: dict) -> str:
    if not isinstance(payload, dict):
        return ""
    s = payload.get("service")
    if not s and isinstance(payload.get("data"), dict):
        s = payload["data"].get("service")
    return str(s or "")


def judge(code: int | None, payload: dict | None, err: str = "") -> tuple[str, str]:
    """纯判据：把 HTTP 结果映射成 GREEN/RED。控制组直接喂假数据。"""
    if code is None:
        return "RED", (f"入口 {HOST}:{PORT} 连不上（{err or '无响应'}）"
                       f" → 客户入口该活着却没活；拉起：.venv\\Scripts\\python.exe "
                       f"ui/server.py --port {PORT}")
    if code != 200:
        return "RED", f"HTTP {code}（不是 200）"
    svc = _service_of(payload or {})
    if not svc:
        return "RED", ("200 但响应里没有身份字段 service（data.service 也没有）"
                       " → 无法证明这是纳佳 UI，可能被别的服务占着端口")
    return "GREEN", f"200 + 身份「{svc}」"


def probe() -> tuple[int | None, dict | None, str]:
    try:
        with urllib.request.urlopen(URL, timeout=8) as r:
            return r.getcode(), json.loads(r.read().decode("utf-8", "replace")), ""
    except urllib.error.HTTPError as e:
        return e.code, None, f"HTTP {e.code}"
    except Exception as e:                                     # noqa: BLE001
        return None, None, f"{type(e).__name__}: {e}"


def reachable(port: int, host: str = HOST) -> bool:
    s = socket.socket()
    s.settimeout(1.5)
    try:
        s.connect((host, port))
        return True
    except OSError:
        return False
    finally:
        s.close()


def emit(verdict: str, fact: str, **extra) -> None:
    obj = {
        "probe": "p39_entry_port_alive",
        "verdict": verdict,
        "title": "客户入口 8877：health 200 且身份自证",
        "fact": fact,
        "expect": f"GET {URL} → 200 且 JSON 含 service 身份字段",
        "actual": fact,
        "source": "quant/ui/server.py",
        "repro": "python scripts/probes/p39_entry_port_alive.py",
        "impact": ("老板双击/收藏的是 8877；它死了仍可能全绿（verify_board 自起临时端口），"
                   "等于交付了一个打不开的看板"),
    }
    obj.update(extra)
    print(json.dumps(obj, ensure_ascii=False))


def main() -> int:
    code, payload, err = probe()
    verdict, why = judge(code, payload, err)
    emit(verdict, why, http_code=code, port_listening=reachable(PORT),
         service=_service_of(payload or {}) or None)
    return 0 if verdict == "GREEN" else 1


def selftest() -> int:
    ok = fail = 0

    def expect(name, cond, extra=""):
        nonlocal ok, fail
        if cond:
            ok += 1
            print(f"[PASS] {name} {extra}")
        else:
            fail += 1
            print(f"[FAIL] {name} {extra}")

    v, _ = judge(200, {"data": {"service": "纳佳量化工作台 · UI"}}, "")
    expect("控制组① 200 + data.service → GREEN", v == "GREEN", v)

    v, why = judge(200, {"ok": True}, "")
    expect("控制组② 200 但无 service 身份 → RED", v == "RED" and "身份" in why, why)

    v, why = judge(500, None, "HTTP 500")
    expect("控制组③ HTTP 500 → RED", v == "RED" and "500" in why, why)

    v, why = judge(None, None, "ConnectionRefusedError: [WinError 10061]")
    expect("控制组④ 端口不通 → RED（不是 BLOCKED）", v == "RED" and "10061" in why, why)

    # 真实失败例：对必然没人监听的端口打分
    dead = not reachable(9)
    expect("控制组⑤ 未监听端口 127.0.0.1:9 实测不通", dead, f"reachable={not dead}")
    v, _ = judge(None, None, "实测拒接")
    expect("控制组⑥ 上述实测结果喂判据 → RED", v == "RED", v)

    print(f"\n合计 PASS {ok} / FAIL {fail}")
    return 0 if fail == 0 else 1


if __name__ == "__main__":
    sys.exit(selftest() if "--selftest" in sys.argv[1:] else main())
