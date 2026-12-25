@echo off
echo ====================================================
echo Starting Chancellor AI Frontend (Vite + React)
echo ====================================================
cd /d "%~dp0frontend"
npm.cmd run dev -- --bypass-lock
pause
