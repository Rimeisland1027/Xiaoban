#Requires -Version 7.0
# codex-ws.ps1 —— 在「挑战杯」目录下启动 Codex，保留 workspace-write 沙箱但允许联网（SSH 需要）
# 用法: pwsh -File codex-ws.ps1 [codex 的任意参数]
# 例:   pwsh -File codex-ws.ps1 --help
#       pwsh -File codex-ws.ps1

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

# workspace-write 沙箱 + 允许联网；其余参数原样透传给 codex
& $CodexExe --sandbox workspace-write -c 'sandbox_workspace_write.network_access=true' @args
exit $LASTEXITCODE
