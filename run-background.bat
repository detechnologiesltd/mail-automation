@echo off
cd /d "%~dp0"

if not exist ".venv\Scripts\pythonw.exe" (
  echo Run setup.bat first.
  pause
  exit /b 1
)

echo Starting Gmail forwarder in background...
start "" /MIN "Gmail Forwarder" .venv\Scripts\pythonw.exe manage.py run_forwarder

echo.
echo Forwarder is running. New mail on SOURCE will forward to DEST automatically.
echo Logs: logs\combined.log
echo To stop: close "Gmail Forwarder" from Task Manager, or run stop-forwarder.bat
pause
