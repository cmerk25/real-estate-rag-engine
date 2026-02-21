# Install pgvector v0.8.1 for PostgreSQL 18 (already downloaded)
# Run as Administrator!

$extractPath = "$env:TEMP\pgvector_new"
$pgHome = "C:\Program Files\PostgreSQL\18"

Write-Host "Installing pgvector v0.8.1 for PostgreSQL 18..." -ForegroundColor Cyan

# Check admin
$currentPrincipal = New-Object Security.Principal.WindowsPrincipal([Security.Principal.WindowsIdentity]::GetCurrent())
if (-not $currentPrincipal.IsInRole([Security.Principal.WindowsBuiltInRole]::Administrator)) {
    Write-Host "ERROR: Run as Administrator!" -ForegroundColor Red
    exit 1
}

# Copy DLL
Write-Host "Copying vector.dll to $pgHome\lib\" -ForegroundColor Yellow
Copy-Item "$extractPath\lib\vector.dll" "$pgHome\lib\vector.dll" -Force
Write-Host "  Done" -ForegroundColor Green

# Copy extension files
Write-Host "Copying extension files to $pgHome\share\extension\" -ForegroundColor Yellow
Copy-Item "$extractPath\share\extension\*" "$pgHome\share\extension\" -Force
Write-Host "  Done" -ForegroundColor Green

# Restart PostgreSQL
Write-Host "Restarting PostgreSQL service..." -ForegroundColor Yellow
net stop postgresql-x64-18 2>$null
Start-Sleep -Seconds 2
net start postgresql-x64-18
Write-Host "  Done" -ForegroundColor Green

Write-Host "`npgvector installed successfully!" -ForegroundColor Green
Write-Host "Test: python -c `"from sqlalchemy import text; from core.database import engine; c=engine.connect(); c.execute(text('CREATE EXTENSION IF NOT EXISTS vector')); c.commit(); print('OK')`"" -ForegroundColor Cyan
