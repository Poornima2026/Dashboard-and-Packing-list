@echo off
REM Stop anything on port 8010, then start backend once
title Backend - port 8010
cd /d "%~dp0Backend"

echo Stopping any existing process on port 8010...
for /f "tokens=5" %%a in ('netstat -ano ^| findstr ":8010" ^| findstr "LISTENING"') do (
  echo   Killing PID %%a
  taskkill /F /PID %%a /T >nul 2>&1
)
timeout /t 2 /nobreak >nul

echo Starting backend on http://127.0.0.1:8010 ...
echo Keep THIS window open. Do not run uvicorn again in another terminal.
echo.
uvicorn main:app --host 0.0.0.0 --port 8010
