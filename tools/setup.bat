@echo off
rem One-time setup: venv with markitdown from this repo, shared by all tools
cd /d "%~dp0"
if not exist .venv\Scripts\python.exe (
  uv venv --seed --python 3.12 .venv 2>nul || "%USERPROFILE%\.local\bin\uv.exe" venv --seed --python 3.12 .venv 2>nul || py -3 -m venv .venv || python -m venv .venv || (echo Python not found & pause & exit /b 1)
)
.venv\Scripts\python -m pip install --upgrade pip
.venv\Scripts\python -m pip install -e "..\packages\markitdown[all]" requests python-calamine
echo.
echo Setup done.
if "%1"=="" pause
