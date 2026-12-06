# -*- coding: utf-8 -*-
"""P32 · 看板启动器必须能真拉起来、真返回中文、真把端口还回去。

为什么有这条（HR-125，老板 2026-12-04 拍板选 A）
--------------------------------------------
老板原话：「加启动器探针（探针编号顺延，p29）」——但 p29/p30/p31 在本轮之前
已分别被「子集运行不污染当日账」「卡片探针同步」「调度器日历自证」占用，
按「编号顺延」的意图应排到 p32，不许覆盖既有探针（覆盖 = 让一条真判据消失）。

要验的是「看板到底能不能打开」这件事的三段闭环，而不是「进程起没起」：
  ① 临时空闲端口拉起 `scripts/board_proxy.py`；
  ② HTTP GET 必须 200，且响应里**真的含中文**（代理没翻译 = 界面还是英文 = 老板看不懂）；
  ③ 进程杀掉后端口必须真的释放（不释放 = 端口泄漏，起第二次就冲突）。

判据
----
· 三步全过 → GREEN（exit 0）
· 拉起失败 / 非 200 / 缺中文 / 端口未释放，任一发生 → RED（exit 1），理由写具体是哪一步
· 上游 backlog 服务（8990）不在 → BLOCKED（exit 2）。这不是「启动器坏了」，
  是前置不存在，判不出来；BLOCKED 不许当绿，按 G20 进卡片。

耗时预算：上限 60 秒（老板 2026-12-04T09:57 把 10 秒放宽到 60 秒）。
60 秒是上限不是目标——正常应在 3 秒内结束。

控制组（--selftest）：直接打 judge()，不碰网络。
"""
from __future__ import annotations

import socket
import subprocess
import sys
import time
import urllib.error
import urllib.request
from pathlib import Path

QUANT = Path(__file__).resolve().parents[2]
PROXY = QUANT / "scripts" / "board_proxy.py"
UPSTREAM = ("127.0.0.1", 8990)
BUDGET_S = 60.0
# R59-8991：生产端口同一端口被多个进程同时 LISTENING = SO_REUSEADDR 静默共享，
# 请求由内核任意分发，行为不可复现。实测曾 4 个 python.exe 同挂 8991。
PROD_PORT = 8991
# 代理翻译后界面上必然出现的词。挑「任务」是因为它同时出现在标题与筛选器里，
# 不依赖某个具体任务名——任务列表空了也不会误判。
CN_MARKERS = ("任务", "看板", "搜索")


def has_cn(text: str) -> bool:
    return any(m in text for m in CN_MARKERS)


def judge(http_code: int | None, body: str, port_free_after: bool,
          elapsed_s: float) -> tuple[str, str]:
    """纯判据：把「三步闭环」的结果映射成 GREEN/RED。

    独立成函数是为了能在控制组里直接喂假数据，
    否则这段逻辑永远只能靠真网络验——真网络一坏就分不清是谁坏。
    """
    if http_code is None:
        return "RED", "拉起后连不上（端口一直没通）"
    if http_code != 200:
        return "RED", f"HTTP {http_code}（不是 200）"
    if not has_cn(body):
        return "RED", f"响应里没有中文标记 {CN_MARKERS} → 代理没在翻译，界面还是英文"
    if not port_free_after:
        return "RED", "进程已杀但端口仍被占用 → 端口泄漏，起第二次会冲突"
    if elapsed_s > BUDGET_S:
        return "RED", f"耗时 {elapsed_s:.1f}s 超过预算 {BUDGET_S:.0f}s"
    return "GREEN", f"200 + 中文命中 + 端口已释放，{elapsed_s:.2f}s"


def free_port() -> int:
    s = socket.socket()
    s.bind(("127.0.0.1", 0))
    p = s.getsockname()[1]
    s.close()
    return p


def port_is_free(port: int) -> bool:
    s = socket.socket()
    try:
        s.bind(("127.0.0.1", port))
        return True
    except OSError:
        return False
    finally:
        s.close()


def upstream_alive() -> bool:
    s = socket.socket()
    s.settimeout(2)
    try:
        s.connect(UPSTREAM)
        return True
    except OSError:
        return False
    finally:
        s.close()


