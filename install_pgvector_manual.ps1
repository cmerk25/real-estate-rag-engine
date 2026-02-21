# Manual pgvector Installation for PostgreSQL 18
# Run this as Administrator

Write-Host "=== pgvector Installation for PostgreSQL 18 ===" -ForegroundColor Cyan

# Step 1: Check PostgreSQL directory
$pgPath = "C:\Program Files\PostgreSQL\18"
if (-not (Test-Path $pgPath)) {
    Write-Host "[ERROR] PostgreSQL 18 not found at $pgPath" -ForegroundColor Red
    exit 1
}
Write-Host "[OK] PostgreSQL 18 found at $pgPath" -ForegroundColor Green

# Step 2: Download pgvector (latest release)
Write-Host "`n=== Step 1: Download pgvector ===" -ForegroundColor Yellow
Write-Host "Go to: https://github.com/pgvector/pgvector/releases/latest"
Write-Host "Download: pgvector-vX.X.X-windows-x64.zip"
Write-Host ""
$downloadPath = Read-Host "Enter the path where you downloaded/extracted pgvector (e.g., C:\Users\cmerc\Downloads\pgvector-v0.8.0-windows-x64)"

if (-not (Test-Path $downloadPath)) {
    Write-Host "[ERROR] Path not found: $downloadPath" -ForegroundColor Red
    exit 1
}

# Step 3: Copy files
Write-Host "`n=== Step 2: Copying files ===" -ForegroundColor Yellow

# Copy DLL
$dllSource = Join-Path $downloadPath "vector.dll"
$dllDest = Join-Path $pgPath "lib\vector.dll"
if (Test-Path $dllSource) {
    Copy-Item $dllSource $dllDest -Force
    Write-Host "[OK] Copied vector.dll to lib\" -ForegroundColor Green
} else {
    Write-Host "[ERROR] vector.dll not found in download folder" -ForegroundColor Red
    exit 1
}

# Copy control file
$controlSource = Join-Path $downloadPath "vector.control"
$controlDest = Join-Path $pgPath "share\extension\vector.control"
if (Test-Path $controlSource) {
    Copy-Item $controlSource $controlDest -Force
    Write-Host "[OK] Copied vector.control to share\extension\" -ForegroundColor Green
} else {
    Write-Host "[ERROR] vector.control not found in download folder" -ForegroundColor Red
}

# Copy SQL files
$sqlFiles = Get-ChildItem -Path $downloadPath -Filter "vector--*.sql"
foreach ($sqlFile in $sqlFiles) {
    $sqlDest = Join-Path $pgPath "share\extension\$($sqlFile.Name)"
    Copy-Item $sqlFile.FullName $sqlDest -Force
    Write-Host "[OK] Copied $($sqlFile.Name) to share\extension\" -ForegroundColor Green
}

# Step 4: Restart PostgreSQL
Write-Host "`n=== Step 3: Restarting PostgreSQL ===" -ForegroundColor Yellow
try {
    Stop-Service postgresql-x64-18 -ErrorAction Stop
    Write-Host "[OK] Stopped PostgreSQL service" -ForegroundColor Green
    Start-Sleep -Seconds 2
    Start-Service postgresql-x64-18 -ErrorAction Stop
    Write-Host "[OK] Started PostgreSQL service" -ForegroundColor Green
} catch {
    Write-Host "[WARNING] Could not restart service: $_" -ForegroundColor Yellow
    Write-Host "Please restart PostgreSQL manually" -ForegroundColor Yellow
}

Write-Host "`n=== Installation Complete ===" -ForegroundColor Cyan
Write-Host "Next step: Run the migration in your project:"
Write-Host "  cd C:\Users\cmerc\Desktop\Projects\RealEstateScraper"
Write-Host "  python migrations\004_add_pgvector_embedding.py"
