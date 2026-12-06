@echo off
setlocal

set "SCRIPT_DIR=%~dp0"
set "DOWNLOADS_DIR=%USERPROFILE%\Downloads"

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

set /p "user_choice=Enter your choice (1-4): "

if "%user_choice%"=="1" goto run_dragon
if "%user_choice%"=="2" goto run_yeti
if "%user_choice%"=="3" goto run_whale
if "%user_choice%"=="4" exit /b 0

echo Invalid choice. Please try again.
pause
goto menu

:run_dragon
call :run_py "dragon.py"
goto end

:run_yeti
call :run_py "yeti.py"
goto end

:run_whale
call :run_py "whale.py"
goto end

:run_py
set "FOUND_DIR="

rem 1. Check the folder where the .bat file is located
if exist "%SCRIPT_DIR%%~1" (
    set "FOUND_DIR=%SCRIPT_DIR%"
    goto launch
)

rem 2. Search Downloads and its subfolders for the script
for /r "%DOWNLOADS_DIR%" %%F in ("%~1") do (
    if exist "%%F" (
        set "FOUND_DIR=%%~dpF"
        goto launch
    )
)

echo [ERROR] Could not find "%~1" in "%SCRIPT_DIR%" or inside "%DOWNLOADS_DIR%".
exit /b 1

:launch
echo Running "%~1" from "%FOUND_DIR%"
pushd "%FOUND_DIR%"
python "%~1"
popd
exit /b 0

:end
echo.
pause
goto menu