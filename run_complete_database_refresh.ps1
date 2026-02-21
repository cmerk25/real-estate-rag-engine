# Complete Database Refresh - PowerShell Edition
# ================================================
# Discovers ALL new properties + Re-validates ALL existing properties
#
# Phase 1: Run all scrapers to discover new listings
# Phase 2: Force re-validate everything with AI (parallel + batch processing)

Write-Host ""
Write-Host "======================================================================" -ForegroundColor Cyan
Write-Host "COMPLETE DATABASE REFRESH (3-PHASE)" -ForegroundColor Cyan
Write-Host "======================================================================" -ForegroundColor Cyan
Write-Host ""
Write-Host "This will:" -ForegroundColor Yellow
Write-Host "  PHASE 1:   Discover and scrape new properties (1-2 hours)" -ForegroundColor White
Write-Host "             - Plusval, RemaxRD, SuperCasas, TuCasaRD, MrHome, MUDATE, Grupal" -ForegroundColor Gray
Write-Host "             - Scans until no more properties found" -ForegroundColor Gray
Write-Host ""
Write-Host "  PHASE 1.5: AI validate new properties (~15-30 min)" -ForegroundColor White
Write-Host "             - Extract missing data from descriptions" -ForegroundColor Gray
Write-Host "             - Clean descriptions and validate images" -ForegroundColor Gray
Write-Host "             - Uses Gemini free tier (fast for new properties only)" -ForegroundColor Gray
Write-Host ""
Write-Host "  PHASE 2:   Force re-validate ALL properties (2-3 hours)" -ForegroundColor White
Write-Host "             - 3 parallel processes with Groq AI" -ForegroundColor Gray
Write-Host "             - Complete re-scrape and validation of everything" -ForegroundColor Gray
Write-Host ""
Write-Host "Estimated total time: 4-6 hours" -ForegroundColor White
Write-Host "Estimated cost: ~$1.50-$2.00 (Groq API in Phase 2)" -ForegroundColor White
Write-Host ""

$response = Read-Host "Start complete refresh? (y/n)"
if ($response -ne "y") {
    Write-Host "Cancelled." -ForegroundColor Red
    exit
}

$startTime = Get-Date

# ============================================================
# PHASE 1: DISCOVER NEW PROPERTIES
# ============================================================
Write-Host ""
Write-Host "======================================================================" -ForegroundColor Cyan
Write-Host "PHASE 1: DISCOVERING NEW PROPERTIES" -ForegroundColor Cyan
Write-Host "======================================================================" -ForegroundColor Cyan
Write-Host ""

# Array of scrapers to run (in order of speed - fastest first)
$scrapers = @(
    @{Name="RemaxRD"; Script="run_remaxrd.py"; Description="API-based, ~6,800 properties"},
    @{Name="Plusval"; Script="run_plusval_full.py"; Description="HTTP requests, ~6,900 properties"},
    @{Name="SuperCasas"; Script="run_supercasas.py"; Description="Selenium, ~2,800 properties"},
    @{Name="TuCasaRD"; Script="run_tucasard.py"; Description="Playwright, ~2,200 properties"},
    @{Name="MrHome"; Script="run_mrhome.py"; Description="Playwright, ~1,600 properties"},
    @{Name="MUDATE"; Script="run_mudate.py"; Description="Playwright, ~1,500 properties"},
    @{Name="Grupal"; Script="run_grupal_selenium.py"; Description="Selenium, ~500 properties"}
)

$phase1Results = @{}

foreach ($scraper in $scrapers) {
    Write-Host ""
    Write-Host "[$($scraper.Name)] Starting..." -ForegroundColor Yellow
    Write-Host "  Description: $($scraper.Description)" -ForegroundColor Gray
    Write-Host "  Script: $($scraper.Script)" -ForegroundColor Gray

    $scraperStart = Get-Date

    try {
        # Run scraper and capture output
        python $scraper.Script

        $scraperEnd = Get-Date
        $scraperDuration = ($scraperEnd - $scraperStart).TotalMinutes

        if ($LASTEXITCODE -eq 0) {
            Write-Host "  [OK] Completed in $([math]::Round($scraperDuration, 1)) minutes" -ForegroundColor Green
            $phase1Results[$scraper.Name] = "Success"
        } else {
            Write-Host "  [FAILED] Exit code: $LASTEXITCODE" -ForegroundColor Red
            $phase1Results[$scraper.Name] = "Failed"
        }
    }
    catch {
        Write-Host "  [ERROR] $($_.Exception.Message)" -ForegroundColor Red
        $phase1Results[$scraper.Name] = "Error"
    }

    # Brief pause between scrapers
    Start-Sleep -Seconds 2
}

