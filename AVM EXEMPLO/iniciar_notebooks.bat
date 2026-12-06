@echo off
REM AVM didatico - abre os notebooks no Jupyter (duplo clique no Windows).
chcp 65001 > nul
set PYTHONUTF8=1
cd /d "%~dp0"
set "PY=%USERPROFILE%\.venvs\avm-ibape\Scripts\python.exe"
if not exist "%PY%" (
  echo Ambiente Python nao encontrado. Veja o README.md, secao "Instalacao no Windows".
  pause
  exit /b 1
)
echo Abrindo o Jupyter na pasta notebooks. Para encerrar, feche esta janela.
"%PY%" -m jupyter lab --notebook-dir=notebooks
