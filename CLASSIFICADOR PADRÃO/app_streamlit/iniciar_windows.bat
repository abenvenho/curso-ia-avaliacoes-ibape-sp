@echo off
chcp 65001 >nul
cd /d "%~dp0"
echo Classificador didatico de padrao construtivo - VALIDO SOMENTE PARA FINS DIDATICOS
set PY=python
where py >nul 2>nul && set PY=py
if not exist .venv (
  echo Criando o ambiente na primeira execucao...
  %PY% -m venv .venv || goto erro
)
call .venv\Scripts\activate.bat || goto erro
python -m pip install --upgrade pip >nul
python -m pip install -r requirements.txt || goto erro
python -m streamlit run app.py
goto fim
:erro
echo.
echo Nao foi possivel iniciar. Instale o Python 3.9 ou mais recente (python.org) marcando "Add Python to PATH" e tente de novo.
pause
:fim
