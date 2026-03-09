@echo off
title Add Firewall Rules for Dashboard - Run as Administrator
echo ========================================
echo Adding Windows Firewall Rules for Dashboard
echo ========================================
echo.
echo This script must be run as Administrator!
echo.
echo Adding firewall rules to allow incoming connections...
echo.

echo Adding rule for Backend (port 8010)...
netsh advfirewall firewall add rule name="Dashboard Backend Port 8010" dir=in action=allow protocol=TCP localport=8010 >nul 2>&1
if %errorlevel% == 0 (
    echo [OK] Backend firewall rule added (port 8010)
) else (
    echo [WARNING] Backend rule may already exist or failed to add
)

echo.
echo Adding rule for Frontend (port 3000)...
netsh advfirewall firewall add rule name="Dashboard Frontend Port 3000" dir=in action=allow protocol=TCP localport=3000 >nul 2>&1
if %errorlevel% == 0 (
    echo [OK] Frontend firewall rule added (port 3000)
) else (
    echo [WARNING] Frontend rule may already exist or failed to add
)

echo.
echo ========================================
echo Verifying firewall rules...
echo ========================================
echo.
echo Backend rule (port 8010):
netsh advfirewall firewall show rule name="Dashboard Backend Port 8010" | findstr /C:"8010" /C:"Enabled"
echo.
echo Frontend rule (port 3000):
netsh advfirewall firewall show rule name="Dashboard Frontend Port 3000" | findstr /C:"3000" /C:"Enabled"
echo.
echo ========================================
echo Firewall configuration complete!
echo ========================================
echo.
echo Both ports (8010 and 3000) should now be accessible from network.
echo.
pause

