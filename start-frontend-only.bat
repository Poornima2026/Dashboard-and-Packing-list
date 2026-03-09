@echo off
title Frontend - Localhost (keep this window open)
cd /d "%~dp0Frontend"

echo Starting Frontend on http://localhost:3000
echo Wait for "Compiled successfully!" before opening in browser.
echo.
set REACT_APP_API_PORT=8010
npm start

pause
