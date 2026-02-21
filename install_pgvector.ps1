# pgvector Installation Script for Windows
# Run as Administrator: powershell -ExecutionPolicy Bypass -File install_pgvector.ps1

Write-Host "====================================" -ForegroundColor Cyan
Write-Host "pgvector Installer for PostgreSQL 18" -ForegroundColor Cyan
Write-Host "====================================" -ForegroundColor Cyan

# Check if running as Administrator
$currentPrincipal = New-Object Security.Principal.WindowsPrincipal([Security.Principal.WindowsIdentity]::GetCurrent())
if (-not $currentPrincipal.IsInRole([Security.Principal.WindowsBuiltInRole]::Administrator)) {
    Write-Host "ERROR: This script must be run as Administrator!" -ForegroundColor Red
    Write-Host "Right-click PowerShell and select 'Run as Administrator'" -ForegroundColor Yellow
    exit 1
}

# Find PostgreSQL installation
$pgPaths = @(
    "C:\Program Files\PostgreSQL\18",
    "C:\Program Files\PostgreSQL\17",
    "C:\PostgreSQL\18",
    "C:\Program Files (x86)\PostgreSQL\18"
)

$pgHome = $null
foreach ($path in $pgPaths) {
    if (Test-Path $path) {
        $pgHome = $path
        Write-Host "Found PostgreSQL at: $pgHome" -ForegroundColor Green
        break
    }
}

if (-not $pgHome) {
    Write-Host "ERROR: PostgreSQL installation not found!" -ForegroundColor Red
    Write-Host "Searched in:" -ForegroundColor Yellow
    foreach ($path in $pgPaths) {
        Write-Host "  - $path" -ForegroundColor Yellow
    }
    exit 1
}

# Download pgvector
Write-Host "`nDownloading pgvector..." -ForegroundColor Cyan

$version = "0.8.0"  # Latest stable version
$url = "https://github.com/pgvector/pgvector/archive/refs/tags/v$version.zip"
$zipFile = "$env:TEMP\pgvector-$version.zip"
$extractPath = "$env:TEMP\pgvector-$version"

try {
    Invoke-WebRequest -Uri $url -OutFile $zipFile
    Write-Host "Downloaded to: $zipFile" -ForegroundColor Green

    # Extract
    Write-Host "Extracting..." -ForegroundColor Cyan
    Expand-Archive -Path $zipFile -DestinationPath $env:TEMP -Force

} catch {
    Write-Host "ERROR: Failed to download pgvector: $_" -ForegroundColor Red
    Write-Host "`nManual installation instructions:" -ForegroundColor Yellow
    Write-Host "1. Download from: https://github.com/pgvector/pgvector/releases" -ForegroundColor Yellow
    Write-Host "2. Look for pre-built Windows binaries" -ForegroundColor Yellow
    Write-Host "3. Copy files to PostgreSQL directories" -ForegroundColor Yellow
    exit 1
}

# Build instructions (requires Visual Studio)
Write-Host "`n====================================" -ForegroundColor Cyan
Write-Host "Building pgvector requires:" -ForegroundColor Yellow
Write-Host "- Visual Studio 2019 or later with C++ tools" -ForegroundColor Yellow
Write-Host "- PostgreSQL development headers" -ForegroundColor Yellow
Write-Host "`nAlternative: Download pre-built binaries from:" -ForegroundColor Yellow
Write-Host "https://github.com/pgvector/pgvector/releases" -ForegroundColor Yellow
Write-Host "====================================" -ForegroundColor Cyan

# Check for Visual Studio
$vsPath = Get-ChildItem "C:\Program Files\Microsoft Visual Studio\" -Recurse -Filter "vcvarsall.bat" -ErrorAction SilentlyContinue | Select-Object -First 1

if ($vsPath) {
    Write-Host "`nVisual Studio found: $($vsPath.FullName)" -ForegroundColor Green
    Write-Host "You can build pgvector from source" -ForegroundColor Green
} else {
    Write-Host "`nVisual Studio not found" -ForegroundColor Yellow
    Write-Host "Recommended: Use pre-built binaries instead" -ForegroundColor Yellow
}

Write-Host "`n====================================" -ForegroundColor Cyan
Write-Host "Next Steps:" -ForegroundColor Cyan
Write-Host "====================================" -ForegroundColor Cyan
Write-Host "1. Download pre-built pgvector for Windows:" -ForegroundColor White
Write-Host "   https://github.com/pgvector/pgvector/releases" -ForegroundColor Yellow
Write-Host ""
Write-Host "2. Copy files to PostgreSQL:" -ForegroundColor White
Write-Host "   vector.dll -> $pgHome\lib\" -ForegroundColor Yellow
Write-Host "   vector.control, vector--*.sql -> $pgHome\share\extension\" -ForegroundColor Yellow
Write-Host ""
Write-Host "3. Restart PostgreSQL service:" -ForegroundColor White
Write-Host "   net stop postgresql-x64-18" -ForegroundColor Yellow
Write-Host "   net start postgresql-x64-18" -ForegroundColor Yellow
Write-Host ""
Write-Host "4. Test installation:" -ForegroundColor White
Write-Host "   cd C:\Users\cmerc\Desktop\Projects\RealEstateScraper" -ForegroundColor Yellow
Write-Host "   python migrations\004_add_pgvector_embedding.py" -ForegroundColor Yellow

Read-Host "`nPress Enter to exit"
