@echo off
cd /d "%~dp0..\Frontend"
set REACT_APP_API_PORT=8010
node node_modules\react-scripts\bin\react-scripts.js start
