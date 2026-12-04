@echo off
rem Open the bot's secret config (token, allowed user id). It lives outside the repo.
set CFG=%USERPROFILE%\.markitdown-bot
if not exist "%CFG%" mkdir "%CFG%"
if not exist "%CFG%\.env" copy /y "%~dp0.env.example" "%CFG%\.env" >nul
notepad "%CFG%\.env"
