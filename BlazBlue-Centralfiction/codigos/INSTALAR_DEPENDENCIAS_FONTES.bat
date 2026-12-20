@echo off
cd /d "%~dp0"
py -3 -m pip install -r requirements-fontes.txt
if errorlevel 1 python -m pip install -r requirements-fontes.txt
pause
