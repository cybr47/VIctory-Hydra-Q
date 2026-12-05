@echo off
rem Hydra-Q rig profile: Ryzen 5 5600 (6C/12T), RTX 3060 12 GB, 32 GB RAM, 1920x1080 monitor.
rem Series X, DLSS Balanced, frame generation off. Each step adds ONE change on top of the one
rem before it, so two neighbouring steps are an A/B of that change alone (docs\rig-5600-3060.md).
rem
rem   Play-Rig-5600-3060.cmd s   stock Hydra 60d36c7 (victory-stock-60d36c7.exe), step 0's settings
rem   Play-Rig-5600-3060.cmd 0   Hydra-Q control: every experiment off, stock-equivalent (catches
rem                              a regression of the ported code itself against "s")
rem   Play-Rig-5600-3060.cmd 1   + 2560x1440 output (VICTORY_NATIVE_1440P=1); stock Auto-Tune keeps
rem                              3840x2160 on a 12 GB card. Steps 2-4 keep 2560x1440.
rem   Play-Rig-5600-3060.cmd 2   + skinned meshes (skin, hair) waited for (VICTORY_CHARACTER_WAIT=1)
rem   Play-Rig-5600-3060.cmd 3   + DLSS told the camera planes nearer first (VICTORY_DLSS_PLANES_ORDER=1)
rem   Play-Rig-5600-3060.cmd 4   + NIS sharpening of DLSS's output (VICTORY_SHARPEN=0.5; F1 changes it live)
rem   Play-Rig-5600-3060.cmd 5   + the NaN scrub keeps infinities (VICTORY_NAN_SCRUB_HOLD=1): a sky or
rem                              sun texel past the float range is 65504, not a black 0
rem   Play-Rig-5600-3060.cmd 6   + exact NVIDIA float forms instead of the fast ones
rem                              (VICTORY_FAST_FLOAT=0 VICTORY_HOST_FLOAT=23); a cold shader cache
rem   Play-Rig-5600-3060.cmd 7   + fast float's two parts that make no NaN back on (VICTORY_FAST_FLOAT=18:
rem                              multiply-adds and the compact sine/cosine); exact forms kept
rem
rem Suffixes, after the number (only one change each):
rem   h   run the face relocation pass (02384a60fda6f2d0) Play-VIctory.cmd leaves out ("2h" vs "2")
rem   f   AMD FSR 3 frame generation 2x ("4f" vs "4"); the logs keep rendered and shown fps apart
rem   w   the water's tile light fixes for 32-lane cards (VICTORY_WATER_LOCAL_PLAIN=1,
rem       VICTORY_WATER_ALL_WRITE=1; "5w" vs "5"); a few shaders translate again
rem
rem No argument: step 4 (steps 5 to 7 are under test). Each run's log goes to bench-logs\, and the F1 menu file is a fresh one
rem per run there, so a choice saved in F1 never leaks into the next step. Then:
rem   python scripts\rig-bench-summary.py bench-logs\step*.log
setlocal EnableExtensions
rem A run that ended abnormally (a launcher error) can leave its VICTORY_* settings in this
rem console: start every step from none, so no step inherits another's (VICTORY_GAME_DIR kept).
for /f "delims==" %%V in ('set VICTORY_ 2^>nul') do if /i not "%%V"=="VICTORY_GAME_DIR" set "%%V="
set "ROOT=%~dp0"
if "%ROOT:~-1%"=="\" set "ROOT=%ROOT:~0,-1%"
set "STEP=%~1"
if "%STEP%"=="" set "STEP=4"
set "STEPNUM=%STEP:h=%"
set "STEPNUM=%STEPNUM:f=%"
set "STEPNUM=%STEPNUM:w=%"
set "FACES=0"
set "FG=0"
set "WATER=0"
if /i not "%STEP:h=%"=="%STEP%" set "FACES=1"
if /i not "%STEP:f=%"=="%STEP%" set "FG=1"
if /i not "%STEP:w=%"=="%STEP%" set "WATER=1"

rem "s": the stock build, with step 0's settings.
if /i "%STEPNUM%"=="s" (
    set "STEPNUM=0"
    set "VICTORY_RUNNER=%ROOT%\victory-stock-60d36c7.exe"
)
if "%STEPNUM%"=="" goto :bad_step
for /f "delims=0123456789" %%X in ("%STEPNUM%") do goto :bad_step
if %STEPNUM% GTR 7 goto :bad_step
if defined VICTORY_RUNNER if not exist "%VICTORY_RUNNER%" (
    echo Not found: %VICTORY_RUNNER%
    echo Step "s" needs the stock build beside this file ^(the CI artifact has it^).
    exit /b 2
)

