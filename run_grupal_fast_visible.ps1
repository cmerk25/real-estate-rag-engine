# Launch Grupal with URL-skip + faster delays in visible window

$baseDir = "c:\Users\cmerc\Desktop\Projects\RealEstateScraper"
$venv = "c:\Users\cmerc\Desktop\Projects\.venv\Scripts\Activate.ps1"

Start-Process powershell -ArgumentList "-NoExit", "-Command", "cd $baseDir; & $venv; Write-Host '[GRUPAL FAST] Restarting with URL-skip + speed boost...' -ForegroundColor Cyan; python run_grupal_selenium.py --max-pages 150; Write-Host '[GRUPAL] DONE!' -ForegroundColor Green"

Write-Host "`n[*] Grupal scraper relaunched with URL-skip!" -ForegroundColor Green
Write-Host "[*] Will skip already-saved properties and only scrape new ones" -ForegroundColor Yellow
