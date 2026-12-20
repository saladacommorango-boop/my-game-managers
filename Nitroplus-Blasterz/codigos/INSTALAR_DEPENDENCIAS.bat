@echo off
setlocal
cd /d "%~dp0"
py -3 -m pip install "Pillow>=10.3"
if errorlevel 1 python -m pip install "Pillow>=10.3"
if errorlevel 1 echo Falha ao instalar Pillow. Confira o Python e a conexao.
pause
