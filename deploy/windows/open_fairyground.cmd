@echo off
setlocal
powershell.exe -NoProfile -ExecutionPolicy Bypass -File "%~dp0open_fairyground.ps1" %*
if errorlevel 1 (
  echo.
  pause
)
