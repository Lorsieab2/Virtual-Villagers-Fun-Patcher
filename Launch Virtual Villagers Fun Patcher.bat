@echo off
setlocal
cd /d "%~dp0"
rem winget, and a program that crashes, end with negative numbers, which "if errorlevel 1" takes for success: so the
rem results of other programs are compared with 0.
set "NO_PILLOW=patcher_no_pillow_prompt.txt"
rem What this launcher installed, for "Uninstall Python and Pillow.bat".
set "INSTALLED=%LocalAppData%\Virtual Villagers Fun Patcher"
rem The Python install manager's "py" and "python" would download a Python by themselves, without asking.
set "PYTHON_MANAGER_AUTOMATIC_INSTALL=false"

call :find_python
if defined PY goto have_python

echo.
echo The patcher needs Python 3.10 or newer, which is free, and it was not found
echo on this PC (or it was installed without its "tcl/tk and IDLE" part).
echo.
where winget >nul 2>nul
if errorlevel 1 goto python_by_hand
call :ask "Download and install Python 3.13 now?"
if errorlevel 1 goto python_by_hand
echo.
rem One that is already there (without tkinter, say) is not this launcher's to remove later.
set "HAD_PYTHON=1"
call winget list --id Python.Python.3.13 --exact --source winget >nul 2>nul
if not "%errorlevel%"=="0" set "HAD_PYTHON="
call winget install --id Python.Python.3.13 --exact --source winget --scope user
if not "%errorlevel%"=="0" goto python_installed
if defined HAD_PYTHON goto python_installed
if not exist "%INSTALLED%\" mkdir "%INSTALLED%"
echo Python.Python.3.13> "%INSTALLED%\python.txt"
echo To remove it later, open "Uninstall Python and Pillow.bat".
:python_installed
call :find_python
if defined PY goto have_python
echo.
echo Python is still not found. If it was just installed, close this window and
echo open the patcher again.

:python_by_hand
echo.
echo To install Python yourself, get it from https://www.python.org/downloads/
echo (keep "tcl/tk and IDLE" ticked), then open the patcher again.
echo.
pause
exit /b 1

:have_python
call %PY% -c "import PIL" >nul 2>nul
if "%errorlevel%"=="0" goto start
if exist "%NO_PILLOW%" goto start
echo.
echo Pillow, a free add-on for Python, is not installed. Only one thing needs it:
echo with HD Graphics, drawing villagers with a Skin Tones color in HD.
echo Everything else works without it.
echo.
call :ask "Download and install Pillow now?"
if errorlevel 1 goto no_pillow
echo.
call %PY% -m pip install pillow
if not "%errorlevel%"=="0" goto pillow_failed
if not exist "%INSTALLED%\" mkdir "%INSTALLED%"
call %PY% -c "import os, sys; open(os.path.join(os.environ['INSTALLED'], 'pillow.txt'), 'a', encoding='utf-8').write(sys.executable + chr(10))"
echo To remove it later, open "Uninstall Python and Pillow.bat".
goto start

:pillow_failed
echo.
echo Pillow could not be installed. The patcher opens without it, and asks again
echo next time.
echo.
pause
goto start

:no_pillow
echo The launcher asks about Pillow again only when a patch needs it.> "%NO_PILLOW%"

:start
call %PY% "src\vv_fun_patcher_gui.py"
if not "%errorlevel%"=="0" pause
exit /b

rem Sets PY to a Python that runs, is 3.10 or newer and has tkinter. It is run to find out: Windows has a
rem "python" of its own that only points to the Microsoft Store.
:find_python
set "PY=py -3"
call :try_python
if not errorlevel 1 exit /b
set "PY=python"
call :try_python
if not errorlevel 1 exit /b
rem Just installed (not yet on this window's PATH), or installed without being put on it.
for /d %%D in ("%LocalAppData%\Programs\Python\Python3*" "%LocalAppData%\Python\pythoncore-3*" "%ProgramFiles%\Python3*") do (
  set PY="%%~D\python.exe"
  call :try_python
  if not errorlevel 1 exit /b
)
set "PY="
exit /b

:try_python
call %PY% -c "import sys, tkinter; sys.exit(sys.version_info < (3, 10))" >nul 2>nul
if "%errorlevel%"=="0" exit /b 0
exit /b 1

rem Asks %1; no error only for an answer that starts with Y.  (Not choice.exe: it beeps at any other key, and without end
rem when it has no keyboard to read.)
:ask
set "ANSWER="
set /p "ANSWER=%~1 [Y/N] "
setlocal enabledelayedexpansion
if /i "!ANSWER:~0,1!"=="Y" endlocal & exit /b 0
endlocal & exit /b 1
