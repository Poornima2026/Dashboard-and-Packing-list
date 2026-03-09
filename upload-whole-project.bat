@echo off
REM Upload whole project to GitHub (one time)
REM Fix: Clear Credential Manager -> git:https://github.com first if push fails

title Upload to GitHub - Poornima2026
cd /d "%~dp0"

echo.
echo ========================================
echo   UPLOAD WHOLE PROJECT TO GITHUB
echo ========================================
echo.
echo Repo: https://github.com/Poornima2026/Dashboard-and-Packing-list
echo.
echo If push fails with "Permission denied":
echo   1. Open Credential Manager (Win+R, type: control)
echo   2. Windows Credentials - Remove "git:https://github.com"
echo   3. Run this script again - will prompt for Poornima2026 login
echo.
echo Pushing...
echo.

git push origin main --force

if %ERRORLEVEL% neq 0 (
    echo.
    echo FAILED. See UPLOAD_TO_GITHUB.md for fix steps.
    echo.
) else (
    echo.
    echo SUCCESS! Whole project uploaded.
    echo Next: Use push-updates.bat for only changed files.
    echo.
)

pause
