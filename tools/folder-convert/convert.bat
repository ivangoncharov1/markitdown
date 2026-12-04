@echo off
rem Drag a folder onto this file, or double-click and paste the folder path
chcp 65001 >nul
set PYTHONIOENCODING=utf-8
cd /d "%~dp0"
if not exist ..\.venv\Scripts\python.exe (echo Run ..\setup.bat first & pause & exit /b 1)
..\.venv\Scripts\python convert.py %1
pause
