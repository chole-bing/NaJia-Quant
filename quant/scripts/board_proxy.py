# -*- coding: utf-8 -*-
"""Backlog.md Web 看板的本地中文翻译代理。

为什么存在：Backlog.md v1.57.4 的 Web 界面是编译进 132MB 二进制的英文 SPA，
无任何语言配置项；直接改二进制需等长字节替换（中文比英文长，多数词放不下）。
所以把 backlog 服务挪到内部端口，本代理对外服务：响应流经时把英文界面词换成中文。
不改二进制、不碰数据、可随时停掉代理直连原始端口回退。

用法：python scripts/board_proxy.py [--upstream 127.0.0.1:8990] [--port 8991]
注意：上游 8990 由「打开任务看板.bat」或 backlog browser --port 8990 拉起。
"""
import argparse
import http.client
import select
import socket
import sys
import urllib.request
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

UPSTREAM_HOST = "127.0.0.1"
UPSTREAM_PORT = 8990
UPSTREAM_ORIGIN = "http://127.0.0.1:8990"  # 上游校验 Origin，不匹配直接 403（实测）

# 翻译表：按顺序替换，长词/带上下文的必须放在短词前面。
# 原则：只替换带引号的 JS 字面量与 HTML 文本；裸标识符、CSS 类名、路由一律不碰。
# "today" 特殊：3 处里 2 处是 CSS class，只换 text:"today" 这一处。
MAP = [
    # ---- 需要上下文或整句的 ----
    ('text:"today"', 'text:"今天"'),
    ('"Search (⌘K)..."', '"搜索 (⌘K)..."'),
    ('"No tasks match the current filters"', '"没有符合当前筛选条件的任务"'),
    ('"No tasks have milestones. Assign milestones to tasks first."', '"暂无带里程碑的任务。请先把任务指派到里程碑。"'),
    ('placeholder:p?"Search"', 'placeholder:p?"搜索"'),
    ('"Updated: "', '"更新于："'),
    ('"Created: "', '"创建于："'),
    ('"Server disconnected"', '"与服务器的连接已断开，正在重连…"'),
    # ---- HTML 外壳 ----
    ('children:"powered by"', 'children:"— 基于"'),
    ("powered by Backlog.md", "由 Backlog.md 驱动"),
    ("<title>Backlog.md - Task Management</title>", "<title>纳佳量化工作台 · 任务看板</title>"),
    # ---- 侧栏分组标题（带计数的复数形式）----
    ('children:["Tasks ("', 'children:["任务 ("'),
    ('children:["Documents ("', 'children:["文档 ("'),
    ('children:["Decisions ("', 'children:["决策 ("'),
    ('children:"Decisions unavailable"', 'children:"决策暂不可用"'),
    ('children:"Documents unavailable"', 'children:"文档暂不可用"'),
    # ---- 侧边栏与页面标题 ----
    ('"Kanban Board"', '"看板视图"'),
    ('"All Tasks"', '"全部任务"'),
    ('"Milestones"', '"里程碑"'),
    ('"Milestone"', '"里程碑"'),
    ('"Drafts"', '"草稿"'),
    ('"Statistics"', '"统计"'),
    ('"Settings"', '"设置"'),
    ('"Documents"', '"文档"'),
    ('"Decisions"', '"决策"'),
    ('"Tasks"', '"任务"'),
    ('"No documents"', '"暂无文档"'),
    ('"No decisions"', '"暂无决策"'),
    # ---- 筛选条 ----
    ('"All assignees"', '"全部负责人"'),
    ('"All types"', '"全部类型"'),
    ('"All priorities"', '"全部优先级"'),
    # ---- 卡片与表单 ----
    ('"+ New Task"', '"+ 新建任务"'),
    ('"Create New Task"', '"新建任务"'),
    ('"Create New Draft"', '"新建草稿"'),
    ('"New Task"', '"新建任务"'),
    ('"Empty"', '"空"'),
    ('"Status"', '"状态"'),
    ('"Priority"', '"优先级"'),
    ('"Assignee"', '"负责人"'),
    ('"Title"', '"标题"'),
    ('"Description"', '"描述"'),
    ('"Labels"', '"标签"'),
    # ---- 通用动作词 ----
    ('"All"', '"全部"'),
    ('"Delete"', '"删除"'),
    ('"Edit"', '"编辑"'),
    ('"Save"', '"保存"'),
    ('"Cancel"', '"取消"'),
    ('"Close"', '"关闭"'),
    ('"Create"', '"创建"'),
    ('"Add"', '"添加"'),
    ('"Remove"', '"移除"'),
    ('"Archive"', '"归档"'),
    ('"Loading..."', '"加载中…"'),
    ('"Loading"', '"加载中…"'),
    ('"Error"', '"错误"'),
    ('"Board"', '"看板"'),
    ('"In Progress"', '"进行中"'),
    ('"Done"', '"已完成"'),
    ('"To Do"', '"待办"'),
    ('"Retry"', '"重试"'),
    ('"Due"', '"截止"'),
    ('"Unassigned"', '"未指派"'),
    ('"Continue"', '"继续"'),
    ('"Completed"', '"已完成"'),
    ('"Parent"', '"父任务"'),
    ('"Next"', '"下一个"'),
    ('"Move"', '"移动"'),
    ('"Draft"', '"草稿"'),
    ('"Search"', '"搜索"'),
]

