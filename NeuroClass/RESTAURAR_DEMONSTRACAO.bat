@echo off
setlocal
cd /d "%~dp0"
if not exist "%CD%\.venv\Scripts\python.exe" (
  echo O NeuroClass ainda nao foi instalado.
  echo Execute primeiro: INSTALAR_NEUROCLASS.bat
  pause
  exit /b 1
)
echo Esta operacao restaura SOMENTE runtime\demonstracao\atual.
set /p "CONFIRMA=Deseja continuar? Digite RESTAURAR: "
if /I not "%CONFIRMA%"=="RESTAURAR" (
  echo Operacao cancelada.
  exit /b 1
)
"%CD%\.venv\Scripts\python.exe" preparar_demonstracao.py restore
if errorlevel 1 (
  echo A restauracao falhou. Verifique se o NeuroClass esta encerrado.
  pause
  exit /b 1
)
echo Restauracao concluida.
pause
endlocal
