# Force AI Validate ALL Properties - Ultra Fast (PowerShell)
# =========================================================
# AI validates ALL 22,282 properties with Groq (1000 RPM)
# Fixes: images, price, beds, baths, location, description, características
# No scraping - just validates existing database

Write-Host ""
Write-Host "======================================================================" -ForegroundColor Cyan
Write-Host "FORCE AI VALIDATE ALL PROPERTIES (ULTRA FAST)" -ForegroundColor Cyan
Write-Host "======================================================================" -ForegroundColor Cyan
Write-Host ""
Write-Host "This will AI validate ALL 22,282 properties:" -ForegroundColor Yellow
Write-Host "  ✓ Extract missing beds/baths from descriptions" -ForegroundColor White
Write-Host "  ✓ Clean descriptions (remove HTML, agent info)" -ForegroundColor White
Write-Host "  ✓ Validate and filter images (no logos/agent photos)" -ForegroundColor White
Write-Host "  ✓ Extract features (pool, gym, security, etc.)" -ForegroundColor White
Write-Host "  ✓ Fix prices, locations, and all missing data" -ForegroundColor White
Write-Host ""
Write-Host "AI Provider: Groq (llama-3.1-8b-instant)" -ForegroundColor Cyan
Write-Host "Speed: 1000 RPM (super fast)" -ForegroundColor Cyan
Write-Host "Parallel: 3 processes × 10 concurrent = 30 properties at once" -ForegroundColor Cyan
Write-Host ""
Write-Host "Estimated time: 1.5-2 hours" -ForegroundColor White
Write-Host "Estimated cost: ~$1.00-$1.50 (well under $5 budget)" -ForegroundColor White
Write-Host ""

$response = Read-Host "Start AI validation? (y/n)"
if ($response -ne "y") {
    Write-Host "Cancelled." -ForegroundColor Red
    exit
}

$startTime = Get-Date

# Groq configuration
$groqKey = $env:GROQ_API_KEY
$batchSize = 10
$groqFlag = "--use-groq --groq-api-key $groqKey --batch-size $batchSize"

Write-Host ""
Write-Host "======================================================================" -ForegroundColor Cyan
Write-Host "LAUNCHING 3 PARALLEL AI VALIDATION PROCESSES" -ForegroundColor Cyan
Write-Host "======================================================================" -ForegroundColor Cyan
Write-Host ""
Write-Host "  Process 1: Properties 0-7,500 (10 concurrent)" -ForegroundColor Yellow
Write-Host "  Process 2: Properties 7,500-15,000 (10 concurrent)" -ForegroundColor Yellow
Write-Host "  Process 3: Properties 15,000-22,282 (10 concurrent)" -ForegroundColor Yellow
Write-Host ""
Write-Host "Total: 30 properties being validated simultaneously" -ForegroundColor Green
Write-Host ""

# Clear previous progress
if (Test-Path "logs\repair_progress.json") {
    Write-Host "Clearing previous progress..." -ForegroundColor Gray
    Remove-Item "logs\repair_progress.json" -Force
}

Write-Host "Launching 3 parallel processes..." -ForegroundColor Green
Write-Host ""

# Process 1: 0-7500
Start-Process powershell -ArgumentList "-NoExit", "-Command", "python smart_repair.py --force --limit 7500 $groqFlag; Write-Host ''; Write-Host '[PROCESS 1] COMPLETE' -ForegroundColor Green; Write-Host 'Press any key to close...'; `$null = `$Host.UI.RawUI.ReadKey('NoEcho,IncludeKeyDown')"

Start-Sleep -Seconds 2

# Process 2: 7500-15000
Start-Process powershell -ArgumentList "-NoExit", "-Command", "python smart_repair.py --force --limit 7500 --offset 7500 $groqFlag; Write-Host ''; Write-Host '[PROCESS 2] COMPLETE' -ForegroundColor Green; Write-Host 'Press any key to close...'; `$null = `$Host.UI.RawUI.ReadKey('NoEcho,IncludeKeyDown')"

Start-Sleep -Seconds 2

# Process 3: 15000-22282
Start-Process powershell -ArgumentList "-NoExit", "-Command", "python smart_repair.py --force --limit 7500 --offset 15000 $groqFlag; Write-Host ''; Write-Host '[PROCESS 3] COMPLETE' -ForegroundColor Green; Write-Host 'Press any key to close...'; `$null = `$Host.UI.RawUI.ReadKey('NoEcho,IncludeKeyDown')"

Write-Host ""
Write-Host "✓ All 3 processes launched in separate windows!" -ForegroundColor Green
Write-Host ""
Write-Host "Monitor progress:" -ForegroundColor Yellow
Write-Host "  python check_repair_status.py" -ForegroundColor White
Write-Host "  python audit_completeness.py" -ForegroundColor White
Write-Host ""
Write-Host "Check logs:" -ForegroundColor Yellow
Write-Host "  tail -f logs/smart_repair.log" -ForegroundColor White
Write-Host ""
Write-Host "What's happening:" -ForegroundColor Yellow
Write-Host "  - Each process validates 10 properties at once (30 total)" -ForegroundColor Gray
Write-Host "  - Groq AI extracts missing data from descriptions" -ForegroundColor Gray
Write-Host "  - Cleans descriptions and validates images" -ForegroundColor Gray
Write-Host "  - Extracts features and fixes all missing fields" -ForegroundColor Gray
Write-Host "  - Progress saved automatically (resume if interrupted)" -ForegroundColor Gray
Write-Host ""
Write-Host "Estimated completion: 1.5-2 hours from now" -ForegroundColor Green
Write-Host "Cost: ~$1.00-$1.50 (well under $5 budget)" -ForegroundColor Green
Write-Host ""
Write-Host "When complete, verify with:" -ForegroundColor Yellow
Write-Host "  python audit_completeness.py" -ForegroundColor White
Write-Host "  python check_total_properties.py" -ForegroundColor White
Write-Host ""
