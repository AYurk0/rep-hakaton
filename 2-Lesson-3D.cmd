@echo off
cd /d "%~dp0" || exit /b 1
call Student\run.cmd Lesson View
if errorlevel 1 echo Check the run log and input files.
pause
