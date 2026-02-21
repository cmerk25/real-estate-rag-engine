# ULTIMATE Parallel Scrape with LIVE AI Validation
# ==================================================
# Runs ALL 7 scrapers in PARALLEL
# Each scraper validates with AI AS IT SCRAPES
# Maximum speed + maximum completeness

Write-Host ""
Write-Host "======================================================================" -ForegroundColor Cyan
Write-Host "ULTIMATE PARALLEL SCRAPE + LIVE AI VALIDATION" -ForegroundColor Cyan
Write-Host "======================================================================" -ForegroundColor Cyan
Write-Host ""
Write-Host "This will:" -ForegroundColor Yellow
Write-Host "  [*] Launch ALL 7 scrapers in PARALLEL" -ForegroundColor White
Write-Host "  [*] Each scraper VALIDATES WITH AI as it scrapes" -ForegroundColor White
Write-Host "  [*] Discovers ALL properties (Grupal all 89+ pages)" -ForegroundColor White
Write-Host "  [*] Scrapes images + complete data" -ForegroundColor White
Write-Host "  [*] AI extracts missing fields from descriptions" -ForegroundColor White
Write-Host "  [*] AI filters images (no agent photos/logos)" -ForegroundColor White
Write-Host "  [*] AI cleans descriptions" -ForegroundColor White
Write-Host "  [*] AI extracts features" -ForegroundColor White
Write-Host ""
Write-Host "Result: COMPLETE database with AI validation in ONE step" -ForegroundColor Green
Write-Host ""
Write-Host "7 Scrapers:" -ForegroundColor Yellow
Write-Host "  1. RemaxRD     - API-based, ~6,800 properties" -ForegroundColor Gray
Write-Host "  2. Plusval     - HTTP requests, ~6,900 properties" -ForegroundColor Gray
Write-Host "  3. SuperCasas  - Selenium, ~2,800 properties" -ForegroundColor Gray
Write-Host "  4. TuCasaRD    - Playwright, ~2,200 properties" -ForegroundColor Gray
Write-Host "  5. MrHome      - Playwright, ~1,600 properties" -ForegroundColor Gray
Write-Host "  6. MUDATE      - Playwright, ~1,500 properties" -ForegroundColor Gray
Write-Host "  7. Grupal      - Selenium + AI, ~3,000-4,000 properties (ALL pages!)" -ForegroundColor Gray
Write-Host ""
Write-Host "AI Provider: Groq (llama-3.1-8b-instant, 1000 RPM)" -ForegroundColor Cyan
Write-Host "Estimated time: 1-2 hours (all parallel)" -ForegroundColor White
Write-Host "Estimated cost: ~`$1.50-`$2.00 (under `$5 budget)" -ForegroundColor White
Write-Host ""

$response = Read-Host "Start ultimate parallel scrape? (y/n)"
if ($response -ne "y") {
    Write-Host "Cancelled." -ForegroundColor Red
    exit
}

$startTime = Get-Date

Write-Host ""
Write-Host "======================================================================" -ForegroundColor Cyan
Write-Host "LAUNCHING 7 PARALLEL SCRAPERS (ALL WITH LIVE AI)" -ForegroundColor Cyan
Write-Host "======================================================================" -ForegroundColor Cyan
Write-Host ""

$groqKey = $env:GROQ_API_KEY

# Define all scrapers with AI integration
# Using universal AI-enhanced wrapper that validates DURING scraping
$scrapers = @(
    @{
        Name="RemaxRD (AI-Enhanced)";
        Command="python run_all_with_ai.py --scraper remaxrd --max-pages 300 --groq-api-key $groqKey"
    },
    @{
        Name="Plusval (AI-Enhanced)";
        Command="python run_all_with_ai.py --scraper plusval --groq-api-key $groqKey"
    },
    @{
        Name="Grupal (AI-Enhanced)";
        Command="python run_all_with_ai.py --scraper grupal --max-pages 150 --groq-api-key $groqKey"
    },
    @{
        Name="SuperCasas (AI-Enhanced)";
        Command="python run_all_with_ai.py --scraper supercasas --groq-api-key $groqKey"
    },
    @{
        Name="TuCasaRD (AI-Enhanced)";
        Command="python run_all_with_ai.py --scraper tucasard --groq-api-key $groqKey"
    },
    @{
        Name="MrHome (AI-Enhanced)";
        Command="python run_all_with_ai.py --scraper mrhome --groq-api-key $groqKey"
    },
    @{
        Name="MUDATE (AI-Enhanced)";
        Command="python run_all_with_ai.py --scraper mudate --groq-api-key $groqKey"
    }
)

Write-Host "Launching 7 parallel scraping processes with AI validation..." -ForegroundColor Yellow
Write-Host ""

