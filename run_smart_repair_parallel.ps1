# Smart Repair - Parallel Execution (PowerShell)
# Re-scrapes properties with missing data using AI validation
# Runs 3 parallel processes to maximize throughput

Write-Host ""
Write-Host "======================================================================" -ForegroundColor Cyan
Write-Host "SMART REPAIR - PARALLEL EXECUTION (FORCE MODE)" -ForegroundColor Cyan
Write-Host "======================================================================" -ForegroundColor Cyan
Write-Host ""
Write-Host "This will launch 3 parallel repair processes:" -ForegroundColor Yellow
Write-Host "  - Process 1: ~7,500 properties" -ForegroundColor White
Write-Host "  - Process 2: ~7,500 properties" -ForegroundColor White
Write-Host "  - Process 3: ~7,282 properties" -ForegroundColor White
Write-Host ""
Write-Host "Total: 22,282 properties (ALL properties - force mode)" -ForegroundColor White
Write-Host "Estimated time: 2-3 hours with batch processing" -ForegroundColor White
Write-Host ""
Write-Host "Each process will:" -ForegroundColor Yellow
Write-Host "  1. Re-scrape properties from source URLs" -ForegroundColor White
Write-Host "  2. AI validate with Gemini (extract data, clean descriptions)" -ForegroundColor White
Write-Host "  3. Filter property images (no agent photos/logos)" -ForegroundColor White
Write-Host "  4. Update database with complete data" -ForegroundColor White
Write-Host ""

$response = Read-Host "Start parallel repair? (y/n)"
if ($response -ne "y") {
    Write-Host "Cancelled." -ForegroundColor Red
    exit
}

Write-Host ""
Write-Host "Launching 3 repair processes..." -ForegroundColor Green
Write-Host ""

# Groq API key (uncomment and set if using Groq)
$groqKey = $env:GROQ_API_KEY
$batchSize = 10  # 10 concurrent properties per process (balanced speed)
$groqFlag = if ($groqKey) { "--use-groq --groq-api-key $groqKey --batch-size $batchSize" } else { "" }

Write-Host "Batch processing: $batchSize concurrent per process" -ForegroundColor Cyan
Write-Host "Total concurrent: $($batchSize * 3) properties across all processes" -ForegroundColor Cyan
Write-Host ""

# Process 1: First ~7,500 properties
Start-Process powershell -ArgumentList "-NoExit", "-Command", "python smart_repair.py --force --limit 7500 $groqFlag; Write-Host ''; Write-Host 'Process 1 COMPLETE' -ForegroundColor Green; Write-Host 'Press any key to close...'; `$null = `$Host.UI.RawUI.ReadKey('NoEcho,IncludeKeyDown')"

Start-Sleep -Seconds 2

# Process 2: Next ~7,500 properties
Start-Process powershell -ArgumentList "-NoExit", "-Command", "python smart_repair.py --force --limit 7500 --offset 7500 $groqFlag; Write-Host ''; Write-Host 'Process 2 COMPLETE' -ForegroundColor Green; Write-Host 'Press any key to close...'; `$null = `$Host.UI.RawUI.ReadKey('NoEcho,IncludeKeyDown')"

Start-Sleep -Seconds 2

# Process 3: Remaining properties
Start-Process powershell -ArgumentList "-NoExit", "-Command", "python smart_repair.py --force --limit 7500 --offset 15000 $groqFlag; Write-Host ''; Write-Host 'Process 3 COMPLETE' -ForegroundColor Green; Write-Host 'Press any key to close...'; `$null = `$Host.UI.RawUI.ReadKey('NoEcho,IncludeKeyDown')"

Write-Host ""
Write-Host "3 processes launched in separate windows!" -ForegroundColor Green
Write-Host ""
Write-Host "Monitor progress:" -ForegroundColor Yellow
Write-Host "  python check_repair_status.py" -ForegroundColor White
Write-Host "  python audit_completeness.py" -ForegroundColor White
Write-Host ""
Write-Host "Check logs:" -ForegroundColor Yellow
Write-Host "  tail -f logs/smart_repair.log" -ForegroundColor White
Write-Host ""
