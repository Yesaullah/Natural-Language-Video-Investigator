param(
    [switch]$AllowModal,
    [switch]$LocalUpload
)

$ErrorActionPreference = "Stop"
$Repo = $PSScriptRoot
$Python = Join-Path $Repo "index\pilot-venv\Scripts\python.exe"
$Url = "http://127.0.0.1:8000"

if (-not (Test-Path $Python)) {
    Write-Host "Python not found at $Python" -ForegroundColor Red
    exit 1
}

# Offline model cache; nothing is downloaded at demo time.
$env:HF_HOME = Join-Path $Repo "index\pilot-model-cache"
$env:HF_HUB_OFFLINE = "1"
$env:TRANSFORMERS_OFFLINE = "1"
$env:DEMO_ALLOW_MODAL = if ($AllowModal) { "1" } else { "0" }
$env:DEMO_UPLOAD_MODE = if ($LocalUpload) { "local" } else { "" }
$UploadState = if ($LocalUpload) { "on, indexed on this laptop" } elseif ($AllowModal) { "on, indexed on Modal" } else { "off" }

$freeGb = [math]::Round((Get-CimInstance Win32_OperatingSystem).FreePhysicalMemory / 1MB, 1)
Write-Host "Free physical memory: $freeGb GB"
if ($freeGb -lt 6) {
    Write-Host "WARNING: less than 6 GB free - close other heavy programs before starting." -ForegroundColor Yellow
}

Write-Host ""
Write-Host "Starting the demo server. Model loading takes a while on first start."
Write-Host "Do not open the audience screen until this window prints READY."
Write-Host "Live upload: $UploadState"
Write-Host "Press Ctrl+C to stop the server."
Write-Host ""

Push-Location $Repo
$server = Start-Process -FilePath $Python -NoNewWindow -PassThru -ArgumentList @(
    "-m", "uvicorn", "app.server:app", "--host", "127.0.0.1", "--port", "8000", "--workers", "1")
try {
    # Poll /api/health every 2 s while the server runs in this console.
    $lastDone = -1
    $finished = $false
    while (-not $server.HasExited) {
        Start-Sleep -Seconds 2
        if ($finished) { continue }
        try {
            $h = Invoke-RestMethod -Uri "$Url/api/health" -TimeoutSec 3
        } catch {
            continue
        }
        if ($h.state -eq "ready") {
            Write-Host "READY - open $Url" -ForegroundColor Green
            $finished = $true
        } elseif ($h.state -eq "error") {
            Write-Host "ERROR: $($h.message)" -ForegroundColor Red
            Write-Host "Hint: check the messages above, free memory, and restart run_demo.ps1."
            $finished = $true
        } else {
            $done = @($h.steps | Where-Object { $_.done }).Count
            if ($done -ne $lastDone) {
                $lastDone = $done
                $current = ($h.steps | Where-Object { -not $_.done } | Select-Object -First 1).name
                Write-Host "Warming up: $done/$(@($h.steps).Count) steps done. Now: $current"
            }
        }
    }
    Write-Host "Server exited with code $($server.ExitCode)."
} finally {
    if (-not $server.HasExited) { Stop-Process -Id $server.Id -Force -ErrorAction SilentlyContinue }
    Pop-Location
}
