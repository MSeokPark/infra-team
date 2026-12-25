@echo off
rem Shared base: double-click this file to start the app of this folder.
chcp 65001 >nul
cd /d "%~dp0"
set "PY="
py -3 -c "import sys; sys.exit(sys.version_info < (3, 9))" >nul 2>nul && set "PY=py -3"
if defined PY goto start
python -c "import sys; sys.exit(sys.version_info < (3, 9))" >nul 2>nul && set "PY=python"
if defined PY goto start
echo Python 3.9 or later is needed. Install it, then open this file again:
echo Python 3.9 이상이 필요합니다. 설치한 뒤 이 파일을 다시 열어 주세요:
echo   https://www.python.org/downloads/
pause
exit /b 1
:start
for %%f in (*_server.py) do set "APP=%%f"
%PY% -B "%APP%" --open %*
if errorlevel 1 pause
