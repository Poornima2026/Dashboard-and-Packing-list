@echo off
cd /d "%~dp0..\Backend"
uvicorn main:app --host 0.0.0.0 --port 8010
