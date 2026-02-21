@echo off
echo ============================================================
echo   AI JANITOR - PARALLEL PROCESSING MODE
echo ============================================================
echo.
echo Starting 3 parallel janitor processes...
echo Each process will handle ~1,300 properties at 5 RPM
echo Total: ~14 RPM (within free tier limit)
echo.
echo Press Ctrl+C to stop all processes
echo ============================================================
echo.

REM Launch 3 parallel processes in new windows
start "Janitor Process 1" cmd /k "cd /d %~dp0 && python run_janitor.py --limit 1400 --rpm 5"
timeout /t 2 /nobreak >nul
start "Janitor Process 2" cmd /k "cd /d %~dp0 && python run_janitor.py --limit 1400 --rpm 5"
timeout /t 2 /nobreak >nul
start "Janitor Process 3" cmd /k "cd /d %~dp0 && python run_janitor.py --limit 1400 --rpm 5"

echo.
echo ============================================================
echo   3 janitor processes launched!
echo ============================================================
echo.
echo Monitor progress: python check_janitor_status.py
echo Expected completion: ~4-5 hours
echo.
pause
