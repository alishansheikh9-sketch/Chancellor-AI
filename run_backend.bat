@echo off
setlocal
echo ====================================================
echo Chancellor AI - Starting Backend (FastAPI :8000)
echo ====================================================
cd /d "%~dp0"

REM 1. Check if port 8000 is already listening
powershell -NoProfile -Command "if (Get-NetTCPConnection -LocalPort 8000 -State Listen -ErrorAction SilentlyContinue) { exit 1 } else { exit 0 }"
if errorlevel 1 (
    echo [INFO] Backend is already running on http://127.0.0.1:8000
    exit /b 0
)

REM 2. Check Ollama fallback availability (do not fail if missing)
powershell -NoProfile -Command "try { Invoke-WebRequest -Uri 'http://127.0.0.1:11434/api/tags' -UseBasicParsing -TimeoutSec 2 | Out-Null; exit 0 } catch { exit 1 }"
if errorlevel 1 (
    echo [WARN] Ollama fallback is not reachable on port 11434.
    echo        Start Ollama manually if fallback is needed: ollama serve
) else (
    echo [OK] Ollama fallback server detected on port 11434.
)

REM 3. Check LoRA worker status
powershell -NoProfile -Command "try { Invoke-WebRequest -Uri 'http://127.0.0.1:11435/health' -UseBasicParsing -TimeoutSec 2 | Out-Null; exit 0 } catch { exit 1 }"
if errorlevel 1 (
    echo [INFO] Fine-tuned LoRA worker will start lazily on first /chat request,
    echo        or run run_services.bat to pre-warm it.
) else (
    echo [OK] Fine-tuned LoRA worker is already warm on port 11435.
)

echo [INFO] Starting FastAPI on http://127.0.0.1:8000 (Docs: /docs)
python -m uvicorn backend.main:app --host 127.0.0.1 --port 8000
if errorlevel 1 (
    echo [ERROR] FastAPI backend failed to start. Check Python environment and .env.
    pause
)
