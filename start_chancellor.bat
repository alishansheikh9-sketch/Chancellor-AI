@echo off
setlocal
echo ============================================================
echo   Chancellor AI - Local University Demo Launcher
echo ============================================================
cd /d "%~dp0"

REM 1. Check Python & Node.js
where python >nul 2>&1
if errorlevel 1 (
    echo [ERROR] Python is not installed or not on PATH.
    exit /b 1
)
where node >nul 2>&1
if errorlevel 1 (
    echo [ERROR] Node.js is not installed or not on PATH.
    exit /b 1
)
if not exist ".venv-finetuning\Scripts\python.exe" (
    echo [WARN] .venv-finetuning not found. Ollama fallback will be used.
)
if not exist "frontend\node_modules" (
    echo [ERROR] frontend\node_modules missing. Run npm install inside frontend first.
    exit /b 1
)

REM 2. Check / Start Ollama & Verify qwen3:4b
powershell -NoProfile -Command "try { Invoke-WebRequest -Uri 'http://127.0.0.1:11434/api/tags' -UseBasicParsing -TimeoutSec 2 | Out-Null; exit 0 } catch { exit 1 }"
if errorlevel 1 (
    where ollama >nul 2>&1
    if errorlevel 1 (
        echo [WARN] Ollama CLI not found. Fallback model will be unavailable.
    ) else (
        echo [1/4] Starting Ollama server (:11434^)...
        powershell -NoProfile -Command "Start-Process -FilePath 'ollama' -ArgumentList 'serve' -WindowStyle Hidden; Start-Sleep -Seconds 3"
    )
) else (
    echo [1/4] Ollama already running on :11434.
)
powershell -NoProfile -Command "try { $t = Invoke-RestMethod -Uri 'http://127.0.0.1:11434/api/tags' -TimeoutSec 3; if ($t.models.name -match 'qwen3:4b') { Write-Host '[OK] Ollama model qwen3:4b verified.' } else { Write-Host '[WARN] qwen3:4b not listed in Ollama tags.' } } catch { Write-Host '[WARN] Could not verify Ollama tags.' }"

REM 3. Start Fine-Tuned LoRA Worker (:11435) if not already running
powershell -NoProfile -Command "try { Invoke-WebRequest -Uri 'http://127.0.0.1:11435/health' -UseBasicParsing -TimeoutSec 2 | Out-Null; exit 0 } catch { exit 1 }"
if errorlevel 1 (
    if exist ".venv-finetuning\Scripts\python.exe" (
        echo [2/4] Starting fine-tuned LoRA worker (:11435^)...
        start /B "" ".venv-finetuning\Scripts\python.exe" "models\lora_worker.py" >nul 2>&1
        powershell -NoProfile -Command "$end=(Get-Date).AddSeconds(45); while ((Get-Date) -lt $end) { try { $r=Invoke-RestMethod -Uri 'http://127.0.0.1:11435/health' -TimeoutSec 2; if ($r.status -eq 'ok') { exit 0 } } catch {}; Start-Sleep -Seconds 1 }; exit 1"
        if errorlevel 1 (
            echo [WARN] LoRA worker did not become ready in 45s. Ollama fallback will handle requests.
        ) else (
            echo [OK] LoRA worker ready on http://127.0.0.1:11435
        )
    )
) else (
    echo [2/4] LoRA worker already running on :11435.
)

REM 4. Start FastAPI Backend (:8000) if not already running
powershell -NoProfile -Command "if (Get-NetTCPConnection -LocalPort 8000 -State Listen -ErrorAction SilentlyContinue) { exit 1 } else { exit 0 }"
if errorlevel 1 (
    echo [3/4] FastAPI backend already running on :8000.
) else (
    echo [3/4] Starting FastAPI backend (:8000^)...
    powershell -NoProfile -Command "$p = Start-Process -FilePath 'python' -ArgumentList '-m','uvicorn','backend.main:app','--host','127.0.0.1','--port','8000' -WindowStyle Hidden -PassThru; Set-Content -Path '.chancellor_backend.pid' -Value $p.Id"
    powershell -NoProfile -Command "$end=(Get-Date).AddSeconds(30); while ((Get-Date) -lt $end) { try { $r=Invoke-RestMethod -Uri 'http://127.0.0.1:8000/health' -TimeoutSec 2; if ($r.status) { exit 0 } } catch {}; Start-Sleep -Seconds 1 }; exit 1"
    if errorlevel 1 (
        echo [ERROR] FastAPI backend failed to respond on http://127.0.0.1:8000/health
        exit /b 1
    )
    echo [OK] FastAPI backend ready on http://127.0.0.1:8000
)

REM 5. Start React/Vite Frontend (:5173) if not already running
powershell -NoProfile -Command "if (Get-NetTCPConnection -LocalPort 5173 -State Listen -ErrorAction SilentlyContinue) { exit 1 } else { exit 0 }"
if errorlevel 1 (
    echo [4/4] React frontend already running on :5173.
) else (
    echo [4/4] Starting React/Vite frontend (:5173^)...
    powershell -NoProfile -Command "$p = Start-Process -FilePath 'cmd.exe' -ArgumentList '/c','cd /d frontend && npm.cmd run dev -- --host 127.0.0.1 --port 5173' -WindowStyle Hidden -PassThru; Set-Content -Path '.chancellor_frontend.pid' -Value $p.Id"
    powershell -NoProfile -Command "$end=(Get-Date).AddSeconds(20); while ((Get-Date) -lt $end) { try { $r=Invoke-WebRequest -Uri 'http://127.0.0.1:5173/' -UseBasicParsing -TimeoutSec 2; if ($r.StatusCode -eq 200) { exit 0 } } catch {}; Start-Sleep -Seconds 1 }; exit 1"
    if errorlevel 1 (
        echo [ERROR] Frontend did not become ready on http://127.0.0.1:5173/
        exit /b 1
    )
    echo [OK] Frontend ready on http://127.0.0.1:5173/
)

echo.
echo ============================================================
echo   Chancellor AI is READY!
echo   Frontend URL:       http://127.0.0.1:5173/
echo   Backend Health URL: http://127.0.0.1:8000/health
echo   API Docs URL:       http://127.0.0.1:8000/docs
echo   Run check_chancellor.bat to verify, stop_chancellor.bat to stop.
echo ============================================================
