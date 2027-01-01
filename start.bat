@echo off
title Clean Explicit Lyrics
cd /d "%~dp0"
if not exist ".venv\Scripts\python.exe" (
  echo Clean Explicit Lyrics is not installed yet. Running the installer first...
  call Install.bat
  if errorlevel 1 exit /b 1
)
start "" http://127.0.0.1:5000
".venv\Scripts\python.exe" app.py
pause
