@echo off
title GGEDXDP
cd /d "%~dp0"
if not exist "app\gamegear\tools\copy_card.py" goto zip
set "PY=py -3"
%PY% -c "import sys; sys.exit(sys.version_info < (3, 9))" >nul 2>nul
if not errorlevel 1 goto pillow
set "PY=python"
%PY% -c "import sys; sys.exit(sys.version_info < (3, 9))" >nul 2>nul
if not errorlevel 1 goto pillow
echo This needs Python, which is free. Its download page will open now.
echo Install it, then double-click this file again.
start "" https://www.python.org/downloads/
goto end
:pillow
%PY% -c "import PIL" >nul 2>nul
if not errorlevel 1 goto run
echo Installing Pillow, which converts the pictures. This is needed once.
%PY% -m pip install --user pillow
if errorlevel 1 goto nopillow
:run
%PY% "app\gamegear\tools\copy_card.py"
goto end
:nopillow
echo Pillow could not be installed. Check your internet connection and try again.
goto end
:zip
echo Please extract the whole ZIP first: right-click it and choose Extract All.
echo Then open the new folder and double-click this file there.
:end
echo.
pause
