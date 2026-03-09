@echo off
REM Push only your updated files to GitHub
REM Run from project root: C:\Updated Dashboard

title Git Push - Dashboard Updates
cd /d "%~dp0"

echo.
echo ========================================
echo   Push Updates to GitHub
echo ========================================
echo.

git status
echo.
echo ---
echo Stage ALL changed files? (y/n)
set /p choice=
if /i "%choice%" neq "y" (
    echo Cancelled. Use "git add <file>" to stage specific files.
    pause
    exit /b 0
)

git add -u
git add .
git status
echo.
echo Enter commit message:
set /p msg=
git commit -m "%msg%"

echo.
echo Pushing to origin main...
git push origin main

echo.
echo Done.
pause
