#!/bin/bash
# Gera o pacote para os alunos, sem chaves — VÁLIDO SOMENTE PARA FINS DIDÁTICOS
cd "$(dirname "$0")" || exit 1
python3 preparar_pacote_alunos.py
