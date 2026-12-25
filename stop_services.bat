@echo off
setlocal
echo ====================================================
echo Chancellor AI - Graceful Service Shutdown
echo ====================================================
cd /d "%~dp0"

REM 1. Gracefully stop fine-tuned LoRA worker via HTTP /shutdown
echo [1/2] Stopping fine-tuned LoRA worker (:11435)...
powershell -NoProfile -Command "try { Invoke-WebRequest -Uri 'http://127.0.0.1:11435/shutdown' -Method POST -UseBasicParsing -TimeoutSec 3 | Out-Null; Write-Host '[OK] Shutdown signal sent to LoRA worker.' } catch { Write-Host '[INFO] LoRA worker is not running.' }"

REM Clean up PID file if process exited
if exist "models\.lora_worker.pid" (
    powershell -NoProfile -Command "$p = Get-Content 'models\.lora_worker.pid' -ErrorAction SilentlyContinue; if ($p) { $proc = Get-Process -Id $p -ErrorAction SilentlyContinue; if ($proc) { Start-Sleep -Seconds 1; Stop-Process -Id $p -ErrorAction SilentlyContinue } }"
    del /q "models\.lora_worker.pid" 2>nul
)

REM 2. Stop FastAPI uvicorn listener on port 8000 (only if listening)
echo [2/2] Stopping FastAPI backend (:8000)...
powershell -NoProfile -Command "$conn = Get-NetTCPConnection -LocalPort 8000 -State Listen -ErrorAction SilentlyContinue; if ($conn) { $pids = $conn | Select-Object -ExpandProperty OwningProcess -Unique; foreach ($id in $pids) { Stop-Process -Id $id -ErrorAction SilentlyContinue; Write-Host ('[OK] Stopped backend PID ' + $id) } } else { Write-Host '[INFO] No FastAPI backend listening on :8000.' }"

echo [DONE] Note: Ollama daemon (:11434) is left untouched so other local apps are unaffected.