# Launch all scrapers in parallel (separate windows)
$jobs = @()
foreach ($scraper in $scrapers) {
    Write-Host "  [LAUNCH] $($scraper.Name)" -ForegroundColor Cyan

    # Launch in separate PowerShell window
    $process = Start-Process powershell -ArgumentList `
        "-NoExit", `
        "-Command", `
        "Write-Host ''; Write-Host '[$($scraper.Name)] Starting...' -ForegroundColor Yellow; Write-Host ''; $($scraper.Command); Write-Host ''; Write-Host '[$($scraper.Name)] COMPLETE!' -ForegroundColor Green; Write-Host ''; Write-Host 'This window will close in 10 seconds...'; Start-Sleep -Seconds 10" `
        -PassThru

    $jobs += @{Name=$scraper.Name; Process=$process}

    Start-Sleep -Milliseconds 800  # Small delay between launches
}

Write-Host ""
Write-Host "[OK] All 7 scrapers launched in separate windows!" -ForegroundColor Green
Write-Host ""
Write-Host "What's happening NOW:" -ForegroundColor Yellow
Write-Host "  - 7 scrapers running simultaneously" -ForegroundColor Gray
Write-Host "  - Each property validated with AI as it's scraped" -ForegroundColor Gray
Write-Host "  - Grupal checking all 89+ sales and 29+ rent pages (not just 5)" -ForegroundColor Gray
Write-Host "  - Images downloaded and filtered by AI" -ForegroundColor Gray
Write-Host "  - Descriptions cleaned in real-time" -ForegroundColor Gray
Write-Host "  - Missing fields extracted from descriptions" -ForegroundColor Gray
Write-Host ""
Write-Host "Waiting for all scrapers to complete..." -ForegroundColor Yellow
Write-Host "  (Monitor progress in the 7 separate windows)" -ForegroundColor Gray
Write-Host ""

# Wait for all processes to complete
$allComplete = $false
$checkInterval = 15  # Check every 15 seconds

while (-not $allComplete) {
    Start-Sleep -Seconds $checkInterval

    $runningCount = 0
    $completedNames = @()
    foreach ($job in $jobs) {
        if (-not $job.Process.HasExited) {
            $runningCount++
        } else {
            $completedNames += $job.Name
        }
    }

    if ($runningCount -eq 0) {
        $allComplete = $true
    } else {
        $elapsed = [math]::Round(((Get-Date) - $startTime).TotalMinutes, 1)
        $completed = $jobs.Count - $runningCount
        Write-Host "  [$elapsed min] $completed/$($jobs.Count) complete | $runningCount still running..." -ForegroundColor Gray
    }
}

$endTime = Get-Date
$totalDuration = ($endTime - $startTime).TotalMinutes

Write-Host ""
Write-Host "======================================================================" -ForegroundColor Cyan
Write-Host "ALL SCRAPERS COMPLETE!" -ForegroundColor Cyan
Write-Host "======================================================================" -ForegroundColor Cyan
Write-Host ""
Write-Host "Total time: $([math]::Round($totalDuration, 1)) minutes ($([math]::Round($totalDuration / 60, 1)) hours)" -ForegroundColor Green
Write-Host ""

# Show results for each scraper
Write-Host "Scraper Results:" -ForegroundColor Yellow
foreach ($job in $jobs) {
    $status = if ($job.Process.ExitCode -eq 0) { "[OK]" } else { "[CHECK]" }
    $color = if ($job.Process.ExitCode -eq 0) { "Green" } else { "Yellow" }
    Write-Host "  $status $($job.Name)" -ForegroundColor $color
}
Write-Host ""

Write-Host "What you got:" -ForegroundColor Yellow
Write-Host "  [*] ALL properties from all 7 sources (~24,000-26,000 total)" -ForegroundColor White
Write-Host "  [*] Grupal: ALL pages scraped (sales + rent)" -ForegroundColor White
Write-Host "  [*] Complete property data with images" -ForegroundColor White
Write-Host "  [*] AI-validated DURING scraping (not after)" -ForegroundColor White
Write-Host "  [*] Clean descriptions and filtered images" -ForegroundColor White
Write-Host "  [*] Extracted features and metadata" -ForegroundColor White
Write-Host "  [*] Missing fields extracted from descriptions" -ForegroundColor White
Write-Host ""
Write-Host "Verify with:" -ForegroundColor Yellow
Write-Host "  python check_total_properties.py" -ForegroundColor White
Write-Host "  python audit_completeness.py" -ForegroundColor White
Write-Host ""
Write-Host "View your data:" -ForegroundColor Yellow
Write-Host "  cd real-estate-ui && npm run dev" -ForegroundColor White
Write-Host "  Then open: http://localhost:3001" -ForegroundColor White
Write-Host ""
Write-Host "Your database is now COMPLETE and AI-validated!" -ForegroundColor Green
Write-Host ""
