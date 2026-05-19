@echo off
cd /d "%~dp0"

if not exist ".venv\Scripts\python.exe" (
  echo Creating virtual environment with Python 3.12...
  py -3.12 -m venv .venv
  if errorlevel 1 (
    echo Failed. Install Python 3.12 from https://www.python.org/downloads/
    pause
    exit /b 1
  )
  .venv\Scripts\pip install -r requirements.txt
)

echo Running migrations...
.venv\Scripts\python manage.py migrate --noinput

echo Checking Gmail connection...
.venv\Scripts\python manage.py check_setup
if errorlevel 1 goto :end

echo.
echo Starting forwarder (Ctrl+C to stop)...
.venv\Scripts\python manage.py run_forwarder

:end
pause
