@echo off
setlocal
echo ============================================================
echo   Chancellor AI - System Health Check
echo ============================================================
cd /d "%~dp0"
python "%~dp0scripts\check_chancellor.py"
exit /b %errorlevel%
