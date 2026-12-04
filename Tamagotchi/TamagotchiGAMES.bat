@echo off

:menu
cd /d "%~dp0"
cls
echo ================================
echo    Select a Tamagotchi Game
echo ================================
echo 1. Dragon (dragon.py)
echo 2. Yeti (yeti.py)
echo 3. Whale (whale.py)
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

:run_dragon
cd /d "%~dp0dragon"
python dragon.py
echo.
pause
goto menu

:run_yeti
cd /d "%~dp0yeti"
python yeti.py
echo.
pause
goto menu

:run_whale
cd /d "%~dp0whale"
python whale.py
echo.
pause
goto menu
