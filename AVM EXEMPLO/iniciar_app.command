#!/bin/bash
# =====================================================================
#  AVM didático — abre o app no navegador (duplo clique no Finder).
#  Ambiente Python: ~/.venvs/avm-ibape (fora do OneDrive).
# =====================================================================
cd "$(dirname "$0")" || exit 1
PY="$HOME/.venvs/avm-ibape/bin/python"

if [ ! -x "$PY" ]; then
  echo "Ambiente Python não encontrado em ~/.venvs/avm-ibape."
  echo "Veja o README.md, seção 'Como rodar do zero'."
  read -n 1 -s -r -p "Pressione qualquer tecla para fechar."
  exit 1
fi

if [ ! -f "modelos_treinados/apartment/conjunto_final.joblib" ]; then
  echo "Os modelos ainda não foram treinados. Rodando as etapas 01, 02 e 03 (cerca de 20 min)..."
  "$PY" scripts/01_preparar_dados.py && "$PY" scripts/02_treinar_modelos.py && "$PY" scripts/03_validar.py || {
    echo "Algo deu errado no treino. Veja as mensagens acima."
    read -n 1 -s -r -p "Pressione qualquer tecla para fechar."
    exit 1
  }
fi

if [ ! -f "cache/mapas/setores.geojson" ]; then
  echo "Baixando as camadas do GeoSampa e gerando os mapas (precisa de internet; cerca de 5 min)..."
  "$PY" scripts/04_baixar_geosampa.py && "$PY" scripts/05_gerar_mapas.py || \
    echo "Aviso: GeoSampa/mapas não gerados; as páginas 9 e 10 ficarão incompletas."
fi

# Procura uma porta livre a partir de 8501. Outros apps Streamlit na máquina
# (ex.: quantlab) podem já estar na 8501 — foi o que causou "Port 8501 is not
# available" e abriu o app errado no navegador.
PORTA=$("$PY" scripts/porta_livre.py)
PORTA=${PORTA:-8501}

echo "Abrindo o AVM didático em http://localhost:$PORTA ..."
echo "(Para encerrar, feche esta janela ou pressione Ctrl+C.)"

# Só abre o navegador quando o servidor responde (até 60 s de espera).
( for i in $(seq 1 60); do
    if curl -s -o /dev/null "http://localhost:$PORTA/_stcore/health"; then
      open "http://localhost:$PORTA"
      break
    fi
    sleep 1
  done ) &

"$PY" -m streamlit run app/app.py --server.port "$PORTA" || {
  echo "O Streamlit encerrou com erro. Veja as mensagens acima."
  read -n 1 -s -r -p "Pressione qualquer tecla para fechar."
  exit 1
}
