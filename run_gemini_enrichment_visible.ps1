# Launch Gemini AI Enrichment in visible PowerShell window

$baseDir = "c:\Users\cmerc\Desktop\Projects\RealEstateScraper"
$venv = "c:\Users\cmerc\Desktop\Projects\.venv\Scripts\Activate.ps1"

Start-Process powershell -ArgumentList "-NoExit", "-Command", "cd $baseDir; & $venv; Write-Host '[GEMINI] Starting AI Enrichment...' -ForegroundColor Cyan; python run_gemini_enrichment.py; Write-Host '[GEMINI] ENRICHMENT COMPLETE!' -ForegroundColor Green"

Write-Host "`n[*] Gemini AI Enrichment launched!" -ForegroundColor Green
Write-Host "[*] Processing ~24,458 properties with gemini-2.0-flash" -ForegroundColor Yellow
