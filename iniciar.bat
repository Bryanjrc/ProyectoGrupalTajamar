@echo off
setlocal
cd /d "%~dp0"
for %%F in (".venv\Scripts\python.exe" ".env" "frontend\dist\frontend\browser\index.html") do (
    if not exist %%F (
        echo Primero ejecuta instalar.bat.
        pause
        exit /b 1
    )
)
echo Cuando aparezca "Application startup complete", abre http://127.0.0.1:8000
echo Deja esta ventana abierta. Pulsa Ctrl+C para terminar.
".venv\Scripts\python.exe" -m uvicorn app.main:app --host 127.0.0.1 --port 8000
if errorlevel 1 pause
