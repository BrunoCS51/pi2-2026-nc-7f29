@echo off
setlocal EnableExtensions
cd /d "%~dp0"

echo ==============================================
echo  Instalacao local do NeuroClass
echo ==============================================

where py >nul 2>nul
if not errorlevel 1 (
  set "PYTHON_LAUNCHER=py -3"
) else (
  where python >nul 2>nul
  if errorlevel 1 (
    echo ERRO: Python 3.11 ou superior nao foi encontrado no PATH.
    echo Instale o Python e marque a opcao de adiciona-lo ao PATH.
    exit /b 1
  )
  set "PYTHON_LAUNCHER=python"
)

%PYTHON_LAUNCHER% -c "import sys; raise SystemExit(0 if sys.version_info >= (3, 11) else 1)"
if errorlevel 1 (
  echo ERRO: o NeuroClass exige Python 3.11 ou superior.
  exit /b 1
)

if not exist ".venv\Scripts\python.exe" (
  echo [1/5] Criando o ambiente virtual...
  %PYTHON_LAUNCHER% -m venv .venv
  if errorlevel 1 goto :erro
) else (
  echo [1/5] Ambiente virtual ja existente.
)

echo [2/5] Atualizando o instalador de pacotes...
".venv\Scripts\python.exe" -m pip install --upgrade pip
if errorlevel 1 goto :erro

echo [3/5] Instalando as dependencias do NeuroClass...
".venv\Scripts\python.exe" -m pip install -r requirements.txt
if errorlevel 1 goto :erro

echo [4/5] Extraindo os seis periodos demonstrativos...
powershell.exe -NoProfile -ExecutionPolicy Bypass -Command "Expand-Archive -LiteralPath 'DATASET_PARA_SIMULACAO_NA_APRESENTACAO\periodos_01_06.zip' -DestinationPath 'DATASET_PARA_SIMULACAO_NA_APRESENTACAO' -Force"
if errorlevel 1 goto :erro

echo [5/5] Restaurando e verificando a demonstracao...
".venv\Scripts\python.exe" preparar_demonstracao.py restore
if errorlevel 1 goto :erro
".venv\Scripts\python.exe" preparar_demonstracao.py status
if errorlevel 1 goto :erro

echo.
echo Instalacao concluida com sucesso.
echo Execute INICIAR_NEUROCLASS.bat para abrir o sistema.
exit /b 0

:erro
echo.
echo ERRO: a instalacao nao foi concluida.
echo Verifique a conexao com a internet, a versao do Python e as mensagens acima.
exit /b 1
