@echo off
setlocal
set "HORIZON_LAUNCHER_NO_SELF_UPDATE=1"
python -I -c "import sys; sys.exit(sys.version_info < (3,11))" >nul 2>&1
if not errorlevel 1 (
    python -I -B "%~dp0tools\max_launcher.py"
    goto result
)
py -3 -I -c "import sys; sys.exit(sys.version_info < (3,11))" >nul 2>&1
if errorlevel 1 (
    echo Install Python 3.11 or later and try again.
    pause
    exit /b 1
)
py -3 -I -B "%~dp0tools\max_launcher.py"
:result
set "rc=%errorlevel%"
if not "%rc%"=="0" echo See docs\max.md for setup and recovery.
pause
exit /b %rc%
