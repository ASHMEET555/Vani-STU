# Start VaniSTU server in deterministic replay mode (Windows PowerShell)
param (
    [string]$HostAddress = "127.0.0.1",
    [int]$Port = 8000
)

Write-Host "==========================================================" -ForegroundColor Cyan
Write-Host "Starting VaniSTU Duplex Server (Replay Mode)" -ForegroundColor Green
Write-Host "URL: http://$HostAddress`:$Port" -ForegroundColor Yellow
Write-Host "==========================================================" -ForegroundColor Cyan

python -m uvicorn src.server.app:app --host $HostAddress --port $Port
