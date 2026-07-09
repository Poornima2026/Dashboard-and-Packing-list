@echo off
cd /d "%~dp0..\Frontend"
set HOST=0.0.0.0
set PORT=3000
set BROWSER=none
set REACT_APP_API_PORT=8010
set REACT_APP_API_HOST=192.168.2.18
node node_modules\react-scripts\bin\react-scripts.js start
