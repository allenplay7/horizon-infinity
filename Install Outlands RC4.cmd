@echo off
setlocal
set "HORIZON_LAUNCHER_NO_SELF_UPDATE=1"
echo Horizon Infinity - Outlands RC4 for Horizon Launcher
echo Close the game and launcher before continuing.
echo This installs or verifies the 49-mod edition and selects it for Play.
echo Existing profiles will not be upgraded or overwritten.
pause
python -I -c "import sys; sys.exit(sys.version_info < (3,11))" >nul 2>&1
if not errorlevel 1 (
    python -I -B "%~dp0tools\install-registry.py" --ensure --select
    goto result
)
py -3 -I -c "import sys; sys.exit(sys.version_info < (3,11))" >nul 2>&1
if errorlevel 1 (
    echo Python 3.11 or later is required for this helper.
    echo You can also import Horizon Infinity: Outlands in Horizon Launcher's Modpacks tab.
    pause
    exit /b 1
)
py -3 -I -B "%~dp0tools\install-registry.py" --ensure --select
:result
set "rc=%errorlevel%"
if not "%rc%"=="0" echo Setup stopped. See https://github.com/allenplay7/horizon-infinity/tree/main/registry
pause
exit /b %rc%
