@echo off
cd /d "%~dp0"
if not exist "data\forwarder.lock" (
  echo No lock file found. Forwarder is not running.
  exit /b 0
)
set /p LOCKPID=<data\forwarder.lock
echo Stopping forwarder PID %LOCKPID%...
taskkill /PID %LOCKPID% /F >nul 2>&1
del /f "data\forwarder.lock" >nul 2>&1
echo Done.
