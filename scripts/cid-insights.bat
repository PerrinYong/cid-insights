@echo off
setlocal
set "SCRIPT_DIR=%~dp0"
cd /d "%SCRIPT_DIR%.." || exit /b 1
uv run python "%SCRIPT_DIR%cid_insights.py" %*
exit /b %ERRORLEVEL%
