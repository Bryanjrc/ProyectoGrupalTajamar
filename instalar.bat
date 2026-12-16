@echo off
setlocal
cd /d "%~dp0"
echo [1/4] Comprobando Python y Node.js...
python -c "import sys; sys.exit(sys.version_info < (3,11))" >nul 2>&1
if errorlevel 1 (
    echo Instala Python 3.14 con la opcion Add Python to PATH.
    goto error
)
node -e "const [a,b,c]=process.versions.node.split('.').map(Number);process.exit(a>=26||a===24&&b>=15||a===22&&b*1000+c>=22003?0:1)" >nul 2>&1
if errorlevel 1 (
    echo Instala Node.js 24 LTS, version 24.15 o superior.
    goto error
)
echo [2/4] Instalando el servidor...
if not exist ".venv\Scripts\python.exe" python -m venv .venv
if errorlevel 1 goto error
".venv\Scripts\python.exe" -m pip install -r requirements.txt
if errorlevel 1 goto error
echo [3/4] Preparando la web...
pushd frontend
call npm.cmd ci
if errorlevel 1 goto error
call npm.cmd run build
if errorlevel 1 goto error
popd
echo [4/4] Comprobando Azure SQL...
".venv\Scripts\python.exe" -m scripts.configurar_equipo
if errorlevel 1 goto error
echo Listo. Abre iniciar.bat para usar CampusFlow.
pause
exit /b 0

:error
echo No se ha completado la instalacion. Revisa el mensaje anterior.
pause
exit /b 1
