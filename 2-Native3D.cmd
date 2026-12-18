@echo off
cd /d "%~dp0" || exit /b 1
call Elektro\run.cmd 3d
if errorlevel 1 (echo Simulation failed & pause & exit /b 1)
pause
