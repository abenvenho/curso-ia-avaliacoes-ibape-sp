#!/bin/bash
# Classificador didático de padrão construtivo — VÁLIDO SOMENTE PARA FINS DIDÁTICOS
cd "$(dirname "$0")" || exit 1
if ! command -v python3 >/dev/null 2>&1; then
  echo "Python 3 não encontrado. Instale a partir de https://www.python.org/downloads/ e tente de novo."
  read -r -p "Pressione Enter para sair."
  exit 1
fi
if [ ! -d .venv ]; then
  echo "Criando o ambiente na primeira execução..."
  python3 -m venv .venv || { read -r -p "Falhou. Pressione Enter para sair."; exit 1; }
fi
source .venv/bin/activate
python -m pip install --upgrade pip >/dev/null
python -m pip install -r requirements.txt || { read -r -p "Falha na instalação. Pressione Enter para sair."; exit 1; }
python -m streamlit run app.py
