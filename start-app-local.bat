@echo off
REM Backend + Frontend run locally | Database: server (192.168.2.18)
title Reporting Dashboard - Local
cd /d "%~dp0"

echo Starting Backend (port 8010) - uses SERVER database...
start "Backend" /min cmd /k "cd /d "%~dp0Backend" && uvicorn main:app --host 127.0.0.1 --port 8010"

:: Wait for backend to initialize
timeout /t 4 /nobreak >nul

echo Starting Frontend (port 3000) - Localhost mode...
start "Frontend" /min cmd /k "cd /d "%~dp0Frontend" && set REACT_APP_API_PORT=8010 && npm start"

echo.
echo Local URLs (Backend+Frontend local | Database: server):
echo   Backend  : http://localhost:8010
echo   Frontend : http://localhost:3000
echo.
echo NOTE: Frontend takes 30-60 seconds to compile on first run.
echo       Wait for "Compiled successfully" before opening the app.
echo.
echo Both services running (minimized). Close their windows to stop.
pause
