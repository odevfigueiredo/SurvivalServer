@echo off
setlocal
cd /d "%~dp0.." || exit /b 1
where py >nul 2>&1
if %errorlevel%==0 (
  set "PYTHON=py -3"
) else (
  set "PYTHON=python"
)
if exist ".venv\Scripts\python.exe" set "PYTHON=.venv\Scripts\python.exe"
%PYTHON% server.py init --if-needed
if errorlevel 1 (pause & exit /b 1)
echo.
echo === Iniciando servidor na rede local ===
%PYTHON% server.py run --lan
pause
