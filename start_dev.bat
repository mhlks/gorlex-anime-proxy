@echo off
setlocal
cd /d "%~dp0"
set "ROOT_DIR=%CD%"

echo ============================================================
echo   gorlex-anime-proxy - Local Dev Launcher
echo ============================================================
echo.

if not exist "%ROOT_DIR%\.env" (
    if exist "%ROOT_DIR%\.env.example" (
        echo [INIT] Creating .env from .env.example...
        copy /Y "%ROOT_DIR%\.env.example" "%ROOT_DIR%\.env" >nul
    )
)

where python >nul 2>nul
if errorlevel 1 (
    echo [ERROR] Python not found in PATH.
    pause
    exit /b 1
)

where node >nul 2>nul
if errorlevel 1 (
    echo [ERROR] Node.js not found in PATH.
    pause
    exit /b 1
)

if not exist "%ROOT_DIR%\backend\.venv\Scripts\python.exe" (
    echo [SETUP] Creating Python virtual environment in backend\.venv...
    python -m venv "%ROOT_DIR%\backend\.venv"
    if errorlevel 1 (
        echo [ERROR] Failed to create venv.
        pause
        exit /b 1
    )
)

"%ROOT_DIR%\backend\.venv\Scripts\python.exe" -c "import fastapi, uvicorn, httpx" >nul 2>nul
if errorlevel 1 (
    echo [SETUP] Installing backend dependencies...
    "%ROOT_DIR%\backend\.venv\Scripts\pip.exe" install -r "%ROOT_DIR%\backend\requirements.txt"
    if errorlevel 1 (
        echo [ERROR] Failed to install backend dependencies.
        pause
        exit /b 1
    )
)

if not exist "%ROOT_DIR%\frontend\node_modules" (
    echo [SETUP] Installing frontend dependencies...
    pushd "%ROOT_DIR%\frontend"
    call npm install
    if errorlevel 1 (
        popd
        echo [ERROR] Failed to install frontend dependencies.
        pause
        exit /b 1
    )
    popd
)

echo.
echo [START] Launching FastAPI backend with console logging on http://0.0.0.0:8000 .changeme..
pushd "%ROOT_DIR%\backend"
start "Gorlex API (FastAPI :8000)" cmd /k ".venv\Scripts\python.exe -m uvicorn app.main:app --reload --host 0.0.0.0 --port 8000 --log-level info"
popd

timeout /t 2 /nobreak >nul

echo [START] Launching React + Vite frontend on http://localhost:5173 ...
echo [INFO]  Swagger API docs: http://127.0.0.1:8000/docs
echo [INFO]  Press Ctrl+C in this window to stop the frontend dev server.
echo.

cd /d "%ROOT_DIR%\frontend"
call npm run dev
