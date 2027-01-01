@echo off
title Clean Explicit Lyrics - Installer
cd /d "%~dp0"
echo ============================================================
echo  Clean Explicit Lyrics - one-time setup
echo  This creates a private Python environment in this folder
echo  and installs the app's dependencies. It does NOT install
echo  Ultimate Vocal Remover, ffmpeg, or Deno - see README if
echo  the checks below report them missing.
echo ============================================================
echo.

where py >nul 2>nul
if %errorlevel%==0 (
  echo Found Python launcher 'py'. Checking version...
  py -3 --version
  if errorlevel 1 goto :try_python
  set "PYCMD=py -3"
  goto :have_python
)
:try_python
where python >nul 2>nul
if %errorlevel%==0 (
  echo Found Python^:
  python --version
  set "PYCMD=python"
  goto :have_python
)
echo.
echo [STOP] Python 3.11 or newer was not found.
echo Install it from https://www.python.org/downloads/
echo IMPORTANT: tick "Add python.exe to PATH" during install.
echo Then re-run Install.bat.
pause
exit /b 1

:have_python
echo.
echo [1/4] Creating virtual environment (.venv) ^(skipped if present^)...
if not exist ".venv\Scripts\python.exe" (
  %PYCMD% -m venv .venv
  if errorlevel 1 goto :fail
) else (
  echo     .venv already exists - keeping it.
)

echo.
echo [2/4] Upgrading pip and installing requirements...
".venv\Scripts\python.exe" -m pip install --upgrade pip
if errorlevel 1 goto :fail
".venv\Scripts\python.exe" -m pip install -r requirements.txt
if errorlevel 1 goto :fail

echo.
echo [3/4] CheckingPainter tools...
where ffmpeg >nul 2>nul && echo     ffmpeg: FOUND || echo     ffmpeg: NOT FOUND - export needs it: https://ffmpeg.org/download.html  ^(or place ffmpeg.exe in this folder^)
where deno >nul 2>nul && echo     deno:   FOUND ^(needed for some YouTube links^) || echo     deno:   NOT FOUND - optional unless YouTube links fail: https://deno.land

echo.
echo [4/4] Checking Ultimate Vocal Remover...
if exist "%LOCALAPPDATA%\Programs\Ultimate Vocal Remover 6\UVR_CLI.exe" (
  echo     UVR 6: FOUND
) else if exist "%ProgramFiles%\Ultimate Vocal Remover 6\UVR_CLI.exe" (
  echo     UVR 6: FOUND
) else (
  echo     UVR 6: NOT FOUND - separation needs it.
  echo     Install from https://github.com/Anjok07/ultimatevocalremovergui/releases
  echo     then open UVR ^> Download Center ^> download an MDX-Net model.
)

echo.
echo ============================================================
echo  Setup finished. Run start.bat to launch Clean Explicit Lyrics.
echo  First transcription downloads the Whisper model (~1.5 GB)
echo  - the app will show progress; please keep it online.
echo ============================================================
pause
exit /b 0

:fail
echo.
echo [STOP] Setup hit an error above. Please read the message,
echo scroll up, fix the cause, then re-run Install.bat.
pause
exit /b 1
