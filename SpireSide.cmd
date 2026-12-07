@echo off
setlocal
cd /d "%~dp0"
if not defined SPIRESIDE_HOME set "SPIRESIDE_HOME=%LOCALAPPDATA%\SpireSide"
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
