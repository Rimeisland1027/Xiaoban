# Windows PowerShell 5.1. Install alongside the machine-local run_service.py.
param([Parameter(Mandatory)][ValidateSet('start','stop')][string]$Action)
$ErrorActionPreference = 'Stop'
$root = Split-Path -Parent $PSScriptRoot
$runner = Join-Path $PSScriptRoot 'run_service.py'
$envFile = Join-Path $root 'venvs\banxue\pyvenv.cfg'
$homeLine = Get-Content -LiteralPath $envFile | Where-Object { $_ -match '^home\s*=' } | Select-Object -First 1
$python = Join-Path (($homeLine -split '=', 2)[1].Trim()) 'pythonw.exe'
foreach ($file in $runner,$python) {
    if (!(Test-Path -LiteralPath $file -PathType Leaf)) { throw "Missing $file" }
}

# Match the interpreter, absolute entry point and exact role. A listening port
# alone is never sufficient reason to terminate an application.
function Get-ManagedService([int]$Port) {
    $line = '"{0}" -B "{1}" {2}' -f $python, $runner, $Port
    Get-CimInstance Win32_Process -Filter "Name='pythonw.exe'" |
        Where-Object { $_.ExecutablePath -eq $python -and $_.CommandLine -eq $line }
}

function Start-XiaobanService([int]$Port, [int[]]$RequiredPorts) {
    if (Get-ManagedService $Port) { return }
    if (Get-NetTCPConnection -State Listen -LocalPort $RequiredPorts -ErrorAction SilentlyContinue) {
        throw "Port conflict for service $Port. No process was stopped."
    }
    if ($Port -eq 8088 -and (Get-NetUDPEndpoint -LocalPort 38088 -ErrorAction SilentlyContinue)) {
        throw 'Port conflict on UDP 38088. No process was stopped.'
    }
    $startup = New-CimInstance -ClassName Win32_ProcessStartup -ClientOnly -Property @{ShowWindow=[uint16]0}
    $result = Invoke-CimMethod -ClassName Win32_Process -MethodName Create -Arguments @{
        CommandLine = '"{0}" -B "{1}" {2}' -f $python, $runner, $Port
        CurrentDirectory = $root
        ProcessStartupInformation = $startup
    }
    if ($result.ReturnValue -ne 0) { throw "Service $Port creation failed ($($result.ReturnValue))" }
    Write-Output "[$Port] PID $($result.ProcessId)"
}

$mutex = New-Object System.Threading.Mutex($false, 'Local\XiaobanLocalServices')
$locked = $false
try {
    try { $locked = $mutex.WaitOne(0) }
    catch [System.Threading.AbandonedMutexException] { $locked = $true }
    if (!$locked) { throw 'Another start/stop is running.' }
    if ($Action -eq 'start') {
        Start-XiaobanService 8092 @(8092)
        Start-XiaobanService 8096 @(8096)
        Start-XiaobanService 8088 @(8088)
        & (Join-Path $PSScriptRoot 'cosyvoice3-service.ps1') start
        Start-XiaobanService 8000 @(8000,8003)
    } else {
        foreach ($port in 8000,8088,8096,8092) {
            foreach ($proc in (Get-ManagedService $port)) {
                $result = Invoke-CimMethod -InputObject $proc -MethodName Terminate
                if ($result.ReturnValue -ne 0) { throw "Failed stopping $port" }
                Wait-Process -Id $proc.ProcessId -Timeout 8 -ErrorAction SilentlyContinue
            }
        }
        & (Join-Path $PSScriptRoot 'cosyvoice3-service.ps1') stop
    }
} finally {
    if ($locked) { $mutex.ReleaseMutex() }
    $mutex.Dispose()
}
