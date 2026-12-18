@echo off
setlocal
cd /d "%~dp0" || exit /b 1
cmake -S . -B ..\build\elektro -G "MinGW Makefiles" -DCMAKE_BUILD_TYPE=Release || exit /b 1
cmake --build ..\build\elektro --parallel 6
