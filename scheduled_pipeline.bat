@echo off
REM =============================================
REM  Scheduled Pipeline - Weekly Re-scrape
REM  For Windows Task Scheduler
REM
REM  Setup:
REM    1. Open Task Scheduler (taskschd.msc)
REM    2. Create Basic Task > Weekly trigger
REM    3. Action: Start a program
REM    4. Program: C:\Users\cmerc\Desktop\Projects\RealEstateScraper\scheduled_pipeline.bat
REM    5. Start in: C:\Users\cmerc\Desktop\Projects\RealEstateScraper
REM =============================================

echo ============================================
echo  Scheduled Pipeline - %DATE% %TIME%
echo ============================================

cd /d C:\Users\cmerc\Desktop\Projects\RealEstateScraper

REM Activate virtual environment
call C:\Users\cmerc\Desktop\Projects\.venv\Scripts\activate.bat

REM Run the pipeline (5 pages per source)
python run_scheduled_pipeline.py --pages 5

echo.
echo Pipeline finished at %TIME%
