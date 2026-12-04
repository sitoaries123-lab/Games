@echo off
cd /d "%~dp0"

:menu
cls
echo ================================
echo    Select a Python Script
echo ================================
echo 1. Run Script One (dragon.py)
echo 2. Run Script Two (yeti.py)
echo 3. Run Script Three (whale.py)
echo 4. Exit
echo.

set /p user_choice="Enter your choice (1-4): "

if "%user_choice%"=="1" goto run_dragon
if "%user_choice%"=="2" goto run_yeti
if "%user_choice%"=="3" goto run_whale
if "%user_choice%"=="4" exit

echo Invalid choice. Please try again.
pause
goto menu

:run_script1
python dragon.py
goto end

:run_script2
python yeti.py
goto end

:run_script3
python whale.py
goto end

:end
echo.
pause
