@echo off
setlocal
cd /d "%~dp0"
if not exist ".venv\Scripts\python.exe" goto failed
".venv\Scripts\python.exe" -B main.py %*
if not errorlevel 1 exit /b 0
:failed
echo NeuroDesk could not start. Check .venv and its Python 3.12 base in pyvenv.cfg.
pause
exit /b 1
