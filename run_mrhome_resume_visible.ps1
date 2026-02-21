# Launch MrHome Resume in visible PowerShell window

$baseDir = "c:\Users\cmerc\Desktop\Projects\RealEstateScraper"
$venv = "c:\Users\cmerc\Desktop\Projects\.venv\Scripts\Activate.ps1"

Start-Process powershell -ArgumentList "-NoExit", "-Command", "cd $baseDir; & $venv; Write-Host '[MRHOME SALES RESUME] Starting from page 50...' -ForegroundColor Cyan; python resume_mrhome_sales.py; Write-Host '[MRHOME] DONE!' -ForegroundColor Green"

Write-Host "`n[*] MrHome scraper launched in new window!" -ForegroundColor Green
Write-Host "[*] Check the PowerShell window for live progress" -ForegroundColor Yellow
