Get-Process python -ErrorAction SilentlyContinue | ForEach-Object {
    $cmd = (Get-CimInstance Win32_Process -Filter "ProcessId=$($_.Id)").CommandLine
    if ($cmd -like "*grupal*") {
        Write-Host "Killing Grupal PID: $($_.Id)"
        Stop-Process -Id $_.Id -Force
    }
}
Get-Process chrome -ErrorAction SilentlyContinue | ForEach-Object {
    $cmd = (Get-CimInstance Win32_Process -Filter "ProcessId=$($_.Id)").CommandLine
    if ($cmd -like "*grupal*" -or $cmd -like "*undetected*") {
        Stop-Process -Id $_.Id -Force -ErrorAction SilentlyContinue
    }
}
Write-Host "Grupal processes killed"
