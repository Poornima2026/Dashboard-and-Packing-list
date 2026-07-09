@echo off
REM Backend + Frontend run locally | Database: server (192.168.2.18)
title Reporting Dashboard - Local
cd /d "%~dp0"

echo Starting Backend (port 8010) - uses SERVER database...
echo Stopping any old backend on port 8010 first...
for /f "tokens=5" %%a in ('netstat -ano ^| findstr ":8010" ^| findstr "LISTENING"') do taskkill /F /PID %%a >nul 2>&1
timeout /t 2 /nobreak >nul
start "Backend" /min cmd /k call "%~dp0scripts\run-backend-local.bat"

:: Wait for backend to initialize
timeout /t 4 /nobreak >nul

echo Starting Frontend (port 3000) - Localhost mode...
start "Frontend" /min cmd /k call "%~dp0scripts\run-frontend-local.bat"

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
