@echo off
REM PRODUCTION: Use this when hosting on network (192.168.2.18)
REM For localhost, use start-app-local.bat instead
title Reporting Dashboard - Production (192.168.2.18)
cd /d "%~dp0"

echo Starting Backend (port 8010) - Production mode...
start "Backend" /min cmd /k "cd /d "%~dp0Backend" && uvicorn main:app --host 0.0.0.0 --port 8010"

:: Wait for backend to initialize
timeout /t 4 /nobreak >nul

echo Starting Frontend (port 3000) - Production mode...
start "Frontend" /min cmd /k "cd /d "%~dp0Frontend" && set REACT_APP_API_PORT=8010 && npm start"

echo.
echo Production URLs (access from any device on network):
echo   Backend  : http://192.168.2.18:8010
echo   Frontend : http://192.168.2.18:3000
echo.
echo NOTE: Frontend takes 30-60 seconds to compile on first run.
echo       Wait for "Compiled successfully" before opening the app.
echo.
echo Both services running (minimized). Close their windows to stop.
pause
