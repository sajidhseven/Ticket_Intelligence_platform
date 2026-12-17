@echo off
cd /d "%~dp0"
set /p ACCOUNT=Username to reset: 
call START.bat --reset "%ACCOUNT%"
