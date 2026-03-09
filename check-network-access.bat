@echo off
title Network Access Check
echo ========================================
echo Network Access Check for Dashboard
echo ========================================
echo.

echo Checking if backend is running on port 8010...
netstat -an | findstr ":8010" >nul
if %errorlevel% == 0 (
    echo [OK] Backend is listening on port 8010
) else (
    echo [ERROR] Backend is NOT listening on port 8010
    echo Please start the backend server first!
    pause
    exit /b 1
)

echo.
echo Checking Windows Firewall rules for port 8010...
netsh advfirewall firewall show rule name="Dashboard Backend Port 8010" >nul 2>&1
if %errorlevel% == 0 (
    echo [OK] Firewall rule found for port 8010
) else (
    echo [WARNING] No firewall rule found for port 8010
    echo.
    echo IMPORTANT: You need to add a firewall rule to allow port 8010
    echo.
    echo To add the firewall rule:
    echo 1. Right-click on "add-firewall-rule.bat" 
    echo 2. Select "Run as administrator"
    echo 3. This will allow incoming connections on port 8010
    echo.
)

echo.
echo Checking if backend is accessible from network...
echo Testing: http://localhost:8010/api/deploy-check
powershell -Command "try { $response = Invoke-WebRequest -Uri 'http://localhost:8010/api/deploy-check' -UseBasicParsing -TimeoutSec 3; if ($response.StatusCode -eq 200) { Write-Host '[OK] Backend is accessible locally' } else { Write-Host '[WARNING] Backend responded with status code:' $response.StatusCode } } catch { Write-Host '[ERROR] Backend is NOT accessible locally' }" 2>nul

echo.
echo ========================================
echo Network Configuration:
echo ========================================
ipconfig | findstr /i "IPv4"
echo.
echo Backend URL: http://YOUR_IP:8010
echo Frontend URL: http://YOUR_IP:3000
echo.
echo Replace YOUR_IP with the IP address shown above
echo.
echo ========================================
pause