# Phase 1 Summary
Write-Host ""
Write-Host "======================================================================" -ForegroundColor Cyan
Write-Host "PHASE 1 COMPLETE" -ForegroundColor Cyan
Write-Host "======================================================================" -ForegroundColor Cyan
Write-Host ""
Write-Host "Scraper Results:" -ForegroundColor Yellow
foreach ($result in $phase1Results.GetEnumerator()) {
    $status = if ($result.Value -eq "Success") { "[OK]" } else { "[FAILED]" }
    $color = if ($result.Value -eq "Success") { "Green" } else { "Red" }
    Write-Host "  $status $($result.Key)" -ForegroundColor $color
}
Write-Host ""

# Ask to continue to phase 1.5
$response = Read-Host "Continue to Phase 1.5 (AI validate new properties)? (y/n)"
if ($response -ne "y") {
    Write-Host "Stopped after Phase 1." -ForegroundColor Yellow
    exit
}

# ============================================================
# PHASE 1.5: AI VALIDATE NEW PROPERTIES
# ============================================================
Write-Host ""
Write-Host "======================================================================" -ForegroundColor Cyan
Write-Host "PHASE 1.5: AI VALIDATING NEW PROPERTIES" -ForegroundColor Cyan
Write-Host "======================================================================" -ForegroundColor Cyan
Write-Host ""
Write-Host "Running AI Janitor on newly discovered properties:" -ForegroundColor Yellow
Write-Host "  - Extract missing bedrooms/bathrooms from descriptions" -ForegroundColor Gray
Write-Host "  - Clean descriptions (remove HTML, agent info)" -ForegroundColor Gray
Write-Host "  - Validate prices and classify property types" -ForegroundColor Gray
Write-Host "  - Extract features (pool, gym, security, etc.)" -ForegroundColor Gray
Write-Host "  - Filter and validate images" -ForegroundColor Gray
Write-Host ""

$janitorStart = Get-Date

Write-Host "Starting AI Janitor..." -ForegroundColor Yellow
python run_janitor.py --limit 5000 --rpm 100

$janitorEnd = Get-Date
$janitorDuration = ($janitorEnd - $janitorStart).TotalMinutes

Write-Host ""
Write-Host "[OK] AI Janitor completed in $([math]::Round($janitorDuration, 1)) minutes" -ForegroundColor Green
Write-Host ""

# Ask to continue to phase 2
$response = Read-Host "Continue to Phase 2 (force re-validate all properties)? (y/n)"
if ($response -ne "y") {
    Write-Host "Stopped after Phase 1.5." -ForegroundColor Yellow
    exit
}

# ============================================================
# PHASE 2: FORCE RE-VALIDATE ALL PROPERTIES
# ============================================================
Write-Host ""
Write-Host "======================================================================" -ForegroundColor Cyan
Write-Host "PHASE 2: RE-VALIDATING ALL PROPERTIES (FORCE MODE)" -ForegroundColor Cyan
Write-Host "======================================================================" -ForegroundColor Cyan
Write-Host ""
Write-Host "This will launch 3 parallel processes:" -ForegroundColor Yellow
Write-Host "  - Process 1: ~7,500 properties" -ForegroundColor White
Write-Host "  - Process 2: ~7,500 properties" -ForegroundColor White
Write-Host "  - Process 3: Remaining properties" -ForegroundColor White
Write-Host ""
Write-Host "Total: ALL properties in database (force re-validation)" -ForegroundColor White
Write-Host "Estimated time: 2-3 hours with batch processing" -ForegroundColor White
Write-Host ""

Start-Sleep -Seconds 2

