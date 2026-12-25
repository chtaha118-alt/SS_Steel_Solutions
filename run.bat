@echo off
cd /d "%~dp0"
if not exist .venv\Scripts\python.exe uv venv --python 3.13
uv pip install --python .venv\Scripts\python.exe -r requirements.txt
.venv\Scripts\python.exe main.py
pause