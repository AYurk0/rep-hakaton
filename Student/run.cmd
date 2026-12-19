@echo off
setlocal
cd /d "%~dp0..\42core" || exit /b 1
set "case=%~1"
set "dir=Run%case%%~2"
if not exist "%dir%" mkdir "%dir%" || exit /b 1
copy /y "..\Student\%case%\*.txt" "%dir%\" >nul || exit /b 1
copy /y "..\Student\%case%\plan.csv" "%dir%\" >nul || exit /b 1
if /I "%~2"=="View" (
  powershell.exe -NoProfile -Command "$p=Join-Path $env:dir 'Inp_Sim.txt'; (Get-Content $p).Replace('FALSE  !  Graphics','TRUE   !  Graphics') | Set-Content $p -Encoding ascii" || exit /b 1
  echo Click the camera window. P = pause or resume. Q = exit.
  42view.exe %dir% > "%dir%\run.log"
  exit /b
)
echo Running %case% with stock 42shell. Please wait...
42sh.exe %dir% > "%dir%\run.log"
if errorlevel 1 exit /b 1
echo Reports: %CD%\%dir%
powershell.exe -NoProfile -Command "$ErrorActionPreference='Stop'; foreach($line in Get-Content ('..\Student\'+$env:case+'.sha256')){$h,$n=$line.Split(' ');$stream=[IO.File]::OpenRead((Join-Path (Get-Location) ($env:dir+'\'+$n)));try{$sum=[BitConverter]::ToString([Security.Cryptography.SHA256]::Create().ComputeHash($stream)).Replace('-','')}finally{$stream.Dispose()};if($sum -ne $h){Write-Host ('New data: '+$n+'. Recheck this run with Student/check.py.');exit 2}};Write-Host 'Native reports match the verified reference run.'"
if errorlevel 1 exit /b 2
if /I "%case%"=="Lesson" echo Lesson: 2/2 targets
if /I "%case%"=="Team" echo Team: 40/40 targets
exit /b 0