TEXT_TYPES = ("text/html", "application/javascript", "text/css",
              "application/x-javascript", "text/javascript")


class Handler(BaseHTTPRequestHandler):
    protocol_version = "HTTP/1.1"

    def _translate(self, body: bytes) -> bytes:
        text = body.decode("utf-8", errors="surrogateescape")
        for src, dst in MAP:
            if src in text:
                text = text.replace(src, dst)
        return text.encode("utf-8", errors="surrogateescape")

    def _tunnel_ws(self):
        """WebSocket 升级请求走原生 TCP 双向隧道（http.client 不支持 Upgrade）。"""
        raw = self.raw_requestline
        skip = ("host", "origin", "referer")
        lines = ["Host: %s:%d" % (UPSTREAM_HOST, UPSTREAM_PORT),
                 "Origin: %s" % UPSTREAM_ORIGIN,
                 "Referer: %s/" % UPSTREAM_ORIGIN]
        for k, v in self.headers.items():
            if k.lower() not in skip:
                lines.append("%s: %s" % (k, v))
        raw += b"".join((l + "\r\n").encode("utf-8") for l in lines) + b"\r\n"
        try:
            up = socket.create_connection((UPSTREAM_HOST, UPSTREAM_PORT), timeout=30)
            up.settimeout(600)
            up.sendall(raw)
            self.close_connection = True
            # 两侧都保持阻塞模式：非阻塞下大帧 sendall 会抛 BlockingIOError，
            # 曾把 7MB 数据帧整包打断导致页面无限加载（实测抓到）
            self.connection.settimeout(600)
            pair = [self.connection, up]
            while True:
                r, _, x = select.select(pair, [], pair, 300)
                if x:
                    break
                if not r:
                    continue  # 长连接允许空闲
                for s in r:
                    data = s.recv(65536)
                    if not data:
                        return
                    (up if s is self.connection else self.connection).sendall(data)
        except (OSError, BrokenPipeError):
            pass
        finally:
            try:
                up.close()
            except Exception:  # noqa: BLE001
                pass

    def _proxy(self):
        if self.headers.get("Upgrade", "").lower() == "websocket":
            self._tunnel_ws()
            return
        path = self.path
        conn = http.client.HTTPConnection(UPSTREAM_HOST, UPSTREAM_PORT, timeout=30)
        headers = {k: v for k, v in self.headers.items()
                   if k.lower() not in ("host", "accept-encoding", "connection",
                                        "origin", "referer")}
        headers["Accept-Encoding"] = "identity"  # 要求未压缩，才能就地翻译
        headers["Host"] = "%s:%d" % (UPSTREAM_HOST, UPSTREAM_PORT)
        headers["Origin"] = UPSTREAM_ORIGIN       # 上游校验 Origin（403 坑）
        headers["Referer"] = UPSTREAM_ORIGIN + "/"
        length = int(self.headers.get("Content-Length") or 0)
        body = self.rfile.read(length) if length else None
        try:
            conn.request(self.command, path, body=body, headers=headers)
            resp = conn.getresponse()
            data = resp.read()
            ctype = resp.getheader("Content-Type") or ""
            # 只翻译文本类响应；JSON 数据不动（statuses 等已是中文真源）
            if any(t in ctype for t in TEXT_TYPES):
                data = self._translate(data)
            self.send_response(resp.status)
            for k, v in resp.getheaders():
                if k.lower() in ("transfer-encoding", "content-length", "connection"):
                    continue
                self.send_header(k, v)
            self.send_header("Content-Length", str(len(data)))
            self.end_headers()
            if self.command != "HEAD":
                self.wfile.write(data)
        except Exception as e:  # noqa: BLE001
            msg = ("翻译代理无法连上看板服务(%s:%d)：%s\n"
                   "上游没起？双击「打开任务看板.bat」重试。" % (UPSTREAM_HOST, UPSTREAM_PORT, e)).encode("utf-8")
            self.send_response(502)
            self.send_header("Content-Type", "text/plain; charset=utf-8")
            self.send_header("Content-Length", str(len(msg)))
            self.end_headers()
            self.wfile.write(msg)
        finally:
            conn.close()

    do_GET = do_POST = do_PUT = do_PATCH = do_DELETE = do_HEAD = do_OPTIONS = _proxy

    def log_message(self, *a):  # 静默，避免黑窗口刷屏（调试时改成打印到 stderr）
        pass


