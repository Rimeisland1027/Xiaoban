@echo off
setlocal
chcp 65001>nul

where pwsh>nul 2>nul
if errorlevel 1 (
    echo 未找到 PowerShell 7 pwsh.exe
    echo 安装: winget install --id Microsoft.PowerShell -e
    pause
    exit /b 1
)

pwsh -NoLogo -NoProfile -ExecutionPolicy Bypass -File "%~dp0codex-ws.ps1" %*
set RC=%ERRORLEVEL%

if not "%RC%"=="0" (
    echo.
    echo Codex 退出码: %RC%
    pause
)
exit /b %RC%
