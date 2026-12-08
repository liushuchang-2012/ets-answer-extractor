@echo off
chcp 65001 >nul
setlocal enabledelayedexpansion
title ETS 试卷答案查看器
cd /d "%~dp0"

rem ================= 1. 找 Python 3 =================
set "PY="

if exist "%~dp0python\python.exe" (
  "%~dp0python\python.exe" -c "import sys" >nul 2>nul && set "PY=%~dp0python\python.exe"
)

if not defined PY (
  for /f "delims=" %%P in ('where python.exe 2^>nul') do (
    if not defined PY (
      "%%P" -c "import sys" >nul 2>nul && set "PY=%%P"
    )
  )
)
if not defined PY (
  for /f "delims=" %%P in ('where python3.exe 2^>nul') do (
    if not defined PY (
      "%%P" -c "import sys" >nul 2>nul && set "PY=%%P"
    )
  )
)
if not defined PY (
  py -3 -c "import sys" >nul 2>nul && (
    for /f "delims=" %%E in ('py -3 -c "import sys;print(sys.executable)" 2^>nul') do set "PY=%%E"
  )
)
if not defined PY (
  for %%D in (
    "%LocalAppData%\Programs\Python\Python313\python.exe"
    "%LocalAppData%\Programs\Python\Python312\python.exe"
    "%LocalAppData%\Programs\Python\Python311\python.exe"
    "%LocalAppData%\Programs\Python\Python310\python.exe"
    "%ProgramFiles%\Python313\python.exe"
    "%ProgramFiles%\Python312\python.exe"
  ) do (
    if not defined PY if exist "%%~D" set "PY=%%~D"
  )
)

if defined PY goto :have_python

echo.
echo   没有找到 Python 3（本机没装，也没有随包带）。
echo   这个工具只用标准库，任何 3.8 以上的 Python 都能跑，不需要 pip install。
echo.
choice /c YN /n /m "  现在自动下载便携版 Python 放进本文件夹吗？（约 10MB 下载 / 30MB 磁盘，不写注册表、不改 PATH）[Y/N] "
if errorlevel 2 goto :give_up

echo.
echo   正在下载便携版 Python…
powershell -NoProfile -ExecutionPolicy Bypass -File "%~dp0tools\get-python.ps1" -Dest "%~dp0."
if errorlevel 1 goto :dl_fail
if not exist "%~dp0python\python.exe" goto :dl_fail
set "PY=%~dp0python\python.exe"

:have_python
rem ================= 2. 版本检查 =================
"%PY%" -c "import sys;sys.exit(0 if sys.version_info>=(3,8) else 1)" >nul 2>nul
if errorlevel 1 goto :too_old

set "PV="
for /f "delims=" %%V in ('""%PY%" -V" 2^>^&1') do set "PV=%%V"
echo   Python : %PY%  %PV%

rem ================= 3. 起服务 =================
if not exist "%~dp0ets_web.py" (
  echo   ! 找不到 ets_web.py，请把本文件和它放在同一个文件夹里。
  pause
  exit /b 1
)

echo   地址   : http://127.0.0.1:8890/
echo   这个窗口就是服务本体，关掉它 = 停止服务。
echo.
"%PY%" "%~dp0ets_web.py" %*
echo.
echo   服务已退出（错误码 %errorlevel%）。
pause
exit /b 0

:too_old
echo   ! 这个 Python 低于 3.8，跑不了。装个新版再双击本文件。
pause
exit /b 1

:dl_fail
echo.
echo   ! 下载失败（网络 / 代理 / 权限都可能导致）。
echo     ① 直接装一个：https://www.python.org/downloads/  勾选 Add python.exe to PATH；
echo     ② 或者把 embeddable 版解压到本文件夹的 python\ 目录（python\python.exe）；
echo     ③ 弄好后再双击本文件。
pause
exit /b 1

:give_up
echo.
echo   已取消。装好 Python 3.8+ 后重新双击本文件即可。
pause
exit /b 1
