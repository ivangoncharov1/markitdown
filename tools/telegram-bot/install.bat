@echo off
rem One-time setup: shared venv + .env + autostart with Windows
cd /d "%~dp0"
call ..\setup.bat nopause || exit /b 1
cd /d "%~dp0"
rem Token lives outside the repo so it can never be pushed to GitHub
set CFG=%USERPROFILE%\.markitdown-bot
if not exist "%CFG%" mkdir "%CFG%"
if not exist "%CFG%\.env" copy /y .env.example "%CFG%\.env" >nul
notepad "%CFG%\.env"
copy /y "%~dp0start-hidden.vbs" "%APPDATA%\Microsoft\Windows\Start Menu\Programs\Startup\markitdown-bot.vbs" >nul
echo.
echo Done. Bot will start with Windows. Starting it now...
wscript "%~dp0start-hidden.vbs"
pause
