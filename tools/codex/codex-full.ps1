#Requires -Version 7.0
# codex-full.ps1 —— 在「挑战杯」目录下启动 Codex，关闭沙箱（SSH 在 Windows 沙箱里会被拦网）
# 实测: workspace-write + network_access=true 在 Windows 受限令牌沙箱下仍然出不了网，
#       ssh 报 "connect to host ... port 22: Permission denied"。因此要连服务器必须用本脚本。
# 用法: pwsh -File codex-full.ps1 [codex 的任意参数]

$ErrorActionPreference = 'Stop'

$WorkDir = 'C:\Users\Administrator\Desktop\挑战杯'
$CodexExe = 'D:\Codex\bin\codex.exe'

if (-not (Test-Path -LiteralPath $WorkDir)) {
    Write-Host "工作目录不存在: $WorkDir" -ForegroundColor Red
    exit 1
}

if (-not (Test-Path -LiteralPath $CodexExe)) {
    Write-Host "找不到 Codex: $CodexExe" -ForegroundColor Red
    exit 1
}

Set-Location -LiteralPath $WorkDir

& $CodexExe --sandbox danger-full-access @args
exit $LASTEXITCODE
