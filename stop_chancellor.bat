@echo off
setlocal
echo ============================================================
echo   Chancellor AI - Safe Service Shutdown
echo ============================================================
cd /d "%~dp0"

REM 1. Stop Vite Frontend (:5173) via tracked PID / port 5173 process tree
echo [1/3] Stopping Chancellor AI Frontend (:5173)...
if exist ".chancellor_frontend.pid" (
    powershell -NoProfile -Command "$pidVal = Get-Content '.chancellor_frontend.pid' -ErrorAction SilentlyContinue; if ($pidVal) { taskkill /PID $pidVal /T /F 2>$null | Out-Null }"
    del /q ".chancellor_frontend.pid" 2>nul
)
powershell -NoProfile -Command "$c = Get-NetTCPConnection -LocalPort 5173 -State Listen -ErrorAction SilentlyContinue; if ($c) { $c | Select-Object -ExpandProperty OwningProcess -Unique | ForEach-Object { taskkill /PID $_ /T /F 2>$null | Out-Null } }"
echo [OK] Frontend stopped.

REM 2. Stop FastAPI Backend (:8000) via tracked PID / port 8000 listener
echo [2/3] Stopping Chancellor AI Backend (:8000)...
if exist ".chancellor_backend.pid" (
    powershell -NoProfile -Command "$pidVal = Get-Content '.chancellor_backend.pid' -ErrorAction SilentlyContinue; if ($pidVal) { Stop-Process -Id $pidVal -ErrorAction SilentlyContinue }"
    del /q ".chancellor_backend.pid" 2>nul
)
powershell -NoProfile -Command "$c = Get-NetTCPConnection -LocalPort 8000 -State Listen -ErrorAction SilentlyContinue; if ($c) { $c | Select-Object -ExpandProperty OwningProcess -Unique | ForEach-Object { Stop-Process -Id $_ -ErrorAction SilentlyContinue } }"
echo [OK] Backend stopped.

REM 3. Gracefully stop Fine-Tuned LoRA Worker (:11435)
echo [3/3] Stopping LoRA Worker (:11435)...
powershell -NoProfile -Command "try { Invoke-WebRequest -Uri 'http://127.0.0.1:11435/shutdown' -Method POST -UseBasicParsing -TimeoutSec 3 | Out-Null } catch {}"
if exist "models\.lora_worker.pid" (
    powershell -NoProfile -Command "$p = Get-Content 'models\.lora_worker.pid' -ErrorAction SilentlyContinue; if ($p) { $proc = Get-Process -Id $p -ErrorAction SilentlyContinue; if ($proc) { Start-Sleep -Seconds 1; Stop-Process -Id $p -ErrorAction SilentlyContinue } }"
    del /q "models\.lora_worker.pid" 2>nul
)
echo [OK] LoRA worker stopped (databases, models, and Ollama daemon preserved).
