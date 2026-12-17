@echo off
setlocal
cd /d "%~dp0"
where py >nul 2>nul
if not errorlevel 1 (
    py -3 start.py %*
) else (
    where python >nul 2>nul
    if errorlevel 1 (
        echo Python was not found. Install Python 3.11 or 3.12, then run START.bat.
        pause
        exit /b 1
    )
    python start.py %*
)
if errorlevel 1 echo Startup stopped. Read the error above or START_HERE.md.
pause
