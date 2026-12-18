# 同时启动前端和后端服务
# 按 Ctrl+C 可同时停止所有服务

$startupClock = [Diagnostics.Stopwatch]::StartNew()
$projectRoot = $PSScriptRoot
$venvPython = Join-Path $projectRoot ".venv\Scripts\python.exe"
# QuestDay needs Python 3.11+ (StrEnum); prefer venv, then 3.12, then PATH python.
$pythonExe = if (Test-Path -LiteralPath $venvPython) {
    $venvPython
} elseif (Test-Path "C:\Python312\python.exe") {
    "C:\Python312\python.exe"
} elseif (Get-Command python3.12 -ErrorAction SilentlyContinue) {
    (Get-Command python3.12).Source
} else {
    "python"
}

# Grok CLI 访问 xAI 需要走本机代理；子进程会继承这些变量。
if (-not $env:HTTP_PROXY) { $env:HTTP_PROXY = "http://127.0.0.1:7890" }
if (-not $env:HTTPS_PROXY) { $env:HTTPS_PROXY = "http://127.0.0.1:7890" }
if (-not $env:ALL_PROXY) { $env:ALL_PROXY = "http://127.0.0.1:7890" }

if (-not $env:XAI_API_KEY) {
    Write-Host "Novel Studio 未检测到 `$env:XAI_API_KEY；也可写在 server/.env 的 XAI_API_KEY= 行（不要加 BOOKLIGHT_ 前缀）。" -ForegroundColor Yellow
}

Write-Host "=== Starting dev services ===" -ForegroundColor Cyan

# 启动后端 FastAPI 服务（工作目录必须是 server/，以便导入 routers / quest / booklight）
$backend = Start-Process -FilePath $pythonExe -ArgumentList "main.py" -WorkingDirectory (Join-Path $projectRoot "server") -PassThru -NoNewWindow
Write-Host "[Backend] [startup] FastAPI process launched +$($startupClock.ElapsedMilliseconds) ms (PID: $($backend.Id)) - http://127.0.0.1:8765  ($pythonExe)" -ForegroundColor Green

# 启动前端 Vite 开发服务
$frontend = Start-Process -FilePath "cmd" -ArgumentList "/c npm run dev" -WorkingDirectory $projectRoot -PassThru -NoNewWindow
Write-Host "[Frontend] [startup] npm process launched +$($startupClock.ElapsedMilliseconds) ms (PID: $($frontend.Id))" -ForegroundColor Green

Write-Host ""
Write-Host "Waiting for service readiness logs. Press Ctrl+C to stop all." -ForegroundColor Yellow

# 注册退出时清理进程
$script:pids = @($backend.Id, $frontend.Id)
$null = Register-EngineEvent -SourceIdentifier PowerShell.Exiting -Action {
    foreach ($id in $Event.MessageData) {
        Stop-Process -Id $id -Force -ErrorAction SilentlyContinue
    }
} -MessageData $script:pids

# 等待任一进程退出
while ($true) {
    $allExited = $true
    foreach ($id in $script:pids) {
        $proc = Get-Process -Id $id -ErrorAction SilentlyContinue
        if ($proc) {
            $allExited = $false
            break
        }
    }
    if ($allExited) { break }
    Start-Sleep -Seconds 1
}

# 清理仍在运行的进程
foreach ($id in $script:pids) {
    Stop-Process -Id $id -Force -ErrorAction SilentlyContinue
}
Write-Host "All services stopped." -ForegroundColor Red
