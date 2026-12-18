@echo off
rem DB Stance Lab: its own engine (engine\), interface (ui\) and your files (Saves\). Opens http://127.0.0.1:7300
cd /d "%~dp0"
if not exist "%~dp0.venv\Scripts\python.exe" (
  echo Setting up DB Stance Lab's Python environment, once...
  py -3.12 -m venv "%~dp0.venv" || python -m venv "%~dp0.venv" || ( echo Python 3.12 is needed. & pause & exit /b 1 )
  "%~dp0.venv\Scripts\python.exe" -m pip install -q -r "%~dp0requirements.txt" || ( pause & exit /b 1 )
)
"%~dp0.venv\Scripts\python.exe" "%~dp0engine\main.py" --open %*
pause
