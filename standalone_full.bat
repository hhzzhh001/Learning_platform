@echo off
cd /d "%~dp0"

echo ============================================
echo   Learning Platform - Starting...
echo ============================================

REM 1. Check Neo4j
netstat -an | find "127.0.0.1:7687" >nul 2>&1
if %errorlevel% neq 0 (
    echo [ERROR] Neo4j is not running! Start Neo4j first.
    pause
    exit /b 1
)
echo [OK] Neo4j

REM 2. Start Flask if not running
netstat -an | find "127.0.0.1:5000" >nul 2>&1
if %errorlevel% neq 0 (
    echo [..] Starting Flask backend...
    start /MIN "" ".venv\Scripts\python.exe" "BackEnd\main.py"
    :wait
    timeout /t 1 /nobreak >nul
    netstat -an | find "127.0.0.1:5000" >nul 2>&1
    if %errorlevel% neq 0 goto wait
    echo [OK] Flask ready
) else (
    echo [OK] Flask already running
)

REM 3. Open frontend
echo [..] Opening app.html...
start "" "app.html"

echo [OK] Done! You can close this window.
timeout /t 2 >nul
exit
