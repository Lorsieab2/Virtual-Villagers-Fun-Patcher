@echo off
setlocal
cd /d "%~dp0"
rem The path of Python is kept in UTF-8.  (<nul: chcp would take the answers when they do not come from a keyboard.)
chcp 65001 >nul <nul
set "INSTALLED=%LocalAppData%\Virtual Villagers Fun Patcher"
rem Where winget puts the Python that the launcher asks it for.
set "PYTHON_313=%LocalAppData%\Programs\Python\Python313\python.exe"

echo.
echo This removes what the Virtual Villagers Fun Patcher's launcher installed when
echo you answered Y: Python, and Pillow (an add-on for Python). It is optional.
echo Your games, your saves and the patcher's folder are not touched, and patched
echo games keep working without Python.
echo.
if exist "%INSTALLED%\pillow.txt" goto pillow
if exist "%INSTALLED%\python.txt" goto python
echo The launcher installed neither of them for you, so there is nothing to remove.
echo (To remove a Python you installed yourself: Windows Settings, Apps.)
echo.
pause
exit /b 0

:pillow
rem pillow.txt has a line for every Python the launcher installed Pillow in.
call :forget_gone
if not exist "%INSTALLED%\pillow.txt" goto python
echo Without Pillow, villagers with a Skin Tones color are not drawn in HD in games
echo you patch from now on. Other Python programs on this PC may use it too.
echo.
call :ask "Uninstall Pillow?"
if errorlevel 1 goto python
echo.
set "FAILED="
for /f "usebackq delims=" %%P in ("%INSTALLED%\pillow.txt") do (
  set "PYTHON_EXE=%%P"
  call :remove_pillow
)
if defined FAILED goto pillow_failed
del "%INSTALLED%\pillow.txt"
echo.
echo Pillow is removed.
goto python

:pillow_failed
echo.
echo Pillow could not be removed. Close the patcher and try again.
goto python

:python
if not exist "%INSTALLED%\python.txt" goto done
echo.
echo The patcher needs Python to open. Other programs on this PC, such as the
echo patchers for other games, may use the same Python: keep it if so.
echo.
call :ask "Uninstall Python 3.13 and every add-on in it?"
if errorlevel 1 goto done
echo.
rem Python's own uninstaller leaves add-ons' files behind, so the launcher's Pillow in this Python goes first.  Pillow in
rem any other Python stays: the answer above was N.
if exist "%INSTALLED%\pillow.txt" for /f "usebackq delims=" %%P in ("%INSTALLED%\pillow.txt") do (
  set "PYTHON_EXE=%%P"
  if /i "%%P"=="%PYTHON_313%" call :remove_pillow
)
rem winget fails with negative numbers, which "if errorlevel 1" takes for success.
call winget uninstall --id Python.Python.3.13 --exact --source winget
if not "%errorlevel%"=="0" goto python_failed
del "%INSTALLED%\python.txt"
if exist "%INSTALLED%\pillow.txt" call :forget_gone
echo.
echo Python is removed. The patcher's launcher offers it again if you open it.
echo If "Python Launcher" is still in Windows Settings, Apps, you can remove it there.
goto done

:python_failed
echo.
echo Python could not be removed. Close the patcher and try again, or remove
echo Python 3.13 in Windows Settings, Apps.

:done
rem Only when it is empty.
rmdir "%INSTALLED%" 2>nul
echo.
pause
exit /b 0

:remove_pillow
if not exist "%PYTHON_EXE%" exit /b
"%PYTHON_EXE%" -m pip uninstall --yes pillow
if not "%errorlevel%"=="0" set "FAILED=1"
exit /b

rem Deletes pillow.txt when no Python it names is there any more.
:forget_gone
for /f "usebackq delims=" %%P in ("%INSTALLED%\pillow.txt") do if exist "%%P" exit /b
del "%INSTALLED%\pillow.txt"
echo Pillow is gone with the Python it was installed in.
exit /b

rem Asks %1; no error only for an answer that starts with Y.  (Not choice.exe: it beeps at any other key, and without end
rem when it has no keyboard to read.)
:ask
set "ANSWER="
set /p "ANSWER=%~1 [Y/N] "
setlocal enabledelayedexpansion
if /i "!ANSWER:~0,1!"=="Y" endlocal & exit /b 0
endlocal & exit /b 1
