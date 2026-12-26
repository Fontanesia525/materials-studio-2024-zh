@echo off
setlocal
pushd "%~dp0" || exit /b 1
py -3 -I -B -c "import sys, tkinter;sys.exit(sys.version_info[:2]<(3,10))" >nul 2>&1
if not errorlevel 1 (
  py -3 -I -B -X utf8 "%~dp0mszh.py"
  if errorlevel 1 pause
  goto :done
)
python -I -B -c "import sys, tkinter;sys.exit(sys.version_info[:2]<(3,10))" >nul 2>&1
if not errorlevel 1 (
  python -I -B -X utf8 "%~dp0mszh.py"
  if errorlevel 1 pause
  goto :done
)
echo Requires Python 3.10+ with Tcl/Tk. See README.md.
pause
:done
popd
endlocal
