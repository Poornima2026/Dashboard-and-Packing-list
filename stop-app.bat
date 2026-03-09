@echo off
title Stop Reporting Dashboard
cd /d "%~dp0"

echo Stopping Backend (8010) and Frontend (3000)...

powershell -Command "Get-NetTCPConnection -LocalPort 8010,3000 -ErrorAction SilentlyContinue | ForEach-Object { Stop-Process -Id $_.OwningProcess -Force -ErrorAction SilentlyContinue }"

echo Done. Services stopped.
timeout /t 2 /nobreak >nul
