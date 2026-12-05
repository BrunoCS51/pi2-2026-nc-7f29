@echo off
setlocal
cd /d "%~dp0"
if not exist "%CD%\.venv\Scripts\python.exe" (
  echo O NeuroClass ainda nao foi instalado.
  echo Execute primeiro: INSTALAR_NEUROCLASS.bat
  pause
  exit /b 1
)
set "NEUROCLASS_SECRET=neuroclass-demonstracao-local-2026-seguro"
set "NEUROCLASS_RUNTIME_DIR=%CD%\runtime\demonstracao\atual"
set "NEUROCLASS_DATABASE_URL=sqlite:///./runtime/demonstracao/atual/neuroclass_demo.db"
if not exist "%NEUROCLASS_RUNTIME_DIR%\neuroclass_demo.db" (
  echo O ambiente de demonstracao ainda nao foi preparado.
  echo Execute novamente: INSTALAR_NEUROCLASS.bat
  pause
  exit /b 1
)
echo NeuroClass disponivel em http://127.0.0.1:8000
echo Pressione Ctrl+C para encerrar.
start "" powershell.exe -NoProfile -WindowStyle Hidden -Command "Start-Sleep -Seconds 2; Start-Process 'http://127.0.0.1:8000'"
"%CD%\.venv\Scripts\python.exe" -m uvicorn Backend.app.main:app --host 127.0.0.1 --port 8000
endlocal
