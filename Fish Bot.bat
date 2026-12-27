@echo off
setlocal
title Fish Bot
cd /d "%~dp0"
if not exist fish_bot.py (
    echo Extract the whole zip to a folder first, then run this file from there.
    pause
    exit /b 1
)
if exist ".venv\ready" goto start

echo First start: installing Fish Bot. This needs internet and a few minutes.
call :find_python
if not defined PY (
    echo Python was not found. Installing it with winget...
    winget install --id Python.Python.3.13 -e --scope user --accept-source-agreements --accept-package-agreements
    call :find_python
)
if not defined PY (
    echo Could not install Python. Get it from https://www.python.org/downloads/ and run this file again.
    pause
    exit /b 1
)
"%PY%" -m venv --clear .venv || goto failed
".venv\Scripts\python.exe" -m pip install --disable-pip-version-check "opencv-python<6" "numpy<3" "mss>=10.2,<11" pywin32 || goto failed
".venv\Scripts\python.exe" -c "import cv2, numpy, mss, win32api, win32gui, win32event, tkinter; mss.MSS" || goto failed
".venv\Scripts\python.exe" -c "import os, pythoncom; from win32com.shell import shell, shellcon; here = os.getcwd(); s = pythoncom.CoCreateInstance(shell.CLSID_ShellLink, None, pythoncom.CLSCTX_INPROC_SERVER, shell.IID_IShellLink); s.SetPath(here + r'\.venv\Scripts\pythonw.exe'); s.SetArguments('fish_bot.py'); s.SetWorkingDirectory(here); s.QueryInterface(pythoncom.IID_IPersistFile).Save(shell.SHGetFolderPath(0, shellcon.CSIDL_DESKTOP, None, 0) + r'\Fish Bot.lnk', 0)" || echo Could not create the desktop shortcut. Use this file to start instead.
echo ok> ".venv\ready"

:start
start "" ".venv\Scripts\pythonw.exe" fish_bot.py
exit /b 0

:failed
echo.
echo Install failed. Check your internet and run this file again. On Windows N, first add the Media Feature Pack.
pause
exit /b 1

:find_python
set "PY="
call :try_python python.exe
for /d %%D in ("%LocalAppData%\Programs\Python\Python3*" "%ProgramFiles%\Python3*") do call :try_python "%%~D\python.exe"
exit /b 0

:try_python
if defined PY exit /b 0
%1 -c "import sys, tkinter; sys.exit(sys.version_info < (3, 10))" >nul 2>&1 && set "PY=%~1"
exit /b 0