rem ---- The fixed part: the same in every step ----
set "VICTORY_RIG_STEP=%STEP%"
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
rem Play-VIctory.cmd's own defaults, named here so the log shows them in every step.
set "VICTORY_NAN_SCRUB=1"
set "VICTORY_FAST_FLOAT=1"

rem ---- The steps (cumulative) ----
set "VICTORY_NATIVE_1440P=0"
set "VICTORY_CHARACTER_WAIT=0"
set "VICTORY_DLSS_PLANES_ORDER=0"
set "VICTORY_SHARPEN=0"
if %STEPNUM% GEQ 1 set "VICTORY_NATIVE_1440P=1"
if %STEPNUM% GEQ 2 set "VICTORY_CHARACTER_WAIT=1"
if %STEPNUM% GEQ 3 set "VICTORY_DLSS_PLANES_ORDER=1"
set "VICTORY_NAN_SCRUB_HOLD=0"
set "VICTORY_HOST_FLOAT=0"
if %STEPNUM% GEQ 4 set "VICTORY_SHARPEN=0.5"
if %STEPNUM% GEQ 5 set "VICTORY_NAN_SCRUB_HOLD=1"
if %STEPNUM% GEQ 6 (
    set "VICTORY_FAST_FLOAT=0"
    set "VICTORY_HOST_FLOAT=23"
)
if %STEPNUM% GEQ 7 set "VICTORY_FAST_FLOAT=18"
set "VICTORY_WATER_LOCAL_PLAIN=0"
set "VICTORY_WATER_ALL_WRITE=0"
if "%WATER%"=="1" (
    set "VICTORY_WATER_LOCAL_PLAIN=1"
    set "VICTORY_WATER_ALL_WRITE=1"
)
rem The stock default (Play-VIctory.cmd), named here so the log shows it in every step.
set "VICTORY_LEAVE_OUT=02384a60fda6f2d0,731a39171b568298"
if "%FACES%"=="1" set "VICTORY_LEAVE_OUT=731a39171b568298"
if "%FG%"=="1" (
    set "VICTORY_FSR_FRAMEGEN=1"
    set "VICTORY_FRAMEGEN_X=2"
)

rem ---- Where the run's log and F1 file go ----
if not exist "%ROOT%\bench-logs" mkdir "%ROOT%\bench-logs"
for /f "usebackq delims=" %%T in (`powershell -NoProfile -Command "Get-Date -Format yyyyMMdd-HHmmss"`) do set "STAMP=%%T"
set "VICTORY_LOG_FILE=%ROOT%\bench-logs\step%STEP%-%STAMP%.log"
set "VICTORY_MENU_FILE=%ROOT%\bench-logs\menu-step%STEP%-%STAMP%.txt"

echo.
echo  Rig profile  : Ryzen 5 5600 / RTX 3060 12 GB / 32 GB / 1080p
echo  Step         : %STEP%   (Series X, DLSS %VICTORY_DLSS_MODE%)
if defined VICTORY_RUNNER echo  Build        : %VICTORY_RUNNER%
echo  1440p output : %VICTORY_NATIVE_1440P%   character wait: %VICTORY_CHARACTER_WAIT%   planes order: %VICTORY_DLSS_PLANES_ORDER%   sharpen: %VICTORY_SHARPEN%
echo  NaN hold     : %VICTORY_NAN_SCRUB_HOLD%   fast float: %VICTORY_FAST_FLOAT%   host float: %VICTORY_HOST_FLOAT%
echo  Leave out    : %VICTORY_LEAVE_OUT%
echo  FSR 3 FG     : %VICTORY_FSR_FRAMEGEN% (x%VICTORY_FRAMEGEN_X%)   water fixes: %WATER%
echo  Log          : %VICTORY_LOG_FILE%
echo.
call "%ROOT%\Play-VIctory.cmd" %2 %3 %4 %5 %6 %7 %8 %9
endlocal & exit /b %errorlevel%

:bad_step
echo Unknown step "%STEP%": use s or 0 to 7, with h, f and/or w after the number.
endlocal & exit /b 2
