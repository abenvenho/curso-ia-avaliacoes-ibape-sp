#!/bin/bash
# AVM didático — abre os notebooks no Jupyter (duplo clique no Finder).
cd "$(dirname "$0")" || exit 1
PY="$HOME/.venvs/avm-ibape/bin/python"
if [ ! -x "$PY" ]; then
  echo "Ambiente Python não encontrado em ~/.venvs/avm-ibape. Veja o README.md."
  read -n 1 -s -r -p "Pressione qualquer tecla para fechar."
  exit 1
fi
echo "Abrindo o Jupyter na pasta notebooks. Para encerrar, feche esta janela."
"$PY" -m jupyter lab --notebook-dir=notebooks
