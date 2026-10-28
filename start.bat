@echo off
REM RepairMind AI - one-click start for Windows.
REM Builds the web app if needed, then starts the server and opens the browser.
cd /d "%~dp0"
if not exist "web\dist\index.html" (
  echo Building the web app...
  call npm --prefix web install
  call npm --prefix web run build
)
python app.py
