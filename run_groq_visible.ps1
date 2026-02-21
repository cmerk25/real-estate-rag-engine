# Launch Groq AI Validation in visible PowerShell window

$baseDir = "c:\Users\cmerc\Desktop\Projects\RealEstateScraper"
$venv = "c:\Users\cmerc\Desktop\Projects\.venv\Scripts\Activate.ps1"

Start-Process powershell -ArgumentList "-NoExit", "-Command", "cd $baseDir; & $venv; Write-Host '[GROQ] Starting AI Validation on ALL properties...' -ForegroundColor Cyan; python run_groq_validation.py; Write-Host '[GROQ] VALIDATION COMPLETE!' -ForegroundColor Green"

Write-Host "`n[*] Groq AI Validation launched!" -ForegroundColor Green
Write-Host "[*] Processing ~24,460 properties with llama-3.1-8b-instant" -ForegroundColor Yellow
Write-Host "[*] Estimated: ~6 hours, ~$1.90 cost" -ForegroundColor Yellow
