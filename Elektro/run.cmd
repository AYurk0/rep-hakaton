@echo off
setlocal
cd /d "%~dp0..\42core" || exit /b 1
set "scenario=ElektroRun"
if /i "%~1"=="3d" set "scenario=Elektro3D"
if not exist "%scenario%" mkdir "%scenario%" || exit /b 1
copy /y "..\Elektro\case\*.txt" "%scenario%\" >nul || exit /b 1
if /i "%~1"=="3d" (
    powershell.exe -NoProfile -Command "$p='Elektro3D/Inp_Sim.txt'; (Get-Content $p).Replace('FALSE  !  Graphics Front End?', 'TRUE   !  Graphics Front End?') | Set-Content $p -Encoding ascii" || exit /b 1
)
Elektro40.exe %scenario%
if errorlevel 1 exit /b 1
echo Reports: %CD%\%scenario%
