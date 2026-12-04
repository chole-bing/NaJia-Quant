@echo off
chcp 936 >nul
setlocal enableextensions
rem 统一子进程编码：批处理控制台是 936，Python 默认可能吐 UTF-8，混合必乱码
set "PYTHONIOENCODING=gbk"
title 纳佳量化工作台 - 任务看板（中文）
cd /d "%~dp0"

set "ROOT=%~dp0"
set "PYQ=%ROOT%quant\.venv\Scripts\python.exe"
set "PROXY=%ROOT%quant\scripts\board_proxy.py"
set "PORTCHK=%ROOT%quant\scripts\port_check.py"
set "IN_PORT=8990"
set "OUT_PORT=8991"

rem 可选参数：--check 只自检不启动；--no-browser 启动但不弹浏览器
set "ARG1=%~1"
set "OPEN_BROWSER=1"
if /i "%ARG1%"=="--no-browser" set "OPEN_BROWSER=0"

echo ============================================
echo   纳佳量化工作台 - 任务看板（中文界面）
echo ============================================
echo.

rem ============================================================
rem  第一段：依赖自检。缺任何一项都停下来把话说清楚，不带病启动。
rem ============================================================
if not exist "%PYQ%" goto :no_python
if not exist "%PROXY%" goto :no_proxy
if not exist "%PORTCHK%" goto :no_portchk

rem 双击时的 PATH 不含 WorkBuddy 会话注入的 node 目录（已实证：注册表 PATH 无 .workbuddy），
rem 所以先查 PATH，查不到再兜底扫描 .workbuddy 的 node 版本目录
where backlog >nul 2>nul
if errorlevel 1 call :find_backlog

where backlog >nul 2>nul
if errorlevel 1 goto :no_backlog

rem ============================================================
rem  第二段：端口预检。已在监听说明上次的窗口没关，不许再起一套。
rem ============================================================
"%PYQ%" "%PORTCHK%" free %IN_PORT% >nul 2>nul
if errorlevel 1 goto :busy_in

"%PYQ%" "%PORTCHK%" free %OUT_PORT% >nul 2>nul
if errorlevel 1 goto :busy_out

rem ============================================================
rem  自检模式：只报告不启动
rem ============================================================
if /i "%ARG1%"=="--check" goto :selfcheck

rem ============================================================
rem  第三段：启动两层服务，并逐一确认端口真的进入监听
rem ============================================================
echo [1/2] 启动看板服务（内部端口 %IN_PORT%，英文原版，浏览器不直接访问）...
start "backlog-%IN_PORT%" /min cmd /c "chcp 65001>nul & backlog browser --port %IN_PORT% --no-open --non-interactive"

"%PYQ%" "%PORTCHK%" wait %IN_PORT% 25 >nul 2>nul
if errorlevel 1 goto :fail_in

echo [2/2] 启动中文界面代理（对外端口 %OUT_PORT%）...
start "board-proxy-%OUT_PORT%" /min "%PYQ%" "%PROXY%" --upstream 127.0.0.1:%IN_PORT% --port %OUT_PORT%

"%PYQ%" "%PORTCHK%" wait %OUT_PORT% 25 >nul 2>nul
if errorlevel 1 goto :fail_out

echo.
echo 启动完成。看板地址：http://127.0.0.1:%OUT_PORT%/  （中文界面）
echo.
echo 窗口说明：
echo   - 任务栏会多出两个最小化窗口：backlog-%IN_PORT% 与 board-proxy-%OUT_PORT%
echo   - 这两个窗口就是服务本体，可以最小化，但不能关闭
echo   - 关闭任一服务窗口 = 看板立即失效
echo   - 停止全部服务：分别在两个窗口按 Ctrl+C
echo.
if "%OPEN_BROWSER%"=="1" (
  start "" "http://127.0.0.1:%OUT_PORT%/"
  echo 已在浏览器打开。若页面是空白，等两三秒刷新一次。
) else (
  echo 已按要求跳过浏览器（--no-browser），请手动打开上面的地址。
)
echo.
pause
exit /b 0

rem ============================================================
rem  以下是各类失败分支：每一支都说清"期望什么、实际什么、怎么办"
rem ============================================================
:no_python
echo [错误] 没找到项目 Python 解释器。
echo        期望路径：%PYQ%
echo        实际状态：该文件不存在
echo        处理办法：确认 quant\.venv 虚拟环境是否被删除或移动；重建后再跑本脚本。
echo.
pause
exit /b 1

:no_proxy
echo [错误] 没找到中文代理脚本。
echo        期望路径：%PROXY%
echo        实际状态：该文件不存在
echo        处理办法：从版本库恢复 quant\scripts\board_proxy.py；缺了它只有英文界面。
echo.
pause
exit /b 1

