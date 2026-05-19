@echo off
cd /d "%~dp0"

set TASK_NAME=GmailForwarder
set RUN_SCRIPT=%~dp0run-service.bat

echo Installing Gmail forwarder autostart...
echo.

schtasks /Delete /TN "%TASK_NAME%" /F >nul 2>&1
schtasks /Create /TN "%TASK_NAME%" /TR "\"%RUN_SCRIPT%\"" /SC ONLOGON /RL LIMITED /F >nul 2>&1
if not errorlevel 1 (
  echo [OK] Scheduled task created - starts when you log in to Windows.
  goto :start_now
)

echo Task Scheduler failed - using Startup folder instead...
powershell -NoProfile -Command "$s = [Environment]::GetFolderPath('Startup'); $w = New-Object -ComObject WScript.Shell; $l = $w.CreateShortcut((Join-Path $s 'GmailForwarder.lnk')); $l.TargetPath = '%RUN_SCRIPT%'; $l.WorkingDirectory = '%~dp0'; $l.WindowStyle = 7; $l.Description = 'Gmail auto-forwarder'; $l.Save()"
if errorlevel 1 (
  echo Failed. Right-click this file and choose "Run as administrator".
  pause
  exit /b 1
)
echo [OK] Shortcut added to Windows Startup folder.

:start_now
call "%~dp0stop-forwarder.bat" >nul 2>&1
start "" /MIN "%RUN_SCRIPT%"

echo.
echo Autostart is ON. New mail forwards automatically - no command needed each time.
echo Logs: %~dp0logs\service.log and logs\combined.log
echo Remove: uninstall-autostart.bat
pause
