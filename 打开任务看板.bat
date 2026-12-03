@echo off
chcp 65001 >nul
title 纳佳量化工作台 - 任务看板（中文）
cd /d "%~dp0"

echo ============================================
echo   纳佳量化工作台 - 任务看板（中文界面）
echo ============================================
echo.
echo 正在启动，请稍候...

where backlog >nul 2>nul
if errorlevel 1 (
  echo [错误] 没找到 backlog 命令。
  echo 请先执行一次：npm i -g backlog.md
  echo.
  pause
  exit /b 1
)

rem 上游：Backlog.md 原始服务（英文）跑在 8990，不直接访问
rem 对外：8991 是中文翻译代理，浏览器只开 8991

echo.
echo 看板地址：http://127.0.0.1:8991/  （中文界面）
echo.
echo 说明：
echo   - 本窗口不要关；关掉窗口 = 看板服务停止
echo   - 浏览器里可以拖动任务卡片改状态
echo   - 用完在浏览器里直接关标签页即可
echo   - 停止服务：在本窗口按 Ctrl+C
echo.

set PYQ=%~dp0quant\.venv\Scripts\python.exe
if not exist "%PYQ%" set PYQ=python

echo [1/2] 启动看板服务（内部端口 8990）...
start "backlog-8990" /min cmd /c "backlog browser --port 8990 --no-open --non-interactive"

echo [2/2] 启动中文界面代理（对外端口 8991）...
timeout /t 2 /nobreak >nul
start "board-proxy-8991" /min cmd /c ""%PYQ%" "%~dp0quant\scripts\board_proxy.py" --upstream 127.0.0.1:8990 --port 8991"

timeout /t 3 /nobreak >nul
start "" "http://127.0.0.1:8991/"

echo.
echo 已在浏览器打开。两个最小化窗口是服务本体，任务栏可最小化但别关闭。
echo 若页面打不开：等几秒刷新，或重新双击本脚本。
echo.
pause
