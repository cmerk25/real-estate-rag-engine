# Simple Parallel Scrape - NO AI (Fast & Reliable)
# ==================================================
# Phase 1: Get ALL properties from all 7 sources
# Phase 2: AI validate everything after (separate step)

Write-Host ""
Write-Host "======================================================================" -ForegroundColor Cyan
Write-Host "PARALLEL SCRAPE (NO AI - FAST & RELIABLE)" -ForegroundColor Cyan
Write-Host "======================================================================" -ForegroundColor Cyan
Write-Host ""
Write-Host "Strategy:" -ForegroundColor Yellow
Write-Host "  1. Run all 7 scrapers in PARALLEL (NO AI = faster, more reliable)" -ForegroundColor White
Write-Host "  2. Get ALL properties first" -ForegroundColor White
Write-Host "  3. Then run AI validation separately (optional)" -ForegroundColor White
Write-Host ""
Write-Host "Scrapers:" -ForegroundColor Yellow
Write-Host "  1. RemaxRD     - ~6,800 properties" -ForegroundColor Gray
Write-Host "  2. Plusval     - ~6,900 properties" -ForegroundColor Gray
Write-Host "  3. Grupal      - ~3,000-4,000 properties (ALL pages!)" -ForegroundColor Gray
Write-Host "  4. SuperCasas  - ~2,800 properties" -ForegroundColor Gray
Write-Host "  5. TuCasaRD    - ~2,200 properties" -ForegroundColor Gray
Write-Host "  6. MrHome      - ~1,600 properties" -ForegroundColor Gray
Write-Host "  7. MUDATE      - ~1,500 properties" -ForegroundColor Gray
Write-Host ""
Write-Host "Expected: ~24,000-26,000 total properties" -ForegroundColor Green
Write-Host "Time: 1-2 hours (all parallel)" -ForegroundColor White
Write-Host ""

$response = Read-Host "Start parallel scrape? (y/n)"
if ($response -ne "y") {
    Write-Host "Cancelled." -ForegroundColor Red
    exit
}

$startTime = Get-Date

Write-Host ""
Write-Host "======================================================================" -ForegroundColor Cyan
Write-Host "LAUNCHING 7 PARALLEL SCRAPERS" -ForegroundColor Cyan
Write-Host "======================================================================" -ForegroundColor Cyan
Write-Host ""

# Define all scrapers (using regular scripts, not AI-enhanced)
$scrapers = @(
    @{Name="RemaxRD"; Command="python run_remaxrd.py --pages 300"},
    @{Name="Plusval"; Command="python run_plusval_full.py"},
    @{Name="Grupal"; Command="python run_grupal_selenium.py --max-pages 150"},
    @{Name="SuperCasas"; Command="python run_supercasas.py"},
    @{Name="TuCasaRD"; Command="python run_tucasard.py"},
    @{Name="MrHome"; Command="python run_mrhome.py"},
    @{Name="MUDATE"; Command="python run_mudate.py"}
)

Write-Host "Launching 7 parallel scraping processes..." -ForegroundColor Yellow
Write-Host ""

# Launch all scrapers in parallel (separate windows)
$jobs = @()
foreach ($scraper in $scrapers) {
    Write-Host "  [LAUNCH] $($scraper.Name)" -ForegroundColor Cyan

    # Launch in separate PowerShell window
    $process = Start-Process powershell -ArgumentList `
        "-NoExit", `
        "-Command", `
        "Write-Host ''; Write-Host '[$($scraper.Name)] Starting...' -ForegroundColor Yellow; Write-Host ''; $($scraper.Command); Write-Host ''; Write-Host '[$($scraper.Name)] COMPLETE!' -ForegroundColor Green; Write-Host ''; Write-Host 'Press any key to close...'; `$null = `$Host.UI.RawUI.ReadKey('NoEcho,IncludeKeyDown')" `
        -PassThru

    $jobs += @{Name=$scraper.Name; Process=$process}

    Start-Sleep -Milliseconds 800
}

Write-Host ""
Write-Host "[OK] All 7 scrapers launched!" -ForegroundColor Green
Write-Host ""
Write-Host "Waiting for all scrapers to complete..." -ForegroundColor Yellow
Write-Host "  (Monitor progress in the 7 separate windows)" -ForegroundColor Gray
Write-Host ""

# Wait for all processes to complete
$allComplete = $false
$checkInterval = 15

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

# Show results
Write-Host "Scraper Results:" -ForegroundColor Yellow
foreach ($job in $jobs) {
    $status = if ($job.Process.ExitCode -eq 0) { "[OK]" } else { "[CHECK]" }
    $color = if ($job.Process.ExitCode -eq 0) { "Green" } else { "Yellow" }
    Write-Host "  $status $($job.Name)" -ForegroundColor $color
}
Write-Host ""

# Show database stats
Write-Host "Checking database..." -ForegroundColor Yellow
python check_total_properties.py

Write-Host ""
Write-Host "Next step (OPTIONAL):" -ForegroundColor Yellow
Write-Host "  Run AI validation: python run_janitor.py --limit 30000 --rpm 1000 --force" -ForegroundColor White
Write-Host ""