class ProxyServer(ThreadingHTTPServer):
    # R59-8991（2026-12-06）：默认 allow_reuse_address=1 在 Windows 上= SO_REUSEADDR，
    # 允许多个进程同时 bind 同一端口 → 请求被内核任意分发，行为不可复现。
    # 实测 8991 曾同时挂着 4 个 LISTENING 进程（历段起服不检查旧实例）。
    # 改 False：重复绑定必须硬失败，不许静默共享。
    allow_reuse_address = False


def _already_serving(port: int) -> bool:
    """生产端口已有活着的代理 → 幂等复用，不再起第二个（R59-8991）。"""
    try:
        with urllib.request.urlopen(f"http://127.0.0.1:{port}/", timeout=3) as r:
            return r.getcode() == 200
    except Exception:                                        # noqa: BLE001
        return False


def main() -> int:
    global UPSTREAM_PORT
    ap = argparse.ArgumentParser(description="Backlog.md 看板中文翻译代理")
    ap.add_argument("--upstream", default="127.0.0.1:8990")
    ap.add_argument("--port", type=int, default=8991)
    args = ap.parse_args()
    UPSTREAM_PORT = int(args.upstream.rsplit(":", 1)[1])
    if _already_serving(args.port):
        print("看板中文代理已在 http://127.0.0.1:%d 运行 → 复用既有实例，不重复起（R59-8991）"
              % args.port, flush=True)
        return 0
    try:
        srv = ProxyServer(("127.0.0.1", args.port), Handler)
    except OSError as e:
        print("FATAL: 端口 %d 绑定失败（%s）；端口被占但 HTTP 不通 = 僵尸监听，"
              "先清掉占用进程再起（不许静默共享端口）" % (args.port, e), flush=True)
        return 1
    print("看板中文代理已启动：http://127.0.0.1:%d （上游 %s）" % (args.port, args.upstream), flush=True)
    srv.serve_forever()
    return 0


if __name__ == "__main__":
    sys.exit(main())
