#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""本地端口探活工具 —— 给 打开任务看板.bat 用。

为什么单独成脚本：
  批处理自己没法可靠判断"端口是否在监听"，只能 timeout 干等。
  干等的后果是：服务没起来也照样打开浏览器，用户看到空白页，
  却不知道是哪一步失败 —— 属于静默兜底。

用法：
  python port_check.py free 8990          # 端口空闲 -> 0；已被占用 -> 1
  python port_check.py wait 8990 10       # 10 秒内进入监听 -> 0；超时 -> 1
  python port_check.py whois 8990         # 打印占用者 PID（仅诊断用，恒 0）

退出码即结论，可被批处理 if errorlevel 直接判断。
"""
import socket
import subprocess
import sys
import time


def is_listening(port: int, timeout: float = 0.4) -> bool:
    s = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
    s.settimeout(timeout)
    try:
        return s.connect_ex(("127.0.0.1", port)) == 0
    finally:
        s.close()


def cmd_free(port: int) -> int:
    if is_listening(port):
        print(f"端口 {port} 已被占用。")
        return 1
    print(f"端口 {port} 空闲。")
    return 0


def cmd_wait(port: int, timeout_sec: float) -> int:
    deadline = time.time() + timeout_sec
    while time.time() < deadline:
        if is_listening(port):
            print(f"端口 {port} 已进入监听（耗时 {timeout_sec - max(0.0, deadline - time.time()):.1f}s）。")
            return 0
        time.sleep(0.25)
    print(f"端口 {port} 在 {timeout_sec:.0f} 秒内没有进入监听。")
    return 1


def cmd_whois(port: int) -> int:
    if not is_listening(port):
        print(f"端口 {port} 当前没有监听者。")
        return 0
    try:
        out = subprocess.run(
            ["netstat", "-ano"], capture_output=True, text=True, errors="replace"
        ).stdout
    except Exception as exc:  # noqa: BLE001
        print(f"读取 netstat 失败：{exc}")
        return 0
    pids = set()
    for line in out.splitlines():
        if f":{port}" in line and "LISTENING" in line.upper():
            parts = line.split()
            if parts:
                pids.add(parts[-1])
    if pids:
        print(f"端口 {port} 被以下进程占用：PID={','.join(sorted(pids))}")
        print(f"  结束命令：taskkill /PID {sorted(pids)[0]} /F")
    else:
        print(f"端口 {port} 在监听，但未从 netstat 解析到 PID。")
    return 0


def main() -> int:
    if len(sys.argv) < 3:
        print(__doc__)
        return 2
    action = sys.argv[1].lower()
    try:
        port = int(sys.argv[2])
    except ValueError:
        print(f"端口号必须是整数，收到：{sys.argv[2]!r}")
        return 2

    if action == "free":
        return cmd_free(port)
    if action == "wait":
        timeout_sec = float(sys.argv[3]) if len(sys.argv) > 3 else 10.0
        return cmd_wait(port, timeout_sec)
    if action == "whois":
        return cmd_whois(port)

    print(f"未知动作：{action}（只支持 free / wait / whois）")
    return 2


if __name__ == "__main__":
    sys.exit(main())
