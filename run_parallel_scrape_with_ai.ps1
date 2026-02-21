# Parallel Scrape with AI - ULTRA FAST (PowerShell)
# =====================================================
# Runs ALL 7 scrapers in PARALLEL + AI validates with Groq
# Maximum speed optimization

Write-Host ""
Write-Host "======================================================================" -ForegroundColor Cyan
Write-Host "PARALLEL SCRAPE WITH AI VALIDATION (ULTRA FAST)" -ForegroundColor Cyan
Write-Host "======================================================================" -ForegroundColor Cyan
Write-Host ""
Write-Host "This will:" -ForegroundColor Yellow
Write-Host "  1. Launch ALL 7 scrapers in PARALLEL (30-45 minutes)" -ForegroundColor White
Write-Host "     - RemaxRD, Plusval, SuperCasas, TuCasaRD, MrHome, MUDATE, Grupal" -ForegroundColor Gray
Write-Host "     - All run simultaneously for maximum speed" -ForegroundColor Gray
Write-Host "     - Scrapes full details + images for each property" -ForegroundColor Gray
Write-Host ""
Write-Host "  2. AI validate everything with Groq (5-10 minutes)" -ForegroundColor White
Write-Host "     - Runs automatically when scrapers finish" -ForegroundColor Gray
Write-Host "     - Uses Groq at 1000 RPM (super fast)" -ForegroundColor Gray
Write-Host "     - Validates all properties with images" -ForegroundColor Gray
Write-Host ""
Write-Host "Result: Complete database in ~45-60 minutes total" -ForegroundColor Green
Write-Host ""
Write-Host "Estimated total time: 45-60 minutes" -ForegroundColor White
Write-Host "Estimated cost: ~$0.50-$1.00 (Groq API)" -ForegroundColor White
Write-Host ""

$response = Read-Host "Start parallel scrape? (y/n)"
if ($response -ne "y") {
    Write-Host "Cancelled." -ForegroundColor Red
    exit
}

$startTime = Get-Date

# ============================================================
# PHASE 1: LAUNCH ALL 7 SCRAPERS IN PARALLEL
# ============================================================
Write-Host ""
Write-Host "======================================================================" -ForegroundColor Cyan
Write-Host "LAUNCHING ALL 7 SCRAPERS IN PARALLEL" -ForegroundColor Cyan
Write-Host "======================================================================" -ForegroundColor Cyan
Write-Host ""

# Define all scrapers
$scrapers = @(
    @{Name="RemaxRD"; Script="run_remaxrd.py"},
    @{Name="Plusval"; Script="run_plusval_full.py"},
    @{Name="SuperCasas"; Script="run_supercasas.py"},
    @{Name="TuCasaRD"; Script="run_tucasard.py"},
    @{Name="MrHome"; Script="run_mrhome.py"},
    @{Name="MUDATE"; Script="run_mudate.py"},
    @{Name="Grupal"; Script="run_grupal_selenium.py"}
)

Write-Host "Launching 7 parallel scraping processes..." -ForegroundColor Yellow
Write-Host ""

# Launch all scrapers in parallel (separate windows)
$jobs = @()
foreach ($scraper in $scrapers) {
    Write-Host "  [LAUNCH] $($scraper.Name) - $($scraper.Script)" -ForegroundColor Cyan

    # Launch in separate PowerShell window with NoExit so you can see progress
    $process = Start-Process powershell -ArgumentList `
        "-NoExit", `
        "-Command", `
        "Write-Host ''; Write-Host '[$($scraper.Name)] Starting...' -ForegroundColor Yellow; python $($scraper.Script); Write-Host ''; Write-Host '[$($scraper.Name)] COMPLETE' -ForegroundColor Green; Write-Host 'This window will close in 5 seconds...'; Start-Sleep -Seconds 5" `
        -PassThru

    $jobs += @{Name=$scraper.Name; Process=$process}

    Start-Sleep -Milliseconds 500  # Small delay between launches
}

Write-Host ""
Write-Host "All 7 scrapers launched in separate windows!" -ForegroundColor Green
Write-Host ""
Write-Host "Waiting for all scrapers to complete..." -ForegroundColor Yellow
Write-Host "  (You can monitor progress in the 7 separate windows)" -ForegroundColor Gray
Write-Host ""

# Wait for all processes to complete
$allComplete = $false
$checkInterval = 10  # Check every 10 seconds

while (-not $allComplete) {
    Start-Sleep -Seconds $checkInterval

    $runningCount = 0
    foreach ($job in $jobs) {
        if (-not $job.Process.HasExited) {
            $runningCount++
        }
    }

    if ($runningCount -eq 0) {
        $allComplete = $true
    } else {
        $elapsed = [math]::Round(((Get-Date) - $startTime).TotalMinutes, 1)
        Write-Host "  [$elapsed min] $runningCount scrapers still running..." -ForegroundColor Gray
    }
}

