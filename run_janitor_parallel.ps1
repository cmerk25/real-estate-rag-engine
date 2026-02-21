# AI Janitor - Parallel Processing Mode (PowerShell)
# Launches 3 parallel janitor processes within free tier limits

Write-Host ""
Write-Host "============================================================" -ForegroundColor Cyan
Write-Host "  AI JANITOR - PARALLEL PROCESSING MODE" -ForegroundColor Cyan
Write-Host "============================================================" -ForegroundColor Cyan
Write-Host ""
Write-Host "Starting 3 parallel janitor processes..." -ForegroundColor Yellow
Write-Host "Each process: ~1,400 properties at 5 RPM" -ForegroundColor Yellow
Write-Host "Total: ~14 RPM (within free tier limit)" -ForegroundColor Yellow
Write-Host ""
Write-Host "Press Ctrl+C to stop all processes" -ForegroundColor Red
Write-Host "============================================================" -ForegroundColor Cyan
Write-Host ""

# Get script directory
$scriptPath = Split-Path -Parent $MyInvocation.MyCommand.Path

# Launch 3 parallel processes
Write-Host "[1/3] Starting Process 1..." -ForegroundColor Green
Start-Process powershell -ArgumentList "-NoExit", "-Command", "cd '$scriptPath'; python run_janitor.py --limit 1400 --rpm 5" -WindowStyle Normal
Start-Sleep -Seconds 2

Write-Host "[2/3] Starting Process 2..." -ForegroundColor Green
Start-Process powershell -ArgumentList "-NoExit", "-Command", "cd '$scriptPath'; python run_janitor.py --limit 1400 --rpm 5" -WindowStyle Normal
Start-Sleep -Seconds 2

Write-Host "[3/3] Starting Process 3..." -ForegroundColor Green
Start-Process powershell -ArgumentList "-NoExit", "-Command", "cd '$scriptPath'; python run_janitor.py --limit 1400 --rpm 5" -WindowStyle Normal

Write-Host ""
Write-Host "============================================================" -ForegroundColor Cyan
Write-Host "  3 JANITOR PROCESSES LAUNCHED!" -ForegroundColor Green
Write-Host "============================================================" -ForegroundColor Cyan
Write-Host ""
Write-Host "Monitor progress:" -ForegroundColor Yellow
Write-Host "  python check_janitor_status.py" -ForegroundColor White
Write-Host ""
Write-Host "Expected completion: ~4-5 hours" -ForegroundColor Yellow
Write-Host ""
Write-Host "Press any key to close this window..." -ForegroundColor Gray
$null = $Host.UI.RawUI.ReadKey("NoEcho,IncludeKeyDown")
