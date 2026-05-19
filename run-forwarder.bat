@echo off
cd /d "%~dp0"
if exist "data\forwarder.lock" (
  echo Forwarder may already be running. Check data\forwarder.lock or run stop-forwarder.bat first.
  exit /b 1
)
echo Starting Gmail forwarder...
".venv\Scripts\python.exe" manage.py run_forwarder
