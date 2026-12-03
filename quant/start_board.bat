@echo off
rem Idempotent: if 8877 is already listening, exit without starting a second server.
setlocal
set "QUANT=%~dp0"
if "%QUANT:~-1%"=="\" set "QUANT=%QUANT:~0,-1%"
set "PY=%QUANT%\.venv\Scripts\python.exe"
set "PORT=8877"
powershell -NoProfile -Command "try{$c=New-Object Net.Sockets.TcpClient;$c.Connect('127.0.0.1',%PORT%);if($c.Connected){exit 0}}catch{};exit 1"
if %ERRORLEVEL%==0 exit /b 0
for /f %%i in ('powershell -NoProfile -Command "Get-Date -Format yyyyMMdd"') do set "D=%%i"
if not exist "%QUANT%\logs" mkdir "%QUANT%\logs"
pushd "%QUANT%"
start "" /b "%PY%" -m ui.server --port %PORT% >> "%QUANT%\logs\ui-%D%.log" 2>&1
popd
exit /b 0
