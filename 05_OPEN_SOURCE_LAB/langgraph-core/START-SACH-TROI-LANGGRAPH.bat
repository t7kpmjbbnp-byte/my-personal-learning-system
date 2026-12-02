@echo off
setlocal
powershell.exe -NoLogo -NoProfile -ExecutionPolicy Bypass -File "%~dp0run-sach-troi-langgraph.ps1"
if errorlevel 1 (
  echo.
  echo SACH TROI LangGraph launcher exited with an error.
  pause
)
endlocal
