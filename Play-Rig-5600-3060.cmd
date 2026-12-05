@echo off
rem Hydra-Q rig profile: Ryzen 5 5600 (6C/12T), RTX 3060 12 GB, 32 GB RAM, 1920x1080 monitor.
rem Series X, DLSS Balanced, frame generation off. Each step adds ONE change on top of the one
rem before it, so two neighbouring steps are an A/B of that change alone (docs\rig-5600-3060.md).
rem
rem   Play-Rig-5600-3060.cmd 0   Stage 18 as it ships for a 12 GB card (3840x2160 output)
rem   Play-Rig-5600-3060.cmd 1   + 2560x1440 output (VICTORY_NATIVE_1440P=1)
rem   Play-Rig-5600-3060.cmd 2   + skinned meshes (skin, hair) waited for (VICTORY_CHARACTER_WAIT=1)
rem   Play-Rig-5600-3060.cmd 3   + DLSS told the camera planes nearer first (VICTORY_DLSS_PLANES_ORDER=1)
rem   Play-Rig-5600-3060.cmd 4   + NIS sharpening of DLSS's output (VICTORY_SHARPEN=0.5; F1 changes it live)
rem   Play-Rig-5600-3060.cmd 2h  step 2 with the face relocation pass run, not left out (A/B, costs GPU time)
rem
rem No argument: the highest step. The log of each run goes to bench-logs\, and the F1 menu
rem file is a fresh one per run there, so a choice saved in F1 never leaks into the next step.
rem Summarise a run:  python scripts\rig-bench-summary.py bench-logs\<log file>
setlocal
set "ROOT=%~dp0"
if "%ROOT:~-1%"=="\" set "ROOT=%ROOT:~0,-1%"
set "STEP=%~1"
if "%STEP%"=="" set "STEP=4"
set "STEPNUM=%STEP:h=%"

rem ---- The fixed part: the same in every step ----
set "VICTORY_CONSOLE=series-x"
set "VICTORY_DLSS=1"
set "VICTORY_DLSS_MODE=balanced"
set "VICTORY_FRAMEGEN=0"
set "VICTORY_FSR_FRAMEGEN=0"
set "VICTORY_FRAMEGEN_X=0"
set "VICTORY_PIPELINE_WORKERS=4"
set "VICTORY_DSTORAGE_WORKERS=4"
set "VICTORY_CARD_WINDOWS_MB=3200"
set "VICTORY_CARD_WINDOWS_IDLE_MS=20000"

rem ---- The steps (cumulative) ----
set "VICTORY_NATIVE_1440P=0"
set "VICTORY_CHARACTER_WAIT=0"
set "VICTORY_DLSS_PLANES_ORDER=0"
set "VICTORY_SHARPEN=0"
if %STEPNUM% GEQ 1 set "VICTORY_NATIVE_1440P=1"
if %STEPNUM% GEQ 2 set "VICTORY_CHARACTER_WAIT=1"
if %STEPNUM% GEQ 3 set "VICTORY_DLSS_PLANES_ORDER=1"
if %STEPNUM% GEQ 4 set "VICTORY_SHARPEN=0.5"
rem "h" after the number: run the face relocation pass (02384a60fda6f2d0) that Play-VIctory.cmd
rem leaves out for speed; heat haze stays left out.
if /i not "%STEP%"=="%STEPNUM%" set "VICTORY_LEAVE_OUT=731a39171b568298"

rem ---- Where the run's log and F1 file go ----
if not exist "%ROOT%\bench-logs" mkdir "%ROOT%\bench-logs"
for /f "usebackq delims=" %%T in (`powershell -NoProfile -Command "Get-Date -Format yyyyMMdd-HHmmss"`) do set "STAMP=%%T"
set "VICTORY_LOG_FILE=%ROOT%\bench-logs\step%STEP%-%STAMP%.log"
set "VICTORY_MENU_FILE=%ROOT%\bench-logs\menu-step%STEP%-%STAMP%.txt"

echo.
echo  Rig profile  : Ryzen 5 5600 / RTX 3060 12 GB / 32 GB / 1080p
echo  Step         : %STEP%   (Series X, DLSS %VICTORY_DLSS_MODE%, frame generation off)
echo  1440p output : %VICTORY_NATIVE_1440P%   character wait: %VICTORY_CHARACTER_WAIT%   planes order: %VICTORY_DLSS_PLANES_ORDER%   sharpen: %VICTORY_SHARPEN%
if defined VICTORY_LEAVE_OUT echo  Leave out    : %VICTORY_LEAVE_OUT%
echo  Log          : %VICTORY_LOG_FILE%
echo.
call "%ROOT%\Play-VIctory.cmd" %2 %3 %4 %5 %6 %7 %8 %9
endlocal
