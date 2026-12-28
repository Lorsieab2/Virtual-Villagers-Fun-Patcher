@echo off
setlocal
cd /d "%~dp0"
rem The path of Python is kept in UTF-8.
chcp 65001 >nul
set "INSTALLED=%LocalAppData%\Virtual Villagers Fun Patcher"
set "PYTHON_EXE="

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
for /f "usebackq delims=" %%P in ("%INSTALLED%\pillow.txt") do set "PYTHON_EXE=%%P"
if not defined PYTHON_EXE goto pillow_gone
if not exist "%PYTHON_EXE%" goto pillow_gone
echo Without Pillow, villagers with a Skin Tones color are not drawn in HD in games
echo you patch from now on. Other Python programs on this PC may use it too.
echo.
choice /C YN /N /M "Uninstall Pillow? [Y/N] "
if errorlevel 2 goto python
if not errorlevel 1 goto python
echo.
"%PYTHON_EXE%" -m pip uninstall --yes pillow
if errorlevel 1 goto pillow_failed
del "%INSTALLED%\pillow.txt"
echo.
echo Pillow is removed.
goto python

:pillow_failed
echo.
echo Pillow could not be removed. Close the patcher and try again.
goto python

:pillow_gone
del "%INSTALLED%\pillow.txt"
echo The Python that Pillow was installed in is gone, and Pillow with it.

:python
if not exist "%INSTALLED%\python.txt" goto done
echo.
echo The patcher needs Python to open. Other programs on this PC, such as the
echo patchers for other games, may use the same Python: keep it if so.
echo.
choice /C YN /N /M "Uninstall Python 3.13 and every add-on in it? [Y/N] "
if errorlevel 2 goto done
if not errorlevel 1 goto done
echo.
rem Python's own uninstaller leaves add-ons' files behind, so Pillow goes first.
if not exist "%INSTALLED%\pillow.txt" goto python_itself
"%PYTHON_EXE%" -m pip uninstall --yes pillow
if not errorlevel 1 del "%INSTALLED%\pillow.txt"
:python_itself
call winget uninstall --id Python.Python.3.13 --exact --source winget
if errorlevel 1 goto python_failed
del "%INSTALLED%\python.txt"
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
