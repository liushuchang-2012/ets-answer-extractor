@echo off
chcp 65001 >nul
title 停止 ETS 答案查看器
cd /d "%~dp0"

powershell -NoProfile -ExecutionPolicy Bypass -File "%~dp0tools\stop-web.ps1" -Port 8890
echo.
pause
