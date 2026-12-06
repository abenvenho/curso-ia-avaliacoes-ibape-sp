"""
Pequenas funções para escrever os relatórios em Markdown com números no
formato brasileiro (1.234,56).
"""
import math

import numpy as np
import pandas as pd


def numero_br(x, casas=None):
    """Formata um número no padrão brasileiro. Sem `casas`, escolhe pelo tamanho."""
    if x is None or (isinstance(x, float) and math.isnan(x)):
        return "—"
    if isinstance(x, (bool, np.bool_)):
        return "sim" if x else "não"
    if isinstance(x, (int, np.integer)):
        return f"{int(x):,}".replace(",", ".")
    x = float(x)
    if casas is None:
        a = abs(x)
        if a == 0:
            casas = 0
        elif a >= 1000:
            casas = 0
        elif a >= 10:
            casas = 1
        elif a >= 0.1:
            casas = 3
        elif a >= 1e-4:
            casas = 4
        else:
            return f"{x:.2e}".replace(".", ",")
    texto = f"{x:,.{casas}f}"
    return texto.replace(",", "X").replace(".", ",").replace("X", ".")


def tabela_md(df, casas=None, indice=False):
    """DataFrame -> tabela Markdown com números formatados."""
    d = df.copy()
    if indice:
        d = d.reset_index()
    cab = [str(c) for c in d.columns]
    linhas = ["| " + " | ".join(cab) + " |",
              "|" + "|".join("---" for _ in cab) + "|"]
    for _, row in d.iterrows():
        celulas = []
        for c in d.columns:
            v = row[c]
            if isinstance(v, (int, float, np.integer, np.floating)) and not isinstance(v, bool):
                celulas.append(numero_br(v, casas.get(c) if isinstance(casas, dict) else casas))
            else:
                celulas.append("—" if pd.isna(v) else str(v))
        linhas.append("| " + " | ".join(celulas) + " |")
    return "\n".join(linhas)
