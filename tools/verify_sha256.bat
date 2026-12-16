@echo off
setlocal
cd /d "%~dp0"
powershell -NoProfile -ExecutionPolicy Bypass -File "%~dp0verify_sha256.ps1"
set "CODE=%ERRORLEVEL%"
echo.
if not "%CODE%"=="0" echo Verification FAILED. Do not run the program; obtain a fresh copy.
if "%CODE%"=="0" echo Verification OK.
if /i not "%~1"=="/nopause" pause
exit /b %CODE%
