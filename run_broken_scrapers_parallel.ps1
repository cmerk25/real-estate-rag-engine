# Launch all broken scrapers in parallel
$venv = "C:\Users\cmerc\Desktop\Projects\.venv\Scripts\Activate.ps1"
$baseDir = "C:\Users\cmerc\Desktop\Projects\RealEstateScraper"

Write-Host "`n[*] Launching 4 broken scrapers in parallel..." -ForegroundColor Yellow

# 1. TuCasaRD (Unicode + ListingType fixes)
Start-Process powershell -ArgumentList "-NoExit", "-Command", "cd $baseDir; & $venv; Write-Host '[TuCasaRD] Starting with fixes...' -ForegroundColor Cyan; python run_tucasard.py; Write-Host '[TuCasaRD] DONE!' -ForegroundColor Green"

# 2. Grupal (Chrome crash recovery)
Start-Process powershell -ArgumentList "-NoExit", "-Command", "cd $baseDir; & $venv; Write-Host '[Grupal] Starting with crash recovery...' -ForegroundColor Cyan; python run_grupal_selenium.py --max-pages 150; Write-Host '[Grupal] DONE!' -ForegroundColor Green"

# 3. MrHome Sales ONLY (rent already done)
Start-Process powershell -ArgumentList "-NoExit", "-Command", "cd $baseDir; & $venv; Write-Host '[MrHome SALES] Starting sales scrape...' -ForegroundColor Cyan; python run_mrhome_sales_only.py; Write-Host '[MrHome SALES] DONE!' -ForegroundColor Green"

# 4. SuperCasas (rerun completely)
Start-Process powershell -ArgumentList "-NoExit", "-Command", "cd $baseDir; & $venv; Write-Host '[SuperCasas] Starting full rescrape...' -ForegroundColor Cyan; python run_supercasas.py; Write-Host '[SuperCasas] DONE!' -ForegroundColor Green"

Write-Host "`n[*] All 4 scrapers launched!" -ForegroundColor Green
Write-Host "[*] Check the 4 PowerShell windows for progress" -ForegroundColor Yellow
