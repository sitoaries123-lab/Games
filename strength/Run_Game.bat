@echo off
title RONOA
cd /d "%~dp0"

where py >nul 2>&1
if %errorlevel%==0 (
    py -3 maine.py
) else (
    python maine.py
)

echo.
pause
