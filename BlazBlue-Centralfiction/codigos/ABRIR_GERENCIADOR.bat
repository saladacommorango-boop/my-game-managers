@echo off
cd /d "%~dp0"
where py >nul 2>nul
if not errorlevel 1 (
  py -3 gerenciador.py %*
  if errorlevel 1 pause
  exit /b
)
where python >nul 2>nul
if not errorlevel 1 (
  python gerenciador.py %*
  if errorlevel 1 pause
  exit /b
)
echo Python 3.10 ou superior nao encontrado. Instale Python para Windows com Tcl/Tk.
echo https://www.python.org/downloads/windows/
pause
