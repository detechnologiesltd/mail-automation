@echo off
cd /d "%~dp0"

set TASK_NAME=GmailForwarder

echo Removing autostart task...
schtasks /Delete /TN "%TASK_NAME%" /F >nul 2>&1

call "%~dp0stop-forwarder.bat"

echo Autostart removed.
pause
