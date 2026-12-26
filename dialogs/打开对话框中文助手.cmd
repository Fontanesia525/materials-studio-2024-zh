@echo off
setlocal
pushd "%~dp0" || exit /b 1
py -3 -I -B -c "import sys, tkinter;sys.exit(sys.version_info[:2]<(3,10))" >nul 2>&1
if not errorlevel 1 (
  where pyw.exe >nul 2>&1
  if not errorlevel 1 (
    start "" pyw.exe -3 -I -B -X utf8 "%~dp0dialogcn.py"
    goto :done
  )
  py -3 -I -B -X utf8 "%~dp0dialogcn.py"
  if errorlevel 1 pause
  goto :done
)
python -I -B -c "import sys, tkinter;sys.exit(sys.version_info[:2]<(3,10))" >nul 2>&1
if not errorlevel 1 (
  where pythonw.exe >nul 2>&1
  if not errorlevel 1 (
    start "" pythonw.exe -I -B -X utf8 "%~dp0dialogcn.py"
    goto :done
  )
  python -I -B -X utf8 "%~dp0dialogcn.py"
  if errorlevel 1 pause
  goto :done
)
echo This offline helper requires Python 3.10+ with Tcl/Tk.
echo Please read the included Chinese instructions.
pause
:done
popd
endlocal
