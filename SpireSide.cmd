@echo off
setlocal DisableDelayedExpansion
chcp 65001 >nul
cd /d "%~dp0"
if defined SPIRESIDE_HOME goto resolved
for /f "tokens=2,*" %%A in ('reg query HKCU\Environment /v SPIRESIDE_HOME 2^>nul') do if /i "%%A"=="REG_SZ" set "SPIRESIDE_HOME=%%B"
if defined SPIRESIDE_HOME goto resolved
set "SPIRESIDE_HOME=%LOCALAPPDATA%\SpireSide"
if exist "%SPIRESIDE_HOME%\ready-v1" goto resolved
echo 首次安装：请输入安装目录，直接按回车使用 "%SPIRESIDE_HOME%"。
set /p "SPIRESIDE_HOME=> "
set "SPIRESIDE_HOME=%SPIRESIDE_HOME:"=%"
for %%I in ("%SPIRESIDE_HOME%") do set "SPIRESIDE_HOME=%%~fI"
powershell.exe -NoProfile -Command "[Environment]::SetEnvironmentVariable('SPIRESIDE_HOME',$env:SPIRESIDE_HOME,'User')"
if errorlevel 1 exit /b 1
:resolved
if not "%~1"=="" goto bootstrap
if not exist "%SPIRESIDE_HOME%\ready-v1" goto bootstrap
"%SPIRESIDE_HOME%\venv\Scripts\python.exe" -X utf8 follow.py --from-start
exit /b %errorlevel%
:bootstrap
if exist "%SPIRESIDE_HOME%\venv\Scripts\python.exe" goto ready
py -3.12 -c "import tkinter; import sys; assert sys.maxsize>2**32" >nul 2>&1
if not errorlevel 1 goto launcher
python -c "import tkinter,sys;assert sys.version_info[:2]==(3,12) and sys.maxsize>2**32" >nul 2>&1
if not errorlevel 1 goto python
winget install --id Python.Python.3.12 -e --scope user --accept-package-agreements --accept-source-agreements
if errorlevel 1 exit /b 1
"%LocalAppData%\Programs\Python\Python312\python.exe" -m venv "%SPIRESIDE_HOME%\venv"
goto created
:launcher
py -3.12 -m venv "%SPIRESIDE_HOME%\venv"
goto created
:python
python -m venv "%SPIRESIDE_HOME%\venv"
:created
if errorlevel 1 exit /b 1
:ready
"%SPIRESIDE_HOME%\venv\Scripts\python.exe" -X utf8 install\setup.py %*
exit /b %errorlevel%
