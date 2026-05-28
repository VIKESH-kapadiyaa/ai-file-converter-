@echo off
title AI File Converter
color 0A

echo.
echo  ============================================
echo    AI File Converter - Starting Up...
echo  ============================================
echo.

:: ── Use full paths so Anaconda doesn't interfere ─────────────────────────────
set PROJ=%~dp0
set UVICORN=%PROJ%venv\Scripts\uvicorn.exe
set BACKEND=%PROJ%backend

:: ── Check uvicorn exists ──────────────────────────────────────────────────────
if not exist "%UVICORN%" (
    echo  [ERROR] uvicorn not found at: %UVICORN%
    echo  Please run: python -m venv venv  then  venv\Scripts\pip install -r backend\requirements.txt
    pause
    exit /b 1
)

:: ── Start Ollama in background (if not already running) ──────────────────────
echo  [1/2] Checking Ollama...
tasklist /FI "IMAGENAME eq ollama.exe" 2>NUL | find /I "ollama.exe" >NUL
if errorlevel 1 (
    start "Ollama" /MIN cmd /c "ollama serve"
    echo       Ollama started in background.
) else (
    echo       Ollama already running.
)

:: ── Open browser after 3 seconds ─────────────────────────────────────────────
start /B cmd /c "timeout /t 3 /nobreak >NUL && start http://localhost:8000"

:: ── Start FastAPI server ─────────────────────────────────────────────────────
echo  [2/2] Starting server...
echo.
echo  ============================================
echo    Site is at: http://localhost:8000
echo    Press Ctrl+C to stop
echo  ============================================
echo.

cd /d "%BACKEND%"
"%UVICORN%" main:app --host 0.0.0.0 --port 8000

pause