# Groq configuration
$groqKey = $env:GROQ_API_KEY
$batchSize = 10
$groqFlag = if ($groqKey) { "--use-groq --groq-api-key $groqKey --batch-size $batchSize" } else { "" }

Write-Host "AI Provider: Groq (llama-3.1-8b-instant)" -ForegroundColor Cyan
Write-Host "Batch processing: $batchSize concurrent per process" -ForegroundColor Cyan
Write-Host "Total concurrent: $($batchSize * 3) properties across all processes" -ForegroundColor Cyan
Write-Host ""

# Clear any previous progress to start fresh
if (Test-Path "logs\repair_progress.json") {
    Write-Host "Clearing previous repair progress..." -ForegroundColor Yellow
    Remove-Item "logs\repair_progress.json" -Force
}

# Launch 3 parallel repair processes with force mode
Write-Host "Launching 3 repair processes..." -ForegroundColor Green
Write-Host ""

# Process 1
Start-Process powershell -ArgumentList "-NoExit", "-Command", "python smart_repair.py --force --limit 7500 $groqFlag; Write-Host ''; Write-Host 'Process 1 COMPLETE' -ForegroundColor Green; Write-Host 'Press any key to close...'; `$null = `$Host.UI.RawUI.ReadKey('NoEcho,IncludeKeyDown')"

Start-Sleep -Seconds 2

# Process 2
Start-Process powershell -ArgumentList "-NoExit", "-Command", "python smart_repair.py --force --limit 7500 --offset 7500 $groqFlag; Write-Host ''; Write-Host 'Process 2 COMPLETE' -ForegroundColor Green; Write-Host 'Press any key to close...'; `$null = `$Host.UI.RawUI.ReadKey('NoEcho,IncludeKeyDown')"

Start-Sleep -Seconds 2

# Process 3
Start-Process powershell -ArgumentList "-NoExit", "-Command", "python smart_repair.py --force --limit 7500 --offset 15000 $groqFlag; Write-Host ''; Write-Host 'Process 3 COMPLETE' -ForegroundColor Green; Write-Host 'Press any key to close...'; `$null = `$Host.UI.RawUI.ReadKey('NoEcho,IncludeKeyDown')"

Write-Host ""
Write-Host "3 parallel processes launched!" -ForegroundColor Green
Write-Host ""
Write-Host "Monitor progress:" -ForegroundColor Yellow
Write-Host "  python check_repair_status.py" -ForegroundColor White
Write-Host "  python audit_completeness.py" -ForegroundColor White
Write-Host ""
Write-Host "Check logs:" -ForegroundColor Yellow
Write-Host "  tail -f logs/smart_repair.log" -ForegroundColor White
Write-Host ""

# Calculate total time
$endTime = Get-Date
$totalDuration = ($endTime - $startTime).TotalMinutes

Write-Host "======================================================================" -ForegroundColor Cyan
Write-Host "COMPLETE REFRESH LAUNCHED" -ForegroundColor Cyan
Write-Host "======================================================================" -ForegroundColor Cyan
Write-Host ""
Write-Host "Phase 1:   Discovery completed in $([math]::Round($totalDuration, 1)) minutes" -ForegroundColor White
Write-Host "Phase 1.5: AI validation completed" -ForegroundColor White
Write-Host "Phase 2:   Re-validation running in 3 parallel windows" -ForegroundColor White
Write-Host ""
Write-Host "Estimated completion: 2-3 hours from now" -ForegroundColor Yellow
Write-Host ""
Write-Host "What Phase 2 is doing:" -ForegroundColor Yellow
Write-Host "  - Re-scraping ALL properties from source URLs" -ForegroundColor Gray
Write-Host "  - AI validating with Groq (extract data, clean descriptions)" -ForegroundColor Gray
Write-Host "  - Filtering images (no agent photos/logos)" -ForegroundColor Gray
Write-Host "  - Updating database with complete, verified data" -ForegroundColor Gray
Write-Host ""
Write-Host "When complete, verify with:" -ForegroundColor Yellow
Write-Host "  python audit_completeness.py" -ForegroundColor White
Write-Host "  python check_total_properties.py" -ForegroundColor White
Write-Host ""
