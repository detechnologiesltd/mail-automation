@echo off
cd /d "%~dp0"

echo Creating virtual environment with Python 3.12...
py -3.12 -m venv .venv
if errorlevel 1 (
  echo Failed. Install Python 3.12 from https://www.python.org/downloads/
  pause
  exit /b 1
)

echo Installing Python dependencies...
.venv\Scripts\pip install --upgrade pip
.venv\Scripts\pip install -r requirements.txt

echo.
echo Creating local SQLite database...
.venv\Scripts\python manage.py migrate --noinput

echo.
echo Testing Gmail credentials...
.venv\Scripts\python manage.py check_setup

echo.
echo Done. Edit .env with Gmail App Passwords if checks failed.
echo Then run: start.bat
pause
