Get-Process python -ErrorAction SilentlyContinue | ForEach-Object {
    $cmd = (Get-CimInstance Win32_Process -Filter "ProcessId=$($_.Id)").CommandLine
    if ($cmd -like "*plusval*") {
        Write-Host "Killing Plusval PID: $($_.Id)"
        Stop-Process -Id $_.Id -Force
    }
}
Write-Host "Plusval processes killed"
