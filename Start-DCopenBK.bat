@echo off
setlocal

REM DCopenBK local development launcher
set "PROJECT_DIR=C:\Users\Public\Documents\DCopenBK"
set "BACKEND_VENV=%PROJECT_DIR%\.venv312"
set "FRONTEND_DIR=%PROJECT_DIR%\frontend"

if not exist "%PROJECT_DIR%\manage.py" (
    echo ERROR: Could not find manage.py in:
    echo %PROJECT_DIR%
    pause
    exit /b 1
)

if not exist "%BACKEND_VENV%\Scripts\Activate.ps1" (
    echo ERROR: Could not find the Python 3.12 virtual environment:
    echo %BACKEND_VENV%
    pause
    exit /b 1
)

if not exist "%FRONTEND_DIR%\package.json" (
    echo ERROR: Could not find frontend\package.json.
    pause
    exit /b 1
)

echo Starting DCopenBK local development...

REM Start Django backend in its own PowerShell window.
start "DCopenBK - Backend (Django)" powershell.exe -NoExit -ExecutionPolicy Bypass -Command "Set-Location -LiteralPath '%PROJECT_DIR%'; . '%BACKEND_VENV%\Scripts\Activate.ps1'; python manage.py runserver 8000"

REM Start React frontend in its own PowerShell window.
start "DCopenBK - Frontend (React)" powershell.exe -NoExit -ExecutionPolicy Bypass -Command "Set-Location -LiteralPath '%FRONTEND_DIR%'; npm start"

echo.
echo Both development windows have been opened.
echo Backend:  http://127.0.0.1:8000
echo Frontend: http://localhost:3000
echo.
echo Keep both PowerShell windows open while developing.
echo Close each window (or press Ctrl+C) to stop its server.
timeout /t 5 >nul

endlocal
