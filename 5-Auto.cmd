@echo off
setlocal
cd /d "%~dp0" || exit /b 1
echo Extracting the selected schedule...
if not exist "42core\RunSelected" mkdir "42core\RunSelected"
tar.exe -xf "outputs\student-auto\Auto.zip" -C "42core\RunSelected" --strip-components 1
if errorlevel 1 goto failed
cd 42core
echo Running stock 42sh for 13 simulated hours. Please wait...
42sh.exe RunSelected > "RunSelected\run.log"
if errorlevel 1 goto failed
powershell.exe -NoProfile -Command "$ErrorActionPreference='Stop';foreach($line in Get-Content '..\outputs\student-auto\Auto.sha256'){$h,$n=$line.Split(' ');$stream=[IO.File]::OpenRead((Join-Path (Get-Location) ('RunSelected\'+$n)));try{$sum=[BitConverter]::ToString([Security.Cryptography.SHA256]::Create().ComputeHash($stream)).Replace('-','')}finally{$stream.Dispose()};if($sum -ne $h){Write-Host ('Different report: '+$n);exit 2}};Write-Host 'Native reports match the reference.';Get-Content '..\outputs\student-auto\score.json'"
if errorlevel 1 goto failed
pause
exit /b 0
:failed
echo Could not reproduce the reference. Check the log or run python Student/auto.py run
pause
exit /b 1
