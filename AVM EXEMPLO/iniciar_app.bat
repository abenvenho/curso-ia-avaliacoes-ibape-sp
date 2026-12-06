@echo off
REM =====================================================================
REM  AVM didatico - abre o app no navegador (duplo clique no Windows).
REM  Ambiente Python: %USERPROFILE%\.venvs\avm-ibape (veja o README).
REM =====================================================================
chcp 65001 > nul
set PYTHONUTF8=1
cd /d "%~dp0"
set "PY=%USERPROFILE%\.venvs\avm-ibape\Scripts\python.exe"

if not exist "%PY%" goto sem_ambiente

if not exist "modelos_treinados\apartment\conjunto_final.joblib" goto treinar
goto mapas

:treinar
echo Os modelos ainda nao foram treinados. Rodando as etapas 01, 02 e 03 - pode levar de 30 a 60 minutos...
"%PY%" scripts\01_preparar_dados.py || goto erro
"%PY%" scripts\02_treinar_modelos.py || goto erro
"%PY%" scripts\03_validar.py || goto erro

:mapas
if exist "cache\mapas\setores.geojson" goto abrir
echo Baixando as camadas do GeoSampa e gerando os mapas - precisa de internet...
"%PY%" scripts\04_baixar_geosampa.py && "%PY%" scripts\05_gerar_mapas.py
if errorlevel 1 echo Aviso: GeoSampa e mapas nao gerados; as paginas 9 e 10 ficarao incompletas.

:abrir
echo Abrindo o AVM didatico em http://localhost:8501 ...
echo Para encerrar, feche esta janela.
start "" cmd /c "timeout /t 5 /nobreak > nul & start http://localhost:8501"
"%PY%" -m streamlit run app\app.py
goto fim

:sem_ambiente
echo Ambiente Python nao encontrado em %USERPROFILE%\.venvs\avm-ibape
echo Veja o README.md, secao "Instalacao no Windows".
pause
exit /b 1

:erro
echo Algo deu errado no treino. Veja as mensagens acima.
pause
exit /b 1

:fim
