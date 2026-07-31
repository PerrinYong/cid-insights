@echo off
setlocal
cd /d "%~dp0.."
uv run cid-insights-upload %*
exit /b %ERRORLEVEL%