def prod_listeners(port: int = PROD_PORT) -> list[int]:
    """数生产端口上有几个不同进程在 LISTENING（netstat 解析；非 Windows 返回 []）。"""
    try:
        # 中文 Windows 的 netstat 输出是 GBK：用 errors="replace" 容错，
        # LISTENING 行是纯 ASCII，不受影响。
        out = subprocess.run(["netstat", "-ano"], capture_output=True, text=True,
                             encoding="utf-8", errors="replace", timeout=10).stdout or ""
    except Exception:                                        # noqa: BLE001
        return []
    pids: set[int] = set()
    for line in out.splitlines():
        parts = line.split()
        if len(parts) >= 5 and parts[3] == "LISTENING" and parts[1].endswith(f":{port}"):
            try:
                pids.add(int(parts[4]))
            except ValueError:
                pass
    return sorted(pids)


def emit(verdict: str, fact: str) -> None:
    """run_probes 只认 stdout 里最后一个带 verdict 的 JSON 对象（纯文本会被判 BROKEN）。"""
    import json
    print(json.dumps({
        "probe": "p32_board_launcher",
        "verdict": verdict,
        "title": "看板启动器：能拉起 / 返回中文 / 端口释放",
        "fact": fact,
        "expect": "临时端口起代理 → GET 200 且含中文 → 杀进程后端口可复用",
        "actual": fact,
        "source": str(PROXY),
        "repro": "python scripts/probes/p32_board_launcher.py",
        "impact": ("看板打不开或界面仍是英文时，老板与自动化都用不了这个入口；"
                   "端口不释放会让第二次启动直接失败"),
    }, ensure_ascii=False))


def main() -> int:
    if not PROXY.is_file():
        emit("BLOCKED", f"找不到 {PROXY}")
        return 2
    if not upstream_alive():
        emit("BLOCKED", f"上游 backlog 服务 {UPSTREAM[0]}:{UPSTREAM[1]} 不在，"
                        f"代理起来也只会 502，判不出启动器好坏（BLOCKED 不当绿）")
        return 2

    # R59-8991：生产端口重复监听必须先红——多进程共享端口时请求分发不可复现。
    dups = prod_listeners()
    if len(dups) > 1:
        emit("RED", f"生产端口 {PROD_PORT} 有 {len(dups)} 个进程同时 LISTENING（pid={dups}）"
                    f"→ SO_REUSEADDR 静默共享，请求分发不可复现；只留一个，其余清掉")
        return 1

    port = free_port()
    t0 = time.time()
    proc = subprocess.Popen(
        [sys.executable, str(PROXY), "--port", str(port)],
        cwd=str(QUANT), stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    code, body = None, ""
    try:
        deadline = t0 + 25
        while time.time() < deadline:
            try:
                with urllib.request.urlopen(f"http://127.0.0.1:{port}/", timeout=3) as r:
                    code = r.getcode()
                    body = r.read(200000).decode("utf-8", "replace")
                    break
            except urllib.error.HTTPError as e:
                code, body = e.code, ""
                break
            except Exception:                                    # noqa: BLE001
                time.sleep(0.3)
    finally:
        proc.terminate()
        try:
            proc.wait(timeout=8)
        except subprocess.TimeoutExpired:
            proc.kill()
            proc.wait(timeout=5)
        # 端口不会立刻回收，给一小段时间再复检；但只等 2 秒，超时就算没释放
        for _ in range(10):
            if port_is_free(port):
                break
            time.sleep(0.2)
        freed = port_is_free(port)

    elapsed = time.time() - t0
    verdict, why = judge(code, body, freed, elapsed)
    emit(verdict, f"端口 {port}：{why}")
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

    v, _ = judge(200, "我的任务列表", True, 1.0)
    expect("控制组① 200+中文+端口释放 → GREEN", v == "GREEN", v)

    v, why = judge(200, "My Tasks", True, 1.0)
    expect("控制组② 200 但没中文 → RED（界面还是英文）", v == "RED" and "中文" in why, why)

    v, why = judge(502, "", True, 1.0)
    expect("控制组③ 502 → RED", v == "RED" and "502" in why, why)

    v, why = judge(200, "任务", False, 1.0)
    expect("控制组④ 端口没释放 → RED", v == "RED" and "泄漏" in why, why)

    v, why = judge(None, "", True, 1.0)
    expect("控制组⑤ 压根连不上 → RED", v == "RED" and "连不上" in why, why)

    v, why = judge(200, "任务", True, 61.0)
    expect("控制组⑥ 超预算 60s → RED", v == "RED" and "预算" in why, why)

    print(f"\n合计 PASS {ok} / FAIL {fail}")
    return 0 if fail == 0 else 1


if __name__ == "__main__":
    sys.exit(selftest() if "--selftest" in sys.argv[1:] else main())
