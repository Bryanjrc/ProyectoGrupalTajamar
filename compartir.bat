@echo off
setlocal
cd /d "%~dp0"
if not exist ".venv\Scripts\python.exe" (
    echo Primero configura CampusFlow en este ordenador siguiendo el README.
    pause
    exit /b 1
)
".venv\Scripts\python.exe" scripts\compartir.py
if errorlevel 1 pause
