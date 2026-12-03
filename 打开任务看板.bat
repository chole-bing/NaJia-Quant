@echo off
chcp 65001 >nul
title 纳佳量化工作台 - 任务看板
cd /d "%~dp0"

echo ============================================
echo   纳佳量化工作台 - 人机共用任务看板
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

echo.
echo 看板地址：http://127.0.0.1:8991/
echo.
echo 说明：
echo   - 本窗口不要关；关掉窗口 = 看板服务停止
echo   - 浏览器里可以拖动任务卡片改状态
echo   - 用完在浏览器里直接关标签页即可
echo   - 停止服务：在本窗口按 Ctrl+C
echo.
echo 按任意键自动打开浏览器...
pause >nul

start "" "http://127.0.0.1:8991/"
backlog browser --port 8991 --no-open --non-interactive
