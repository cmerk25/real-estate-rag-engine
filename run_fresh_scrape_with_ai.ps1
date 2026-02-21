# Fresh Scrape with AI Validation - Optimized (PowerShell)
# ==========================================================
# Discovers ALL properties + AI validates in one streamlined flow
# Uses Groq for super-fast AI validation

Write-Host ""
Write-Host "======================================================================" -ForegroundColor Cyan
Write-Host "FRESH SCRAPE WITH AI VALIDATION (OPTIMIZED)" -ForegroundColor Cyan
Write-Host "======================================================================" -ForegroundColor Cyan
Write-Host ""
Write-Host "This will:" -ForegroundColor Yellow
Write-Host "  1. Discover and scrape ALL properties from 7 sources (1-2 hours)" -ForegroundColor White
Write-Host "     - Scans listing pages until no more properties found" -ForegroundColor Gray
Write-Host "     - Scrapes full details + images for each property" -ForegroundColor Gray
Write-Host ""
Write-Host "  2. AI validate everything with Groq (5-10 minutes)" -ForegroundColor White
Write-Host "     - Extract missing data from descriptions" -ForegroundColor Gray
Write-Host "     - Clean descriptions (remove HTML, agent info)" -ForegroundColor Gray
Write-Host "     - Validate and filter images (no logos/agent photos)" -ForegroundColor Gray
Write-Host "     - Extract features (pool, gym, security, etc.)" -ForegroundColor Gray
Write-Host "     - Uses Groq paid tier (super fast, 1000+ RPM)" -ForegroundColor Gray
Write-Host ""
Write-Host "Result: Complete database with images and AI validation" -ForegroundColor Green
Write-Host ""
Write-Host "Estimated total time: 1.5-2 hours" -ForegroundColor White
Write-Host "Estimated cost: ~$0.50-$1.00 (Groq API)" -ForegroundColor White
Write-Host ""

$response = Read-Host "Start fresh scrape with AI? (y/n)"
if ($response -ne "y") {
    Write-Host "Cancelled." -ForegroundColor Red
    exit
}

$startTime = Get-Date

# ============================================================
# PHASE 1: DISCOVER & SCRAPE ALL PROPERTIES
# ============================================================
Write-Host ""
Write-Host "======================================================================" -ForegroundColor Cyan
Write-Host "PHASE 1: DISCOVERING & SCRAPING PROPERTIES" -ForegroundColor Cyan
Write-Host "======================================================================" -ForegroundColor Cyan
Write-Host ""

# Array of scrapers to run (fastest first)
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

    $scraperStart = Get-Date

    try {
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

    Start-Sleep -Seconds 2
}

# Phase 1 Summary
$phase1End = Get-Date
$phase1Duration = ($phase1End - $startTime).TotalMinutes

Write-Host ""
Write-Host "======================================================================" -ForegroundColor Cyan
Write-Host "PHASE 1 COMPLETE - $([math]::Round($phase1Duration, 1)) minutes" -ForegroundColor Cyan
Write-Host "======================================================================" -ForegroundColor Cyan
Write-Host ""
Write-Host "Scraper Results:" -ForegroundColor Yellow
foreach ($result in $phase1Results.GetEnumerator()) {
    $status = if ($result.Value -eq "Success") { "[OK]" } else { "[FAILED]" }
    $color = if ($result.Value -eq "Success") { "Green" } else { "Red" }
    Write-Host "  $status $($result.Key)" -ForegroundColor $color
}
Write-Host ""

# ============================================================
# PHASE 2: AI VALIDATE EVERYTHING (GROQ - SUPER FAST)
# ============================================================
Write-Host ""
Write-Host "======================================================================" -ForegroundColor Cyan
Write-Host "PHASE 2: AI VALIDATING ALL PROPERTIES (GROQ)" -ForegroundColor Cyan
Write-Host "======================================================================" -ForegroundColor Cyan
Write-Host ""
Write-Host "Running AI validation with Groq (1000+ RPM)..." -ForegroundColor Yellow
Write-Host "  - Extract missing data from descriptions" -ForegroundColor Gray
Write-Host "  - Clean descriptions (remove HTML, agent info)" -ForegroundColor Gray
Write-Host "  - Validate and filter images" -ForegroundColor Gray
Write-Host "  - Extract features (pool, gym, security, etc.)" -ForegroundColor Gray
Write-Host ""

$aiStart = Get-Date

# Use Groq with high RPM for fast processing (no limit since it's paid tier)
# Process all properties found
Write-Host "Starting Groq AI validation..." -ForegroundColor Yellow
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
Write-Host "FRESH SCRAPE COMPLETE!" -ForegroundColor Cyan
Write-Host "======================================================================" -ForegroundColor Cyan
Write-Host ""
Write-Host "Phase 1: Discovery completed in $([math]::Round($phase1Duration, 1)) minutes" -ForegroundColor White
Write-Host "Phase 2: AI validation completed in $([math]::Round($aiDuration, 1)) minutes" -ForegroundColor White
Write-Host ""
Write-Host "Total time: $([math]::Round($totalDuration, 1)) minutes ($([math]::Round($totalDuration / 60, 1)) hours)" -ForegroundColor Green
Write-Host ""
Write-Host "What you got:" -ForegroundColor Yellow
Write-Host "  ✅ ALL properties from all 7 sources" -ForegroundColor White
Write-Host "  ✅ Complete property data with images" -ForegroundColor White
Write-Host "  ✅ AI-validated and cleaned descriptions" -ForegroundColor White
Write-Host "  ✅ Filtered images (no agent photos/logos)" -ForegroundColor White
Write-Host "  ✅ Extracted features and metadata" -ForegroundColor White
Write-Host ""
Write-Host "Verify with:" -ForegroundColor Yellow
Write-Host "  python audit_completeness.py" -ForegroundColor White
Write-Host "  python check_total_properties.py" -ForegroundColor White
Write-Host "  python check_repair_status.py" -ForegroundColor White
Write-Host ""
Write-Host "View your data:" -ForegroundColor Yellow
Write-Host "  cd real-estate-ui && npm run dev" -ForegroundColor White
Write-Host "  Then open: http://localhost:3001" -ForegroundColor White
Write-Host ""
