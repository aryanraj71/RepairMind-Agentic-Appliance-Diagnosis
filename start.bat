@echo off
REM RepairMind AI - one-click start for Windows.
REM Builds the web app if needed, then starts the server and opens the browser.
cd /d "%~dp0"
if not exist "web\dist\index.html" (
  echo Building the web app...
  REM npm install ignores --prefix on recent npm versions, so run it inside web\
  pushd web
  call npm install
  call npm run build
  popd
)
python app.py
