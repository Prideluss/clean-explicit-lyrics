@echo off
title Clean Explicit Lyrics - Build installer payload
cd /d "%~dp0"
echo ============================================================
echo  Builds dist\CleanExplicitLyrics\CleanExplicitLyrics.exe with PyInstaller,
echo  then (if Inno Setup is installed) a Setup .exe in dist\.
echo  Requires: pip install pyinstaller  (and Inno Setup 6:
echo  https://jrsoftware.org/isinfo.php)
echo ============================================================
echo.
if not exist ".venv\Scripts\python.exe" (
  echo .venv not found - running Install.bat first...
  call Install.bat
)
".venv\Scripts\python.exe" -m pip install pyinstaller
if errorlevel 1 goto :fail
".venv\Scripts\pyinstaller.exe" clean_lyrics.spec --noconfirm
if errorlevel 1 goto :fail
echo.
echo PyInstaller output: dist\CleanExplicitLyrics\CleanExplicitLyrics.exe
where iscc >nul 2>nul
if %errorlevel%==0 (
  echo Building Inno Setup installer...
  iscc installer.iss
  echo Installer: dist\CleanExplicitLyrics-Setup.exe
) else (
  echo Inno Setup (iscc) not found - skipping Setup .exe.
  echo Install Inno Setup 6, then run: iscc installer.iss
)
pause
exit /b 0
:fail
echo Build failed - see errors above.
pause
exit /b 1
