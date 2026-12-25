@echo off
setlocal
echo ====================================================
echo Chancellor AI — Service Readiness Launcher
echo ====================================================
cd /d "%~dp0"

REM Step 1: Verify Ollama (start if not running)
powershell -NoProfile -Command "try { Invoke-WebRequest -Uri 'http://127.0.0.1:11434/api/tags' -UseBasicParsing -TimeoutSec 2 | Out-Null; exit 0 } catch { exit 1 }"
if errorlevel 1 (
    echo [1/3] Starting Ollama server in background...
    start /B "" ollama serve >nul 2>&1
    timeout /t 3 /nobreak >nul
) else (
    echo [1/3] Ollama already running on :11434.
)

REM Step 2: Check / pre-warm fine-tuned LoRA worker (skip if already online)
powershell -NoProfile -Command "try { Invoke-WebRequest -Uri 'http://127.0.0.1:11435/health' -UseBasicParsing -TimeoutSec 2 | Out-Null; exit 0 } catch { exit 1 }"
if errorlevel 1 (
    if exist ".venv-finetuning\Scripts\python.exe" (
        echo [2/3] Starting fine-tuned LoRA worker on :11435...
        start /B "" ".venv-finetuning\Scripts\python.exe" "models\lora_worker.py" >nul 2>&1
        powershell -NoProfile -Command "$end=(Get-Date).AddSeconds(45); while ((Get-Date) -lt $end) { try { $r=Invoke-RestMethod -Uri 'http://127.0.0.1:11435/health' -TimeoutSec 2; if ($r.status -eq 'ok') { exit 0 } } catch {}; Start-Sleep -Seconds 1 }; exit 1"
        if errorlevel 1 (
            echo [WARN] LoRA worker did not become ready within 45s. Ollama fallback will be used.
        ) else (
            echo [OK] LoRA worker is ready on :11435.
        )
    ) else (
        echo [WARN] .venv-finetuning not found. Using Ollama fallback.
    )
) else (
    echo [2/3] Fine-tuned LoRA worker already running on :11435.
)

REM Step 3: Check FastAPI backend (start if not running)
echo [3/3] Starting FastAPI backend on :8000...
call "%~dp0run_backend.bat"