:no_portchk
echo [错误] 没找到端口探活脚本。
echo        期望路径：%PORTCHK%
echo        实际状态：该文件不存在
echo        处理办法：恢复 quant\scripts\port_check.py；缺了它无法判断服务是否真起来。
echo.
pause
exit /b 1

:no_backlog
echo [错误] 没找到 backlog 命令。
echo        已查三处：① E:\_NAJIA_TOOLS\najia-backlog\backlog.cmd（固定安装位）
echo                  ② %USERPROFILE%\.workbuddy\binaries\node\versions\ 下的 backlog.cmd
echo                  ③ 系统 PATH 里的 backlog
echo        实际状态：三处都没扫到
echo        处理办法：装到固定目录（一次，升级不再丢）：
echo                  "%USERPROFILE%\.workbuddy\binaries\node\versions\当前版本目录\npm.cmd" i -g --prefix "E:\_NAJIA_TOOLS\najia-backlog" backlog.md@1.57.4
echo        自查命令：dir /b "E:\_NAJIA_TOOLS\najia-backlog" 与 dir /b "%USERPROFILE%\.workbuddy\binaries\node\versions\"
echo.
pause
exit /b 1

rem ------------------------------------------------------------
rem  兜底查找，三级：
rem   ① E:\_NAJIA_TOOLS\najia-backlog —— 固定安装位，WorkBuddy 升级 node 时
rem      会把装在其版本目录里的全局包连根删掉（2026-12-04 实证），所以
rem      看板 CLI 必须有一份升级不会动的地方；
rem   ② %USERPROFILE%\.workbuddy\binaries\node\versions\* —— 会话注入目录，
rem      存在就能用，升级后可能消失；
rem   ③ 系统 PATH 本身。
rem  setlocal 已隔离，改 PATH 只影响本窗口，不污染系统。
rem ------------------------------------------------------------
:find_backlog
if exist "E:\_NAJIA_TOOLS\najia-backlog\backlog.cmd" set "WB_NODE_DIR=E:\_NAJIA_TOOLS\najia-backlog"
if not defined WB_NODE_DIR for /d %%D in ("%USERPROFILE%\.workbuddy\binaries\node\versions\*") do (
  if exist "%%D\backlog.cmd" set "WB_NODE_DIR=%%D"
)
if defined WB_NODE_DIR set "PATH=%WB_NODE_DIR%;%PATH%"
goto :eof

:busy_in
echo [占用] 内部端口 %IN_PORT% 已被占用，看板服务可能已经在运行。
"%PYQ%" "%PORTCHK%" whois %IN_PORT%
echo.
echo        处理办法：先到任务栏找到标题为 backlog-%IN_PORT% 的窗口并关闭；
echo                  或按上面提示的 taskkill 命令结束该进程，然后重跑本脚本。
echo.
pause
exit /b 1

:busy_out
echo [占用] 对外端口 %OUT_PORT% 已被占用，中文代理可能已经在运行。
"%PYQ%" "%PORTCHK%" whois %OUT_PORT%
echo.
echo        处理办法：先到任务栏找到标题为 board-proxy-%OUT_PORT% 的窗口并关闭；
echo                  或按上面提示的 taskkill 命令结束该进程，然后重跑本脚本。
echo.
pause
exit /b 1

:fail_in
echo [失败] 看板服务没有在 25 秒内监听 %IN_PORT% 端口。
echo        说明：backlog browser 已发出但没起来，常见原因是端口被抢或 backlog 装坏了。
echo        自查命令：backlog browser --port %IN_PORT% --no-open
echo                 直接在前台运行它，就能看到真实报错。
echo.
pause
exit /b 1

:fail_out
echo [失败] 中文代理没有在 25 秒内监听 %OUT_PORT% 端口。
echo        说明：%PROXY% 启动后立刻退出了，通常是参数错或端口被抢。
echo        自查命令："%PYQ%" "%PROXY%" --upstream 127.0.0.1:%IN_PORT% --port %OUT_PORT%
echo                 前台运行可看到完整报错栈。
echo.
pause
exit /b 1

:selfcheck
echo [自检] 逐项核对启动条件（本模式不会启动任何服务）
echo.
echo   Python 解释器   OK   %PYQ%
echo   中文代理脚本     OK   %PROXY%
echo   端口探活脚本     OK   %PORTCHK%
echo   backlog 命令     OK
where backlog
echo   端口 %IN_PORT%         空闲
echo   端口 %OUT_PORT%         空闲
echo.
echo [自检结论] 全部就绪，可以双击本脚本启动看板。
echo.
echo 可用参数：--check 只自检    --no-browser 启动但不弹浏览器
echo.
pause
exit /b 0