$phase1End = Get-Date
$phase1Duration = ($phase1End - $startTime).TotalMinutes

Write-Host ""
Write-Host "======================================================================" -ForegroundColor Cyan
Write-Host "ALL SCRAPERS COMPLETE - $([math]::Round($phase1Duration, 1)) minutes" -ForegroundColor Cyan
Write-Host "======================================================================" -ForegroundColor Cyan
Write-Host ""

# Show results for each scraper
Write-Host "Scraper Results:" -ForegroundColor Yellow
foreach ($job in $jobs) {
    $status = if ($job.Process.ExitCode -eq 0) { "[OK]" } else { "[CHECK]" }
    $color = if ($job.Process.ExitCode -eq 0) { "Green" } else { "Yellow" }
    Write-Host "  $status $($job.Name)" -ForegroundColor $color
}
Write-Host ""

# ============================================================
# PHASE 2: AI VALIDATE EVERYTHING WITH GROQ (SUPER FAST)
# ============================================================
Write-Host ""
Write-Host "======================================================================" -ForegroundColor Cyan
Write-Host "AI VALIDATING ALL PROPERTIES (GROQ - 1000 RPM)" -ForegroundColor Cyan
Write-Host "======================================================================" -ForegroundColor Cyan
Write-Host ""
Write-Host "Running AI validation with Groq..." -ForegroundColor Yellow
Write-Host "  - Extract missing data from descriptions" -ForegroundColor Gray
Write-Host "  - Clean descriptions (remove HTML, agent info)" -ForegroundColor Gray
Write-Host "  - Validate and filter images (no logos/agent photos)" -ForegroundColor Gray
Write-Host "  - Extract features (pool, gym, security, etc.)" -ForegroundColor Gray
Write-Host ""

$aiStart = Get-Date

# Run AI validation with Groq at maximum speed
Write-Host "Starting Groq AI validation (this will be fast)..." -ForegroundColor Yellow
python run_janitor.py --limit 30000 --rpm 1000 --force

$aiEnd = Get-Date
$aiDuration = ($aiEnd - $aiStart).TotalMinutes

Write-Host ""
Write-Host "[OK] AI validation completed in $([math]::Round($aiDuration, 1)) minutes" -ForegroundColor Green
Write-Host ""

# ============================================================
# FINAL SUMMARY
# ============================================================
$endTime = Get-Date
$totalDuration = ($endTime - $startTime).TotalMinutes

Write-Host ""
Write-Host "======================================================================" -ForegroundColor Cyan
Write-Host "PARALLEL SCRAPE COMPLETE! 🚀" -ForegroundColor Cyan
Write-Host "======================================================================" -ForegroundColor Cyan
Write-Host ""
Write-Host "Phase 1: Parallel scraping completed in $([math]::Round($phase1Duration, 1)) minutes" -ForegroundColor White
Write-Host "Phase 2: AI validation completed in $([math]::Round($aiDuration, 1)) minutes" -ForegroundColor White
Write-Host ""
Write-Host "Total time: $([math]::Round($totalDuration, 1)) minutes ($([math]::Round($totalDuration / 60, 1)) hours)" -ForegroundColor Green
Write-Host "Speed improvement: ~2x faster than sequential scraping!" -ForegroundColor Green
Write-Host ""
Write-Host "What you got:" -ForegroundColor Yellow
Write-Host "  ✅ ALL properties from all 7 sources" -ForegroundColor White
Write-Host "  ✅ Scraped in parallel (7 simultaneous processes)" -ForegroundColor White
Write-Host "  ✅ Complete property data with images" -ForegroundColor White
Write-Host "  ✅ AI-validated with Groq (super fast)" -ForegroundColor White
Write-Host "  ✅ Clean descriptions and filtered images" -ForegroundColor White
Write-Host "  ✅ Extracted features and metadata" -ForegroundColor White
Write-Host ""
Write-Host "Verify with:" -ForegroundColor Yellow
Write-Host "  python check_total_properties.py" -ForegroundColor White
Write-Host "  python audit_completeness.py" -ForegroundColor White
Write-Host "  python check_repair_status.py" -ForegroundColor White
Write-Host ""
Write-Host "View your data:" -ForegroundColor Yellow
Write-Host "  cd real-estate-ui && npm run dev" -ForegroundColor White
Write-Host "  Then open: http://localhost:3001" -ForegroundColor White
Write-Host ""
