# Launch SuperCasas Rescrape in visible PowerShell window

$baseDir = "c:\Users\cmerc\Desktop\Projects\RealEstateScraper"
$venv = "c:\Users\cmerc\Desktop\Projects\.venv\Scripts\Activate.ps1"

Start-Process powershell -ArgumentList "-NoExit", "-Command", "cd $baseDir; & $venv; Write-Host '[SUPERCASAS RESCRAPE] Scraping 50 pages per type...' -ForegroundColor Cyan; python rescrape_supercasas_full.py; Write-Host '[SUPERCASAS] DONE!' -ForegroundColor Green"

Write-Host "`n[*] SuperCasas rescrape launched in new window!" -ForegroundColor Green
Write-Host "[*] Target: ~2,047 properties (42 pages sales + 42 pages rent)" -ForegroundColor Yellow
