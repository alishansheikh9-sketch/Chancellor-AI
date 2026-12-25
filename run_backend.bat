@echo off
echo ====================================================
echo Starting Chancellor AI Backend (FastAPI on Port 8000)
echo ====================================================
cd /d "%~dp0"
python -m uvicorn backend.main:app --reload --port 8000
pause
